"""Score each public repo's README and write suggested patches. Never edits a remote repo."""

from __future__ import annotations

import base64
import json
import os
import re
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from typing import Any

import requests

from shared.io_utils import DATA, FIXTURES, ROOT, SAMPLE_NOTE, md, write_text
from shared.security import USER_AGENT
from shared.skills import extract_skills

API = "https://api.github.com"
_TESTS = re.compile(r"(?i)(?:^|/)(?:tests?|__tests__)/|(?:^|/)test_[^/]+\.py$|\.(?:test|spec)\.[jt]sx?$")
_CI = re.compile(r"^\.github/workflows/.+\.ya?ml$")


def _heading(words: str) -> Callable[[dict[str, Any]], bool]:
    pattern = re.compile(rf"(?im)^#+\s.*\b(?:{words})\b")
    return lambda r: bool(pattern.search(r["readme"]))


def _has(words: str) -> Callable[[dict[str, Any]], bool]:
    pattern = re.compile(words, re.IGNORECASE)
    return lambda r: bool(pattern.search(r["readme"]))


def _file(pattern: re.Pattern[str]) -> Callable[[dict[str, Any]], bool]:
    return lambda r: any(pattern.search(p) for p in r["files"])


# name, points, test, what to do when it is missing
CHECKS: list[tuple[str, int, Callable[[dict[str, Any]], bool], str]] = [
    ("Repo description", 5, lambda r: bool(r["description"]), "Add one line in the About box: what it does and for whom"),
    ("Title and intro", 5, lambda r: bool(re.search(r"(?m)^#\s+\S", r["readme"])) and len(r["readme"]) > 300, "Start with a title and two plain sentences"),
    ("Live link", 10, lambda r: bool(r["homepage"]) or bool(re.search(r"(?i)https://[\w./-]+\.(?:streamlit\.app|onrender\.com|vercel\.app|netlify\.app|fly\.dev)", r["readme"])), "Link a live demo, or say in one line that it runs locally only"),
    ("Badges", 5, _has(r"img\.shields\.io|/badge\.svg"), "Add the CI badge"),
    ("Install or quickstart", 15, _heading("install(?:ation)?|quick ?start|getting started|setup|run(?:ning)? (?:it )?locally|how to run|run it"), "Add commands that work on a clean computer"),
    ("Architecture", 10, _heading("architecture|how it works|design|structure|system overview"), "Add a short diagram or a five-line data flow"),
    ("Usage", 10, _heading("usage|examples?|api|endpoints?|commands?|features?|cli"), "Show one real command with its output"),
    ("Results or metrics", 10, _heading("results?|evaluation|metrics|benchmarks?|performance"), "Add numbers you measured, and how"),
    ("Tests", 5, _file(_TESTS), "Add a few tests"),
    ("CI", 5, _file(_CI), "Run the tests in GitHub Actions"),
    ("Limits or privacy", 5, _heading("limits?|limitations?|privacy|security|known issues|non-goals|scope"), "Say what it does not do"),
    ("License", 5, lambda r: bool(r["license"]), "Choose a license. Without one, nobody may legally reuse the code"),
    ("Screenshots", 5, _has(r"!\[[^\]]*\]\((?!https://(?:img\.shields|github\.com/[^)]*badge))[^)]+\)|<img"), "Add one screenshot"),
    ("Topics", 5, lambda r: bool(r["topics"]), "Add five to eight topics so search can find it"),
]  # fmt: skip

LANE_SKILLS = {
    "applied_ai": {"Machine Learning", "Embeddings", "Information Retrieval", "LLMs", "RAG", "PyTorch", "scikit-learn", "Natural Language Processing", "BERT", "Deep Learning", "Computer Vision", "OpenCV", "YOLO"},
    "technical_pm": {"Product Requirements", "Product Roadmap", "User Research"},
    "product_engineer": {"React", "TypeScript", "Streamlit", "Next.js", "Node.js"},
    "backend_python": {"FastAPI", "REST APIs", "PostgreSQL", "SQLite", "Docker", "Async Python", "Express.js", "Node.js"},
    "data_etl": {"ETL", "Pandas", "Web Scraping", "Data Visualization", "SQL", "Statistics"},
    "agent_devtools": {"AI Agents"},
}  # fmt: skip


