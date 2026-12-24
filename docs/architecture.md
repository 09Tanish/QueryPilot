# QueryPilot architecture

Next.js serves a React SQL editor and forwards same-origin /api requests to a private FastAPI service. A workspace owns its connections, saved queries, immutable versions and execution records. Each workspace has a single owner in this release. Authorization runs on the server for every object lookup.

PostgreSQL stores application state. SQLite is available for local development. Target databases use their own short-lived connections. An operator maps connection aliases to secrets outside the web root. Users can attach only aliases assigned to their account. The sample store is separate from application data.

1. Discover tables, keys and indexes from the selected target.
2. Use the SQLGlot syntax tree for local analysis and schema checks. Optional structured generation receives column metadata only when a user requests it. Treat every output as untrusted editor text.
3. Run and plan are separate user actions. Check ownership and revalidate the exact statement on every request, apply a dialect policy, then execute with time and result limits in a read-only session.
4. Keep execution metrics and audit outcomes. No row data goes into the history database. Plans and measurements for comparisons belong to the exact SQL and target that produced them.

Keep short requests synchronous and bounded. Use Redis for shared throttling in production. Introduce workers only for longer jobs. There is no unattended execution path.
