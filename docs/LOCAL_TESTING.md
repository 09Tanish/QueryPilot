# Test on your own machine

| Command | |
| --- | --- |
| `make ci-local` | **Level 1**, before every commit. The quick checks |
| `make ci-full` | **Level 2**, before a merge. Everything that one machine can do |
| `make setup`, `lint`, `test-unit`, `test-integration`, `test-e2e`, `test-security`, `build` | One group, where this project has it |
| `make clean` | Removes `.ci-local/` and what the program started |

**Level 3** is GitHub, and only when the owner allows it. On Windows write `.\make.ps1` instead of `make`. Both call `python ci/local.py`, which needs Python 3.11 or newer.
You also need: Python 3.12, Node.js 24 and Docker. Port 3000 must be free for the browser tests, and Chromium comes once through `setup-browser`.

| Exit code | Meaning |
| --- | --- |
| 0 | Everything ran and passed |
| 1 | Something failed |
| 2 | Nothing failed, but a test was skipped or a step could not run. **That is not "tested"** |

`.ci-local/report.md` names the exact commit, uncommitted changes, and the passed and skipped tests of every step.
Each step gets its own new database with a random password or none, reachable from this machine only. Steps do not see your keys or addresses.

## What runs
| Step | Group | Level |
| --- | --- | --- |
| Tests of the local runner | `test-unit` | 1 and 2 |
| API lint | `lint` | 1 and 2 |
| Web types | `typecheck` | 1 and 2 |
| API tests with SQLite | `test-unit` | 1 and 2 |
| Web build | `build` | 1 and 2 |
| API tests with SQLite, PostgreSQL and MySQL | `test-integration` | 2 |
| Known vulnerabilities of the packages | `test-security` | 2 |
| Browser tests | `test-e2e` | 2 |
| Docker images | `build` | 2 |

## Not covered here
- Live model requests, least-privilege deployments and Firefox or Safari are not tested.
- `compose.yaml` itself is not started. Its two images are built, and the API must load in its image.

## On GitHub
This project has no workflow on GitHub, so these are its only automatic checks. The repository is public, so hosted runs would cost no minutes. None was added: that is the owner's decision.

**Still needs a check there:** Nothing: no check on GitHub exists.

## Results of 27 December 2026
On a Linux machine, commit `6af5ae4` with these files added. Everything ran and passed:

| Check | Result |
| --- | --- |
| API with SQLite | 46 tests passed. 8 need another database and are in the next line |
| API with SQLite, PostgreSQL and MySQL | 54 tests passed, none skipped |
| Browser tests in Chromium | 6 passed |
| Lint, types, web build, both Docker images | Passed |
| Known vulnerabilities | None published on this day |
