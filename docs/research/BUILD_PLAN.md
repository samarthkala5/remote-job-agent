# Build plan

## Build

| Item | Location | Tests |
|---|---|---|
| Python HTTP adapter (standard library) | `api/` | pytest against a live loopback server |
| Tracker | `shared/tracker.py` | pytest |
| Shared types and input checks | `packages/shared-types/` | vitest |
| BFF | `services/bff/` | vitest + supertest, plus a run against the real adapter |
| React UI: leads, why panel, check one job, tracker, history, profile, offline indicator | `frontend-react/` | Vitest component tests, Playwright end to end |
| Electron shell | `desktop/` | unit tests for the security rules, Playwright Electron test |
| Docker, run script, Make targets, Ubuntu CI | repo root, `scripts/linux/` | CI builds the image and calls its health check |

## Not building

| Item | Decision | Reason |
|---|---|---|
| Swift and Kotlin clients | REJECT | Data is local and there is one user |
| Auto-apply, email sending, LinkedIn automation | REJECT | Against the project's rules and site terms |
| Cloud sync and accounts | REJECT | Breaks local-only privacy |
| Resume parsing, profile editing, LLM drafting, installers, scheduling, new sources | DEFER | See USE_CASE_DECISIONS.md |

## Feature flags

| Variable | Values | Default | Effect |
|---|---|---|---|
| `RJA_UI` | `streamlit`, `react` | `streamlit` | Which UI `run_local.sh` starts |
| `RJA_DATA_DIR` | path | `data/` | Where the adapter writes results |
| `RJA_PYTHON` | path | `.venv` Python | Python used by the BFF and Electron |

## Rollback

Unset `RJA_UI`. The launchers, `app.py`, `cli.py` and the agents behave as before. Removing `api/`, `packages/`, `services/`, `frontend-react/` and `desktop/` removes the new stack. The only change inside the old code is the tracker module and its ignore rules.

## Metrics to record

| Metric | How |
|---|---|
| Python tests | `python -m pytest -q` |
| Node tests | `npm test` |
| End-to-end tests | `npm run test:e2e`, `npm run test:desktop` |
| Offline sample counts | `python cli.py run-all --offline` |
| Parity | Same offline input through Python, BFF and the React table |
