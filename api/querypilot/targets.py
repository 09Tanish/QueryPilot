"""Operator-provisioned, isolated read-only data sources."""

import math
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter
from urllib.parse import quote

from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import NullPool

from .intelligence import Problem, render

DRIVERS = {
    "postgresql+psycopg": "postgres",
    "mysql+pymysql": "mysql",
    "sqlite": "sqlite",
}
ROW_LIMIT = 200


def check_url(url, production):
    parsed = make_url(url)
    dialect = DRIVERS.get(parsed.drivername)
    if not dialect or not parsed.database:
        raise ValueError("Choose a supported driver and database")
    if dialect == "sqlite":
        if (
            not Path(parsed.database).is_absolute()
            or not Path(parsed.database).is_file()
        ):
            raise ValueError("Use an absolute path to an existing SQLite file")
    elif production:
        if dialect == "postgres" and parsed.query.get("sslmode") != "verify-full":
            raise ValueError("PostgreSQL requires sslmode=verify-full")
        if dialect == "mysql" and not parsed.query.get("ssl_ca"):
            raise ValueError("MySQL requires ssl_ca")
    return dialect


def engine_for(url, production):
    dialect = check_url(url, production)
    if dialect == "sqlite":
        path = Path(make_url(url).database).resolve()

        def connect():
            con = sqlite3.connect(
                "file:" + quote(str(path)) + "?mode=ro", uri=True, timeout=2
            )
            con.execute("PRAGMA trusted_schema=OFF")
            con.execute("PRAGMA query_only=ON")
            con.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1_000_000)
            con.setlimit(sqlite3.SQLITE_LIMIT_COLUMN, 250)
            return con

        return create_engine("sqlite://", creator=connect, poolclass=NullPool)
    kw = {"connect_timeout": 4}
    if dialect == "postgres":
        kw["options"] = (
            "-c default_transaction_read_only=on -c statement_timeout=5000 -c lock_timeout=1500"
        )
    else:
        kw.update(read_timeout=6, write_timeout=5, local_infile=False)
        if production:
            kw["ssl_verify_identity"] = True
            kw["ssl_verify_cert"] = True
    return create_engine(url, connect_args=kw, poolclass=NullPool, hide_parameters=True)


@contextmanager
def connect(url, production=False):
    engine = None
    try:
        engine = engine_for(url, production)
        with engine.connect() as conn:
            if conn.dialect.name == "postgresql":
                conn.exec_driver_sql("SET TRANSACTION READ ONLY")
                conn.exec_driver_sql("SET LOCAL search_path TO pg_catalog, public")
                conn.exec_driver_sql("SET LOCAL statement_timeout = 5000")
            elif conn.dialect.name == "mysql":
                conn.exec_driver_sql("SET SESSION MAX_EXECUTION_TIME=5000")
                conn.exec_driver_sql("SET SESSION lock_wait_timeout=3")
                conn.exec_driver_sql("START TRANSACTION READ ONLY")
            try:
                yield conn
            finally:
                conn.rollback()
    except (SQLAlchemyError, sqlite3.Error, ValueError, OSError) as exc:
        msg = str(getattr(exc, "orig", exc)).lower()
        detail = "Database unavailable or query rejected. Check the connection, SQL types and reader permissions."
        if any(
            x in msg for x in ("timeout", "interrupted", "execution time", "timed out")
        ):
            detail = "The database time limit was reached. Filter the query or simplify its joins."
        if "division by zero" in msg:
            detail = (
                "Division by zero. Use NULLIF(denominator, 0) to return NULL instead."
            )
        if "group by" in msg:
            detail = "Include each non-aggregated column in GROUP BY or apply an aggregate function."
        raise Problem(detail) from None
    finally:
        if engine is not None:
            engine.dispose()


def schema(conn):
    inspector = inspect(conn)
    ns = "public" if conn.dialect.name == "postgresql" else None
    names = inspector.get_table_names(schema=ns)
    if len(names) > 100:
        raise Problem(
            "More than 100 tables detected. Connect a narrower reporting schema."
        )
    tables = []
    for name in sorted(names):
        pk = inspector.get_pk_constraint(name, schema=ns)["constrained_columns"]
        columns = [
            dict(
                name=c["name"],
                type=str(c["type"]),
                pk=c["name"] in pk,
                nullable=c.get("nullable", True),
            )
            for c in inspector.get_columns(name, schema=ns)
        ]
        indexes = [
            dict(
                name=i["name"], columns=i["column_names"], unique=bool(i.get("unique"))
            )
            for i in inspector.get_indexes(name, schema=ns)
        ]
        # Some dialects expose UNIQUE constraints separately from physical indexes.
        for key in inspector.get_unique_constraints(name, schema=ns):
            cols = key["column_names"]
            if cols and not any(i["unique"] and i["columns"] == cols for i in indexes):
                indexes.append(
                    dict(
                        name=key["name"] or "UNIQUE (" + ", ".join(cols) + ")",
                        columns=cols,
                        unique=True,
                    )
                )
        indexes.sort(key=lambda i: i["name"] or "")
        fks = [
            dict(
                columns=k["constrained_columns"],
                table=k["referred_table"],
                references=k["referred_columns"],
            )
            for k in inspector.get_foreign_keys(name, schema=ns)
            if k["referred_table"] in names
            and k.get("referred_schema") in (None, ns or inspector.default_schema_name)
        ]
        fks.sort(key=lambda k: (k["table"], str(k["columns"]), str(k["references"])))
        tables.append(dict(name=name, columns=columns, indexes=indexes, foreign=fks))
    return tables


