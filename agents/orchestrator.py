"""Run everything and build a package for each of the best leads."""

from __future__ import annotations

import os
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

from agents import email_matcher, github_auditor, jd_matcher, lead_sourcer, profile_optimizer, research
from shared.io_utils import DATA, SAMPLE_NOTE, md, md_link, one_line, slugify, stamp, write_text
from shared.scoring import breakdown


def job_package(lead: dict[str, Any], profile: dict[str, Any], offline: bool = False) -> str:
    codes = {f["code"] for f in lead["flags"]}
    steps = ["Open the job post and check it is still up."]
    if codes & {"region", "onsite"}:
        steps.append("Ask whether they hire in India before you spend an hour on the application.")
    if "scam" in codes:
        steps.append("Check the company's own website first. Never pay for a job.")
    steps += [
        "Fill in every [VERIFY] and [Name]. Delete any line you would not say out loud.",
        "Send it by hand. Follow up once after 4 days and once after 11.",
        "Add a row to your tracker.",
    ]
    # The package already shows the title, score and link at the top.
    repeated = ("# ", "**", "- Score:", "- [Job post]")
    fit = "\n".join(x for x in jd_matcher.report(lead, profile).splitlines() if not x.startswith(repeated))
    return "\n".join(
        [
            f"# Job package: {md(lead['title'])}, {md(lead['company'])}\n",
            SAMPLE_NOTE if offline else "",
            f"- **{lead['score']}/100, {lead['verdict']}** ({breakdown(lead)})",
            f"- Location: {md(lead.get('location_text')) or 'not stated'}",
            f"- {md_link('Job post', lead['url'])}",
            f"- Contact: {md(lead['contact_email_or_url'])} ({lead['contact_role']}, {lead['confidence']} confidence)",
            f"- Contact found at: {md(lead['contact_source_url'])}\n",
            "## What the post says\n",
            f"> {md(one_line(lead['description_text'])[:600])}\n",
            "## Fit\n",
            fit.replace("\n## ", "\n### ").strip() + "\n",
            "## Email draft (not sent)\n",
            "```text",
            profile_optimizer.email_draft(lead, profile),
            "```\n",
            "## Connection note\n",
            f"> {profile_optimizer.outreach_note(lead, profile)}\n",
            "## LinkedIn headline for this kind of role\n",
            profile["lanes"][lead["lane"]]["headline"] + "\n",
            "## Resume: move these to the top\n",
            *[f"- {f['text']}" for f in profile_optimizer.pick_facts(lead, profile)],
            "\n## Next steps\n",
            *[f"{i}. {s}" for i, s in enumerate(steps, 1)],
        ]
    )


def run_all(
    profile: dict[str, Any],
    config: dict[str, Any],
    offline: bool = False,
    out: Path | None = None,
    log: Callable[[str], None] = print,
) -> dict[str, Any]:
    """Leads, market numbers, GitHub audit, email and packages. One failure does not stop the rest."""
    base = out or DATA
    results: dict[str, Any] = {}
    notes: list[str] = []

    def step(name: str, fn: Callable[[], dict[str, Any]], done: Callable[[dict[str, Any]], str]) -> None:
        log(f"{name}...")
        try:
            results[name] = fn()
            notes.append(f"- {name}: {done(results[name])}")
        except Exception as exc:
            reason = str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__
            notes.append(f"- {name}: did not finish. {reason}")
        log("  " + notes[-1].split(": ", 1)[1])

    step(
        "Leads",
        lambda: lead_sourcer.run(profile, config, offline, base / "leads"),
        lambda r: (
            f"{len(r['leads'])} jobs in your roles, "
            f"{sum(x['verdict'] in ('apply', 'ask first') for x in r['leads'])} worth a look. {r['csv'].name}"
        ),
    )
    leads = results.get("Leads", {})
    if leads:
        step(
            "Market numbers",
            lambda: research.run(leads["jobs"], config, offline, base / "out" if offline else None),
            lambda r: r["md"].name,
        )
    step(
        "GitHub audit",
        lambda: github_auditor.run(profile, config, offline, base / "out" if offline else None),
        lambda r: f"{len(r['repos'])} repos. {r['md'].name}",
    )
    if offline or os.environ.get("IMAP_PASS"):
        step(
            "Email",
            lambda: email_matcher.run(profile, config, offline, out=base / "email"),
            lambda r: f"{len(r['matches'])} jobs in {r['scanned']} emails. {r['csv'].name}",
        )
    else:
        notes.append("- Email: skipped, because .env has no mail login.")
    good = [x for x in leads.get("leads", []) if x["verdict"] in ("apply", "ask first")]
    packages = []
    for lead in good[: config["packages"]]:
        name = f"job_package_{slugify(lead['company'], 40)}_{slugify(lead['title'], 60)}.md"
        packages.append(write_text(base / "out" / name, job_package(lead, profile, offline)))
    notes.append(f"- Job packages: {len(packages)}")
    notes += [f"  - {p.name}" for p in packages]
    summary = write_text(
        base / "out" / f"run_summary_{stamp(offline)}.md",
        f"# Run summary, {date.today().isoformat()}\n\n{SAMPLE_NOTE if offline else ''}"
        + "\n".join(notes)
        + "\n\nNothing was sent or applied to. That part is yours.",
    )
    log(f"Summary: {summary}")
    return {**results, "packages": packages, "summary": summary, "notes": notes}
