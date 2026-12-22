"""Paths, config, .env loading and file writing."""

from __future__ import annotations

import csv
import json
import os
import re
import unicodedata
from collections.abc import Iterable
from datetime import date
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
FIXTURES = ROOT / "tests" / "fixtures"
SAMPLE_NOTE = "> **Sample data.** Made in offline mode from made-up jobs. Do not apply to these.\n\n"


def load_config(path: Path | None = None) -> dict[str, Any]:
    return yaml.safe_load((path or ROOT / "config.yaml").read_text(encoding="utf-8"))


def load_profile(path: Path | None = None) -> dict[str, Any]:
    return json.loads((path or DATA / "profile.json").read_text(encoding="utf-8"))


def load_env(path: Path | None = None) -> None:
    """Read KEY=value lines from .env. Variables already set in the shell win."""
    path = path or ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if value:
            os.environ.setdefault(key.strip(), value)


def stamp(offline: bool = False) -> str:
    """20270105, or 20270105_offline so sample runs never replace real results."""
    return date.today().strftime("%Y%m%d") + ("_offline" if offline else "")


def slugify(text: str, limit: int = 50) -> str:
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:limit].strip("-") or "unknown"


def one_line(text: Any) -> str:
    return re.sub(r"\s+", " ", "" if text is None else str(text)).strip()


def md(text: Any) -> str:
    """Make outside text safe inside Markdown: one line, no table or link syntax."""
    return re.sub(r"([|\[\]<>`*])", r"\\\1", one_line(text))


def md_link(label: str, url: str) -> str:
    if not re.match(r"https?://", url or ""):
        return md(label)
    return f"[{md(label)}]({url.replace('(', '%28').replace(')', '%29').replace(' ', '%20')})"


def _cell(value: Any) -> str:
    """Job posts are outside text. A leading = + - @ would run as a formula in Excel."""
    text = one_line("; ".join(map(str, value)) if isinstance(value, (list, tuple)) else value)
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


def write_csv(path: Path, columns: list[str], rows: Iterable[dict[str, Any]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, columns)
        writer.writeheader()
        writer.writerows({c: _cell(row.get(c)) for c in columns} for row in rows)
    return path


def write_text(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n", encoding="utf-8")
    return path
