# Phase 2 · Database intelligence

## Connection lifecycle

Open the database selector and choose **Test connection**. QueryPilot opens the scoped connection, reflects the catalog, executes a constant read and rolls back. The result reports how many tables were visible. It does not prove the database role has only read privileges. Configure that independently.

| Adapter | Discovery scope | Plan | Measured profiling |
| --- | --- | --- | --- |
| PostgreSQL | public schema | EXPLAIN with JSON output | Explicit EXPLAIN ANALYZE review |
| MySQL | Selected database | EXPLAIN | Unavailable |
| SQLite | Main database file | EXPLAIN QUERY PLAN | Unavailable |

Choose **Revoke** and confirm **Revoke everywhere** to clear a provisioned credential across the owner's workspaces. This is permanent within QueryPilot. Provision a new source to restore access. The database account itself remains unchanged. Already dispatched operations may finish. Prior versions and history remain stored. Audit events identify every affected target. The built-in demo cannot be revoked.

## Catalog and drift

Use the relationship icon beside Schema explorer. Filter by table, column, referenced table or index and choose a result. Each reference shows its declared foreign key. The interface avoids assuming cardinality from a foreign key alone.

The first discovery records a baseline. Subsequent discovery compares per-table signatures and reports added, removed and changed tables. Refreshing after a structural change clears displayed results and plans but keeps SQL drafts. Execution rechecks live metadata even without manual refresh. This is on-demand detection. Changes between observations that leave the same final structure are invisible.

The additive catalog_signatures table stores one set of table names, digests and a timestamp per target. It uses the existing startup schema creation process. For local upgrades, back up the application database and key first. Rolling back the code leaves the extra table unused. The signatures cover reflected columns, primary keys, declared foreign keys, unique keys and indexes. Views, routine bodies and grants are outside this comparison.

## Model data sharing

In Pilot AI, click the table count to inspect model input without making a provider request. For remote generation, sign in with a registered account on a configured server, enable the remote option and enter a prompt. Select tables, preview the exact question and schema payload, then explicitly choose **Send to OpenAI**. The payload includes all column names, types and primary-key flags on selected tables plus relationships between them. It excludes sample rows, index names and references to unselected tables. The question itself is sent verbatim. The preview covers the input field, excluding fixed provider instructions and response-format settings.

The server rebuilds the input from the current catalog and checks the preview identifier before generation. The identifier detects stale input and is not a substitute for authorization. The returned SQL is checked against the selected tables. Running a draft always requires the separate execution review.

## API additions

Append these paths to the current workspace and target route under /api/w/{wid}/{tid}.

| Method and suffix | Contract |
| --- | --- |
| GET /schema | Adds version, checked (Unix seconds) and changes grouped by added, removed and changed table names. |
| POST /test | Takes an empty JSON object. Returns table count and adapter capabilities. |
| POST /revoke | Takes an empty JSON object after user confirmation. Only available to the source owner on provisioned connections. |
| POST /preview | Takes action generate, prompt and a nonempty scope array of table names. Returns payload and preview_id. |
| POST /query | Remote generation now requires the reviewed scope and preview_id. Local generation is unchanged. |

Older remote clients must adopt preview before sending a generation request. The target list in GET /api/me now includes capabilities. There are no new secrets or dependencies.
