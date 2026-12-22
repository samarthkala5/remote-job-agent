"""Keep the playbook's market numbers current. The advice itself is written by hand."""

from __future__ import annotations

import re
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

from agents.lead_sourcer import dedupe
from shared.io_utils import DATA, ROOT, SAMPLE_NOTE, write_text
from shared.scoring import _JUNIOR, _SENIOR, find_flags, lane_for
from shared.skills import extract_skills

PLAYBOOK = ROOT / "research" / "high_paying_remote_playbook.md"
START, END = "<!-- market:start -->", "<!-- market:end -->"


def snapshot(jobs: list[dict[str, Any]], config: dict[str, Any]) -> str:
    """Counts over the listings in target roles."""
    wanted = {k: config["roles"][k] for k in config["source_roles"]}
    jobs = [j for j in dedupe(jobs) if lane_for(j["title"], wanted)]
    if not jobs:
        return "No listings in the target roles in this run."
    n = len(jobs)

    def share(count: int) -> str:
        return f"{count} of {n} ({round(100 * count / n)}%)"

    codes = Counter(c for j in jobs for c in {(f["level"], f["code"]) for f in find_flags(j, config)})
    skills = Counter(s for j in jobs for s in set(extract_skills(j["description_text"])))
    open_to_india = sum(bool(re.search(config["regions_ok"], j["location_text"] or "", re.I)) for j in jobs)
    return "\n".join(
        [
            f"Counted by script on {date.today().isoformat()} from {n} listings in the target roles.\n",
            f"- Senior, lead or staff in the title: {share(sum(bool(_SENIOR.search(j['title'])) for j in jobs))}",
            f"- Junior, associate, intern or new grad in the title: {share(sum(bool(_JUNIOR.search(j['title'])) for j in jobs))}",
            f"- Location says worldwide, India or Asia: {share(open_to_india)}",
            f"- Location limited to somewhere else: {share(codes[('block', 'region')])}",
            f"- Asks for {config['verdict']['skip_years']}+ years: {share(codes[('block', 'years')])}",
            "- Most named skills: "
            + ", ".join(f"{s} {round(100 * c / n)}%" for s, c in skills.most_common(10)),
        ]
    )


def run(
    jobs: list[dict[str, Any]], config: dict[str, Any], offline: bool = False, out: Path | None = None
) -> dict[str, Any]:
    """Write the snapshot into the playbook, or to data/out when offline."""
    text = snapshot(jobs, config)
    if offline:
        path = (out or DATA / "out") / "market_snapshot_offline.md"
        return {"md": write_text(path, f"# Market snapshot\n\n{SAMPLE_NOTE}{text}"), "text": text}
    path = out or PLAYBOOK
    page = path.read_text(encoding="utf-8")
    if START not in page or END not in page:
        raise RuntimeError(f"The market markers are missing from {path.name}.")
    before, after = page.split(START)[0], page.split(END)[1]
    return {"md": write_text(path, f"{before}{START}\n{text}\n{END}{after}"), "text": text}
