"""Pure analysis. No target credentials or execution handles in this module."""

import difflib
import re

from sqlglot import ErrorLevel, exp, parse
from sqlglot.errors import ParseError, SqlglotError
from sqlglot.optimizer.qualify import qualify

from .semantics import join_warnings


class Problem(Exception):
    def __init__(self, message, line=None, column=None, suggestion=None):
        self.detail = dict(
            message=message, line=line, column=column, suggestion=suggestion
        )
        super().__init__(message)


# Fail closed on unknown syntax, including extension functions and side effects.
NODES = set(
    [
        "Select",
        "From",
        "Table",
        "TableAlias",
        "Identifier",
        "Alias",
        "Column",
        "Star",
        "Literal",
        "Boolean",
        "Null",
        "Where",
        "Group",
        "Having",
        "Order",
        "Ordered",
        "Limit",
        "Offset",
        "Join",
        "On",
        "With",
        "CTE",
        "Subquery",
        "Union",
        "Intersect",
        "Except",
        "Add",
        "Sub",
        "Mul",
        "Div",
        "IntDiv",
        "Mod",
        "Neg",
        "Paren",
        "And",
        "Or",
        "Xor",
        "Not",
        "Is",
        "EQ",
        "NEQ",
        "GT",
        "LT",
        "GTE",
        "LTE",
        "Like",
        "ILike",
        "Between",
        "In",
        "Exists",
        "Distinct",
        "NullSafeEQ",
        "DPipe",
        "Escape",
        "Tuple",
        "Window",
        "WindowSpec",
        "RowNumber",
        "Rank",
        "DenseRank",
        "Lag",
        "Lead",
        "FirstValue",
        "LastValue",
        "Ntile",
        "Count",
        "Sum",
        "Min",
        "Max",
        "Avg",
        "Round",
        "Floor",
        "Ceil",
        "Abs",
        "Sqrt",
        "Lower",
        "Upper",
        "Length",
        "Substring",
        "Trim",
        "Coalesce",
        "Nullif",
        "Case",
        "If",
        "Concat",
        "ConcatWs",
        "Replace",
        "Date",
        "CurrentDate",
        "CurrentTimestamp",
        "Extract",
        "Var",
        "DateTrunc",
        "TimestampTrunc",
        "TimeToStr",
        "TsOrDsToTimestamp",
        "Cast",
        "DataType",
        "DataTypeParam",
        "Interval",
        "Filter",
    ]
)


def missing(sql, name, choices, kind, tree):
    # Anchor the diagnostic to a parsed identifier, never a comment or string.
    nodes = tree.find_all(exp.Table if kind == "table" else exp.Column)
    token = next(
        (
            x.this
            for x in nodes
            if x.name.lower() == name.lower() and isinstance(x.this, exp.Identifier)
        ),
        None,
    )
    offset = token.meta.get("start") if token is not None else None
    line = col = None
    if offset is not None:
        line = sql.count("\n", 0, offset) + 1
        col = offset - sql.rfind("\n", 0, offset)
    match = difflib.get_close_matches(name, sorted(choices), n=1, cutoff=0.62)
    suggestion = None
    msg = f"Unknown or ambiguous {kind} ‘{name}’. Check the schema and qualify names with a table alias."
    if match and match[0] != name and re.fullmatch(r"\w+", match[0]):
        msg += f" Did you mean ‘{match[0]}’?"
        if offset is not None and not token.quoted:
            suggestion = sql[:offset] + match[0] + sql[token.meta["end"] + 1 :]
    raise Problem(msg, line, col, suggestion)


def render(tree, dialect, pretty=False):
    return tree.sql(
        dialect=dialect,
        comments=False,
        pretty=pretty,
        unsupported_level=ErrorLevel.RAISE,
    )


