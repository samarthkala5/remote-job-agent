"""Compare one job description with the profile and write a fit report."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any

from agents import profile_optimizer
from shared.io_utils import DATA, md, md_link, one_line, slugify, write_text
from shared.job_boards import hn_item
from shared.scoring import breakdown, evaluate, proof_for
from shared.security import PoliteFetcher

_TIMEZONE = re.compile(
    r"[^.\n]{0,60}\b(?:EST|EDT|PST|PDT|CET|CEST|GMT|UTC|time\s?zones?|overlap)\b[^.\n]{0,60}"
)


def html_to_text(page: str) -> str:
    page = re.sub(r"(?is)<(script|style|noscript|svg)\b.*?</\1>", " ", page)
    page = re.sub(r"(?i)<(?:br|/p|/div|/li|/h[1-6]|/tr)\b[^>]*>", "\n", page)
    text = html.unescape(re.sub(r"<[^>]+>", " ", page))
    return "\n".join(line for line in map(one_line, text.splitlines()) if line)


def _structured(page: str) -> dict[str, Any] | None:
    """The page's schema.org JobPosting, if it has one."""
    for block in re.findall(r"(?is)<script[^>]+ld\+json[^>]*>(.*?)</script>", page):
        try:
            data = json.loads(block)
        except ValueError:
            continue
        items = data if isinstance(data, list) else data.get("@graph", [data])
        for item in items:
            if isinstance(item, dict) and item.get("@type") == "JobPosting":
                return item
    return None


def from_text(text: str, url: str = "") -> dict[str, Any]:
    """Read title, company and place out of a pasted job description."""

    def field(names: str) -> str:
        m = re.search(rf"(?im)^\s*(?:{names})\s*:\s*(.+)$", text)
        return one_line(m.group(1)) if m else ""

    lines = [one_line(x) for x in text.splitlines() if one_line(x)]
    first = lines[0][:120] if lines else ""
    title, company = field("job title|title|role|position"), field("company|employer")
    if not title:
        m = re.match(r"(.+?)\s+(?:at|@)\s+(.+)", first)
        title, company = (m[1], company or m[2]) if m else (first, company)
    return {
        "title": title,
        "company": company or "Company not stated",
        "location_text": field("location"),
        "description_text": text,
        "url": url,
        "source": "jd",
    }


def from_page(page: str, url: str) -> dict[str, Any]:
    data = _structured(page)
    if data:
        org = data.get("hiringOrganization") or {}
        remote = data.get("jobLocationType") == "TELECOMMUTE"
        needs = data.get("applicantLocationRequirements") or []
        needs = needs if isinstance(needs, list) else [needs]
        return {
            "title": one_line(html.unescape(data.get("title", ""))),
            "company": one_line(org.get("name") if isinstance(org, dict) else org) or "Company not stated",
            "location_text": ", ".join(n.get("name", "") for n in needs if isinstance(n, dict)),
            "description_text": html_to_text(html.unescape(data.get("description", ""))),
            "url": url,
            "source": "jd",
            **({"remote": True} if remote else {}),
        }
    heading = re.search(r"(?is)<h1[^>]*>(.*?)</h1>", page) or re.search(
        r"(?is)<title[^>]*>(.*?)</title>", page
    )
    job = from_text(html_to_text(page), url)
    return {**job, "title": html_to_text(heading.group(1)).replace("\n", " ") if heading else job["title"]}


def load_jd(url: str = "", text: str = "") -> dict[str, Any]:
    if text.strip():
        return from_text(text, url)
    if m := re.match(r"https://news\.ycombinator\.com/item\?id=(\d+)", url):
        if post := hn_item(m[1]):
            return post
        raise RuntimeError(
            "That Hacker News post is not in the 'Company | Role | Remote' form. Paste its text."
        )
    page = PoliteFetcher().get(url)
    if page is None:
        raise RuntimeError(
            "Could not read that page. The site may block automated reading. "
            "Copy the job text and paste it instead."
        )
    job = from_page(page[1], page[0])
    if len(job["description_text"]) < 200:
        raise RuntimeError("That page has almost no text without a browser. Paste the job text instead.")
    return job


def report(job: dict[str, Any], profile: dict[str, Any]) -> str:
    wanted = len(job["matched_skills"]) + len(job["missing_skills"])
    lines = [
        f"# Fit report: {md(job['title'])}, {md(job['company'])}\n",
        f"**{job['score']}/100. Verdict: {job['verdict']}.**\n",
        f"- Score: {breakdown(job)}",
        f"- Skills covered: {len(job['matched_skills'])} of {wanted} the skill list recognises",
        f"- Closest lane: {profile['lanes'][job['lane']]['label']}",
    ]
    if job.get("url"):
        lines.append(f"- {md_link('Job post', job['url'])}")
    if zone := _TIMEZONE.search(job["description_text"]):
        lines.append(f'- Time zone text: "{md(zone.group(0))}"')
    lines.append("\n## Risks\n")
    lines += [f"- {'Stop' if f['level'] == 'block' else 'Ask'}: {md(f['text'])}" for f in job["flags"]]
    if not job["flags"]:
        lines.append("- None found. Read the post yourself before applying.")
    lines.append("\n## Skills you can prove\n")
    for skill in job["matched_skills"]:
        fact = proof_for(skill, profile)
        lines.append(
            f"- **{skill}**: {fact['text']} ({fact['org']})"
            if fact
            else f"- **{skill}**: on your skills list, but no project line shows it. VERIFY before you lean on it."
        )
    if not job["matched_skills"]:
        lines.append("- None of the skills it names.")
    lines.append("\n## Missing. Do NOT add these unless they are true\n")
    lines += [f"- {s}" for s in job["missing_skills"]] or ["- Nothing the skill list recognises."]
    return "\n".join(lines)


def run(
    job: dict[str, Any], profile: dict[str, Any], config: dict[str, Any], out: Path | None = None
) -> dict[str, Any]:
    """Write the fit report, LinkedIn variant and resume notes for one job."""
    out = out or DATA / "out"
    job = job if "verdict" in job else evaluate(job, profile, config)
    slug = slugify(f"{job['company']} {job['title']}", 70)
    return {
        "job": job,
        "fit": write_text(out / f"jd_fit_{slug}.md", report(job, profile)),
        "linkedin": write_text(
            out / f"linkedin_variant_{slug}.md", profile_optimizer.linkedin_variant(job, profile)
        ),
        "resume": write_text(out / f"resume_notes_{slug}.md", profile_optimizer.resume_notes(job, profile)),
    }
