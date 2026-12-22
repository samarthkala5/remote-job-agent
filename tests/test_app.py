"""Opens the dashboard and presses its buttons in offline mode."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from agents import email_matcher, github_auditor, jd_matcher, lead_sourcer, orchestrator, research
from shared.io_utils import FIXTURES, ROOT


@pytest.fixture
def app(tmp_path, monkeypatch):
    """Same app, but results go to a temporary folder."""
    for module, folder in (
        (lead_sourcer, ""),
        (email_matcher, ""),
        (orchestrator, ""),
        (jd_matcher, ""),
        (github_auditor, ""),
        (research, ""),
    ):
        monkeypatch.setattr(module, "DATA", Path(tmp_path) / folder)
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    at.sidebar.toggle(key="offline").set_value(True).run()
    return at


def test_app_opens(app):
    assert not app.exception
    assert app.title[0].value == "Samarth Remote Job Agent"


@pytest.mark.parametrize("key", ["leads", "email", "github", "research", "run_all"])
def test_app_buttons(app, key):
    app.button(key=key).click().run()
    assert not app.exception
    assert not app.error
    assert app.success


def test_app_optimize(app):
    app.text_area(key="jd_text").set_value((FIXTURES / "jd.txt").read_text()).run()
    app.button(key="optimize").click().run()
    assert not app.exception and not app.error
    assert any("Fit report" in m.value for m in app.markdown)


def test_app_optimize_without_input_explains(app):
    app.button(key="optimize").click().run()
    assert not app.exception
    assert app.warning
