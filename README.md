# QueryPilot · Local development preview

QueryPilot is a Next.js and FastAPI SQL workspace. Read [the research and implementation plan](docs/implementation.md) for the product decisions, source links, acceptance criteria and proposed architecture. The current API uses /api/w/{workspace}/{target} and is earlier than the planned v1 contract.

## Phase 3 · AI and SQL intelligence

[Try the new question patterns, SQL diagnostics and owner verification](docs/ai-sql-intelligence.md). Pilot AI now asks for clarification on ambiguous metrics, checks direct joins for duplicated totals and offers editable drafts for aggregates, rankings, subqueries and related tables. Saved questions are marked stale when the schema changes.

## Phase 2 · Database intelligence

[Connection testing, revocation, schema changes and model input preview](docs/database-intelligence.md) are available in the local workspace. Open the database selector for connection actions, use the relationship icon to search the catalog, or click the table count in Pilot AI to inspect a selection locally.

## Start with Docker Compose

Run `docker compose up --build` from the extracted project folder and open http://127.0.0.1:3000. The local configuration binds the web port to loopback and uses SQLite in a named volume. The included Compose files have been reviewed but Docker was unavailable during verification. For the verified native workflow use the following steps.

## Native setup

Use Python 3.12 and Node.js 24. In a terminal at the project root run the following commands.

```sh
cd api
python -m venv .venv
source .venv/bin/activate
python -m pip install -r dev.txt
python -m uvicorn querypilot.main:create_app --factory --host 127.0.0.1 --port 8000
```

On Windows PowerShell replace the activation line with `.\.venv\Scripts\Activate.ps1`. In a second terminal at the project root run the following commands.

```sh
cd web
npm ci
npm run build
npm start
```

Open http://127.0.0.1:3000. For development, use `npm run dev` in place of the last two commands. All fonts and icons are bundled. No provider key is required for the synthetic store.

## Try the workflow

1. The initial Top customers result is a labeled fixture from the sample store, computed at API startup. Choose Run query to inspect the SQL and approve one run. No generated or saved statement runs automatically.
2. Choose Optimize query, Compare queries, then Review comparison. Inspect the four statements before approving both plans and both reads. Each operation has a separate one-use review, so failures can leave a partial comparison. A single run cannot establish a speedup.
3. Try “Monthly revenue” in Pilot AI. Select an order or payment definition and submit the clarified question. Open the generated draft in a new tab. Check its meaning before execution.
4. Save a named query and reopen it from Saved queries. Version groups use the exact name and target. The latest 200 events feed the dashboard. Statement IDs group identical effective SQL within one target. Closing tabs, switching workspaces or reloading can discard unsaved work.
5. Sign out of the temporary session to register locally before attaching an operator-managed source. Guest sessions cannot be recovered after sign-out.

## Configuration and limits

- Local state defaults to api/.state. Keep the key and database private. New saved SQL and notes are encrypted. Titles are visible. New events omit SQL and result rows. Existing plaintext records from an earlier prototype are not automatically migrated. Use a fresh state directory for evaluation.
- Set QP_STATE to a private directory. Set QP_DATABASE_URL for a PostgreSQL application store using the postgresql+psycopg driver. Local mode uses an in-process request limiter. Production configuration requires QP_MODE=production, PostgreSQL, QP_REDIS_URL and a stable server-only Fernet key in QP_KEY. This configuration alone does not establish production readiness.
- Provision an account with `python -m querypilot.admin account user@example.org`. Register a disposable database via `python -m querypilot.admin source USER_ID DisplayName` from the API directory. Supply a SQLAlchemy URL at the hidden prompt. Supported drivers are postgresql+psycopg, mysql+pymysql and sqlite with an absolute file path. Use dedicated restricted readers on isolated test fixtures. An operator must restrict accessible destinations and files. Select the alias in Databases. Schema discovery supports up to 100 visible tables and PostgreSQL public schema.
- Local mode provides deterministic suggestions. Optional OPENAI_API_KEY and QP_MODEL enable remote drafting for registered accounts with an explicit checkbox. Preview and confirm the question and selected tables before sending them to the provider. Do not enter private values. Live provider requests were not tested.
- Reviews expire after 120 seconds. The API validates the submitted SQL and recomputes the binding before dispatch. The browser confirmation expresses intent. API clients with a session can also request and consume reviews. The bounded SELECT may use LIMIT 201 to detect truncation at 200 rows. PostgreSQL profiling executes the statement. A read-only role and resource isolation remain necessary.

## Verification

`python ci/local.py ci-full` runs everything below with throwaway databases, and also the Docker images: [how it works](docs/LOCAL_TESTING.md). By hand:

From api with the virtual environment active run `python -m pytest -q` and `ruff check .`. Two execution tests skip without QP_TEST_POSTGRES and QP_TEST_MYSQL. Use disposable test DSNs with an items table containing integer primary keys 1, 2 and 3 in column id. Three catalog tests verify primary keys, foreign keys, unique constraints and indexes. SQLite runs locally. Set QP_CATALOG_POSTGRES and QP_CATALOG_MYSQL only for disposable databases where the tests may create and drop their own temporary fixture tables. For web tests start the API with fresh local state, build the web app, stop any other process on port 3000, then run `npx playwright install chromium`, `npm run check` and `npm test` from web. CHROMIUM_PATH can select a local Chromium executable.

The local verification used temporary PostgreSQL and MySQL servers and a synthetic SQLite store. Pending work includes least-privilege deployment tests, formal migrations, security review, multi-user membership, live model evaluation, benchmark repetitions, orchestration checks and cloud release. Keep this preview on a trusted local machine.
