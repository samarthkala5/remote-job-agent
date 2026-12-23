import csv

import pytest

from shared import tracker


def test_add_update_remove_round_trip(tmp_path):
    path = tmp_path / "tracker.csv"
    row = tracker.add(
        path, {"company": "Sample Supply Co", "role": "Developer", "link": "https://a.example/1"}
    )
    assert row["status"] == "to apply" and row["date"] and row["id"]
    tracker.update(path, row["id"], {"status": "applied", "notes": "sent\nby hand"})
    assert tracker.load(path)[0] | {} == {**row, "status": "applied", "notes": "sent by hand"}
    tracker.remove(path, row["id"])
    assert tracker.load(path) == []


def test_header_matches_the_plan(tmp_path):
    plan = (tracker.Path(__file__).parent.parent / "plan.md").read_text()
    for header in list(tracker.FIELDS.values())[1:]:
        assert header.split(" (")[0] in plan


def test_formulas_are_guarded_in_the_file_and_stable_on_reload(tmp_path):
    path = tmp_path / "tracker.csv"
    row = tracker.add(path, {"company": "=HYPERLINK(1)", "notes": "- call back"})
    assert "'=HYPERLINK(1)" in path.read_text()
    tracker.update(path, row["id"], {"status": "applied"})
    saved = tracker.load(path)[0]
    assert saved["company"] == "=HYPERLINK(1)" and saved["notes"] == "- call back"
    assert "''" not in path.read_text()


def test_duplicates_bad_values_and_missing_rows_are_refused(tmp_path):
    path = tmp_path / "tracker.csv"
    tracker.add(path, {"company": "A", "role": "B", "link": "https://a.example/1"})
    for values in ({"company": "a", "role": "b"}, {"company": "C", "link": "https://a.example/1"}):
        with pytest.raises(ValueError, match="already"):
            tracker.add(path, values)
    with pytest.raises(ValueError, match="Unknown"):
        tracker.add(path, {"company": "D", "salary": "1"})
    with pytest.raises(ValueError, match="Status"):
        tracker.add(path, {"company": "D", "status": "hired!"})
    with pytest.raises(ValueError, match="company or a role"):
        tracker.add(path, {"notes": "x"})
    with pytest.raises(tracker.NotFound):
        tracker.update(path, "nope", {"status": "applied"})
    with pytest.raises(tracker.NotFound):
        tracker.remove(path, "nope")


def test_columns_and_rows_added_by_hand_survive(tmp_path):
    path = tmp_path / "tracker.csv"
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerows([["Company", "Role", "My column"], ["A", "B", "keep me"]])
    rows = tracker.load(path)
    assert rows[0]["company"] == "A" and rows[0]["id"] == "row1"
    tracker.update(path, "row1", {"status": "applied"})
    assert tracker.load(path)[0]["My column"] == "keep me"
