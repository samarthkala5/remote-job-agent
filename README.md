# Remote Job Agent

[![CI](https://github.com/samarthkala5/remote-job-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/samarthkala5/remote-job-agent/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)

A job search assistant that runs on your own computer. Press a button and it collects remote jobs, scores them against your real experience, and drafts the messages. You read them and send them yourself.

I built it because most remote posts cannot hire a new graduate in India, and reading them one by one to find that out takes all day.

![Dashboard with scored sample jobs](docs/dashboard.png)

## Quickstart

```bash
git clone https://github.com/samarthkala5/remote-job-agent.git
cd remote-job-agent
./run_local.sh
```

The first run takes a minute or two, then the dashboard opens at http://localhost:8501. You need Python 3.11 or newer.

No terminal? Double-click `start_agent.command` on a Mac, `start_agent.bat` on Windows, or `start_agent.desktop` on Linux (allow it to run first).

To look around without internet or logins, turn on "Offline sample mode" in the sidebar.

## What the buttons do

| Button | What you get | Saved in |
|---|---|---|
| Run all | Everything below, plus packages for the top 5 jobs | `data/out/` |
| Source leads | Scored jobs with a public contact | `data/leads/` |
| Scan email | Jobs from alerts and recruiter mail | `data/email/` |
| Audit GitHub | README scores and suggested patches | `github_audit.md`, `github_readme_patches/` |
| Research playbook | Fresh market numbers | `research/` |
| Optimize for this job | Fit report, LinkedIn copy, resume notes | `data/out/` |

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

`python cli.py source-leads --offline` prints:

```text
sample file: 9 listings
Saved data/leads/leads_20261222_offline.csv
Saved data/leads/leads_20261222_offline.md
```

## Email and GitHub logins (optional)

The first run creates `.env` from `.env.example`. Open it in a text editor.

- **Email:** for Gmail, turn on 2-step verification and create an [app password](https://myaccount.google.com/apppasswords). Put it in `IMAP_PASS`. Your normal password will not work.
- **GitHub:** `GITHUB_TOKEN` is optional. Without it you get 60 requests an hour, enough for one audit of about 20 repos.

## How it works

```mermaid
flowchart LR
  S[Job boards, HN thread, RSS] --> F[Keep target roles, drop duplicates]
  M[Mailbox, read-only] --> F
  J[Pasted job] --> E
  F --> E[Score and flag]
  P[(profile.json, true facts only)] --> E
  E --> C[Public contact lookup]
  C --> K[Job package: fit, drafts, next steps]
```

Score out of 100 = **0.40 skills + 0.30 meaning + 0.20 experience + 0.10 title**, the weights from my [job prioritizer](https://github.com/samarthkala5/ai-job-application-prioritizer).

- Skills: how many of the skills in the post are in the profile, from a list of 112.
- Meaning: TF-IDF by default, so it runs offline. For SBERT, run `pip install -r requirements-sbert.txt` and set `semantic: sbert` in `config.yaml`.
- Flags decide the verdict. Senior titles, 4+ years, on-site work and country limits mean "skip", whatever the score. An unclear location means "ask first".

Drafts are templates filled from `data/profile.json`. There is no LLM in it, so it cannot invent experience. Skills you lack go on a "do NOT add" list.

## Change what it looks for

Edit `config.yaml` for roles, sources, score limits and how many contacts to look up. Edit `data/profile.json` for facts, and replace the two `[VERIFY]` values there first.

## Privacy

- Results stay on your computer. `.env`, leads, email matches and job packages are ignored by git.
- The mailbox is opened read-only with `BODY.PEEK`, so mail stays unread. Message text is never saved, and login tokens are cut out of alert links.
- Contact lookup reads only pages the job post links to. It follows robots.txt, makes at most one request a second per site, and keeps shared inboxes such as careers@, not people's personal addresses.
- `python -m shared.security` checks staged files for secrets before a commit.

## What it does NOT do

- Send email, apply, connect, comment or post
- Read or automate LinkedIn. It only reads LinkedIn alerts already in your mailbox
- Guess email addresses, salaries or skills

## Limits

- The score is not your chance of getting hired. The weights and limits have not been tested against real outcomes.
- Flags come from word patterns and will miss some limits. Read the post before you apply.
- Some job pages need a browser or block automated reading. Paste the text for those.
- The skill list is English and mostly technical.

## Tests

```bash
make install
make check    # lint, tests, then a full offline run
```

Tests block the network and use made-up jobs and emails.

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

## Other files

[plan.md](plan.md) · [playbook](research/high_paying_remote_playbook.md) · [outreach](outreach_playbook.md) · [LinkedIn copy](linkedin_optimized.md) · [GitHub audit](github_audit.md)
