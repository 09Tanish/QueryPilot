"""Conservative diagnostics for direct equality joins within a SELECT."""

from sqlglot import exp


def join_warnings(tree, tables):
    schema = {t["name"]: t for t in tables}
    warnings = []
    for select in tree.find_all(exp.Select):
        source = select.args.get("from_")
        joins = select.args.get("joins", [])
        if not source or not joins:
            continue
        aliases = {
            t.alias_or_name: schema[t.name]
            for t in [source.this, *[j.this for j in joins]]
            if isinstance(t, exp.Table) and t.name in schema
        }
        for join in joins:
            on = join.args.get("on")
            if not isinstance(on, exp.EQ):
                continue
            left, right = on.left, on.right
            if not isinstance(left, exp.Column) or not isinstance(right, exp.Column):
                continue
            if not left.table or not right.table:
                continue
            if left.table == right.table or join.alias_or_name not in (
                left.table,
                right.table,
            ):
                warnings.append(
                    "This join condition does not link both tables. Check the aliases to avoid a Cartesian product."
                )
                continue
            links = []
            for c, p in ((left, right), (right, left)):
                if c.table not in aliases or p.table not in aliases:
                    continue
                child, parent = aliases[c.table], aliases[p.table]
                for key in child["foreign"]:
                    if key["table"] == parent["name"]:
                        links.append((c, p, key))
            matched = [
                (c, p)
                for c, p, k in links
                if k["columns"] == [c.name] and k["references"] == [p.name]
            ]
            if links and not matched:
                c, p, k = links[0]
                expected = " AND ".join(
                    f"{c.table}.{a} = {p.table}.{b}"
                    for a, b in zip(k["columns"], k["references"], strict=True)
                )
                warnings.append(
                    f"Join differs from the declared relationship. Check whether you meant {expected}."
                )
            for c, p in matched:
                t = aliases[c.table]
                if [v["name"] for v in t["columns"] if v["pk"]] == [c.name] or any(
                    i["unique"] and i["columns"] == [c.name]
                    for i in t.get("indexes", [])
                ):
                    continue
                for agg in select.find_all(exp.Sum, exp.Avg, exp.Count):
                    if agg.find_ancestor(exp.Select) is not select or isinstance(
                        agg.this, exp.Distinct
                    ):
                        continue
                    for col in agg.find_all(exp.Column):
                        if col.table == p.table or (
                            not col.table
                            and any(
                                x["name"] == col.name
                                for x in aliases[p.table]["columns"]
                            )
                        ):
                            warnings.append(
                                f"Possible double-counting of {p.table}.{col.name}. Multiple {t['name']} rows can match one parent. Aggregate the child rows by {c.name} first."
                            )
    return list(dict.fromkeys(warnings))
