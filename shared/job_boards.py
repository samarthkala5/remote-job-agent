"""Fetch remote job listings from public, keyless sources.

Arbeitnow, Remotive and Jobicy adapters come from ai-job-application-prioritizer.
This version also reads the Hacker News "Who is hiring" thread and RSS job feeds,
and keeps the links found in each posting so the company site can be identified.
A source that fails is skipped and named in the result.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen
from xml.etree import ElementTree

ARBEITNOW = "https://www.arbeitnow.com/api/job-board-api"
REMOTIVE = "https://remotive.com/api/remote-jobs"
JOBICY = "https://jobicy.com/api/v2/remote-jobs"
HN_SEARCH = "https://hn.algolia.com/api/v1/search_by_date"
HEADERS = {"User-Agent": "remote-job-agent/1.0"}
NOT_LISTED = "Company not listed"
# Limits the boards publish: Remotive 4 fetches a day, Jobicy one an hour.
MIN_INTERVAL = {REMOTIVE: 6 * 3600, JOBICY: 3600}
# data/leads/ is gitignored.
CACHE_DIR = Path(__file__).resolve().parents[1] / "data" / "leads" / ".cache"

_ROLE_NOUN = re.compile(
    r"\b(?:engineers?|developers?|programmers?|scientists?|analysts?|designers?|"
    r"managers?|architects?|specialists?|consultants?|technicians?|interns?|"
    r"internship|werkstudent\w*|praktikant\w*)\b|\((?:m/w/d|m/f/d|f/m/d|w/m/d|gn)\)",
    re.IGNORECASE,
)
_LEGAL_SUFFIX = re.compile(
    r"\b(?:gmbh|ag|se|kg|ug|inc|llc|ltd|limited|plc|bv|b\.v|sas|sarl|s\.a|sa|"
    r"srl|oy|ab|as|aps|corp|corporation|co|group|gruppe)\b\.?",
    re.IGNORECASE,
)
_ABOUT = re.compile(
    r"^\s*About\s+(?:Us|the\s+Company)\s*:?\s+"
    r"(?P<name>[A-Z0-9][\w&.'-]*(?:\s+[A-Z0-9][\w&.'-]*){0,3})\s+(?:is|are)\b"
)


def strip_html(raw: str, unescape: bool = False) -> str:
    if not raw:
        return ""
    text = re.sub(r"<[^>]+>", " ", raw)
    if unescape:
        text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _looks_like_role(company: str, title: str = "") -> bool:
    company = (company or "").strip()
    if not company:
        return False
    if title and company.casefold() == title.strip().casefold():
        return True
    return bool(_ROLE_NOUN.search(company)) and not _LEGAL_SUFFIX.search(company)


def clean_company(company: str, title: str, description: str) -> str:
    """Keep the company name unless it reads like a job title."""
    company = (company or "").strip()
    if not _looks_like_role(company, title):
        return company
    m = _ABOUT.match(description or "")
    if m and not _looks_like_role(m.group("name"), title):
        return m.group("name")
    return NOT_LISTED


def _text(value: Any) -> str:
    if isinstance(value, (list, tuple)):
        return ", ".join(str(v) for v in value if v)
    return "" if value is None else str(value)


def links_in(raw: str) -> list[str]:
    """Every http(s) link target in a posting, in order, without repeats."""
    raw = re.sub(r"&#x2F;", "/", raw or "", flags=re.IGNORECASE)
    found = re.findall(r"""href=["'](https?://[^"'\s>]+)""", raw, re.IGNORECASE)
    return list(dict.fromkeys(html.unescape(u) for u in found))


def _read(url: str, timeout: float) -> bytes:
    """Fetch a URL. Limited boards are answered from disk until their interval passes."""
    wait = next((s for base, s in MIN_INTERVAL.items() if url.startswith(base)), 0)
    cached = CACHE_DIR / hashlib.sha256(url.encode()).hexdigest() if wait else None
    if cached and cached.exists() and time.time() - cached.stat().st_mtime < wait:
        return cached.read_bytes()
    with urlopen(Request(url, headers=HEADERS), timeout=timeout) as resp:
        data = resp.read(20_000_000)
    if cached:
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(data)
    return data


def _get(url: str, timeout: float) -> dict[str, Any]:
    return json.loads(_read(url, timeout).decode("utf-8"))


def _job(source: str, native: str, **fields: Any) -> dict[str, Any]:
    job = {
        "id": f"{source}:{native}",
        "source": source,
        "title": "",
        "company": "",
        "location_text": "",
        "remote": True,
        "country_hint": "",
        "description_text": "",
        "url": "",
        "apply_url": "",
        "posted_at": "",
        "employment_type": "",
        "salary": "",
        "category": "",
        "links": [],
    }
    job.update(fields)
    return job


def arbeitnow(limit: int, timeout: float) -> list[dict[str, Any]]:
    out = []
    for item in (_get(ARBEITNOW, timeout).get("data") or [])[:limit]:
        title = item.get("title", "")
        desc = strip_html(item.get("description", ""))
        out.append(
            _job(
                "arbeitnow",
                item.get("slug", ""),
                title=title,
                company=clean_company(item.get("company_name", ""), title, desc),
                location_text=item.get("location", ""),
                remote=bool(item.get("remote", False)),
                country_hint=item.get("country", ""),
                description_text=desc,
                url=item.get("url", ""),
                apply_url=item.get("application_url", ""),
                posted_at=item.get("created_at", ""),
                employment_type=", ".join(item.get("job_types") or []),
                salary=item.get("salary", ""),
                category=", ".join(str(t) for t in (item.get("tags") or []) if t),
                links=links_in(item.get("description", "")),
            )
        )
    return out


def remotive(limit: int, timeout: float) -> list[dict[str, Any]]:
    out = []
    for item in (_get(REMOTIVE, timeout).get("jobs") or [])[:limit]:
        title = item.get("title", "")
        desc = strip_html(item.get("description", ""))
        url = item.get("url", "")
        out.append(
            _job(
                "remotive",
                str(item.get("id", "")),
                title=title,
                company=clean_company(item.get("company_name", ""), title, desc),
                location_text=item.get("candidate_required_location", ""),
                description_text=desc,
                url=url,
                apply_url=url,
                posted_at=item.get("publication_date", ""),
                employment_type=item.get("job_type", ""),
                salary=item.get("salary", ""),
                category=str(item.get("category") or ""),
                links=links_in(item.get("description", "")),
            )
        )
    return out


def jobicy(limit: int, timeout: float) -> list[dict[str, Any]]:
    count = max(1, min(limit, 100))
    out = []
    for item in (_get(f"{JOBICY}?count={count}", timeout).get("jobs") or [])[:limit]:
        title = strip_html(_text(item.get("jobTitle")), True)
        if not title:
            continue
        desc = strip_html(_text(item.get("jobDescription")) or _text(item.get("jobExcerpt")), True)
        low, high = item.get("annualSalaryMin"), item.get("annualSalaryMax")
        salary = f"{low}-{high} {item.get('salaryCurrency') or ''}".strip() if low and high else ""
        url = _text(item.get("url"))
        out.append(
            _job(
                "jobicy",
                str(item.get("id", "")),
                title=title,
                company=clean_company(strip_html(_text(item.get("companyName")), True), title, desc),
                location_text=_text(item.get("jobGeo")),
                description_text=desc,
                url=url,
                apply_url=url,
                posted_at=_text(item.get("pubDate")),
                employment_type=_text(item.get("jobType")),
                salary=salary,
                category=strip_html(_text(item.get("jobIndustry")), True),
                links=links_in(_text(item.get("jobDescription"))),
            )
        )
    return out


def parse_hn(comment: dict[str, Any]) -> dict[str, Any] | None:
    """Turn a 'Company | Role | Place | REMOTE' comment into a job. None if not remote."""
    raw = comment.get("comment_text") or ""
    header, _, _ = raw.partition("<p>")
    fields = [f.strip() for f in strip_html(header, True).split("|") if f.strip()]
    if len(fields) < 3 or not re.search(r"\bremote\b", " ".join(fields), re.IGNORECASE):
        return None
    roles = [f for f in fields[1:] if _ROLE_NOUN.search(f)]
    place = next((f for f in fields[1:] if re.search(r"\bremote\b", f, re.IGNORECASE)), "")
    if not roles:
        return None
    url = f"https://news.ycombinator.com/item?id={comment['objectID']}"
    return _job(
        "hacker_news",
        str(comment["objectID"]),
        title=roles[0],
        company=re.sub(r"\s*\(.*?\)", "", fields[0]).strip()[:80],
        # "Remote (US)" and "REMOTE - Europe" keep only the place.
        location_text=re.sub(r"(?i)\bremote\b|[()\[\]:,/-]+", " ", place).strip(),
        description_text=strip_html(raw.replace("<p>", " "), True),
        url=url,
        apply_url=url,
        posted_at=comment.get("created_at", ""),
        links=links_in(raw),
        poster=comment.get("author", ""),
    )


def hn_item(item_id: str, timeout: float = 20.0) -> dict[str, Any] | None:
    """One Hacker News job comment, without the rest of the page."""
    item = _get(f"https://hn.algolia.com/api/v1/items/{item_id}", timeout)
    return parse_hn({"objectID": item_id, "comment_text": item.get("text"), "author": item.get("author")})


def hacker_news(limit: int, timeout: float) -> list[dict[str, Any]]:
    stories = _get(f"{HN_SEARCH}?tags=story,author_whoishiring&hitsPerPage=6", timeout)["hits"]
    story = next(s["objectID"] for s in stories if "who is hiring" in s["title"].lower())
    hits = _get(f"{HN_SEARCH}?tags=comment,story_{story}&hitsPerPage=1000", timeout)["hits"]
    top_level = [h for h in hits if str(h.get("parent_id")) == str(story)]
    return [j for j in map(parse_hn, top_level) if j]


def parse_rss(data: bytes) -> list[dict[str, Any]]:
    if b"<!DOCTYPE" in data[:2000] or b"<!ENTITY" in data:
        raise ValueError("feed uses a DTD")
    out = []
    for item in ElementTree.fromstring(data).iter("item"):
        company, sep, title = (item.findtext("title") or "").partition(": ")
        raw, url = item.findtext("description") or "", item.findtext("link") or ""
        if not sep:
            continue
        site = re.search(r"URL:</strong>\s*<a href=[\"'](https?://[^\"']+)", raw)
        out.append(
            _job(
                "rss",
                item.findtext("guid") or url,
                title=title.strip(),
                company=company.strip(),
                location_text=item.findtext("region") or "",
                description_text=strip_html(raw, True),
                url=url,
                apply_url=url,
                posted_at=item.findtext("pubDate") or "",
                employment_type=item.findtext("type") or "",
                category=item.findtext("category") or "",
                links=links_in(raw),
                company_site=site.group(1) if site else "",
            )
        )
    return out


BOARDS = {"arbeitnow": arbeitnow, "remotive": remotive, "jobicy": jobicy}


def fetch_all(
    sources: dict[str, Any], limit: int = 100, timeout: float = 20.0
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Fetch every enabled source at once. Returns jobs and a status per source."""
    tasks: dict[str, Any] = {}
    if sources.get("boards"):
        for name, fn in BOARDS.items():
            tasks[name] = lambda fn=fn: fn(limit, timeout)
    if sources.get("hacker_news"):
        tasks["hacker_news"] = lambda: hacker_news(limit, timeout)
    for url in sources.get("rss") or []:
        tasks[url] = lambda url=url: parse_rss(_read(url, timeout))
    jobs: list[dict[str, Any]] = []
    status: dict[str, str] = {}
    with ThreadPoolExecutor(max_workers=max(1, len(tasks))) as pool:
        futures = {name: pool.submit(task) for name, task in tasks.items()}
        for name, future in futures.items():
            try:
                found = future.result()
                jobs += found
                status[name] = f"{len(found)} listings"
            except Exception as exc:  # one source down must not stop the others
                status[name] = f"failed ({type(exc).__name__})"
    return jobs, status
