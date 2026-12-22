"""Find job alerts and recruiter mail in your inbox. Read-only, never sends."""

from __future__ import annotations

import imaplib
import os
import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from email import message_from_bytes, policy
from email.message import EmailMessage
from email.utils import parseaddr, parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from shared.io_utils import DATA, FIXTURES, SAMPLE_NOTE, md, md_link, one_line, stamp, write_csv, write_text
from shared.scoring import VERDICT_ORDER, evaluate, lane_for
from shared.security import strip_tracking

COLUMNS = [
    "date", "kind", "sender_domain", "subject", "role", "company", "url", "score",
    "matched_skills", "missing_skills", "verdict", "action", "notes",
]  # fmt: skip
_ALERT_SENDERS = re.compile(
    r"(?:^|\.)(?:linkedin\.com|wellfound\.com|angel\.co|ycombinator\.com|workatastartup\.com|otta\.com"
    r"|welcometothejungle\.com|remotive\.com|weworkremotely\.com|jobicy\.com|himalayas\.app"
    r"|instahyre\.com|cutshort\.io|weekday\.works)$",
    re.IGNORECASE,
)
_ALERT_WORDS = re.compile(r"\b(?:jobs?|roles?|hiring|openings?|matches)\b", re.IGNORECASE)
_RECRUITER = re.compile(
    r"\b(?:recruit\w*|opportunit(?:y|ies)|interview|hiring|your\s+(?:application|profile|resume)"
    r"|open\s+role|position)\b",
    re.IGNORECASE,
)
_ROLE_SUBJECT = re.compile(r"\b(?:engineer|developer|product manager|intern)\b.*\bat\b", re.IGNORECASE)
_JOB_URL = re.compile(
    r"linkedin\.com/(?:comm/)?jobs/view|wellfound\.com/(?:jobs|l/)|workatastartup\.com/jobs"
    r"|/remote-jobs?/|jobicy\.com/jobs|welcometothejungle\.com/.*jobs|otta\.com/jobs"
    r"|greenhouse\.io|lever\.co|ashbyhq\.com|workable\.com|/(?:careers|jobs)/",
    re.IGNORECASE,
)
_ROLE_AT = re.compile(
    r"(?P<role>[A-Z][\w /&,.+#()-]{3,70}?)\s+(?:role\s+|position\s+)?at\s+(?P<co>[A-Z][\w.& -]{1,40})"
)


class _Lines(HTMLParser):
    """Visible text as (text, link) lines."""

    _BREAK = {"p", "div", "br", "tr", "td", "li", "h1", "h2", "h3", "h4", "a", "table"}

    def __init__(self) -> None:
        super().__init__()
        self.lines: list[tuple[str, str]] = []
        self._buf, self._href, self._hidden = "", "", 0

    def flush(self) -> None:
        if text := one_line(self._buf):
            self.lines.append((text, self._href))
        self._buf = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("style", "script", "title"):
            self._hidden += 1
        if tag in self._BREAK:
            self.flush()
        if tag == "a":
            self._href = dict(attrs).get("href") or ""

    def handle_endtag(self, tag: str) -> None:
        if tag in ("style", "script", "title"):
            self._hidden = max(0, self._hidden - 1)
        if tag in self._BREAK:
            self.flush()
        if tag == "a":
            self._href = ""

    def handle_data(self, data: str) -> None:
        if not self._hidden:
            self._buf += data


def body_lines(msg: EmailMessage) -> list[tuple[str, str]]:
    part = msg.get_body(preferencelist=("html", "plain"))
    if part is None:
        return []
    try:
        text = part.get_content()
    except (LookupError, ValueError):  # unknown or broken character set
        text = (part.get_payload(decode=True) or b"").decode("utf-8", "replace")
    if part.get_content_type() == "text/html":
        parser = _Lines()
        parser.feed(text)
        parser.flush()
        return parser.lines
    lines = []
    for line in text.splitlines():
        url = re.search(r"https?://\S+", line)
        if one_line(line):
            lines.append((one_line(re.sub(r"https?://\S+", "", line)), url.group(0) if url else ""))
    return lines


