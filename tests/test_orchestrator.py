import pytest

import cli
from agents import orchestrator, research
from shared.io_utils import ROOT


def test_run_all_offline(tmp_path, profile, config):
    result = orchestrator.run_all(profile, config, offline=True, out=tmp_path, log=lambda _: None)
    made = {p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*") if p.is_file()}
    assert "out/job_package_sample-supply-co_junior-python-backend-engineer.md" in made
    assert any(m.startswith("leads/leads_") for m in made)
    assert any(m.startswith("email/email_matches_") for m in made)
    assert any(m.startswith("out/run_summary_") for m in made)
    assert 1 <= len(result["packages"]) <= config["packages"]
    package = result["packages"][0].read_text()
    for part in ("Email draft (not sent)", "Next steps", "Sample data", "Do NOT add", "Contact:"):
        assert part in package
    assert "did not finish" not in result["summary"].read_text()


def test_one_failure_does_not_stop_the_rest(tmp_path, profile, config, monkeypatch):
    monkeypatch.setattr(orchestrator.github_auditor, "run", lambda *a, **k: 1 / 0)
    result = orchestrator.run_all(profile, config, offline=True, out=tmp_path, log=lambda _: None)
    assert "GitHub audit: did not finish. ZeroDivisionError" in result["summary"].read_text()
    assert result["packages"]


def test_live_research_only_replaces_the_marked_part(tmp_path, config):
    page = tmp_path / "p.md"
    page.write_text(f"top\n{research.START}\nold\n{research.END}\nbottom\n")
    research.run([], config, out=page)
    text = page.read_text()
    assert text.startswith("top\n") and text.endswith("bottom\n") and "old" not in text


def test_playbook_has_its_markers():
    text = (ROOT / "research" / "high_paying_remote_playbook.md").read_text()
    assert research.START in text and research.END in text


def test_cli_needs_a_command_and_reports_errors(capsys):
    with pytest.raises(SystemExit):
        cli.main([])
    assert cli.main(["scan-email"]) == 1
    assert "IMAP_HOST" in capsys.readouterr().err
