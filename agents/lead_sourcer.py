"""Collect remote jobs, score them, and find a public contact for the best ones."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlsplit

from shared.io_utils import DATA, FIXTURES, SAMPLE_NOTE, md, md_link, stamp, write_csv, write_text
from shared.job_boards import fetch_all
from shared.scoring import VERDICT_ORDER, breakdown, evaluate, lane_for
from shared.security import PoliteFetcher

COLUMNS = [
    "date", "company", "role", "location", "source", "url", "score", "score_breakdown",
    "matched_skills", "missing_skills", "contact_name", "contact_role", "contact_email_or_url",
    "contact_source_url", "confidence", "verdict", "notes",
]  # fmt: skip
_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}\b", re.IGNORECASE)
_SHARED_INBOX = re.compile(
    r"^(?:careers?|jobs?|hiring|talent|recruit(?:ing|ment)?|work|join|hello|hi|hey|contact|info|team|hr|people)\b",
    re.IGNORECASE,
)
# Hosts that are never the employer's own website.
_NOT_EMPLOYER = re.compile(
    r"(?:^|\.)(?:linkedin|greenhouse|lever|ashbyhq|workable|bamboohr|breezy|notion|google|github|twitter"
    r"|x|youtube|facebook|instagram|ycombinator|remotive|jobicy|arbeitnow|weworkremotely|typeform"
    r"|calendly|wellfound|smartrecruiters|personio|recruitee|teamtailor|medium|substack)\.\w+$",
    re.IGNORECASE,
)
_FILE_LIKE = re.compile(r"\.(?:png|jpe?g|gif|svg|webp)$", re.IGNORECASE)


def _key(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def dedupe(jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep the first copy of each company and title."""
    seen: dict[tuple[str, str], dict[str, Any]] = {}
    for job in jobs:
        seen.setdefault((_key(job.get("company", "")), _key(job.get("title", ""))), job)
    return list(seen.values())


def rank_leads(
    jobs: list[dict[str, Any]], profile: dict[str, Any], config: dict[str, Any]
) -> list[dict[str, Any]]:
    """Keep target roles, score them, best first. Jobs to skip go last."""
    wanted = {k: config["roles"][k] for k in config["source_roles"]}
    leads = [evaluate(j, profile, config) for j in dedupe(jobs) if lane_for(j["title"], wanted)]
    return sorted(leads, key=lambda j: (VERDICT_ORDER[j["verdict"]], -j["score"], j["company"].lower()))


def company_site(job: dict[str, Any]) -> str:
    """The employer's site, only when the posting itself links to it. Never guessed."""
    if job.get("company_site"):
        return job["company_site"]
    name = _key(re.sub(r"(?i)\b(?:inc|llc|ltd|gmbh|corp|co|labs?|ai|io)\b\.?", "", job["company"]))
    for url in job.get("links") or []:
        host = (urlsplit(url).hostname or "").removeprefix("www.")
        if not host or _NOT_EMPLOYER.search(host):
            continue
        label = _key(host.split(".")[-2] if host.count(".") else host)
        if len(name) > 2 and (name in label or (len(label) > 3 and label in name)):
            return url
    return ""


def _contact(value: str, source: str, confidence: str, name: str = "", role: str = "") -> dict:
    return {
        "contact_name": name,
        "contact_role": role,
        "contact_email_or_url": value,
        "contact_source_url": source,
        "confidence": confidence,
    }


def find_contact(
    job: dict[str, Any], pages: list[str], get: Callable[[str], tuple[str, str] | None] | None
) -> dict[str, str]:
    """A public way to reach the employer, with the page it came from.

    Order: an address in the job post, a shared inbox on the company site, the
    company's contact page, then the job post itself. Named people's addresses
    on company sites are left alone.
    """
    poster = job.get("poster", "")
    role = "Posted the job on Hacker News" if poster else ""
    if m := _EMAIL.search(job.get("description_text", "")):
        return _contact(m.group(0), job["url"], "high", poster, role or "Address in the job post")
    site = company_site(job)
    if site and get:
        root = "{0.scheme}://{0.netloc}".format(urlsplit(site))
        domain = (urlsplit(site).hostname or "").removeprefix("www.")
        first_page = ""
        for path in pages:
            page = get(urljoin(root, path))
            if not page:
                continue
            final_url, text = page
            first_page = first_page or final_url
            for address in dict.fromkeys(_EMAIL.findall(text)):
                user, _, host = address.lower().partition("@")
                if host.endswith(domain) and _SHARED_INBOX.match(user) and not _FILE_LIKE.search(host):
                    return _contact(address, final_url, "medium", poster, role or "Shared inbox")
        if first_page:
            return _contact(first_page, first_page, "medium", poster, role or "Company page")
    return _contact(job["url"], job["url"], "low", poster, role or "Apply through the job post")


