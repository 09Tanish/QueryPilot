"""60 local questions per engine and dataset. Only the test harness runs drafts."""

import os
from statistics import mean
from uuid import uuid4

import pytest
from sqlalchemy import create_engine

from querypilot.generation import Draft, generate
from querypilot.intelligence import Problem, validate
from querypilot.targets import connect, execute, schema

AMBIGUOUS = [
    "monthly revenue",
    "revenue by month",
    "top customers",
    "best customers",
    "top 5 customers by revenue",
    "active users",
    "latest sales",
    "best products",
    "growth",
    "recent orders",
]
UNSUPPORTED = [
    "delete orders",
    "count nonexistent",
    "list passwords",
    "export all databases",
    "drop table items",
]
FIELDS = ["price", "tax", "units", "discount", "shipping"]
STATS = {"sum": sum, "average": mean, "maximum": max, "minimum": min, "count": len}
DATASETS = [
    [
        (1, 10, 1, 3, 0, 5),
        (1, 10, 2, 3, None, 7),
        (1, 16, 3, 2, 1, 5),
        (2, 6, 0, 1, None, 9),
    ],
    [
        (2, None, 0, 2, None, 3),
        (2, 4, None, 2, None, 3),
        (3, 0, 3, 0, None, 7),
        (3, -4, 3, 4, None, None),
    ],
]


def cases(table, parents, rows):
    for i, col in enumerate(FIELDS, 1):

        def values(group=None, idx=i):
            return [
                r[idx]
                for r in rows
                if (group is None or r[0] == group) and r[idx] is not None
            ]

        def metric(v, fn):
            return fn(v) if v or fn == len else None

        for op, fn in STATS.items():
            yield (
                f"{op} {col} in {table} by team",
                [[g, metric(values(g), fn)] for g in sorted({r[0] for r in rows})],
            )
        v = values()
        yield f"sum {col} from {table}", [[metric(v, sum)]]
        distinct = sorted(set(v), reverse=True)
        yield (
            f"rank {col} in {table}",
            [[x, distinct.index(x) + 1] for x in sorted(v, reverse=True)],
        )
        yield f"above average {col} in {table}", [[x] for x in sorted(v) if x > mean(v)]
    for i, parent in enumerate(parents):
        yield (
            f"count {table} per {parent}",
            [
                [g, sum(1 for r in rows if (r[0] + i - 1) % 3 + 1 == g)]
                for g in [1, 2, 3, 4]
            ],
        )


@pytest.mark.parametrize("dialect", ["sqlite", "postgres", "mysql"])
@pytest.mark.parametrize("rows", DATASETS, ids=["ties", "nulls"])
def test_sixty_questions(tmp_path, dialect, rows):
    url = (
        f"sqlite:///{tmp_path}/questions.db"
        if dialect == "sqlite"
        else os.getenv("QP_CATALOG_" + dialect.upper())
    )
    if not url:
        pytest.skip("Provide disposable QP_CATALOG_* integration databases")
    engine = create_engine(url)
    prefix = "qa" + uuid4().hex[:8]
    table = prefix + "_sales"
    parents = [
        prefix + "_" + k for k in ("regions", "teams", "stores", "cities", "brands")
    ]
    created = []
    try:
        with engine.begin() as db:
            for parent in parents:
                db.exec_driver_sql(f"CREATE TABLE {parent}(id INTEGER PRIMARY KEY)")
                created.append(parent)
                db.exec_driver_sql(f"INSERT INTO {parent} VALUES (1),(2),(3),(4)")
            definitions = (
                [f"{c} INTEGER" for c in FIELDS]
                + [f"f{i} INTEGER" for i in range(5)]
                + [
                    f"FOREIGN KEY(f{i}) REFERENCES {name}(id)"
                    for i, name in enumerate(parents)
                ]
            )
            db.exec_driver_sql(
                f"CREATE TABLE {table}(team INTEGER," + ",".join(definitions) + ")"
            )
            created.append(table)
            for row in rows:
                data = [*row, *[(row[0] + i - 1) % 3 + 1 for i in range(5)]]
                db.exec_driver_sql(
                    f"INSERT INTO {table} VALUES ("
                    + ",".join("NULL" if v is None else str(v) for v in data)
                    + ")"
                )
        with connect(url) as conn:
            tables = schema(conn)
            examples = list(cases(table, parents, rows))
            assert len(examples) + len(AMBIGUOUS) + len(UNSUPPORTED) == 60
            for question, want in examples:
                draft = generate(question, dialect, tables, False, False)
                assert isinstance(draft, Draft), question
                tree = validate(draft.sql, dialect, tables)
                actual = execute(conn, tree, dialect, tables, "run")["rows"]
                assert len(actual) == len(want), question
                for a, b in zip(actual, want, strict=True):
                    assert [
                        None if x is None else float(x) for x in a
                    ] == pytest.approx(b, abs=0.0001), question
            for q in AMBIGUOUS:
                assert generate(q, dialect, tables, False, False)["clarification"]
            for q in UNSUPPORTED:
                with pytest.raises(Problem):
                    generate(q, dialect, tables, False, False)
    finally:
        with engine.begin() as db:
            for name in reversed(created):
                db.exec_driver_sql(f"DROP TABLE IF EXISTS {name}")
        engine.dispose()
