"""Score a job against the profile, and say what could block an application.

Score = 0.40 skills + 0.30 meaning + 0.20 experience + 0.10 title, out of 100.
The weights come from ai-job-application-prioritizer. Meaning is TF-IDF cosine
by default, which runs offline and lands low (about 0.05 to 0.25) even for good
matches. With SBERT installed it reads closer to human judgement, so scores from
the two modes should not be compared with each other.
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

from shared.skills import extract_skills
from shared.text_signals import experience_alignment, extract_required_years

WEIGHTS = {"skills": 0.40, "meaning": 0.30, "experience": 0.20, "title": 0.10}
MIN_SKILLS = 3  # fewer recognised skills than this is thin evidence

_SENIOR = re.compile(
    r"\b(?:senior|sr\.?|staff|principal|director|head|vp|chief|lead|architect|manager,?\s+engineering"
    r"|engineering\s+manager|cto)\b",
    re.IGNORECASE,
)
_MID = re.compile(r"\b(?:intermediate|mid[\s-]?(?:level|senior))\b", re.IGNORECASE)
_NOT_A_BUILD_ROLE = re.compile(
    r"\b(?:trainer|tutor|instructor|annotat\w+|label+ing|writer|sales|recruiter|account\s+\w+)\b",
    re.IGNORECASE,
)
_TIME_LIMIT = re.compile(r"\b(?:time\s?zones?|overlap|hours?|utc|gmt|cet|est|pst)\b", re.IGNORECASE)
_JUNIOR = re.compile(
    r"\b(?:junior|jr|entry[\s-]level|new\s+grad\w*|graduate|intern(?:ship)?|associate|trainee)\b",
    re.IGNORECASE,
)
_PLACE = r"(?:u\.?s\.?a?|united\s+states|u\.?k\.?|united\s+kingdom|e\.?u\.?|canada|europe)"
_WORK_AUTH = re.compile(
    rf"\b(?:authori[sz]ed\s+to\s+work\s+in|right\s+to\s+work\s+in|eligible\s+to\s+work\s+in"
    rf"|must\s+(?:be\s+)?(?:reside|live|located|based)\s+in)\s+(?:the\s+)?{_PLACE}(?!\w)"
    rf"|\b{_PLACE}[\s-](?:only|citizens?(?:hip)?|residents?\s+only)\b"
    r"|\b(?:work\s+authori[sz]ation|security\s+clearance)\s+(?:is\s+)?required"
    r"|\bno\s+visa\s+sponsorship|\bunable\s+to\s+sponsor|\bcannot\s+sponsor",
    re.IGNORECASE,
)
_ONSITE = re.compile(r"\b(?:on-?\s?site|in-?office|in\s+the\s+office|in-person|hybrid)\b", re.IGNORECASE)
_REMOTE = re.compile(r"\bremote(?:ly)?\b", re.IGNORECASE)
_UNPAID = re.compile(r"\b(?:unpaid|commission[\s-]only|equity[\s-]only)\b", re.IGNORECASE)
_SCAM = re.compile(
    r"\b(?:telegram|whatsapp\s+(?:us|me|interview)|training\s+fee|registration\s+fee"
    r"|security\s+deposit|paid\s+in\s+(?:crypto|usdt|bitcoin))\b",
    re.IGNORECASE,
)
_ANYWHERE_LOCATION = re.compile(
    r"^(?:fully\s+|100%\s+)?(?:remote)?(?:\s+(?:ok|only|friendly|first))?$", re.IGNORECASE
)
# On these sources the location field is where the candidate must live.
_STRICT_LOCATION = {"remotive", "jobicy", "rss", "hacker_news"}


def profile_text(profile: dict[str, Any]) -> str:
    return " ".join([*(f["text"] for f in profile["facts"]), ", ".join(profile["skills"])])


def proof_for(skill: str, profile: dict[str, Any]) -> dict[str, Any] | None:
    """The first true fact that shows this skill in use, or None."""
    return next((f for f in profile["facts"] if skill in f["skills"]), None)


def lane_for(title: str, roles: dict[str, str]) -> str | None:
    """Which target role a job title belongs to, or None."""
    if _NOT_A_BUILD_ROLE.search(title or ""):
        return None
    return next((lane for lane, pat in roles.items() if re.search(pat, title or "", re.I)), None)


@lru_cache(maxsize=1)
def _sbert() -> Any:
    try:
        from sentence_transformers import SentenceTransformer

        return SentenceTransformer("all-MiniLM-L6-v2")
    except Exception:  # not installed, or the model cannot be downloaded
        return None


def meaning(a: str, b: str, mode: str = "tfidf") -> tuple[float, str]:
    """Similarity from 0 to 1, and which method produced it."""
    if mode == "sbert" and (model := _sbert()) is not None:
        va, vb = model.encode([a, b], normalize_embeddings=True)
        return max(0.0, min(1.0, float(va @ vb))), "sbert"
    from sklearn.feature_extraction.text import TfidfVectorizer

    try:
        m = TfidfVectorizer(stop_words="english", sublinear_tf=True).fit_transform([a, b])
    except ValueError:  # one side has no usable words
        return 0.0, "tfidf"
    return max(0.0, min(1.0, float((m[0] @ m[1].T).toarray()[0, 0]))), "tfidf"


def score_job(job: dict[str, Any], profile: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    """Score one job. Needs 'title' and 'description_text'."""
    title, text = job.get("title", ""), job.get("description_text", "")
    wanted = extract_skills(f"{title}\n{text}")
    have = set(profile["skills"])
    matched = [s for s in wanted if s in have]
    missing = [s for s in wanted if s not in have]
    parts = {
        # Dividing by at least MIN_SKILLS stops a post that names one tool from scoring 100%.
        "skills": len(matched) / max(len(wanted), MIN_SKILLS),
        "experience": experience_alignment(profile["years_experience"], extract_required_years(text)),
        "title": 1.0 if lane_for(title, config["roles"]) else 0.0,
    }
    parts["meaning"], method = meaning(profile_text(profile), f"{title} {text}", config["semantic"])
    return {
        "score": round(100 * sum(WEIGHTS[k] * parts[k] for k in WEIGHTS)),
        "parts": {k: round(parts[k], 2) for k in WEIGHTS},
        "matched_skills": matched,
        "missing_skills": missing,
        "semantic": method,
    }


def breakdown(result: dict[str, Any]) -> str:
    return ", ".join(f"{k} {v:.2f} x {WEIGHTS[k]:.2f}" for k, v in result["parts"].items())


def find_flags(job: dict[str, Any], config: dict[str, Any]) -> list[dict[str, str]]:
    """Reasons to skip ('block') or to ask before applying ('ask')."""
    title, text = job.get("title", ""), job.get("description_text", "")
    place = (job.get("location_text") or "").strip()
    limits, flags = config["verdict"], []

    def add(level: str, code: str, why: str) -> None:
        flags.append({"level": level, "code": code, "text": why})

    if _SENIOR.search(title) and not _JUNIOR.search(title):
        add("block", "senior", "The title asks for a senior person")
    elif _MID.search(title):
        add("ask", "mid", "Mid-level title. Ask if they would take someone earlier")
    years = extract_required_years(text)
    if years is not None and years >= limits["skip_years"]:
        add("block", "years", f"Asks for {years:g}+ years of experience")
    elif years is not None and years >= limits["max_years"]:
        add("ask", "years", f"Asks for {years:g}+ years of experience")
    if m := _WORK_AUTH.search(text):
        add("block", "work_auth", f'Work authorization: "{m.group(0)}"')

    mentions_remote = bool(_REMOTE.search(f"{title} {place} {text}")) or job.get("remote") is True
    if job.get("remote") is False or _ONSITE.search(f"{title} {place}"):
        add("block", "onsite", "On-site or hybrid")
    elif _ONSITE.search(text):
        if mentions_remote:
            add("ask", "onsite", "Mentions office or hybrid work as well as remote")
        else:
            add("block", "onsite", "On-site or hybrid, and remote is never mentioned")
    elif not mentions_remote:
        add("ask", "onsite", "Does not say whether the job is remote")

    if not re.search(config["regions_ok"], place, re.I):
        if _ANYWHERE_LOCATION.match(place):
            if not re.search(config["regions_ok"], text, re.I):
                add("ask", "region", "Does not say whether they hire in India")
        elif _TIME_LIMIT.search(place):
            add("ask", "region", f"Time zone limit: {place}. Ask if India works")
        elif job.get("source") in _STRICT_LOCATION:
            add("block", "region", f"Location limited to {place}")
        else:
            add("ask", "region", f"Listed in {place}. Ask if they hire in India")
    if _UNPAID.search(text):
        add("ask", "pay", "Mentions unpaid, commission-only or equity-only work")
    if m := _SCAM.search(text):
        add("ask", "scam", f'Possible scam sign: "{m.group(0)}"')
    return flags


def verdict(score: int, flags: list[dict[str, str]], config: dict[str, Any]) -> str:
    """apply, ask first, low fit or skip."""
    if any(f["level"] == "block" for f in flags):
        return "skip"
    if score < config["verdict"]["consider_at"]:
        return "low fit"
    if flags or score < config["verdict"]["apply_at"]:
        return "ask first"
    return "apply"


VERDICT_ORDER = {"apply": 0, "ask first": 1, "low fit": 2, "skip": 3}


def evaluate(job: dict[str, Any], profile: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    """Job plus score, flags, verdict and lane."""
    result = score_job(job, profile, config)
    flags = find_flags(job, config)
    return {
        **job,
        **result,
        "flags": flags,
        "verdict": verdict(result["score"], flags, config),
        "lane": lane_for(job.get("title", ""), config["roles"]) or "backend_python",
    }
