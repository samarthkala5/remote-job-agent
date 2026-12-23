# Use-case decisions

Scorecard columns, each yes (Y) or no (N):

1. Fits the repo's purpose
2. Solves a real user need
3. Testable
4. Measurable
5. Respects licences and terms
6. Does not duplicate the Python core
7. Maintainable
8. Improves user experience or a metric

"Partly" means the answer is weak. The rationale says why.

| Candidate | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | Decision |
|---|---|---|---|---|---|---|---|---|---|
| React + TypeScript UI | Y | Partly | Y | Y | Y | Y | Y | Partly | VALID |
| TypeScript shared types | Y | N (developer need) | Y | Y | Y | Y | Y | Partly | VALID |
| Python HTTP adapter | Y | Partly | Y | Y | Y | Y | Y | Partly | VALID |
| Node/TypeScript BFF | Partly | N | Y | Y | Y | Y | Partly | N | VALID, weak |
| Electron desktop shell | Y | Partly | Y | Y | Y | Y | Partly | Partly | VALID, weak |
| Swift client | N | N | Y | N | Y | Y | N | N | REJECT |
| Kotlin client | N | N | Y | N | Y | Y | N | N | REJECT |
| Linux target (Docker, script, Ubuntu CI) | Y | Partly | Y | Y | Y | Y | Y | Partly | VALID |
| Why panel | Y | Y | Y | Y | Y | Y | Y | Y | VALID |
| History | Y | Y | Y | Y | Y | Y | Y | Y | VALID |
| Tracker with CSV export | Y | Y | Y | Y | Y | Y | Y | Y | VALID |
| Read-only profile review | Y | Y | Y | Y | Y | Y | Y | Y | VALID |
| Profile editing from the UI | Y | Partly | Y | N | Y | Y | N | Partly | DEFER |
| Resume upload and parsing | Partly | Partly | Y | Y | Y | N | N | Partly | DEFER |
| Scheduled runs and alerts | Y | Y | Y | Y | Partly | Y | Partly | Y | DEFER |
| More job sources | Y | Y | Y | Y | Y | Y | Y | Y | DEFER |
| LLM drafting | Partly | Partly | Partly | N | Y | Y | N | Partly | DEFER |
| Packaged installers | Y | Partly | Y | Y | Y | Y | N | Partly | DEFER |
| Auto-apply or autofill | N | Partly | Partly | Y | N | Y | N | N | REJECT |
| Email sending | N | Partly | Y | Y | N | Y | Partly | N | REJECT |
| LinkedIn automation or scraping | N | Partly | N | Y | N | Y | N | N | REJECT |
| Cloud sync and accounts | N | N | Y | Y | Y | Y | N | N | REJECT |

## Rationale

**React + TypeScript UI. VALID.** Streamlit already runs the agent well, so the need is moderate. React earns its place with three things Streamlit does poorly: a score panel beside the list, an editable tracker, and a renderer that Electron can load with no Python web server in the page. The cost is a Node toolchain for anyone who wants it. Streamlit stays the default, chosen by the `RJA_UI` variable.

**TypeScript shared types. VALID.** The browser path and the Electron path must send and accept the same shapes. One package holds the types and the input checks, so the two paths cannot drift. It has no direct user value.

**Python HTTP adapter. VALID.** The repo had no API. A small standard-library server calls the existing agent functions and returns their results. It adds no Python dependency and holds no scoring logic.

**Node/TypeScript BFF. VALID, weak.** Stated plainly: for one local user, the Python adapter could serve the built React files itself and this layer would not be missed. It is built because the migration asks for it. It is kept small: it checks input, checks the Host and Origin headers, holds the adapter token so the browser never sees it, serves the static files and forwards calls. It has no business logic. Electron reuses its client code, which gives it a second use.

**Electron desktop shell. VALID, weak.** The repo already has double-click launchers, so a desktop shell adds little. What it does add is a window with no browser tab or open web port for the UI, a renderer with no network access, and one close action that also stops Python. It still needs Python and Node installed, and no installer is built. It is worth keeping only if the owner wants a desktop window.

**Swift and Kotlin clients. REJECT.** This tool has one user and keeps its data on their laptop. A phone client would need the laptop to serve on the network and would add two codebases for a list the user reads at a desk.

**Linux target. VALID.** CI already runs on Ubuntu. A Dockerfile, a Makefile target and a run script make the same steps repeatable. The container publishes its port on the host's loopback only.

**Why panel. VALID.** The score parts, weights, flags, matched and missing skills, and proof lines already exist in Python. Showing them costs little and lets the user decide whether to trust a number.

**History. VALID.** Every run already writes dated files. Listing and opening them needs no new storage.

**Tracker with CSV export. VALID.** plan.md names the columns and every job package says to add a row, but there was no tracker. It is a small Python module that writes one CSV, ignored by git, with the existing guard against spreadsheet formulas. Sample-mode rows go to a separate file.

**Read-only profile review. VALID.** The drafts are built from `data/profile.json`, which still has `[VERIFY]` values. A screen that lists facts and unfilled values helps the user fix them. It does not show the email address or phone number.

**Profile editing from the UI. DEFER.** `data/profile.json` is committed to a public repo. A form would invite typing personal details into a tracked file. Editing the file by hand keeps that step deliberate.

**Resume upload and parsing. DEFER.** `profile.json` is the single source of facts. Parsing a resume would create a second one and handle a file full of personal data.

**Scheduled runs and alerts. DEFER.** Useful, but feed rules limit how often to fetch and the code has no throttle yet. Add the throttle first.

**More job sources. DEFER.** Public employer feeds are a good next step. They are core Python work and outside this migration.

**LLM drafting. DEFER.** Templates cannot invent experience. A model can. It would also send profile data off the machine.

**Packaged installers. DEFER.** A real installer must ship Python and be signed. That is a release project of its own.

**Auto-apply, autofill, email sending, LinkedIn automation. REJECT.** The project's stated rule is that a person sends everything. LinkedIn's user agreement bans bots and scraping.

**Cloud sync and accounts. REJECT.** It would break the local-only privacy model for a single user.