def mail_kind(sender: str, subject: str) -> str | None:
    """'alert', 'recruiter' or None when the mail is not about a job."""
    domain = parseaddr(sender)[1].rpartition("@")[2]
    if _ALERT_SENDERS.search(domain):
        return "alert" if _ALERT_WORDS.search(subject) else None
    return "recruiter" if _RECRUITER.search(subject) or _ROLE_SUBJECT.search(subject) else None


def parse_message(raw: bytes, config: dict[str, Any]) -> list[dict[str, Any]]:
    """Jobs found in one email. An email that is not about a job gives []."""
    msg = message_from_bytes(raw, policy=policy.default)
    sender, subject = str(msg.get("From", "")), one_line(msg.get("Subject", ""))
    kind = mail_kind(sender, subject)
    if not kind:
        return []
    try:
        sent = parsedate_to_datetime(str(msg["Date"])).date().isoformat()
    except (TypeError, ValueError):
        sent = ""
    base = {
        "date": sent,
        "kind": kind,
        "sender_domain": parseaddr(sender)[1].rpartition("@")[2].lower(),
        "subject": subject,
        "source": "email",
        "location_text": "",
    }
    lines = body_lines(msg)
    if kind == "recruiter":
        text = " ".join(t for t, _ in lines)
        found = _ROLE_AT.search(subject) or _ROLE_AT.search(text)
        role = one_line(found["role"]) if found else subject
        url = next((u for _, u in lines if _JOB_URL.search(u)), "")
        return [
            {
                **base,
                "title": re.sub(r"(?i)^(?:re|fwd?|interview|opportunity)\s*[:,-]\s*", "", role),
                "company": one_line(found["co"]) if found else "",
                "url": strip_tracking(url) if url else "",
                "description_text": text,
            }
        ]
    jobs = []
    for i, (text, url) in enumerate(lines):
        if not url and i + 1 < len(lines) and not lines[i + 1][0]:
            url = lines[i + 1][1]  # plain text: the link sits on its own line below
        if not _JOB_URL.search(url) or not lane_for(text, config["roles"]):
            continue
        after = next((t for t, _ in lines[i + 1 : i + 3] if t), "")
        company, _, place = after.partition("·")
        jobs.append(
            {
                **base,
                "title": text[:120],
                "company": company.strip()[:80],
                "location_text": re.sub(r"[()]", " ", place).strip(),
                "url": strip_tracking(url),
                "description_text": f"{text} {after}",
            }
        )
    return jobs


def fetch_imap(days: int, limit: int, client: Callable[[str], Any] = imaplib.IMAP4_SSL) -> list[bytes]:
    """Read recent job mail. Opens the folder read-only and uses BODY.PEEK, so nothing is marked read."""
    host, user = os.environ.get("IMAP_HOST"), os.environ.get("IMAP_USER")
    password = os.environ.get("IMAP_PASS")
    if not (host and user and password):
        raise RuntimeError("Email is not set up. Add IMAP_HOST, IMAP_USER and IMAP_PASS to .env.")
    try:
        box = client(host)
        box.login(user, password)
    except (imaplib.IMAP4.error, OSError) as exc:
        # The server's own text can repeat the address, so only the type is shown.
        raise RuntimeError(f"Could not sign in to the mail server ({type(exc).__name__}).") from None
    try:
        folder = os.environ.get("IMAP_FOLDER") or "INBOX"
        if box.select(f'"{folder}"', readonly=True)[0] != "OK":
            raise RuntimeError("IMAP_FOLDER was not found.")
        since = (datetime.now(UTC) - timedelta(days=days)).strftime("%d-%b-%Y")
        ids = box.search(None, "SINCE", since)[1][0].split()[-limit:]
        messages = []
        for num in reversed(ids):
            head = box.fetch(num, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT)])")[1]
            peek = message_from_bytes(head[0][1], policy=policy.default)
            if mail_kind(str(peek.get("From", "")), str(peek.get("Subject", ""))):
                messages.append(box.fetch(num, "(BODY.PEEK[])")[1][0][1])
        return messages
    finally:
        box.logout()


