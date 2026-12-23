# Service landscape

All web pages were accessed on 2026-12-23. "Opened" means the page was fetched and read. "Search result" means the fact comes from a search result summary, often of third-party pages, and should be checked before it is relied on. Prices change often.

## 1A. The category

**Category:** local-first job search assistant. It collects job posts, scores them against one person's profile, keeps the results and drafts messages.

**User:** one job seeker, here a final-year student who wants remote work from India, running the tool on their own computer.

**Job it does:** turn a few hundred posts into a short list worth reading, say why each one is on it or off it, and prepare drafts that use only true facts.

**Data in:** public job feeds, a job mailbox (read-only), a pasted job description or link, `data/profile.json`, `config.yaml`, public GitHub READMEs.

**Data out:** scored lead tables (CSV and Markdown), job packages with drafts, fit reports, a README audit, a tracker.

**What good looks like:**

- A person can see why a job got its score.
- Jobs that cannot hire the user are marked before they cost an hour.
- Nothing is sent, applied or posted by the tool.
- Personal results never leave the computer and never enter git.
- It runs with no internet on sample data.

## 1B. Comparable products

| Product | Target user | Core features | Input / output | Price or free tier | Privacy model | Surfaces | Open source | Limits | Learn | Do not copy |
|---|---|---|---|---|---|---|---|---|---|---|
| [Huntr](https://huntr.co/pricing) (opened) | Job seekers | Tracker, contact and interview tracking, resume builder, matching, autofill | Resume and clipped jobs in, tracked jobs and documents out | Free with 100 tracked jobs; Pro $40 a month | Cloud | Web, Chrome extension, mobile app linked | No | Job cap on free tier | A tracker with status and next step is expected | Account and cloud storage |
| [Teal](https://www.kickresume.com/en/help-center/alternative-to-teal/) (search result; vendor page returned 403) | Job seekers | Tracker, resume builder, keyword match, extension | Jobs and resume in, tailored resume out | Free tracker; Teal+ reported at $13 a week | Cloud | Web, extension | No | Paid AI features, sources disagree on limits | Keyword gap list next to the job | Weekly billing |
| [Simplify](https://simplify.jobs) (opened) | Job seekers and employers | Job matches, tracker, form autofill, Autopilot that applies | Profile in, filled or submitted forms out | Search, tracker and autofill free; paid Simplify+ | Cloud; profile shown to employers on apply or opt-in | Web, Chrome extension | No | Autofill only on supported sites | Export and delete controls | Applying on the user's behalf |
| [Jobright](https://jobright.ai) (opened) | Job seekers | Match score with fit details, autofill, resume tailoring | Profile in, ranked jobs out | Not shown on the page | Cloud | Web, autofill | No | States the score does not guarantee anything | Show the parts of the score | Unexplained time-saved claims |
| [Jobscan](https://pitchmeai.com/blog/jobscan-pricing-plans) (search result) | Job seekers | Resume against job description scan | Resume and JD in, match report out | About 5 free scans a month; about $49.95 a month | Cloud | Web | No | Scan limits | Missing-skill list | Scoring that pushes keyword stuffing |
| [Careerflow](https://www.capterra.com/p/10015230/Careerflow-ai/pricing/) (search result) | Job seekers | Tracker, LinkedIn profile help, autofill | Profile and jobs in, documents out | Free tier; Premium reported at about $24 a month | Cloud | Web, extension | No | Region-based pricing | Limited-tracker free tier | Profile automation |
| [Eztrackr](https://eztrackr.app) (opened) | Job seekers | Kanban tracker, extension clipper, skill match, cover letters | Clipped jobs in, board out | Free tracking; Pro price not on the page | Cloud | Web, extension | Not stated | Export not mentioned | Import from a spreadsheet | No visible export |
| [LazyApply](https://lazyapply.com) (opened) | High-volume applicants | Auto-apply, referral emails, analytics | Profile in, submitted applications out | $99 to $999 a year, by daily application count | Cloud; page does not describe data handling | Extension | No | Volume over fit | Nothing to add | Auto-apply and bulk email |
| [LoopCV](https://www.loopcv.pro/pricing/) (opened) | Job seekers | Daily scan, auto-apply, email sending and finder | CV and search in, applications out | Free plan with limits; paid prices not on the page | Cloud | Web, extension | No | Page gives two different free limits | Scheduled daily run | Sending mail and guessing addresses |
| [HiringCafe](https://jobright.ai/blog/hiringcafe-review-2026-features-pros-cons-and-alternatives/) (search result; vendor page returned 403) | Job seekers | Large job search with filters, tracker | Filters in, employer links out | Reported free for seekers | Cloud | Web | No | Third-party sources only | Link to the employer's own page | Nothing to add |
| [JobSpy](https://github.com/speedyapply/JobSpy) (opened) | Developers | Scrapes many boards into one table | Query in, CSV or JSONL out | Free | Local library | CLI, MCP server | Yes, MIT | Boards rate limit and block | One schema across sources | Scraping LinkedIn or Indeed |
| [JobFunnel](https://github.com/PaulMcInnis/JobFunnel) (opened) | Developers | Scrape to one CSV, dedupe, status column | Config in, CSV out | Free | Local | CLI | Yes, MIT | Archived 2025-12-10 because of bot detection | Status column in a plain CSV | Scrapers that fight bot detection |
| [career-ops](https://github.com/santifer/career-ops) (opened) | Developers using AI CLIs | Scores jobs against a CV, drafts documents, tracker; never submits or sends | JD and CV in, documents and tracker out | Free, plus the AI provider's cost | Local files; CV goes to the chosen AI provider | CLI, terminal dashboard, alpha web UI | Yes, MIT | Needs an AI CLI | Same no-submit rule; plain-file tracker | Sending the CV to a model provider by default |
| [AIHawk](https://github.com/feder-cr/Jobs_Applier_AI_Agent_AIHawk) (opened) | Applicants who want auto-apply | Scores and submits applications | Resume in, submitted forms out | Free, plus a paid model key | Local run, cloud model | CLI | Yes, MIT | No sending on macOS | Keep a record per application | Automated submission |
| [Resume Matcher](https://github.com/srbhr/Resume-Matcher) (opened) | Job seekers who can self-host | Tailors a resume to a JD, ATS checks, PDF | Resume and JD in, PDF out | Free | Local, optional cloud model | Web app | Yes, Apache-2.0 | Heavy setup (Python 3.14, Node 26) | Forbid invented skills; keep setup light | A heavy stack for one user |
| [JobSync](https://github.com/Gsync/jobsync) (opened) | Self-hosters | Tracker, AI matching, scheduled discovery from Greenhouse, Lever and Ashby, REST API, extension | Jobs and resume in, board out | Free | Self-hosted | Web, extension, API, MCP | Yes, MIT | Needs PostgreSQL | Public ATS feeds as sources | A database server for one user |
| [Reactive Resume](https://github.com/AmruthPillai/Reactive-Resume) (opened) | Anyone writing a resume | Resume builder, application tracking, exports | Form in, PDF, Word, Markdown, JSON out | Free | Self-hostable, no tracking | Web | Yes, MIT | Needs PostgreSQL | Export in open formats | Scope beyond job sourcing |

### Gaps this repo fills

- Most hosted products score keyword overlap for one job at a time and keep the data in their cloud.
- Few mark whether a remote post can hire someone in a given country before the user reads it. This repo does, with word patterns that can miss cases.
- The tools that automate applying trade fit for volume. This repo refuses to send anything.

### What this repo lacks next to them

A tracker (plan.md lists the columns, the code had none), a view of past runs, and a score explanation on screen. Those three are in the build plan.

## 1C. APIs and services

| Service | Auth | Rate limit | Cost | Terms or licence constraint | Privacy risk | Offline fallback | Test strategy | Decision |
|---|---|---|---|---|---|---|---|---|
| [Remotive API](https://github.com/remotive-com/remote-jobs-api) (opened) | None | At most 2 requests a minute; advised at most 4 fetches a day | Free | Link back and name Remotive; no resubmission to third-party job sites | None sent | `tests/fixtures/jobs.json` | Fixtures, sockets blocked | VALID, already used |
| [Jobicy API](https://jobicy.com/jobs-rss-feed) (opened) | None | 30 a second; start a sync at most once an hour | Free | Credit and link Jobicy | None sent | Fixtures | Fixtures | VALID, already used |
| [Arbeitnow API](https://www.arbeitnow.com/blog/job-board-api) (opened) | None | Not stated | Free; asks commercial users to agree a fee | No attribution rule stated | None sent | Fixtures | Fixtures | VALID, already used |
| [HN Search (Algolia)](https://hn.algolia.com/api) (opened, page has no limits) | None | 10,000 an hour per IP, from third-party sources only | Free | `[VERIFY]` official limit | None sent | Fixtures | Fixtures | VALID, already used |
| [We Work Remotely RSS](https://weworkremotely.com/api-terms-and-guidelines) (search result; page returned 403) | None | Not stated | Free | Attribute links to the site; API terms restrict storing data, and it is unclear whether that covers RSS | None sent | Fixtures | Fixtures | VALID for personal reading, `[VERIFY]` storage terms |
| [GitHub REST](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api) (opened) | Optional token | 60 an hour without, 5,000 with | Free | GitHub terms | Token in `.env` | `tests/fixtures/repos.json` | Fixtures | VALID, already used |
| Gmail IMAP with an app password ([search result](https://support.google.com/a/answer/6260879)) | App password | Not checked | Free | Google is moving apps to OAuth; no removal date for personal app passwords was found | Full mailbox access, high | `tests/fixtures/eml` and `--eml-dir` | Fake IMAP client in tests | VALID, keep read-only |
| [Greenhouse Job Board API](https://docs.greenhouse.io/job-board.html) (opened) | None for GET | "May be rate limited" | Free | Per employer board | None sent | Fixtures | Fixtures | DEFER: a new source is a core feature, not part of this migration |
| [Adzuna API](https://developer.adzuna.com/docs/terms_of_service) (search result) | API key | Not in the terms; third-party figures disagree | Free for evaluation | Commercial use may need a licence | Query terms sent | None | Recorded responses | DEFER |
| [LinkedIn](https://www.linkedin.com/legal/user-agreement) (opened) | n/a | n/a | n/a | Section 8.2 bans scraping tools and bots | Account loss | Read alerts already in the mailbox | n/a | REJECT for any direct access |
| Email sending (SMTP, Gmail send) | Password or OAuth | n/a | Free | Unsolicited mail risk | Acts in the user's name | n/a | n/a | REJECT |
| Contact-finding services that guess addresses | API key | n/a | Paid | Personal data of third parties | High | n/a | n/a | REJECT |
| SBERT model `all-MiniLM-L6-v2` | None | n/a | Free, about 1 GB with PyTorch | Model licence applies | Runs locally | TF-IDF | TF-IDF in tests | VALID, already optional |

Note: nothing in the code limits how often a person presses Run. Remotive asks for at most four fetches a day and Jobicy for at most one an hour. That is a follow-up for the Python core.
