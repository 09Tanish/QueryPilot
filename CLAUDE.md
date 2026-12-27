# QueryPilot: working notes

`docs/architecture.md` explains the design, `docs/implementation.md` what is built.

- A preview for a trusted machine. Never call it ready for production, and never test against a real database.
- Never remove the review before a statement is executed, the limit of rows or the read-only connection.
- `QP_CATALOG_*` databases are written to by the tests: throwaway servers only.

## Test locally first (since 27 December 2026)
The owner has used up the GitHub minutes of the account and paused hosted checks for all projects. **Until the owner says that they may run again:**
- This project has no workflow on GitHub. Do not add one without the owner's approval.
- Do not merge, force-push, change billing or branch protection, register runners, or deploy.
- Test with `python ci/local.py ci-local` before a commit, and `ci-full` before you call work finished. Exit code 2 means that something
  was skipped: say so, and never report it as passed.
- Never remove or weaken a test to save time. How it works, and what is not covered: `docs/LOCAL_TESTING.md`.
