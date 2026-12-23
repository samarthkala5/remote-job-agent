# Architecture and integration plan

Current architecture is described in [BASELINE.md](BASELINE.md). Decisions and their reasons are in [../research/USE_CASE_DECISIONS.md](../research/USE_CASE_DECISIONS.md).

## Target

```mermaid
flowchart LR
  subgraph Browser path
    R[React UI] -->|HTTP, same origin| B[Node BFF 127.0.0.1]
  end
  subgraph Desktop path
    R2[React UI in Electron] -->|IPC| M[Electron main]
  end
  B -->|HTTP + token, loopback| A[Python adapter api/]
  M -->|HTTP + token, loopback| A
  A --> AG[agents/ and shared/]
  ST[Streamlit app.py] --> AG
  CLI[cli.py] --> AG
  AG --> D[(data/ files)]
```

One rule: scoring, flags, verdicts and drafts come from Python. TypeScript only shows them.

## Parts

| Part | Job | Does not do |
|---|---|---|
| `api/` | Call agent functions, return JSON, keep one run at a time | Score, rank or filter |
| `packages/shared-types` | Types, the list of operations, input checks | Any I/O |
| `services/bff` | Check requests, hold the token, start Python, serve the built UI | Business logic |
| `frontend-react` | Screens | Store personal data in the browser |
| `desktop/` | Window, preload bridge, start and stop Python | Open a web port for the UI |

## Security rules

- The adapter and the BFF listen on 127.0.0.1. In Docker the BFF listens inside the container and the port is published on the host's loopback.
- The adapter needs a random bearer token on every route except `/health`.
- The BFF rejects unknown Host headers (DNS rebinding) and cross-origin writes, and accepts JSON bodies only, up to 200 KB.
- Errors return a short message. No stack traces. Secrets and email addresses in messages are masked by the existing `redact` function.
- History and file reads are limited to a listed set of output files.
- Electron: `contextIsolation` on, `sandbox` on, `nodeIntegration` off, a preload with one function, checked IPC sender, a custom `app://` protocol, a strict Content Security Policy, navigation and new windows blocked.

## Use cases

Valid: ranked leads with a score explanation, one-job check, history, tracker with CSV export, read-only profile review, offline sample mode in all UIs.

Rejected: phone clients, auto-apply, email sending, LinkedIn automation, cloud accounts.

## Phases

| Phase | Output | Check |
|---|---|---|
| 2 | Shared types, adapter, BFF | Unit and contract tests, parity with direct Python |
| 3 | React UI | Component tests, end-to-end offline run |
| 4 | Electron | Launch, IPC and one offline run |
| 6 | Docker, Make, run script, CI | CI on Ubuntu |
| 7 | Parity tests | Python, BFF and UI give the same rows |
| 8 | README | Measured numbers only |

## Flags and rollback

`RJA_UI=react` starts the new UI from `run_local.sh`. Anything else starts Streamlit, which stays the default. Rollback is unsetting the variable. See [BUILD_PLAN.md](../research/BUILD_PLAN.md).

## Parity tests

With sample data, compare these between a direct Python call, the BFF and the React table: order of leads, score, verdict, score parts, matched skills, missing skills, flags, contact, and the saved CSV byte for byte.

## Metrics to verify after each step

`ruff check`, `pytest`, `npm test`, `tsc --noEmit`, `npm run build`, the offline counts in BASELINE.md (9 listings, 7 in roles, 5 worth a look, 5 packages, 3 job emails), and the Streamlit tests.
