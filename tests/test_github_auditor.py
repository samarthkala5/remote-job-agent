from agents import github_auditor
from agents.github_auditor import CHECKS


def test_points_add_up_to_100():
    assert sum(points for _, points, _, _ in CHECKS) == 100


def test_offline_audit(tmp_path, profile, config):
    result = github_auditor.run(profile, config, offline=True, out=tmp_path)
    good, empty = result["repos"]
    assert good["score"] == 100 and good["missing"] == []
    assert empty["score"] == 10  # tests and CI only
    assert "applied_ai" in good["lanes"]
    patch = (result["patches"] / "sample-empty-repo_README_patch.md").read_text()
    assert "pip install -r requirements.txt" in patch
    assert "actions/workflows/test.yml/badge.svg" in patch
    assert "[VERIFY" in patch
    assert "Which repo to send" in result["md"].read_text()
