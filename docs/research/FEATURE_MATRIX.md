# Feature matrix

Product sources are in [SERVICE_LANDSCAPE.md](SERVICE_LANDSCAPE.md). "Here now" describes the code before this migration.

| Feature | Seen in products | User value | Complexity | Fit with repo | Testable | Privacy / ToS risk | Decision |
|---|---|---|---|---|---|---|---|
| Ranked lead list | Jobright, Simplify, career-ops | High | Here now | High | Yes | Low | Keep, show in React |
| Score explanation (why panel) | Jobright, Jobscan | High | Low | High, parts already computed | Yes | Low | VALID |
| Missing-skill list | Jobscan, Teal | High | Here now | High | Yes | Low | Keep |
| Country and work-rule flags | Rare | High for this user | Here now | High | Yes | Low | Keep |
| Run history | career-ops, JobFunnel | Medium | Low, files exist | High | Yes | Low, files stay local | VALID |
| Application tracker | Huntr, Teal, Eztrackr, Simplify | High | Medium | High, plan.md lists columns | Yes | Medium, holds contacts; keep out of git | VALID |
| CSV export | JobSpy, JobFunnel | High | Low | High | Yes | Formula injection; reuse the existing cell guard | VALID |
| Offline sample mode | Rare | High for trial and tests | Here now | High | Yes | None | Keep, show clearly |
| Profile review screen | Most hosted tools have an editor | Medium | Low (read-only) | Medium, no resume parser exists | Yes | Low if email and phone are left out | VALID, read-only |
| Resume upload and parsing | Huntr, Resume Matcher | Medium | High | Low, profile.json is the fact source | Yes | High, resume files | DEFER |
| Alerts or scheduled runs | LoopCV, JobSync | Medium | Medium | Medium | Yes | Feed rate rules | DEFER |
| Health check | JobSync | Low | Low | Needed by the BFF, Docker and Electron | Yes | None | VALID |
| CLI | JobSpy, career-ops | High | Here now | High | Yes | None | Keep |
| HTTP API | JobSync | Low for the user, needed by the new UI | Low | Medium | Yes | Local attack surface | VALID, loopback only |
| Desktop app | Resume Matcher (local web), Huntr (mobile) | Medium | Medium | Medium | Yes | Low with a sandboxed renderer | VALID, minimal |
| Mobile read-only view | Huntr | Low | High | Low, data is on the laptop | Yes | Exposing the laptop on a network | REJECT |
| Browser extension clipper | Huntr, Teal, Eztrackr | Medium | High | Low | Partly | Touches job sites' pages | DEFER |
| Autofill and auto-apply | Simplify, LazyApply, LoopCV, AIHawk | Claimed speed | High | None | Partly | ToS and account risk | REJECT |
| Email sending | LazyApply, LoopCV | Claimed speed | Medium | None | Yes | Spam, acts in the user's name | REJECT |
| LinkedIn automation or scraping | AIHawk topics, JobSpy | Volume | Medium | None | No | Breaks the user agreement | REJECT |
| LLM-written documents | Resume Matcher, career-ops | Medium | Medium | Low, drafts must not invent | Hard | Data leaves the machine, cost | DEFER |
| More job sources (Greenhouse, Lever, Ashby) | JobSync | Medium | Low to medium | High, but core work | Yes | Low | DEFER |
| Cloud sync and accounts | Huntr, Teal | Low for one user | High | None | Yes | High | REJECT |
| Docs | All open-source tools | High | Low | High | n/a | None | VALID |
| Tests and CI | JobSync | High | Here now, extend | High | Yes | None | VALID |
| Docker | Resume Matcher, JobSync, Reactive Resume | Medium on Linux | Low | Medium | In CI | Publish the port on loopback only | VALID |