def validate(sql, dialect, tables):
    tree = None
    try:
        parts = parse(sql, read=dialect)
        if len(parts) != 1 or not isinstance(parts[0], (exp.Select, exp.SetOperation)):
            raise Problem("Only one read-only SELECT or WITH query is allowed.")
        tree = parts[0]
        if any(not n.expressions for n in tree.find_all(exp.Select)):
            raise Problem("Choose at least one output column after SELECT.")
        for i, node in enumerate(tree.walk()):
            kind = type(node).__name__
            if i > 750 or node.depth > 55:
                raise Problem("Simplify this query. It exceeds the analysis budget.")
            if kind not in NODES:
                raise Problem(f"{kind} is outside the supported read-only SQL subset.")
            if isinstance(node, exp.With) and node.args.get("recursive"):
                raise Problem("Recursive queries are disabled.")
            if isinstance(node, exp.Join) and not (
                node.args.get("on") or node.args.get("using")
            ):
                raise Problem("Add an ON or USING condition to each join.")
            if isinstance(node, exp.DataType) and node.this.name not in {
                "INT",
                "BIGINT",
                "SMALLINT",
                "FLOAT",
                "DOUBLE",
                "DECIMAL",
                "REAL",
                "TEXT",
                "DATE",
                "TIMESTAMP",
                "BOOLEAN",
                "VARCHAR",
            }:
                raise Problem("Unsupported conversion type.")
            if isinstance(node, exp.Var) and not re.fullmatch(r"[A-Za-z_]+", node.name):
                raise Problem("Unsupported date field.")
            if isinstance(node, exp.Column) and (node.db or node.catalog):
                raise Problem("Use only the selected database and schema.")
        names = {t["name"] for t in tables}
        ctes = {t.alias for t in tree.find_all(exp.CTE)}
        for table in tree.find_all(exp.Table):
            if table.db or table.catalog or not isinstance(table.this, exp.Identifier):
                raise Problem(
                    "Only tables in the current database schema are supported."
                )
            if table.name not in names | ctes:
                missing(sql, table.name, names | ctes, "table", tree)
        schema = {
            t["name"]: {c["name"]: "UNKNOWN" for c in t["columns"]} for t in tables
        }
        qualify(
            tree.copy(),
            schema=schema,
            dialect=dialect,
            quote_identifiers=False,
            max_nodes=4000,
        )
        render(tree, dialect)
        return tree
    except ParseError as e:
        error = e.errors[0]
        raise Problem(
            error["description"], error.get("line"), error.get("col")
        ) from None
    except (SqlglotError, ValueError, RecursionError, TypeError) as e:
        match = re.search(r"Column '([^']+)'", str(e))
        if match and tree is not None:
            missing(
                sql,
                match[1].split(".")[-1],
                {c["name"] for t in tables for c in t["columns"]},
                "column",
                tree,
            )
        raise Problem(
            "The SQL could not be resolved. Check syntax, table aliases and column names."
        ) from None


