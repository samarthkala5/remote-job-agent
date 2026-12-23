"""The old Streamlit table and the new adapter must show the same leads."""

from streamlit.testing.v1 import AppTest

from agents import lead_sourcer
from api.server import Service
from shared.io_utils import ROOT


def test_app_table_matches_the_adapter(tmp_path, monkeypatch):
    monkeypatch.setattr(lead_sourcer, "DATA", tmp_path / "streamlit")
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    app.sidebar.toggle(key="offline").set_value(True).run()
    app.sidebar.toggle(key="hide_skips").set_value(False).run()
    app.button(key="leads").click().run()
    table = app.dataframe[0].value

    result = Service(tmp_path / "adapter").run({"kind": "leads", "offline": True})
    rows = result["leads"]

    assert list(table["Score"]) == [r["score"] for r in rows]
    assert list(table["Verdict"]) == [r["verdict"] for r in rows]
    assert list(table["Role"]) == [r["title"] for r in rows]
    assert list(table["Company"]) == [r["company"] for r in rows]
    assert list(table["Missing"]) == [", ".join(r["missing_skills"]) for r in rows]
    assert list(table["Contact"]) == [r["contact"]["value"] for r in rows]

    saved = next((tmp_path / "streamlit" / "leads").glob("*.csv"))
    assert saved.read_bytes() == (tmp_path / "adapter" / result["files"][0]["id"]).read_bytes()