def fetch(user: str) -> list[dict[str, Any]]:
    """Read public repos through the GitHub API. GITHUB_TOKEN is optional."""
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"})
    if token := os.environ.get("GITHUB_TOKEN"):
        session.headers["Authorization"] = f"Bearer {token}"

    def api(path: str) -> Any:
        resp = session.get(f"{API}{path}", timeout=20)
        if resp.status_code in (403, 429):
            raise RuntimeError("GitHub's hourly limit is used up. Add GITHUB_TOKEN to .env or wait.")
        return resp.json() if resp.status_code == 200 else None

    repos = api(f"/users/{user}/repos?per_page=100&sort=pushed")
    if repos is None:
        raise RuntimeError(f"Could not read GitHub user {user}.")

    def details(repo: dict[str, Any]) -> dict[str, Any]:
        full = repo["full_name"]
        readme = api(f"/repos/{full}/readme") or {}
        tree = api(f"/repos/{full}/git/trees/{repo['default_branch']}?recursive=1") or {}
        return {
            "name": repo["name"],
            "description": repo["description"] or "",
            "homepage": repo["homepage"] or "",
            "language": repo["language"] or "",
            "license": (repo["license"] or {}).get("spdx_id", ""),
            "topics": repo.get("topics") or [],
            "readme": base64.b64decode(readme.get("content", "")).decode("utf-8", "replace"),
            "files": [t["path"] for t in tree.get("tree", []) if t["type"] == "blob"],
        }

    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(details, (r for r in repos if not r["fork"] and not r["archived"])))


def audit(repo: dict[str, Any]) -> dict[str, Any]:
    failed = [(name, points, fix) for name, points, test, fix in CHECKS if not test(repo)]
    skills = set(extract_skills(f"{repo['description']}\n{repo['readme']}"))
    lanes = sorted(
        ((len(skills & wanted), lane) for lane, wanted in LANE_SKILLS.items()),
        key=lambda x: -x[0],
    )
    if any(re.search(r"(?i)(?:^|/)(?:prd|product_requirements)", p) for p in repo["files"]):
        lanes.insert(0, (9, "technical_pm"))
    if any("SKILL.md" in p for p in repo["files"]):
        lanes.insert(0, (9, "agent_devtools"))
    return {
        **repo,
        "score": 100 - sum(p for _, p, _ in failed),
        "missing": failed,
        "lanes": list(dict.fromkeys(lane for n, lane in lanes if n >= 2 or (n and lane == "technical_pm")))[
            :3
        ],
    }


def _install_steps(files: list[str]) -> list[str]:
    steps = []
    for req in sorted((f for f in files if re.fullmatch(r"(?:\w+/)?requirements\.txt", f)), key=len)[:1]:
        steps += ["python3 -m venv .venv", "source .venv/bin/activate", f"pip install -r {req}"]
    for pkg in [f for f in files if re.fullmatch(r"(?:\w+/)?package\.json", f)][:2]:
        folder = pkg.rpartition("/")[0]
        steps.append(f"(cd {folder} && npm install)" if folder else "npm install")
    return steps or ["# [VERIFY: install command]"]