def analyze(tree, dialect, tables):
    steps = []
    advice = join_warnings(tree, tables)
    indexes = []
    simple = tree.copy()
    schema = {t["name"]: t for t in tables}
    aliases = {
        t.alias_or_name: t.name for t in tree.find_all(exp.Table) if t.name in schema
    }

    def describe(col):
        if not isinstance(col, exp.Column):
            return None
        name = (
            aliases.get(col.table)
            if col.table
            else next(iter(aliases.values()), None)
            if len(aliases) == 1
            else None
        )
        return schema.get(name)

    def primary(col):
        table = describe(col)
        return table and [c["name"] for c in table["columns"] if c["pk"]] == [col.name]

    def show(node):
        return render(node, dialect)

    for select in tree.find_all(exp.Select):
        source = select.args.get("from_")
        if source:
            steps.append("Read rows from " + show(source.this) + ".")
        for join in select.args.get("joins", []):
            condition = join.args.get("on")
            steps.append(
                "Join "
                + show(join.this)
                + " using "
                + (show(condition) if condition else "the shared columns")
                + "."
            )
            if join.alias_or_name and not any(
                c.table == join.alias_or_name and not c.find_ancestor(exp.Join)
                for c in select.find_all(exp.Column)
            ):
                advice.append(
                    "Check whether the join to "
                    + show(join.this)
                    + " filters or duplicates rows before considering removal."
                )
        where = select.args.get("where")
        if where:
            steps.append("Keep rows where " + show(where.this) + ".")
        if group := select.args.get("group"):
            steps.append(
                "Make one group per " + ", ".join(map(show, group.expressions)) + "."
            )
        for win in select.find_all(exp.Window):
            if win.find_ancestor(exp.Select) is select:
                steps.append(
                    f"Compute {show(win)} across related rows, retaining each row."
                )
        for agg in select.find_all(exp.Count, exp.Sum, exp.Avg, exp.Min, exp.Max):
            if agg.find_ancestor(exp.Select) is select:
                meaning = {
                    "count": "Count rows"
                    if agg.this.is_star
                    else "Count non-null values",
                    "sum": "Add non-null values",
                    "avg": "Average non-null values",
                    "min": "Find the smallest value",
                    "max": "Find the largest value",
                }[agg.key]
                steps.append(f"{meaning} using {show(agg)}.")
        projections = ", ".join(show(x) for x in select.expressions)
        steps.append("Return " + projections + ".")
        if having := select.args.get("having"):
            steps.append("Keep groups where " + show(having.this) + ".")
        if order := select.args.get("order"):
            steps.append("Sort by " + ", ".join(map(show, order.expressions)) + ".")
        if limit := select.args.get("limit"):
            steps.append("Return at most " + show(limit.expression) + " rows.")
        if any(x.is_star for x in select.expressions):
            advice.append("Project only the columns you need to reduce data transfer.")
        if not select.args.get("limit") and not select.find(exp.AggFunc):
            advice.append(
                "Use a LIMIT for exploration. QueryPilot caps results at 200 rows."
            )
    if tree.find(exp.Subquery):
        advice.append(
            "Inspect the plan for repeated subquery work. Compare with a join only if it preserves row counts."
        )
    for where in tree.find_all(exp.Where):
        for pred in where.find_all(
            exp.EQ, exp.GT, exp.GTE, exp.LT, exp.LTE, exp.Between
        ):
            col = pred.this
            if isinstance(col, exp.Func):
                advice.append(
                    "A function on a filtered column can prevent index use. Consider a range on the raw value."
                )
            table = describe(col)
            if (
                table
                and not primary(col)
                and not any(
                    idx["columns"][:1] == [col.name] for idx in table["indexes"]
                )
            ):
                indexes.append(
                    f"Consider an index on {table['name']} ({col.name}) if this filter is selective and frequent. Verify the plan first. An index adds storage and write cost."
                )
        for eq in where.find_all(exp.EQ, exp.NEQ):
            if isinstance(eq.expression, exp.Null):
                advice.append(
                    "Use IS NULL or IS NOT NULL. Equality with NULL never evaluates to true."
                )
    # Narrow proof: the key being counted is unique and the only join matches at most one row.
    joins = simple.args.get("joins", [])
    if (
        isinstance(simple, exp.Select)
        and len(aliases) == 2
        and len(joins) == 1
        and not simple.find(exp.CTE, exp.Subquery, exp.Window)
        and len(list(simple.find_all(exp.Table))) == 2
    ):
        on = joins[0].args.get("on")
        if (
            isinstance(on, exp.EQ)
            and isinstance(on.left, exp.Column)
            and isinstance(on.right, exp.Column)
            and on.left.table != on.right.table
        ):
            for count in simple.find_all(exp.Count):
                item = count.this
                if isinstance(item, exp.Distinct) and len(item.expressions) == 1:
                    col = item.expressions[0]
                    if primary(col) and (
                        (col.table == on.left.table and primary(on.right))
                        or (col.table == on.right.table and primary(on.left))
                    ):
                        count.set("this", col.copy())
                        advice.append(
                            "Remove DISTINCT inside COUNT. The counted key is unique and the join matches at most one row on the other primary key. This can avoid a deduplication step."
                        )
    for condition in list(simple.find_all(exp.And)):
        if condition.left == condition.right:
            condition.replace(condition.left.copy())
            advice.append(
                "Remove the repeated filter. Both sides of AND are identical."
            )
    return dict(
        steps=steps,
        advice=list(dict.fromkeys(advice)),
        indexes=list(dict.fromkeys(indexes)),
        formatted=render(tree, dialect, True) + ";",
        candidate=render(simple, dialect, True) + ";" if simple != tree else None,
    )
