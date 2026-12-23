"""The application tracker: one CSV file you can also open in a spreadsheet.

The columns are the ones listed in plan.md, with an ID in front. The file holds
contacts, so it is ignored by git.
"""

from __future__ import annotations

import csv
import os
import uuid
from datetime import date
from pathlib import Path

from shared.io_utils import one_line, write_csv

# key -> column header, in file order
FIELDS = {
    "id": "ID",
    "date": "Date",
    "company": "Company",
    "role": "Role",
    "link": "Link",
    "source": "Source",
    "hires_in_india": "Hires in India (yes/no/unknown)",
    "contact": "Contact",
    "contact_link": "Contact link",
    "message_version": "Message version",
    "resume_version": "Resume version",
    "status": "Status",
    "follow_up_1": "Follow-up 1",
    "follow_up_2": "Follow-up 2",
    "reply": "Reply",
    "next_step": "Next step",
    "notes": "Notes",
}
STATUSES = ["to apply", "applied", "replied", "interview", "offer", "closed"]


class NotFound(ValueError):
    """No row has that ID."""


def _unguard(text: str) -> str:
    """Undo the quote that write_csv puts in front of spreadsheet formulas."""
    return text[1:] if text[:1] == "'" and text[1:2] in ("=", "+", "-", "@") else text


def load(path: Path) -> list[dict[str, str]]:
    """Rows as {key: value}. Columns added by hand are kept under their header."""
    if not path.exists():
        return []
    keys = {header: key for key, header in FIELDS.items()}
    with path.open(newline="", encoding="utf-8-sig") as f:
        rows = []
        for number, raw in enumerate(csv.DictReader(f), 1):
            row = dict.fromkeys(FIELDS, "")
            for header, value in raw.items():
                if header is not None:
                    row[keys.get(header, header)] = _unguard(value or "")
            row["id"] = row["id"] or f"row{number}"
            rows.append(row)
    return rows


def _save(path: Path, rows: list[dict[str, str]]) -> None:
    columns = dict(FIELDS)
    for row in rows:
        columns.update({key: key for key in row if key not in columns})
    temp = path.with_suffix(".csv.tmp")
    write_csv(temp, list(columns.values()), ({columns[k]: v for k, v in row.items()} for row in rows))
    os.replace(temp, path)


def _clean(values: dict[str, str]) -> dict[str, str]:
    if unknown := set(values) - (set(FIELDS) - {"id"}):
        raise ValueError(f"Unknown tracker field: {', '.join(sorted(unknown))}")
    cleaned = {key: one_line(value) for key, value in values.items()}
    if cleaned.get("status") and cleaned["status"] not in STATUSES:
        raise ValueError(f"Status must be one of: {', '.join(STATUSES)}")
    return cleaned


def add(path: Path, values: dict[str, str]) -> dict[str, str]:
    """Add one application. The same link, or the same company and role, is refused."""
    values = _clean(values)
    if not values.get("company") and not values.get("role"):
        raise ValueError("Give at least a company or a role.")
    rows = load(path)

    def key(row: dict[str, str]) -> tuple[str, str]:
        return row.get("company", "").lower(), row.get("role", "").lower()

    for row in rows:
        if (values.get("link") and row["link"] == values["link"]) or key(row) == key(values):
            raise ValueError("That job is already in the tracker.")
    new = {**dict.fromkeys(FIELDS, ""), **values, "id": uuid.uuid4().hex[:12]}
    new["date"] = new["date"] or date.today().isoformat()
    new["status"] = new["status"] or STATUSES[0]
    _save(path, [*rows, new])
    return new


def update(path: Path, row_id: str, values: dict[str, str]) -> dict[str, str]:
    values = _clean(values)
    rows = load(path)
    for row in rows:
        if row["id"] == row_id:
            row.update(values)
            _save(path, rows)
            return row
    raise NotFound("No tracker row has that ID.")


def remove(path: Path, row_id: str) -> None:
    rows = load(path)
    kept = [row for row in rows if row["id"] != row_id]
    if len(kept) == len(rows):
        raise NotFound("No tracker row has that ID.")
    _save(path, kept)
