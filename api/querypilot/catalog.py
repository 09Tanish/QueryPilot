"""Record structural changes without persisting rows or connection strings."""

import json

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from .access import digest
from .intelligence import Problem
from .store import Catalog, now

PLANS = {
    "sqlite": "EXPLAIN QUERY PLAN",
    "postgres": "EXPLAIN (FORMAT JSON)",
    "mysql": "EXPLAIN",
}


def capabilities(dialect):
    return {
        "plan": PLANS[dialect],
        "profile": dialect == "postgres",
        "scope": {
            "sqlite": "Main file",
            "postgres": "Public schema",
            "mysql": "Selected database",
        }[dialect],
    }


def version(tables):
    return digest(json.dumps(tables, sort_keys=True, default=str))


def refresh(db, target, tables):
    previous = db.get(Catalog, target.id)
    current = {t["name"]: version(t) for t in tables}
    before = previous.signatures if previous else current
    changes = {
        "added": sorted(current.keys() - before.keys()),
        "removed": sorted(before.keys() - current.keys()),
        "changed": sorted(
            k for k in current.keys() & before.keys() if current[k] != before[k]
        ),
    }
    insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    values = {"signatures": current, "checked": now()}
    db.execute(
        insert(Catalog)
        .values(target=target.id, **values)
        .on_conflict_do_update(index_elements=["target"], set_=values)
    )
    return {
        "changes": changes,
        "checked": values["checked"],
        "version": version(tables),
    }


def scoped(tables, names):
    chosen = set(names)
    if not chosen or chosen - {t["name"] for t in tables}:
        raise Problem("Select at least one available table and refresh the preview.")
    return [
        {
            "name": t["name"],
            "columns": [
                {k: c[k] for k in ("name", "type", "pk")} for c in t["columns"]
            ],
            "foreign": [f for f in t["foreign"] if f["table"] in chosen],
        }
        for t in tables
        if t["name"] in chosen
    ]