def cell(value):
    if value is None or isinstance(value, (int, bool)):
        return value
    if isinstance(value, float) and math.isfinite(value):
        return value
    if isinstance(value, (bytes, memoryview)):
        return f"[{len(value)} bytes]"
    return str(value)[:2048]


def guard_sqlite(conn, tables):
    allowed = {t["name"] for t in tables}

    def authorize(op, table, field, db, source):
        if op == sqlite3.SQLITE_READ and table in allowed:
            return sqlite3.SQLITE_OK
        if op in {
            sqlite3.SQLITE_SELECT,
            sqlite3.SQLITE_FUNCTION,
            sqlite3.SQLITE_RECURSIVE,
        }:
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY

    raw = conn.connection.driver_connection
    end = perf_counter() + 5
    raw.set_progress_handler(lambda: int(perf_counter() > end), 1000)
    raw.set_authorizer(authorize)


def plan_nodes(result, dialect):
    nodes = []
    if dialect == "postgres":

        def visit(node, depth):
            label = node["Node Type"]
            if node.get("Relation Name"):
                label += " on " + node["Relation Name"]
            nodes.append(
                dict(
                    depth=depth,
                    label=label,
                    cost=node.get("Total Cost"),
                    rows=node.get("Plan Rows"),
                    ms=node.get("Actual Total Time"),
                )
            )
            for child in node.get("Plans", []):
                visit(child, depth + 1)

        visit(result.scalar_one()[0]["Plan"], 0)
    elif dialect == "sqlite":
        levels = {0: 0}
        for i, parent, _, detail in result:
            depth = levels.get(parent, 0)
            levels[i] = depth + 1
            nodes.append(dict(depth=depth, label=detail))
    else:
        for item in result.mappings():
            nodes.append(
                dict(
                    depth=0,
                    label=f"{item['table'] or 'Result'} · {item['type'] or 'constant'} · {item['Extra'] or item['key'] or 'no index'}",
                    rows=item["rows"],
                )
            )
    for node in nodes:
        label = node["label"].lower()
        node["warning"] = any(
            x in label
            for x in ("seq scan", "scan ", "temp b-tree", "· all ·", "filesort")
        )
    return nodes


def statement(tree, dialect, action):
    query = tree.copy()
    limit = query.args.get("limit")
    if limit and (not limit.expression.is_int or int(limit.expression.name) < 0):
        raise Problem("Use a non-negative integer LIMIT.")
    if not limit or int(limit.expression.name) > ROW_LIMIT:
        query = query.limit(ROW_LIMIT + 1)
    sql = render(query, dialect)
    if action in ("plan", "profile"):
        if action == "profile" and dialect != "postgres":
            raise Problem("EXPLAIN ANALYZE is available only for PostgreSQL.")
        prefix = {
            "postgres": "EXPLAIN (FORMAT JSON) ",
            "sqlite": "EXPLAIN QUERY PLAN ",
            "mysql": "EXPLAIN ",
        }[dialect]
        if action == "profile":
            prefix = "EXPLAIN (ANALYZE, FORMAT JSON) "
        return prefix + sql
    return sql


def execute(conn, tree, dialect, tables, action):
    if dialect == "sqlite":
        guard_sqlite(conn, tables)
    sql = statement(tree, dialect, action)
    start = perf_counter()
    result = dict(columns=[], rows=[], plan=[], truncated=False)
    if action in ("plan", "profile"):
        result["plan"] = plan_nodes(
            conn.exec_driver_sql(sql, execution_options={"no_parameters": True}),
            dialect,
        )
    else:
        with conn.exec_driver_sql(
            sql, execution_options={"no_parameters": True, "stream_results": True}
        ) as cursor:
            result["columns"] = list(cursor.keys())
            if len(result["columns"]) > 100:
                raise Problem("Select at most 100 columns.")
            size = 0
            for row in cursor:
                values = [cell(v) for v in row]
                size += sum(len(str(v).encode()) for v in values)
                if len(result["rows"]) == ROW_LIMIT or size > 1_000_000:
                    result["truncated"] = True
                    break
                result["rows"].append(values)
    result["duration"] = round((perf_counter() - start) * 1000, 3)
    return result
