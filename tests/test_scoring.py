import pytest

from shared.scoring import WEIGHTS, evaluate, find_flags, lane_for, proof_for, score_job
from shared.skills import SkillOntology


def job(title="Python Developer", text="Remote. Python.", place="Worldwide", source="remotive", **kw):
    return {"title": title, "description_text": text, "location_text": place, "source": source, **kw}


def codes(j, config):
    return {(f["level"], f["code"]) for f in find_flags(j, config)}


def test_weights_sum_to_one():
    assert sum(WEIGHTS.values()) == pytest.approx(1)


def test_profile_uses_only_known_skills_and_facts(profile):
    names = set(SkillOntology.load().skills)
    ids = {f["id"] for f in profile["facts"]}
    assert set(profile["skills"]) <= names
    for fact in profile["facts"]:
        assert set(fact["skills"]) <= set(profile["skills"]), fact["id"]
    for lane in profile["lanes"].values():
        assert set(lane["facts"]) <= ids
        assert len(lane["headline"]) <= 220


def test_profile_does_not_claim_llm_or_agent_work(profile):
    assert not {"LLMs", "RAG", "AI Agents", "Kubernetes", "AWS"} & set(profile["skills"])


def test_score_is_repeatable_and_rewards_fit(profile, config):
    good = job(text="Remote. Python, FastAPI, Docker, pytest and SQL.")
    bad = job(text="Remote. Java, Kubernetes, AWS and Terraform.")
    a, b = score_job(good, profile, config), score_job(good, profile, config)
    assert a == b
    assert a["score"] > score_job(bad, profile, config)["score"] + 20
    assert score_job(bad, profile, config)["missing_skills"] == ["Java", "Kubernetes", "AWS", "Terraform"]


def test_one_named_skill_is_not_a_full_match(profile, config):
    assert score_job(job(text="Python"), profile, config)["parts"]["skills"] == pytest.approx(0.33)


@pytest.mark.parametrize(
    ("j", "expected"),
    [
        (job("Senior Python Developer"), ("block", "senior")),
        (job(text="Remote. 5+ years of experience."), ("block", "years")),
        (job(text="Remote. 2+ years of experience."), ("ask", "years")),
        (job(text="Remote. Must be authorized to work in the US."), ("block", "work_auth")),
        (job(text="Remote, but US only."), ("block", "work_auth")),
        (job(place="USA"), ("block", "region")),
        (job(place="", text="Remote. Python."), ("ask", "region")),
        (job(place="Berlin", source="arbeitnow", remote=True), ("ask", "region")),
        (job("Intermediate Python Developer"), ("ask", "mid")),
        (job(place="2h CET overlap", source="hacker_news"), ("ask", "region")),
        (job(remote=False), ("block", "onsite")),
        (job(place="", source="jd", text="Work from our office on-site."), ("block", "onsite")),
        (job(text="Remote. Pay the training fee first."), ("ask", "scam")),
    ],
)
def test_flags(j, expected, config):
    assert expected in codes(j, config)


def test_open_junior_job_has_no_flags(config):
    assert codes(job("Junior Python Developer"), config) == set()


def test_blocked_job_is_skipped_whatever_the_score(profile, config):
    j = job("Senior Python Developer", "Remote. Python, FastAPI, Docker, pytest, SQL.")
    assert evaluate(j, profile, config)["verdict"] == "skip"


def test_lanes(config):
    assert lane_for("Associate Product Manager", config["roles"]) == "technical_pm"
    assert lane_for("Founding Engineer", config["roles"]) == "product_engineer"
    assert lane_for("Machine Learning Engineer", config["roles"]) == "applied_ai"
    assert lane_for("Back-End Developer", config["roles"]) == "backend_python"
    assert lane_for("Account Executive", config["roles"]) is None
    assert lane_for("Python Coding AI Trainer", config["roles"]) is None


def test_proof_only_from_facts(profile):
    assert proof_for("FastAPI", profile)["id"] == "orderbook_backend"
    assert proof_for("GCP", profile) is None