def add_contacts(leads: list[dict[str, Any]], config: dict[str, Any], offline: bool) -> list[dict[str, Any]]:
    """Look up contacts for the top leads. The rest point at the job post."""
    settings = config["contacts"]
    top = settings["max_companies"] if settings["enabled"] else 0
    get = None if offline else PoliteFetcher().get

    def look_up(pair: tuple[int, dict[str, Any]]) -> dict[str, Any]:
        i, lead = pair
        live = get if i < top and lead["verdict"] != "skip" else None
        return {**lead, **find_contact(lead, settings["pages"], live)}

    with ThreadPoolExecutor(max_workers=6) as pool:
        return list(pool.map(look_up, enumerate(leads)))


def to_row(lead: dict[str, Any]) -> dict[str, Any]:
    return {
        **{c: lead.get(c, "") for c in COLUMNS},
        "date": date.today().isoformat(),
        "role": lead["title"],
        "location": lead.get("location_text") or "Remote, place not stated",
        "score_breakdown": breakdown(lead),
        "notes": "; ".join(f["text"] for f in lead["flags"]),
    }


def render(leads: list[dict[str, Any]], status: dict[str, str], offline: bool) -> str:
    counts = {v: sum(x["verdict"] == v for x in leads) for v in VERDICT_ORDER}
    lines = [
        f"# Remote job leads, {date.today().isoformat()}\n",
        SAMPLE_NOTE if offline else "",
        f"{len(leads)} jobs match your target roles: "
        + ", ".join(f"{n} {v}" for v, n in counts.items())
        + ".\n",
        "Sources: " + ", ".join(f"{md(k)} ({v})" for k, v in status.items()) + ".\n",
    ]
    shown = [x for x in leads if x["verdict"] != "skip"][:25]
    if not shown:
        lines.append("Nothing worth applying to in this run. Try again tomorrow.\n")
    for i, x in enumerate(shown, 1):
        lines += [
            f"## {i}. {md(x['title'])}, {md(x['company'])}\n",
            f"- **{x['score']}/100, {x['verdict']}** ({breakdown(x)})",
            f"- Location: {md(x.get('location_text')) or 'not stated'}",
            f"- You have: {md(', '.join(x['matched_skills'])) or 'none of the skills it names'}",
            f"- Missing: {md(', '.join(x['missing_skills'])) or 'nothing the skill list recognises'}",
            f"- Check first: {md('; '.join(f['text'] for f in x['flags'])) or 'nothing'}",
            f"- Contact ({x['confidence']} confidence): {md(x['contact_email_or_url'])}",
            f"- {md_link('Job post', x['url'])}\n",
        ]
    return "\n".join(lines)


def run(
    profile: dict[str, Any], config: dict[str, Any], offline: bool = False, out: Path | None = None
) -> dict[str, Any]:
    """Source, score and save leads."""
    out = out or DATA / "leads"
    if offline:
        jobs = json.loads((FIXTURES / "jobs.json").read_text(encoding="utf-8"))
        status = {"sample file": f"{len(jobs)} listings"}
    else:
        jobs, status = fetch_all(config["sources"], config["max_per_board"])
    leads = add_contacts(rank_leads(jobs, profile, config), config, offline)
    if not offline and all(s.startswith("failed") for s in status.values()):
        raise RuntimeError("Every job source failed. Check your internet connection.")
    name = f"leads_{stamp(offline)}"
    return {
        "jobs": jobs,
        "leads": leads,
        "status": status,
        "csv": write_csv(out / f"{name}.csv", COLUMNS, map(to_row, leads)),
        "md": write_text(out / f"{name}.md", render(leads, status, offline)),
    }
