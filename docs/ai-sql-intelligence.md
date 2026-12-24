# Phase 3 · AI and SQL intelligence

## Try the sample store

Open Pilot AI, type **Monthly revenue**, and choose the date and amount you intend. Completed orders are grouped by creation date and payments by payment date. The selection populates an editable question. Submit it again to see the SQL. Selecting a clarification never sends a new model request or runs a statement.

| Question | Local behavior |
| --- | --- |
| Top 5 customers | Ask whether to rank by completed order value or completed order count. Customer ID breaks ties. |
| Sum total in orders by status | Group non-null order totals by status. |
| Count orders per customers | Follow a single declared foreign key. Include customers with no orders. |
| Rank price in products | Use descending dense ranks, omit NULLs and preserve ties. |
| Above average total in orders | Use a scalar subquery to compute the overall mean. |
| Count products | Count all product rows. |

Local mode supports these constrained patterns with catalog names consisting of word characters. Other measures include average, minimum, maximum and count. Counting a column ignores NULLs. The sample revenue and ranking answers are specific to Commerce DB. Local mode declines unsupported requests rather than discarding extra filters. Review every draft before use.

## Explain and debug

Use **Explain this query** to see clause-level steps and the role of aggregates or window functions. **Find and fix errors** highlights unresolved references where identifier positions are available. A spelling correction opens a new tab so the original stays available. A matched word in a string literal or comment is left alone.

Try the following in the editor and run the debugger.

```sql
SELECT SUM(o.total)
FROM orders o
JOIN order_items i ON o.id = i.order_id
```

An order with three items contributes its full total three times. For total order revenue, sum the orders directly. If you need an item filter, consider an EXISTS condition. Summing distinct amounts can accidentally collapse separate orders with the same total.

Checks cover simple qualified equality joins, aliases that fail to connect both tables, mismatches with a declared key, and possible repeated parent aggregates. They are conservative heuristics. They can miss compound predicates, derived tables, multi-hop duplication or undeclared relationships. A flagged generated draft is withheld. Hand-written SQL gets advisory findings in Debug and Optimize. Passing these checks cannot prove business correctness.

## Owner verification

After checking a result, choose **Save**, explicitly confirm verification and enter the business question. Search **Saved queries** by question, title or SQL. Reopen a version to inspect or edit it. No versions are verified automatically, and ordinary saves do not inherit verification.

A verification records the owner, an encrypted question, a revision reference and a catalog digest. SQL stays encrypted in the existing revision. A different schema makes the version stale. An unreachable catalog shows unchecked. Recheck the answer and save a new verified version after a schema change. A matching digest does not establish that source data or business definitions are unchanged. This is a human attestation, not proof of execution.

The additive verified_questions table is created on startup. Back up application data and the encryption key before upgrading. The previous application ignores this table. A production migration and recovery rehearsal remain outstanding.

## API behavior

The existing workspace and target routes remain in use. Generation returns either sql and explanation or clarification and choices. Callers must handle both variants before inserting SQL. A remote clarification needs a fresh preview when the prompt changes. The provider receives only the approved scope and question as its input. Known ambiguous patterns are checked before model dispatch.

Saving a verified version requires verify=true, a nonempty question and the current schema_version from GET /schema. The server rechecks catalog and SQL. GET /activity returns question and verification for owned revisions in the latest 200 versions. When verified versions are present this endpoint also checks the live catalog. Generation, analysis and verification inspect metadata without executing the proposed query.

## Evaluation and limits

The reproducible suite in [test_evaluation.py](../api/tests/test_evaluation.py) contains 60 fixed question patterns. It runs each against two datasets per engine with synthetic names. Expected results come from Python calculations over the fixture rows. Only the test harness executes generated drafts in disposable databases. No provider or customer data is used.

| Engine | Correct supported answers | Clarified | Declined unsupported |
| --- | ---: | ---: | ---: |
| PostgreSQL | 90/90 | 20/20 | 10/10 |
| MySQL | 90/90 | 20/20 | 10/10 |
| SQLite | 90/90 | 20/20 | 10/10 |

Each dataset covers 25 grouped aggregates, 5 direct sums, 5 rankings, 5 subqueries, 5 foreign-key joins, 10 ambiguous questions and 5 unsupported requests. Fixtures include repeated values, negative numbers, NULLs, empty parent groups and multiple children. This is a regression suite for a limited grammar, not an independent natural-language accuracy estimate. It repeats patterns across fields and dialects. Provider tests use simulated structured responses including malformed content, unsafe statements, missing tables and ambiguous questions. Live model accuracy, latency and cost remain unmeasured.

Run the backend suite as described in the [README](../README.md). The evaluation uses the same disposable QP_CATALOG_POSTGRES and QP_CATALOG_MYSQL databases as the catalog checks. The full matrix requires both. Without those settings the external-engine cases are skipped.
