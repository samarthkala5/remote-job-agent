"""LinkedIn copy, resume notes and outreach drafts built only from profile.json facts."""

from __future__ import annotations

import os
from typing import Any

from shared.io_utils import md
from shared.scoring import proof_for


def pick_facts(job: dict[str, Any], profile: dict[str, Any], n: int = 4) -> list[dict[str, Any]]:
    """Facts to lead with: the lane's own order, with facts that match this job's skills first."""
    order = profile["lanes"][job["lane"]]["facts"]
    wanted = set(job["matched_skills"])

    def rank(fact: dict[str, Any]) -> tuple[bool, bool, int]:
        in_lane = fact["id"] in order
        return not in_lane, not wanted & set(fact["skills"]), order.index(fact["id"]) if in_lane else 0

    return sorted(profile["facts"], key=rank)[:n]


def outreach_note(job: dict[str, Any], profile: dict[str, Any]) -> str:
    """A connection note. LinkedIn's free limit is about 200 characters."""
    fact = pick_facts(job, profile, 1)[0]
    note = f"Hi [Name], {fact['say'][0].lower() if fact['say'][:2] != 'I ' else 'I'}{fact['say'][1:]}"
    note = note.split(". ")[0].rstrip(".")
    tail = f". Would like to connect about the {job['title']} role."
    return note + tail if len(note + tail) <= 200 else note + ". Would like to connect."


def email_draft(job: dict[str, Any], profile: dict[str, Any]) -> str:
    """A short cold email. Nobody has read it but you, so check every line."""
    first, second = pick_facts(job, profile, 2)
    codes = {f["code"] for f in job["flags"]}
    when = profile["availability"]
    if codes & {"region", "onsite"}:
        ask = "Are you open to hiring someone in India, as a contractor or through an employer of record?"
    else:
        ask = "Would a 15-minute call this week make sense?"
    link = first.get("live") or first.get("url")
    see = f"You can see it here: {link}" if link else f"My code is here: {profile['github']}"
    return (
        f"Subject: {job['title']} at {job['company']}\n\n"
        "Hi [Name],\n\n"
        f"I'm applying for the {job['title']} role. {first['say']} {second['say']}\n\n"
        f"{see}\n\n"
        f"I'm in the final year of an engineering degree in India, finishing in {when['graduates']}. "
        f"Until then I can work {when['hours_per_week_now']}, with 4+ hours of overlap with your day."
        f"\n\n{ask}\n\nSamarth"
    )


def linkedin_variant(job: dict[str, Any], profile: dict[str, Any]) -> str:
    lane = profile["lanes"][job["lane"]]
    facts = pick_facts(job, profile)
    skills = job["matched_skills"] + [s for s in profile["skills"] if s not in job["matched_skills"]]
    about = " ".join(f["say"] for f in facts[:3])
    return "\n".join(
        [
            f"# LinkedIn copy for {md(job['title'])}, {md(job['company'])}\n",
            "Copy and paste by hand. Your profile is public, so only change it if you are applying to "
            "several jobs of this type.\n",
            f"## Headline ({len(lane['headline'])} of 220 characters)\n\n{lane['headline']}\n",
            f"## About, opening lines\n\n{about}\n\nFinal-year ECE at SVNIT Surat, graduating "
            f"{profile['availability']['graduates']}. Open to remote work with "
            f"{profile['availability']['overlap']}.\n",
            "## Bullets to put first\n",
            *[f"- {f['text']} ({f['org']})" for f in facts],
            f"\n## Skills order\n\n{', '.join(skills[:12])}\n",
            f"## Connection note\n\n> {outreach_note(job, profile)}\n",
            "Every line comes from data/profile.json. Nothing was added to match the job.",
        ]
    )


def resume_notes(job: dict[str, Any], profile: dict[str, Any]) -> str:
    facts = pick_facts(job, profile)
    lines = [
        f"# Resume notes for {md(job['title'])}, {md(job['company'])}\n",
        "## Move to the top\n",
        *[f"{i}. {f['org']}: {f['text']}" for i, f in enumerate(facts, 1)],
        "\n## Skills line\n",
        f"Start with: {', '.join(job['matched_skills']) or 'keep the current order'}.",
    ]
    if unproven := [s for s in job["matched_skills"] if not proof_for(s, profile)]:
        lines.append(
            f"\nVERIFY: {', '.join(unproven)} is on your skills list, but no bullet shows it. "
            "Add one true line, or expect a question about it."
        )
    lines += [
        "\n## Leave out unless true\n",
        *([f"- {s}" for s in job["missing_skills"]] or ["- Nothing."]),
        "\n## Keep it readable for ATS software\n",
        f"- Contact line as plain text: {profile['email']}, "
        f"{os.environ.get('PROFILE_PHONE') or '[phone]'}, {profile['linkedin']}, {profile['github']}",
        "- Show project URLs as visible text, not only as links behind words.",
        f'- Put "{md(job["title"])}" in the summary only as the role you are applying for, not a job you held.',
    ]
    return "\n".join(lines)
