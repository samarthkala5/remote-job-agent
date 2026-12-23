"""What the adapter sends out. Only reshapes what the agents returned."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from shared.io_utils import one_line
from shared.scoring import WEIGHTS, breakdown, proof_for

FOLDERS = ("leads", "email", "out")


def lead(job: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    """One scored job, with everything the "why" panel shows."""
    proof = []
    for skill in job["matched_skills"]:
        fact = proof_for(skill, profile)
        proof.append(
            {"skill": skill, "fact": fact["text"] if fact else None, "org": fact["org"] if fact else None}
        )
    contact = None
    if "contact_email_or_url" in job:
        contact = {
            "name": job.get("contact_name", ""),
            "role": job.get("contact_role", ""),
            "value": job["contact_email_or_url"],
            "source_url": job.get("contact_source_url", ""),
            "confidence": job.get("confidence", ""),
        }
    return {
        "title": job.get("title", ""),
        "company": job.get("company", ""),
        "location": job.get("location_text") or "",
        "url": job.get("url", ""),
        "source": job.get("source", ""),
        "kind": job.get("kind"),
        "action": job.get("action"),
        "score": job["score"],
        "verdict": job["verdict"],
        "lane": job["lane"],
        "lane_label": profile["lanes"][job["lane"]]["label"],
        "semantic": job["semantic"],
        "breakdown": [{"part": k, "value": job["parts"][k], "weight": WEIGHTS[k]} for k in WEIGHTS],
        "breakdown_text": breakdown(job),
        "matched_skills": job["matched_skills"],
        "missing_skills": job["missing_skills"],
        "flags": job["flags"],
        "proof": proof,
        "contact": contact,
        "excerpt": one_line(job.get("description_text", ""))[:600],
    }


def profile_summary(profile: dict[str, Any]) -> dict[str, Any]:
    """The facts drafts are built from. Email address and phone are left out on purpose."""
    availability = profile["availability"]
    return {
        "name": profile["name"],
        "location": profile["location"],
        "years_experience": profile["years_experience"],
        "availability": availability,
        "unverified": [f"availability.{k}" for k, v in availability.items() if "[VERIFY" in str(v)],
        "education": profile["education"],
        "skills": profile["skills"],
        "facts": [{"id": f["id"], "org": f["org"], "text": f["text"]} for f in profile["facts"]],
        "lanes": [
            {"id": k, "label": v["label"], "headline": v["headline"]} for k, v in profile["lanes"].items()
        ],
    }


def file_ref(path: Path, base: Path) -> dict[str, Any]:
    stat = path.stat()
    with path.open(encoding="utf-8", errors="replace") as f:
        head = f.read(600)
    return {
        "id": path.relative_to(base).as_posix(),
        "name": path.name,
        "folder": path.parent.name,
        "size": stat.st_size,
        "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
        "sample": "_offline" in path.name or "**Sample data.**" in head,
    }


def history(base: Path) -> list[dict[str, Any]]:
    """Every saved result file, newest first."""
    files = [
        path
        for folder in FOLDERS
        for path in (base / folder).glob("*")
        if path.is_file() and path.suffix in (".csv", ".md")
    ]
    files.sort(key=lambda p: (-p.stat().st_mtime, p.as_posix()))
    return [file_ref(path, base) for path in files]
