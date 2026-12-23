# Remote Job Agent

[![CI](https://github.com/samarthkala5/remote-job-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/samarthkala5/remote-job-agent/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)

A job search assistant that runs on your own computer. Press a button and it collects remote jobs, scores them against your real experience, and drafts the messages. You read them and send them yourself.

I built it because most remote posts cannot hire a new graduate in India, and reading them one by one to find that out takes all day.

It runs locally only. There is no hosted demo.

![React UI with scored sample jobs and the score panel](docs/react-dashboard.png)

The screenshot is the React UI on made-up sample jobs. The default Streamlit dashboard is [shown here](docs/dashboard.png).

## Three ways to use it

| Interface | Start it with | Needs |
|---|---|---|
| Streamlit dashboard (default) | `./run_local.sh` or a double-click launcher | Python 3.11+ |
| React UI | `RJA_UI=react ./run_local.sh`, then open http://127.0.0.1:4300 | Python 3.11+, Node 22.12+ |
| Desktop window (Electron) | `npm ci` then `npm run desktop` | Python 3.11+, Node 22.12+ |

## Quickstart

```bash
git clone https://github.com/samarthkala5/remote-job-agent.git
cd remote-job-agent
./run_local.sh
```

The first run takes a minute or two, then the dashboard opens at http://localhost:8501. You need Python 3.11 or newer.

No terminal? Double-click `start_agent.command` on a Mac, `start_agent.bat` on Windows, or `start_agent.desktop` on Linux (allow it to run first).

To look around without internet or logins, turn on "Offline sample mode" in the sidebar.

### React UI and desktop app

```bash
./run_local.sh                      # once, to set up Python (stop it with Ctrl+C)
RJA_UI=react ./run_local.sh         # installs Node packages, builds, serves on 127.0.0.1:4300
npm ci && npm run desktop           # the same screens in a window
```

The first desktop start downloads Electron (about 260 MB on disk on a Mac). No installer is built, so the desktop app runs from this folder. On Windows, where `run_local.sh` does not run, set up `.venv` with `start_agent.bat`, then `npm ci`, `npm run build` and `npm start`. Windows has not been tested.

The React screens are: ranked leads with a "why this score" panel, check one job, a tracker with CSV export, history of saved results, a read-only profile review and an offline indicator.

### Linux and Docker

```bash
scripts/linux/run.sh                # React UI
scripts/linux/run.sh streamlit      # Streamlit
scripts/linux/run.sh docker         # build the image and run it
```

In Docker the port is published on 127.0.0.1 only, results go to `./results`, and `.env` is passed in at run time, never built into the image.

## What the buttons do

| Button | What you get | Saved in |
|---|---|---|
| Run all | Everything below, plus packages for the top 5 jobs | `data/out/` |
| Source leads | Scored jobs with a public contact | `data/leads/` |
| Scan email | Jobs from alerts and recruiter mail | `data/email/` |
| Audit GitHub | README scores and suggested patches | `github_audit.md`, `github_readme_patches/` |
| Research playbook | Fresh market numbers | `research/` |
| Optimize for this job | Fit report, LinkedIn copy, resume notes | `data/out/` |
| Tracker (React and desktop) | One row per application, CSV export | `data/tracker.csv` |

## Usage from the terminal

```bash
source .venv/bin/activate
python cli.py run-all --offline          # sample data, no internet
python cli.py run-all                    # the real thing
python cli.py source-leads
python cli.py scan-email --days 7
python cli.py scan-email --eml-dir ~/mail   # saved .eml files instead of a mailbox
python cli.py audit-github
python cli.py research
python cli.py optimize-jd --file job.txt
python cli.py optimize-jd --url https://example.com/jobs/1
```

`python cli.py source-leads --offline` printed this on 2026-12-23 (the program prints full paths, shortened here):

```text
sample file: 9 listings
Saved data/leads/leads_20261223_offline.csv
Saved data/leads/leads_20261223_offline.md
```

`python cli.py run-all --offline`:

```text
Leads...
  7 jobs in your roles, 5 worth a look. leads_20261223_offline.csv
Market numbers...
  market_snapshot_offline.md
GitHub audit...
  2 repos. github_audit_offline.md
Email...
  3 jobs in 3 emails. email_matches_20261223_offline.csv
Summary: data/out/run_summary_20261223_offline.md
```

## Email and GitHub logins (optional)

The first run creates `.env` from `.env.example`. Open it in a text editor.

- **Email:** for Gmail, turn on 2-step verification and create an [app password](https://myaccount.google.com/apppasswords). Put it in `IMAP_PASS`. Your normal password will not work.
- **GitHub:** `GITHUB_TOKEN` is optional. Without it you get 60 requests an hour, enough for one audit of about 20 repos.

## How it works

```mermaid
flowchart LR
  subgraph UIs
    ST[Streamlit app.py]
    CLI[cli.py]
    R[React in a browser]
    E[React in Electron]
  end
  R -->|same origin| B[Node BFF 127.0.0.1]
  E -->|IPC| M[Electron main]
  B -->|loopback + token| API[Python adapter api/]
  M -->|loopback + token| API
  ST --> A[agents/]
  CLI --> A
  API --> A
  A --> S[shared/ scoring, flags, tracker]
  P[(profile.json, true facts only)] --> A
  J[Job boards, HN, RSS] --> A
  I[Mailbox, read-only] --> A
  A --> D[(data/ files)]
```

Python does all scoring, flags, verdicts and drafting. The TypeScript layers check requests and show results.

```text
app.py, cli.py            Streamlit dashboard and command line
agents/, shared/          the Python core
api/                      loopback HTTP adapter over the core
packages/shared-types/    TypeScript types and input checks
services/bff/             Express server for the React UI
frontend-react/           React screens
desktop/                  Electron shell
tests/                    Python tests and sample data
scripts/linux/run.sh      Linux entry point
docs/                     research, decisions, migration notes
```

More detail: [architecture](docs/migration/ARCHITECTURE.md), [decisions and what was rejected](docs/research/USE_CASE_DECISIONS.md), [baseline before the change](docs/migration/BASELINE.md).

Score out of 100 = **0.40 skills + 0.30 meaning + 0.20 experience + 0.10 title**, the weights from my [job prioritizer](https://github.com/samarthkala5/ai-job-application-prioritizer).

- Skills: how many of the skills in the post are in the profile, from a list of 112.
- Meaning: TF-IDF by default, so it runs offline. For SBERT, run `pip install -r requirements-sbert.txt` and set `semantic: sbert` in `config.yaml`.
- Flags decide the verdict. Senior titles, 4+ years, on-site work and country limits mean "skip", whatever the score. An unclear location means "ask first".

Drafts are templates filled from `data/profile.json`. There is no LLM in it, so it cannot invent experience. Skills you lack go on a "do NOT add" list.

## Change what it looks for

Edit `config.yaml` for roles, sources, score limits and how many contacts to look up. Edit `data/profile.json` for facts, and replace the two `[VERIFY]` values there first.

## Privacy

- Results stay on your computer. `.env`, leads, email matches, job packages and the tracker are ignored by git.
- The React UI's server and the Python adapter listen on 127.0.0.1. The adapter needs a random token made at each start. The server refuses unknown host names and writes from other web pages.
- The desktop window runs sandboxed with no network access of its own, and asks before it opens a link in your browser.
- The mailbox is opened read-only with `BODY.PEEK`, so mail stays unread. Message text is never saved, and login tokens are cut out of alert links.
- Contact lookup reads only pages the job post links to. It follows robots.txt, makes at most one request a second per site, and keeps shared inboxes such as careers@, not people's personal addresses.
- `python -m shared.security` checks staged files for secrets before a commit.

## What it does NOT do

- Send email, apply, connect, comment or post
- Read or automate LinkedIn. It only reads LinkedIn alerts already in your mailbox
- Guess email addresses, salaries or skills

## Results

Measured on 2026-12-23 on macOS (arm64), Python 3.11.14 and Node 22.17.1. The data is the made-up sample in `tests/fixtures`, so these show that the parts work, not how good the scoring is.

| Measure | Value | Reproduce with |
|---|---|---|
| Sample listings / in target roles / worth a look | 9 / 7 / 5 | `python cli.py run-all --offline` |
| Job packages written | 5 | same |
| Sample emails read / jobs found | 3 / 3 | same |
| Top sample lead | 73/100, "apply" | `python cli.py source-leads --offline` |
| Python tests (76 before the migration) | 96 passed | `make test` |
| TypeScript unit and component tests | 30 passed | `npm run build && npm test` |
| Browser end to end tests | 7 passed | `npm run test:e2e` |
| Desktop app tests | 5 passed | `npm run build && npm run test:desktop` |

The browser tests need `npx playwright install chromium` once. On the sample data, the leads and email CSV files are identical to the ones the code wrote before the migration, and the React table shows the same rows in the same order as a direct Python call.

## Limits

- The score is not your chance of getting hired. The weights and limits have not been tested against real outcomes.
- Flags come from word patterns and will miss some limits. Read the post before you apply.
- Some job pages need a browser or block automated reading. Paste the text for those.
- The skill list is English and mostly technical.
- Nothing limits how often you fetch. Remotive asks for at most 4 fetches a day and Jobicy for at most one an hour, so do not press Run again and again.
- The React UI has no login. Any program running under your account can call it, as with Streamlit.
- The desktop app is not packaged or signed, and still needs Python and Node installed.
- The tracker keeps each value on one line, and it does not sync with any other tracker.

## Tests

```bash
make install
make check          # Python lint, tests, then a full offline run
make web-install    # npm ci
make web-check      # build, type check, unit and browser tests
make desktop-test   # Electron tests
```

Tests use made-up jobs and emails and need no internet. The Python tests block the network; some open local loopback sockets.

## Troubleshooting

| Problem | Fix |
|---|---|
| "Email is not set up" | Fill in the three `IMAP_` lines in `.env` |
| "Could not sign in to the mail server" | Use an app password, not your normal one |
| "GitHub's hourly limit is used up" | Add `GITHUB_TOKEN` or wait an hour |
| "Could not read that page" | Paste the job text instead |
| A source says "failed" | That site is down. The rest still work |
| Mac refuses to open `start_agent.command` | Right-click it, choose Open, then Open again |
| Port 8501 is busy | `./run_local.sh --server.port 8502` |
| Port 4300 is busy | `BFF_PORT=4301 RJA_UI=react ./run_local.sh` |
| "Python was not found" from the React UI or desktop app | Run `./run_local.sh` once, or set `RJA_PYTHON` to your Python |
| "Electron failed to install" | `npx install-electron` |

## License

No license has been chosen yet, so normal copyright applies. See [LICENSE_DECISION_NEEDED.md](LICENSE_DECISION_NEEDED.md).

## Other files

[plan.md](plan.md) · [playbook](research/high_paying_remote_playbook.md) · [outreach](outreach_playbook.md) · [LinkedIn copy](linkedin_optimized.md) · [GitHub audit](github_audit.md)
