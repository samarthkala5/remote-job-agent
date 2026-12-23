# Baseline, before the React / TypeScript / Node work

Recorded 2026-12-23 on macOS arm64, Python 3.11.14, on commit `9e17d8b`.

## What it is

A local tool that collects remote jobs, scores them against one profile file, reads job mail (read-only), audits public GitHub READMEs and writes draft messages. A person sends everything by hand.

## Architecture

```mermaid
flowchart LR
  U[Person] --> ST[Streamlit app.py]
  U --> CLI[cli.py]
  ST --> A[agents/]
  CLI --> A
  A --> SH[shared/]
  A --> OUT[(data/leads, data/email, data/out)]
  P[(data/profile.json, config.yaml, .env)] --> A
  A -->|HTTPS GET| B[Job boards, HN, RSS, employer pages, GitHub API]
  A -->|read-only IMAP| M[Mailbox]
```

There is no HTTP API, no database and no background process. State is the files under `data/`.

## File tree

```text
app.py                  Streamlit dashboard
cli.py                  command line
agents/                 lead_sourcer, email_matcher, jd_matcher, profile_optimizer,
                        github_auditor, research, orchestrator
shared/                 io_utils, job_boards, scoring, security, skills, text_signals
data/                   profile.json, ontology.json, and ignored output folders
tests/                  8 test files, fixtures with made-up jobs, mail and repos
config.yaml             roles, sources, score limits
run_local.sh            first-run setup and dashboard start
start_agent.command     macOS double-click launcher
start_agent.bat         Windows launcher
start_agent.desktop     Linux launcher
Makefile                install, run, test, lint, check
.github/workflows/ci.yml   lint, tests, offline run on Ubuntu
```

No package.json, Dockerfile or LICENSE exists.

## Commands and results

Full output is in [baseline_output.txt](baseline_output.txt).

| Command | Result |
|---|---|
| `ruff check .` (ruff 0.17.8) | All checks passed |
| `ruff format --check .` | 40 files already formatted |
| `python -m pytest -q` | 76 passed |
| `python cli.py run-all --offline` | exit 0 |
| `streamlit run app.py` | `/_stcore/health` answered `ok` |

Tests by file: test_app 8, test_email_parser 7, test_github_auditor 2, test_jd_matcher 7, test_lead_sourcer 8, test_orchestrator 5, test_scoring 22, test_security 17.

## Offline sample metrics

Measured from the run above, on the made-up data in `tests/fixtures`.

| Measure | Value |
|---|---|
| Listings in the sample file | 9 |
| Jobs in the target roles | 7 |
| Marked "apply" or "ask first" | 5 |
| Job packages written | 5 |
| Repos audited | 2 |
| Emails read / jobs found | 3 / 3 |
| Top lead | Junior Python Backend Engineer, 73/100 |

Lead order and scores: 73, 72, 51, 45, 44, 45 (skip), 24 (skip). Jobs to skip sort last whatever their score.

These are not accuracy figures. The score weights and limits have not been tested against real outcomes.

## Risks for the migration

- The scoring lives in Python. A second copy in TypeScript would drift, so the new UI must only display what Python returns.
- A local HTTP API is new attack surface. A web page open in the same browser can send requests to 127.0.0.1, so the API needs a host check, an origin check and a token.
- Output can hold real mail subjects and contacts. Those files are ignored by git and must stay so.
- Job text comes from strangers. The new UI must not render it as HTML.
- `data/profile.json` is public and holds `[VERIFY]` values for weekly hours and full-time start month.
- The three launchers start Streamlit. They must keep working.