def action_for(job: dict[str, Any]) -> str:
    if job["verdict"] == "skip":
        return "ignore"
    if job["kind"] == "recruiter":
        return "reply"
    return "ignore" if job["verdict"] == "low fit" and job["score"] < 20 else "apply"


def draft_reply(job: dict[str, Any], profile: dict[str, Any]) -> str:
    fact = profile["facts"]
    lane = profile["lanes"][job["lane"]]["facts"][0]
    proof = next(f for f in fact if f["id"] == lane)
    asks = [f["text"] for f in job["flags"] if f["code"] in ("region", "onsite")]
    question = (
        "Before we go further, is the role fully remote, and can you hire someone in India?"
        if asks
        else "What would you want this person to finish in the first month?"
    )
    return (
        f"Thanks for writing. {proof['say']} {proof.get('live') or profile['github']}\n\n"
        f"I'm in India, finishing my degree in {profile['availability']['graduates']}, and I can "
        f"overlap 4+ hours with US or European working hours. {question}\n\nSamarth"
    )


def render(jobs: list[dict[str, Any]], profile: dict[str, Any], offline: bool) -> str:
    lines = ["# Job emails worth a look\n", SAMPLE_NOTE if offline else ""]
    lines.append("Alerts carry only a title and company, so open the post before you decide.\n")
    if not jobs:
        lines.append("No job emails found in this period.\n")
    for i, j in enumerate(jobs[:15], 1):
        lines += [
            f"## {i}. {md(j['title'])}{', ' + md(j['company']) if j['company'] else ''}\n",
            f"- **{j['action']}**, score {j['score']}/100, {j['kind']} from {md(j['sender_domain'])}, {j['date']}",
            f"- Check first: {md('; '.join(f['text'] for f in j['flags'])) or 'nothing'}",
        ]
        if j["url"]:
            lines.append(f"- {md_link('Open the job', j['url'])}")
        if j["action"] == "reply":
            lines.append("\nDraft reply (not sent):\n\n> " + draft_reply(j, profile).replace("\n", "\n> "))
        lines.append("")
    return "\n".join(lines)


def run(
    profile: dict[str, Any],
    config: dict[str, Any],
    offline: bool = False,
    eml_dir: Path | None = None,
    days: int | None = None,
    out: Path | None = None,
) -> dict[str, Any]:
    """Read mail (or .eml files), score each job and save the matches. Bodies are never saved."""
    out = out or DATA / "email"
    if offline and eml_dir is None:
        eml_dir = FIXTURES / "eml"
    if eml_dir:
        if not Path(eml_dir).is_dir():
            raise RuntimeError(f"No such folder: {eml_dir}")
        raw = [p.read_bytes() for p in sorted(Path(eml_dir).glob("*.eml"))]
    else:
        raw = fetch_imap(days or config["email"]["days"], config["email"]["max_messages"])
    seen: dict[tuple[str, str], dict[str, Any]] = {}
    for job in (j for r in raw for j in parse_message(r, config)):
        seen.setdefault((job["title"].lower(), job["company"].lower()), job)
    jobs = [evaluate(j, profile, config) for j in seen.values()]
    for job in jobs:
        job["action"] = action_for(job)
    jobs.sort(key=lambda j: (j["action"] == "ignore", VERDICT_ORDER[j["verdict"]], -j["score"]))
    rows = [{**j, "role": j["title"], "notes": "; ".join(f["text"] for f in j["flags"])} for j in jobs]
    name = f"email_matches_{stamp(offline)}"
    return {
        "scanned": len(raw),
        "matches": jobs,
        "csv": write_csv(out / f"{name}.csv", COLUMNS, rows),
        "md": write_text(out / f"{name}.md", render(jobs, profile, offline)),
    }
