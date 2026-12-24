# QueryPilot implementation priorities · 24 December 2026

## Phase 3 delivery

The [Phase 3 guide and evaluation results](ai-sql-intelligence.md) cover clarification, editable SQL, join diagnostics and encrypted owner-verified questions. The local evaluation spans 60 patterns on three engines with two datasets each. Live model evaluation remains open. Phase 4 will extend plan-backed optimization and index advice.

## Phase 2 delivery

The [database intelligence guide](database-intelligence.md) documents connection tests, owner revocation, driver capabilities, searchable relationships, schema drift detection and a table-scoped model preview. Production migrations, least-privilege verification and cloud deployment remain open.

## What existing tools teach us

This is a review of public documentation and issue reports. It cannot measure prevalence or establish that historical bugs still occur. The opportunity is to combine exact execution review, minimal data sharing and measured optimization across three engines. Each is a hypothesis to test with users.

| Evidence | Risk to the user | QueryPilot decision and acceptance test |
|---|---|---|
| A [DBeaver user report #29942](https://github.com/dbeaver/dbeaver/issues/29942) describes unintended execution of multiple statements. This is historical evidence of a failure mode. | Editor selection and what the database receives can diverge. | P0 · Show the effective statement including any limit. Bind review to one session, target, operation, exact text and schema for 120 seconds. Reject edited, expired or repeated submissions. |
| [DBeaver’s privacy documentation](https://dbeaver.com/docs/dbeaver/AI-Assistance-and-Data-Privacy/) distinguishes metadata sharing from tools that can transmit sample rows and comparison data. | Users need to understand what leaves their environment. | P0 · Default to local analysis. Exclude result rows from generation and SQL text from new audit events. Verify with synthetic markers. P1 · Let the user inspect and narrow outgoing metadata. |
| [Google BigQuery](https://docs.cloud.google.com/bigquery/docs/write-sql-gemini) warns that plausible generated answers can be wrong. | SQL can run successfully while counting the wrong entity. | P1 · Ask which date and revenue definition to use. Test a one-to-many join where an order has three line items. Score answers against expected values, including ties and NULLs. |
| [Snowflake Cortex Analyst](https://docs.snowflake.com/en/user-guide/views-semantic/verified-query-suggestions) offers reviewed suggestions for semantic models. | Business context requires ongoing curation. This is a competitive benchmark. | P1 · Save reviewed questions with SQL, schema version and owner. Mark them stale when relationships change. Never silently promote a generated answer. |
| [pganalyze standalone Index Advisor](https://pganalyze.com/docs/index-advisor/standalone) documents limits involving statistics, partitioning and custom functions. These apply to the standalone advisor. | A plausible index recommendation may be misleading on the actual workload. | P1 · Label heuristic suggestions and missing evidence. Compare plans and result shape. P2 · Collect multiple measurements on controlled fixtures, report timing spread, account for index write cost and suppress inconclusive speedup claims. |

## Revised order of work

1. **P0 · Now, phases 1 and 5 safety prerequisites.** Fix the prototype’s unbound approval flag and plaintext audit history. Establish a working editor with review, results and saved versions. Exercise rejection, concurrency, expiry, privacy and a browser run. Keep explicit saves distinct from audit history.
2. **P1 · Phases 2–4.** Add a scoped metadata preview, ambiguity handling, verified questions, schema drift indicators and a regression suite for join errors. Compare alternatives only after reviewing both. Require every tested ambiguous prompt to clarify or abstain.
3. **P2 · Phases 5–6.** Benchmark equivalent outputs, test restricted roles, migrate existing plaintext records under a backup plan, rehearse restore and validate operating costs. Keep customer data out until those checks pass.

## How to validate demand

Recruit five SQL users for a pilot. Ask each to spot an unintended query change, predict which data will reach the model, and evaluate a faster but incorrect rewrite. Measure correct decisions and time per task against their usual tools. Target at least four of five correct decisions per task and zero unintended executions. No user study has been conducted yet.

## Original architecture and roadmap with revised sequencing

The repository inspection and test counts below are the original baseline. See README for implementation status.

## 01   /   System architecture · Separate drafting from execution

One service owns authentication, SQL policy and the audit trail. Only the database adapter can execute a reviewed statement.

```mermaid
flowchart TD
  A["Next.js editor and review"] -->|HTTPS| B["FastAPI identity, scope and SQL checks"]
  B --> C["PostgreSQL state and audit"]
  B --> D["Redis rate limits"]
  B -->|Minimized schema| E["Optional model"]
  E -->|Draft only| B
  B -->|Approved statement| F["Read-only adapter"]
  F --> G["PostgreSQL, MySQL or SQLite"]
```

The model has no database credentials or execution tools.

### A request through the system

| Step | Data and controls |
| --- | --- |
| 1   Discover | Authenticate and check membership. Resolve the connection alias on the server. Read authorized tables, columns, keys and indexes. Cache metadata under the workspace, connection, role and schema version. |
| 2   Draft | Select relevant schema fragments. Local analysis uses SQLGlot. Optional model generation takes an approved question and minimized schema, then returns structured SQL, assumptions and warnings. There is no execution permission in this step. [1] |
| 3   Review | Resolve identifiers and parameter types, validate the dialect and calculate limits. Show the exact effective SQL and target. A change invalidates the review. The user chooses Plan, Run or Profile. |
| 4   Execute | Recheck access and consume the review once. Execute in a separate read-only connection, stream a bounded result and close the transaction. Return typed rows or a plan. Record redacted metrics and the outcome. |
| 5   Learn | Save a version on request. Compare results and plans with the same parameters, target and schema. The dashboard covers QueryPilot runs only. Server-wide monitoring needs separate permissions and collection. |

> **User interface**
>
> The editor combines schema search, editable SQL, an assistant and a result grid. The optimization view pairs plans and timings. The dashboard shows connections, recent runs, slow statements and trends. Keep keyboard access, mobile layouts and light and dark themes in scope.

## 02   /   Repository structure · Repository and environment

The first table records the pre-implementation baseline. The second shows the proposed layout after approval.

| Observed item | Verified state |
| --- | --- |
| Git | Local main at a09c224 contains the first architecture note. Branch feature/querypilot-workspace at 354daa7 adds the backend and tests. The web directory is untracked. No remote, push, pull request or deployment. |
| Backend | api/querypilot contains access, store, admin, targets, generation, intelligence, sample and main modules. api/tests/test_product.py covers API and adapter behavior. The current database bootstrap uses create_all. |
| Frontend | web/app and web/components contain unfinished Next.js and React files. The entry point imports a missing workspace component and stylesheet. No successful production build or browser workflow is recorded. |
| Toolchain | Python 3.12.16, Node.js 24.24.0, npm 11.21.3, Git 2.56.1 and Chromium are available. Temporary PostgreSQL 16.2 and MySQL 8.4.13 servers were used for tests. No Docker, Podman or Redis server executable was on PATH. |

### Proposed monorepo

| Path | Responsibility after approval |
| --- | --- |
| web/app, web/components | Routes, layouts and shared accessible controls. Use feature folders for editor, schema, assistant, comparisons and dashboard. |
| web/lib, web/tests | Typed API client, non-sensitive view state and Playwright flows. Generate types from the approved API contract. |
| api/querypilot/{auth,workspaces} | Sessions, membership and project permissions. Keep credential provisioning in a separate operator command. |
| api/querypilot/{catalog,adapters} | Schema snapshots, capability flags and reader connections. One adapter per SQL dialect. |
| api/querypilot/{sql,ai,execution} | Parsing, diagnostics, optional model client, one-use reviews, execution budgets and normalized plans. |
| api/querypilot/{analytics,audit} | Timing summaries, query fingerprints, retention and security events. |
| api/migrations, api/tests | Alembic revisions, fixtures, contract checks and real-engine suites. |
| infra, docs, .github/workflows | Compose, deployment configuration, decision records, threat model, runbooks and CI. Keep secrets and generated state outside Git. |

After approval, preserve the current branch and review its diff. Use a clean branch from the documented baseline for each approved change. Bring over reviewed pieces selectively. Protect main with required tests and review.

## 03   /   Database schema · Identity, tenancy and connections

Proposed application store in PostgreSQL. The external databases remain independent and receive no QueryPilot metadata tables.

### Identity model

| Table | Principal fields | Constraint or purpose |
| --- | --- | --- |
| users | id, email_normalized, password_hash, status, created_at | Unique email. Separate guest sessions from registered accounts. |
| sessions | token_digest, user_id, expires_at, revoked_at | Digest primary key. Index user and expiry. Rotate on sign-in. |
| workspaces | id, name, created_at, status | Tenant boundary. One owner at launch. |
| memberships | workspace_id, user_id, role, added_at | Composite primary key. One owner per workspace. Add collaborators later. |
| projects | id, workspace_id, name, created_by | Unique name within workspace. Create a default project. |

### Connection model

| Table | Principal fields | Constraint or purpose |
| --- | --- | --- |
| connections | id, workspace_id, alias, dialect, schema_scope, status, credential_version | Unique workspace alias. Store only approved targets. Disable on revocation. |
| connection_secrets | workspace_id, connection_id, secret_ref or ciphertext, key_version, rotated_at | One active credential version. Restrict reads to the connector identity. No API serialization. |
| schema_snapshots | id, workspace_id, connection_id, digest, metadata_json, captured_at, expires_at | Version table, column, PK, FK and index metadata. No sample rows. Invalidate on role or scope changes. |

### Isolation rules

Use UUID identifiers and UTC timestamps. Every tenant-owned parent has a unique (workspace_id, id) pair. Children reference the pair so a valid ID from another tenant cannot be linked by mistake. Set the tenant context within each transaction. Test row policies using a non-owner runtime role without BYPASSRLS. [2, 3]

> **Migration from the prototype**
>
> Current users, sessions and workspaces can inform the migration. Expand owner-linked sources and targets into workspace-scoped connections. Check duplicates and orphaned links first. Keep the original database intact until restore and migration checks pass.

## 03   /   Database schema · Queries, evidence and retention

Separate intentionally saved SQL from operational history. SQL literals and plan predicates can contain sensitive information.

| Table | Principal fields in addition to workspace_id | Integrity and lifecycle |
| --- | --- | --- |
| queries | id, project_id, connection_id, title, created_by, updated_at, archived_at | Stable identity across renames. Index project and update time. |
| query_versions | id, query_id, version_no, sql_ciphertext, parameter_types, note, created_by, created_at | Unique query and version. Append only. Encrypt SQL and notes. Exclude bound values. |
| reviews | id, user_id, session_digest, connection_id, action, statement_digest, schema_digest, policy_version, credential_version, expires_at, consumed_at | Single-use review. Bind parameters and connection version. Proposed lifetime of 120 seconds. |
| executions | id, review_id, query_version_id?, connection_id, fingerprint, status, started_at, duration_ms, db_ms?, rows, truncated, error_code? | Unique review ID. Index connection and time, then fingerprint and time. Unsaved runs need no version. |
| plans | id, execution_id, mode, dialect, estimated_cost?, actual_ms?, sanitized_nodes | Separate estimates from actuals. Remove literals and sensitive predicates. No raw plans by default. |
| recommendations | id, query_version_id, plan_id?, kind, reason, candidate_version_id?, tradeoff, decision | Attach rationale to a version. Keep index suggestions advisory. |
| audit_events | id, actor_id, action, resource_type, resource_id, request_id, outcome, occurred_at | Append-only for runtime role. Index workspace and time. Record denied attempts without exposing SQL. |

### Retention defaults for review

Keep a saved version until its owner deletes it. Retain execution metrics for 30 days, sanitized plans for 7 days and security events for 90 days. Expire unused reviews promptly. Final retention, backups and deletion rules depend on customer requirements. Query rows stay in memory for the response only.

> **History and replay**
>
> Default history can reopen a saved version. For an unsaved run, show the fingerprint, timing and outcome. Make exact SQL replay an explicit opt-in with encryption and expiry. The prototype currently persists successful SQL in events and needs revision before live data.

## 04   /   API architecture · A reviewable execution contract

Proposed JSON API under /api/v1. Workspace resources use W = /workspaces/{wid}. Connection resources use C = W/connections/{cid}.

| Method and path | Authorization and response |
| --- | --- |
| POST /sessions  ·  DELETE /sessions/current | Create or revoke an opaque session cookie. GET /me returns identity, available workspaces and allowed actions. |
| GET, POST /workspaces  ·  GET, POST W/projects | Create a workspace or list accessible resources. Isolate project identifiers and prevent cross-workspace links. |
| GET, POST W/connections  ·  DELETE C | Owner selects a provisioned alias or disables a connection. Return display name, dialect, health and capabilities. Omit secrets. |
| POST C/test  ·  GET C/schema  ·  POST C/schema/refresh | Check reachability, read the scoped catalog or refresh it. Return a schema digest and timestamp, including stale status. |
| POST C/generate  ·  POST C/analyze | Return a structured draft, or diagnostics with line, column, clause explanation, candidate SQL and index rationale. Neither endpoint runs the submitted query. |
| POST C/reviews | Accept operation, SQL, typed parameters and schema digest. Return effective SQL, limits, warnings, review ID and expiry. Reject unsupported syntax. |
| POST C/executions  ·  GET C/executions/{id} | Resubmit reviewed SQL and values with the review ID. Recompute the digest and consume once. Return rows or a plan and timing. GET returns metadata only. |
| POST C/comparisons | Consume the separately reviewed originals and candidates as one explicit comparison. Return a per-statement outcome, plan differences, timings and result-check status. |
| POST W/queries  ·  POST W/queries/{id}/versions | Save a query or append a version. GET the version collection to compare history. Check the expected base version on concurrent saves. |
| GET W/history  ·  GET W/metrics  ·  GET W/audit | Cursor pagination, authorized date and target filters. Separate historical metrics from owner-only audit access. |

### Failure and retry behavior

Return a stable code, safe message, request ID and optional SQL location. Use 401 for missing authentication, 404 for inaccessible objects, 409 for stale or consumed reviews, 422 for invalid SQL, 429 for throttling, 503 for unavailable dependencies and 504 for timeout.

A duplicate submission returns the existing execution status. If the network fails after dispatch, mark the outcome unknown until reconciled. Do not retry a query automatically. Replace the prototype’s single action endpoint and client-supplied approval flag.

## 05   /   Security architecture · Enforce read-only access in layers

The model may draft text. The user approves an operation. The server decides whether that operation is permitted. The database independently limits what can happen.

| Boundary | Proposed control and failure behavior |
| --- | --- |
| Browser and session | Use HTTPS, secure HttpOnly SameSite cookies, origin checks and a CSRF token on mutations. Hash passwords with Argon2id, limit attempts per account and trusted client IP, expire and revoke sessions. Disable anonymous access to live targets. [2, 4] |
| Workspace objects | Check membership, action and parent chain on every request. Scope schema caches, plans, revisions, exports and background jobs to a workspace and role. Enforce composite foreign keys and PostgreSQL row policies as a second check. [2, 3] |
| Target credentials | Provision aliases through a trusted operator or secret manager. Keep keys separate from ciphertext and backups. Verify TLS peer identities, restrict egress to approved destinations and forbid browser-supplied URLs and arbitrary file paths. Rotate and revoke secrets with an audit record. [5] |
| Model context | Require an explicit choice before remote generation. Send only the prompt and necessary names, types and relationships. Exclude result rows, credentials, raw plans and comments. Treat identifiers as untrusted content. Validate structured output and reject invented references. [1] |
| SQL policy | Parse exactly one statement in the selected dialect. Walk all nested queries, allow only approved expressions and tables, and reject unknown functions, writes, locking, file access and unbounded recursion. Bind data values and validate identifiers. SQL parsing alone cannot authorize a statement. [6] |
| Review integrity | Bind the actor, session, operation, SQL, parameters, target, policy, credential and schema versions. Use a server-side keyed digest. Recheck on submission and atomically mark the review used. A material change requires another review. |
| Execution resources | Use a least-privileged reader, isolated connection, transaction cleanup, concurrency quota and driver cancellation. Start with a 5 second database timeout, a 1 second lock budget where supported, 200 rows, 100 columns and 1 MB of serialized output. Apply a separate request deadline. [7–11] |
| Audit and recovery | Write intent before dispatch and record success, denial, timeout or uncertainty afterward. Keep credentials, raw SQL, bound values, rows and provider payloads out of logs. Fail closed for execution if authorization or required audit storage is unavailable. [12] |

> **Writes are out of scope for the proposed release**
>
> No write or index creation endpoint. Future writes would need an independent role, explicit approval flow, recovery plan and separate security review.

## Technical risks · What could make the product wrong?

Prioritize correctness, privacy and explainability before adding more automated recommendations.

| Risk and priority | Failure signal | Mitigation and evidence |
| --- | --- | --- |
| Critical · tenant mix-up | A second account sees a table, plan or saved SQL. | Check every parent and cache key. Exercise two users, two workspaces and identically named objects, including after membership revocation. |
| Critical · unintended execution | A draft, edit or replay causes a database call. | Separate model and execution permissions. Require a valid review. Test double-clicks, timeouts and concurrent requests. |
| High · schema drift | A generated join still parses after a key or type changes. | Refresh a versioned catalog. Recheck on review and invalidate stale approvals. Ask for clarification when multiple join paths exist. |
| High · misleading speedup | The candidate runs faster but changes rows, ordering or NULL behavior. | Summing order totals after joining order items can inflate revenue. Test multiple items per order, NULLs, ties and empty sets. Flag truncated results as inconclusive. |
| High · excessive work | A small result requires a large scan, sort or expensive join. | Inspect plans, restrict functions, cap execution time and concurrency. Validate cancellation using real engines. Output limits alone cannot bound database work. |
| High · sensitive metadata | An identifier or predicate appears in a prompt, log or export. | Minimize schema context. Scan captured requests and logs with synthetic markers. Sanitize plan output and spreadsheet exports. |
| Medium · unreliable advice | The advisor suggests an existing or low-value index. | Check existing index prefixes, uniqueness, predicate selectivity and write cost. Identify missing statistics explicitly. Request evidence before recommending a change. |
| Medium · budget exhaustion | Free compute, storage or model usage spikes. | Apply per-user and workspace quotas. Bound schema size and cache lifetime. Keep local analysis available when model access is disabled. |

### How to compare alternatives

Collect estimated plans first. PostgreSQL EXPLAIN ANALYZE executes a statement, so give Profile its own confirmation. Show estimated cost in planner units and measured time in milliseconds. Do not compare cost units across engines. [7]

For a credible benchmark, use a stable fixture and equivalent parameters. Alternate execution order, record warm-up behavior and report sample count, median and spread. A single pair is illustrative. Matching samples do not prove general equivalence.

## 06   /   Development roadmap · Sequence work around evidence

Follow the six phases in the brief. The research priorities above determine sequencing. Estimates are planning ranges for one engineer and exclude external review delays.

| Phase and effort | Deliverable | Exit evidence |
| --- | --- | --- |
| 1   Foundation · 1–2 weeks | Review local work. Agree on data classification and API contracts. Establish clean branches, migrations, auth, tenant rules, basic navigation, Compose and CI. | Fresh setup works. Two accounts cannot cross workspaces. Migration, rollback and session revocation pass in CI. Review the threat model. |
| 2   Database intelligence · 1–2 weeks | Implement operator-managed connections, test and revoke actions, schema discovery, a searchable relationship view and explicit driver capabilities. Covers G. | Real PostgreSQL, MySQL and SQLite fixtures return expected keys and indexes. Revoked credentials fail. Schema changes invalidate old snapshots. |
| 3   AI and SQL · 1–2 weeks | Deliver editable drafts, clause explanations, error positions and structured model integration. Include local sample prompts and model-off behavior. Covers A, C and D. | Measure results on a fixed question set. Reject missing objects and unsafe drafts. Show zero target-query executions from Generate, Explain or Debug. |
| 4   Optimization · 1–2 weeks | Add structural findings, estimated plan trees, side-by-side SQL and index trade-offs. Test alternative queries on fixtures. Covers B, F and the planning part of E. | Validate transformations on duplicates and NULLs. Separate estimates from measured time. No automatic DDL. Flag uncertain recommendations. |
| 5   Execution and analytics · 2–3 weeks | Add scoped reviews, bounded execution, explicit profiling and comparison, projects, saved versions, history and performance dashboards. Covers E, H and I. | Demonstrate an approved query through all layers. Verify result caps, cancellation, plan and timing provenance, version recovery and correct aggregate metrics. |
| 6   Release readiness · 1–2 weeks | Conduct security review, data retention checks, performance tests, deployment rehearsal, restore drills and a pilot with synthetic data. | Review findings resolved or explicitly accepted. Verify monitoring, rollback and cost controls. Authorize any production launch separately. |

> **Planning range   /   7–13 engineer-weeks**
>
> Re-estimate after Phase 1. The range assumes one primary owner per workspace, a bounded SQL subset and no billing, write workflow, enterprise SSO or continuous server-wide monitoring.

Each change needs tests, error handling, a security review, documentation, a reviewed diff and a meaningful commit. Record gaps explicitly when evidence is unavailable.

## 07   /   Testing strategy · Test the claims users will rely on

Use disposable databases and synthetic data by default. These are proposed release checks, separate from the earlier prototype results.

| Suite | Acceptance criteria |
| --- | --- |
| Unit and contract | Use pytest for AST policy, schema resolution, diagnostics, redaction and plan normalization. Validate every request and response against versioned OpenAPI. Test unsupported dialect constructs and unknown model fields. |
| Database integration | Run CI against real PostgreSQL and MySQL reader roles, SQLite files in read-only mode and PostgreSQL application storage. Verify permissions, metadata, plans, locks, statement cancellation, connection cleanup and serialized byte limits. [7–11] |
| Tenant isolation | Parameterize every resource and mutation across two accounts and multiple spaces. Test stale sessions, revoked access, swapped IDs, expired approvals and simultaneous duplicate submits. Require zero unauthorized reads or executions. |
| AI quality | Create 60 reviewed cases spanning joins, aggregates, subqueries, windows, ambiguity and unsupported requests. Compare results on multiple fixtures. Target at least 90% correct results on supported cases and zero unsafe auto-runs. Report abstentions and accuracy per dialect. |
| Optimization | Use known-equivalent and intentionally different statements. Check ordered or unordered comparisons as appropriate, NULL semantics and duplicate counts. No unqualified equivalence claim for capped or unstable output. |
| Web and accessibility | Run TypeScript checks, a production build and Playwright. Cover sign-in, table search, edit, draft, approval, execution, export, save, reopen, compare and logout. Exercise failed requests, keyboard use, narrow screens and both color themes. |
| Reliability and load | Test cold and warm startup separately. Initial target on documented staging hardware is p95 below 500 ms for cached schema access at 10 concurrent users. Verify bounded memory, cancellation and recovery when Redis, a target or the model is unavailable. |
| Release checks | Run lint, dependency and secret checks, clean migrations, integration tests, build and browser tests on each pull request. Require backup restore and rollback evidence before a live pilot. Document and resolve failures before merge. |

### Evidence already available

The previous run reported 29 passing backend cases with one test-client deprecation warning. The real-engine tests used temporary local servers and privileged fixture accounts. They did not establish least-privilege grants, live model quality, production TLS, Redis behavior or browser correctness.

## 08   /   Deployment strategy · A free-tier demonstration

Proposed public demonstration with synthetic data. Provider limits below were checked on 24 December 2026. Recheck the account dashboard before provisioning.

| Service | Published constraint | Design consequence |
| --- | --- | --- |
| Render Free web service [13] | 750 instance-hours per workspace each month. Sleeps after 15 idle minutes. Wake-up takes about a minute. Disk is ephemeral. | Run one service and keep only reproducible sample data on local disk. Avoid continuous polling. Render advises against production use of free instances. |
| Next.js static export [14] | A static export cannot support a dynamic request-dependent Next.js route handler. | For this demonstration, serve a built client interface and same-origin API from FastAPI. Replace the prototype proxy only after approval. Keep a separate Next.js runtime if server rendering becomes necessary. |
| Neon Free PostgreSQL [15] | 100 CU-hours per project each month, 1 GB storage per project and 5 GB egress per project on the published pricing page. | Store the application catalog, versions and metrics. Keep result rows transient. Bound connection pools and monitor retention. Avoid using a 30-day Render Free Postgres instance for durable history. |
| Upstash Redis Free [16] | 500,000 commands per month and 10 GB monthly bandwidth. The plan card lists 250 MB of data. | Use short-lived counters and small cache entries. No result data. Measure commands per request. Degrade safely if execution quotas cannot be checked. |
| Model provider [1, 17] | API costs vary by model and token use. A free infrastructure allocation does not cover model spending. | Default to local parsing, explanations and restricted templates. Label that mode clearly. Enable remote generation only with consent, a server-side key and a cost ceiling. |

### Capacity examples

A 31-day month has 744 hours. Two continuously active services would require 1,488 hours, more than the shared 750-hour allocation. One service avoids that specific limit, although other free-tier quotas still apply.

At an assumed four Redis commands per request, 500,000 commands support about 125,000 requests before other use. At 2 KB per event and 1,000 events per day, 30 days of event data alone is about 60 MB before indexes. Measure actual sizes.

> **Upgrade trigger**
>
> Start planning a paid deployment at 70% of a recurring quota or earlier if a customer needs availability, private connectivity, durable backups, an always-on worker or predictable response times. The 70% threshold is a proposal.

## 08   /   Deployment strategy · From local testing to a live pilot

Keep deployment reversible. Treat customer network access and publication as separate decisions.

| Environment | Topology | Data and access |
| --- | --- | --- |
| Local | Docker Compose with Next.js, FastAPI, PostgreSQL and Redis. Add disposable MySQL and SQLite fixtures for tests. | Local credentials and synthetic rows. Model access optional. Use ignored environment files with a secret-free example. |
| Public demo | One immutable image builds the Next.js client and serves it through FastAPI. Neon holds application records. Upstash supports quotas. | Synthetic store only. No public database URL field. Reset demo state on a schedule. Use disposable sessions, strict limits and no paid model calls by default. |
| Staging | Run the same release image with separate secrets, managed PostgreSQL and Redis. Verify production configuration and network restrictions. | Sanitized fixtures and reader accounts. Use an isolated model evaluation project. Never copy production data into preview environments. |
| Production pilot | Use always-on compute, a same-origin gateway, private application storage and restricted outbound networking. Split web and API runtimes only when required. | Allow approved database aliases only. Use verified TLS and separate reader roles. Prefer a private connector if the target cannot safely accept traffic from the service. |

### Release and recovery

| Stage | Required evidence |
| --- | --- |
| Before deploy | Tag a reviewed commit and immutable image. Validate secrets and migration compatibility. Take a backup and rehearse restoration. Record the last known-good release. |
| Deploy | Run migrations once with a separate role. Use backward-compatible changes. Verify readiness, auth, workspace boundaries and a sample query. Require manual approval to promote. |
| Operate | Measure API latency and error rates, active target connections, timeouts, audit failures, model tokens and provider quotas. Exclude raw SQL and row content from telemetry. |
| Rollback | Disable remote generation or execution independently. Revert to the prior compatible image, preserve audit records and verify access boundaries. Restore data only under a separately reviewed recovery plan. |

> **Implementation scope**
>
> Start with the local foundation and execution safeguards. No cloud account, external repository, customer database connection or paid model usage is needed to make that decision.

## References · Sources and verification notes

Official documentation and pricing pages reviewed on 24 December 2026. Select a source title to open the underlying documentation.

1. [OpenAI — Structured model outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
2. [OWASP — Authorization and least privilege](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
3. [PostgreSQL — Row security policies and owner exceptions](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
4. [OWASP — Password storage and Argon2id](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
5. [OWASP — Secrets management and rotation](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
6. [OWASP — SQL parameterization and validation](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html)
7. [PostgreSQL — EXPLAIN and the execution semantics of ANALYZE](https://www.postgresql.org/docs/current/sql-explain.html)
8. [PostgreSQL — Statement and lock timeouts](https://www.postgresql.org/docs/current/runtime-config-client.html)
9. [MySQL — Transaction access modes](https://dev.mysql.com/doc/refman/8.4/en/commit.html)
10. [MySQL — Execution time limits for SELECT](https://dev.mysql.com/doc/refman/8.4/en/server-system-variables.html#sysvar_max_execution_time)
11. [SQLite — Compile-time authorization callbacks](https://www.sqlite.org/c3ref/set_authorizer.html)
12. [OWASP — Logging and sensitive data exclusions](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
13. [Render — Free web services and datastore limits](https://render.com/docs/free)
14. [Next.js — Static exports and unsupported server features](https://nextjs.org/docs/app/guides/static-exports)
15. [Neon — Free plan compute, storage and egress](https://neon.com/pricing)
16. [Upstash — Redis free plan limits](https://upstash.com/pricing/redis)
17. [OpenAI — API pricing and usage units](https://developers.openai.com/api/docs/pricing)

### Evidence boundaries

Repository findings come from the local Git log, tracked and untracked file inventory, source inspection, installed tool versions and the captured test output. They describe the local prototype only. No cloud account, production configuration, vendor invoice or external security assessment was inspected.

Capacity calculations are examples. Engineering estimates, review lifetimes, performance targets, retention periods and spending thresholds are proposed choices for approval, not commitments from providers.
