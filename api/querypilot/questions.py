"""Deterministic questions for discovered schemas. No execution handles."""

import re

from sqlglot import exp

from .intelligence import Problem

MONTHS = [
    "Monthly completed orders by creation date",
    "Monthly payments by payment date",
]


def normalize(prompt):
    return " ".join(prompt.lower().strip().rstrip("?").split())


def clarify(prompt, sample):
    q = normalize(prompt)
    if re.fullmatch(
        r"(?:show |what is )?(?:monthly revenue|revenue by month|revenue|sales by month|monthly sales)",
        q,
    ):
        return {
            "clarification": "Which amount and date define revenue? Specify order status and order date, or use received payments and payment date.",
            "choices": MONTHS if sample else [],
        }
    if re.fullmatch(
        r"(?:show )?(?:top|best|biggest)(?: \d+)? customers(?: by revenue)?", q
    ):
        n = re.search(r"\d+", q)
        k = int(n[0]) if n else 10
        return {
            "clarification": "How should customers be ranked? Choose a metric and order status.",
            "choices": [
                f"Top {k} customers by completed order revenue",
                f"Top {k} customers by completed order count",
            ]
            if sample and 1 <= k <= 200
            else [],
        }
    if q in {
        "recent orders",
        "active users",
        "latest sales",
        "best products",
        "growth",
        "recent customers",
        "sales",
        "top products",
    }:
        return {
            "clarification": "Specify the metric, date column and time range before drafting SQL.",
            "choices": [],
        }
    return None


def analytic(prompt, dialect, tables):
    """Resolve identifiers from catalog entries before quoting them."""
    q = normalize(prompt)

    def lookup(entries, name):
        hits = [e for e in entries if e["name"].lower() == name]
        if len(hits) != 1:
            raise Problem(f"Choose an unambiguous table or column for ‘{name}’.")
        return hits[0]

    def quote(name):
        return exp.to_identifier(name, quoted=True).sql(dialect=dialect)

    match = re.fullmatch(
        r"(sum|average|minimum|maximum|count|rank|above average) (\w+) (?:in|from) (\w+)(?: by (\w+))?",
        q,
    )
    if match:
        op, col, table, group = match.groups()
        src = lookup(tables, table)
        field = lookup(src["columns"], col)
        if op != "count" and not re.search(
            "INT|REAL|FLOAT|DOUBLE|DECIMAL|NUMERIC", field["type"].upper()
        ):
            raise Problem("Choose a numeric measure.")
        c = quote(field["name"])
        t = quote(src["name"])
        if op in ("rank", "above average"):
            if group:
                raise Problem(
                    "Grouped rankings and grouped thresholds need an explicit partition definition."
                )
            if op == "rank":
                return (
                    f"SELECT {c}, DENSE_RANK() OVER (ORDER BY {c} DESC) AS position_no FROM {t} WHERE {c} IS NOT NULL ORDER BY {c} DESC;",
                    "Rank non-null values highest first. Ties share a rank without gaps.",
                )
            return (
                f"SELECT {c} FROM {t} WHERE {c} > (SELECT AVG({c}) FROM {t}) ORDER BY {c};",
                "Compare each value to the overall mean, ignoring NULLs.",
            )
        func = {
            "sum": "SUM",
            "average": "AVG",
            "minimum": "MIN",
            "maximum": "MAX",
            "count": "COUNT",
        }[op]
        g = quote(lookup(src["columns"], group)["name"]) if group else None
        prefix = f"{g}, " if g else ""
        suffix = f" GROUP BY {g} ORDER BY {g}" if g else ""
        return (
            f"SELECT {prefix}{func}({c}) AS metric_value FROM {t}{suffix};",
            f"Calculate {op} over non-null {col} values"
            + (f" per {group}." if g else "."),
        )
    match = re.fullmatch(r"count (\w+) per (\w+)", q)
    if match:
        child, parent = [lookup(tables, n) for n in match.groups()]
        keys = [k for k in child["foreign"] if k["table"] == parent["name"]]
        if len(keys) != 1 or len(keys[0]["columns"]) != 1:
            raise Problem(
                "Choose a single join key. The catalog has no unique, single-column relationship for this question."
            )
        fk = quote(keys[0]["columns"][0])
        pk = quote(keys[0]["references"][0])
        return (
            f"SELECT p.{pk}, COUNT(c.{fk}) AS child_count FROM {quote(parent['name'])} p LEFT JOIN {quote(child['name'])} c ON c.{fk} = p.{pk} GROUP BY p.{pk} ORDER BY p.{pk};",
            "Use the declared foreign key and include parents with zero matching children.",
        )
    return None