def patch(repo: dict[str, Any], user: str) -> str:
    """Suggested README text. Anything the code cannot know is marked [VERIFY]."""
    missing = {name for name, _, _ in repo["missing"]}
    name = repo["name"]
    out = [
        f"# Suggested README changes: {name}\n",
        f"Score now: {repo['score']}/100. Copy what is true, delete the rest. Replace every [VERIFY].\n",
    ]

    def block(title: str, body: str) -> None:
        out.append(f"## {title}\n\n````markdown\n{body}\n````\n")

    if missing & {"Title and intro", "Repo description"}:
        block(
            "Top of the README, and the About box",
            f"# {name}\n\n[VERIFY: what it does, in one sentence.] [VERIFY: who it is for.]",
        )
    if "Badges" in missing and "CI" not in missing:
        flow = next(p.rpartition("/")[2] for p in repo["files"] if _CI.search(p))
        link = f"https://github.com/{user}/{name}/actions/workflows/{flow}"
        block("Badge under the title", f"[![CI]({link}/badge.svg)]({link})")
    if "Live link" in missing:
        block("Live link", "Live demo: [VERIFY: URL]\n\nor: This project runs locally only.")
    if "Install or quickstart" in missing:
        steps = "\n".join(
            [
                f"git clone https://github.com/{user}/{name}.git",
                f"cd {name}",
                *_install_steps(repo["files"]),
                "# [VERIFY: start command]",
            ]
        )
        block("Quickstart", f"## Quickstart\n\n```bash\n{steps}\n```")
    if "Usage" in missing:
        block(
            "Usage",
            "## Usage\n\n```bash\n[VERIFY: one real command]\n```\n\nOutput:\n\n```text\n[VERIFY: paste the real output]\n```",
        )
    if "Architecture" in missing:
        folders = sorted({p.split("/")[0] for p in repo["files"] if "/" in p and not p.startswith(".")})[:8]
        rows = "\n".join(f"- `{f}/`: [VERIFY]" for f in folders) or "- [VERIFY]"
        block("How it works", f"## How it works\n\n{rows}")
    if "Results or metrics" in missing:
        block(
            "Results", "## Results\n\n[VERIFY: a number you measured, on what data, and how to run it again.]"
        )
    if "Limits or privacy" in missing:
        block(
            "Limits", "## Limits\n\n- [VERIFY: what it does not do]\n- [VERIFY: when it gives wrong answers]"
        )
    settings = [
        fix for n, _, fix in repo["missing"] if n in {"Topics", "License", "Screenshots", "Tests", "CI"}
    ]
    if settings:
        out.append("## Outside the README\n\n" + "\n".join(f"- {s}." for s in settings) + "\n")
    if len(out) == 2:
        out.append("Nothing is missing.\n")
    return "\n".join(out)


def render(repos: list[dict[str, Any]], user: str, profile: dict[str, Any], offline: bool) -> str:
    lines = [
        f"# GitHub README audit: {user}\n",
        SAMPLE_NOTE if offline else "",
        f"{len(repos)} public repos, checked {date.today().isoformat()}. A script looks for headings, "
        "links and files. It cannot tell whether the writing is good.\n",
        "| Repo | Score | Missing | Best role fit |\n|---|---|---|---|",
    ]
    for r in repos:
        gaps = ", ".join(n for n, _, _ in r["missing"]) or "nothing"
        fit = ", ".join(profile["lanes"][x]["label"] for x in r["lanes"]) or "unclear from the README"
        lines.append(f"| {md(r['name'])} | {r['score']} | {gaps} | {fit} |")
    lines.append("\n## Fix these first\n")
    for r in repos:
        if r["missing"]:
            top = sorted(r["missing"], key=lambda x: -x[1])[:3]
            lines.append(f"- **{md(r['name'])}**: " + "; ".join(f"{fix} (+{p})" for _, p, fix in top) + ".")
    lines.append("\n## Which repo to send for which role\n")
    for lane, info in profile["lanes"].items():
        names = [r["name"] for r in sorted(repos, key=lambda r: -r["score"]) if lane in r["lanes"]]
        lines.append(f"- {info['label']}: {', '.join(names[:3]) or 'none yet'}")
    lines.append("\n## How the score works\n")
    lines.append(", ".join(f"{name} {points}" for name, points, _, _ in CHECKS) + ".")
    return "\n".join(lines)


def run(
    profile: dict[str, Any], config: dict[str, Any], offline: bool = False, out: Path | None = None
) -> dict[str, Any]:
    """Audit every public repo. Offline results go to data/out so they never replace a real audit."""
    user = config["github_user"]
    if offline:
        raw = json.loads((FIXTURES / "repos.json").read_text(encoding="utf-8"))
        out = out or DATA / "out"
        report, patches = out / "github_audit_offline.md", out / "readme_patches_offline"
    else:
        raw, out = fetch(user), out or ROOT
        report, patches = out / "github_audit.md", out / "github_readme_patches"
    repos = sorted(map(audit, raw), key=lambda r: -r["score"])
    for repo in repos:
        write_text(patches / f"{repo['name']}_README_patch.md", patch(repo, user))
    return {
        "repos": repos,
        "md": write_text(report, render(repos, user, profile, offline)),
        "patches": patches,
    }
