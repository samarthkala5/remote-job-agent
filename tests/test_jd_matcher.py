import json

from agents import jd_matcher
from agents.profile_optimizer import email_draft, outreach_note
from shared.io_utils import FIXTURES
from shared.scoring import evaluate


def test_text_jd_writes_three_files(tmp_path, profile, config):
    job = jd_matcher.load_jd(text=(FIXTURES / "jd.txt").read_text())
    result = jd_matcher.run(job, profile, config, tmp_path)
    assert (job["title"], job["company"]) == ("Associate Product Manager, API", "Sample Supply Co")
    assert result["job"]["lane"] == "technical_pm"
    names = sorted(p.name for p in tmp_path.iterdir())
    slug = "sample-supply-co-associate-product-manager-api"
    assert names == [f"jd_fit_{slug}.md", f"linkedin_variant_{slug}.md", f"resume_notes_{slug}.md"]
    fit = result["fit"].read_text()
    assert "Do NOT add" in fit and "Kubernetes" in fit.split("Do NOT add")[1]
    assert "overlap with CET" in fit


def test_missing_skills_never_reach_the_copy(profile, config):
    job = evaluate(
        {"title": "Applied AI Engineer", "company": "X", "url": "", "location_text": "", "source": "jd",
         "description_text": "Remote. LLMs, RAG, Kubernetes, AWS and Python."}, profile, config,
    )  # fmt: skip
    copy = jd_matcher.profile_optimizer.linkedin_variant(job, profile) + email_draft(job, profile)
    for skill in ("LLM", "RAG", "Kubernetes", "AWS"):
        assert skill not in copy


def test_connection_notes_fit_linkedin(profile, config):
    for title in ("Applied AI Engineer", "Backend Engineer", "Product Engineer", "Associate Product Manager"):
        job = evaluate(
            {"title": title, "company": "X", "description_text": "Remote Python SQL"}, profile, config
        )
        assert len(outreach_note(job, profile)) <= 200


def test_structured_page():
    data = {"@type": "JobPosting", "title": "Python Dev", "hiringOrganization": {"name": "Acme"},
            "jobLocationType": "TELECOMMUTE", "description": "&lt;p&gt;Python&lt;/p&gt;",
            "applicantLocationRequirements": {"@type": "Country", "name": "India"}}  # fmt: skip
    page = f'<script type="application/ld+json">{json.dumps(data)}</script>'
    job = jd_matcher.from_page(page, "https://a.com")
    assert (job["title"], job["company"], job["location_text"], job["remote"]) == (
        "Python Dev",
        "Acme",
        "India",
        True,
    )
    assert job["description_text"] == "Python"


def test_plain_page_and_first_line_title():
    job = jd_matcher.from_page("<h1>Data <b>Engineer</b></h1><script>x()</script><p>Remote</p>", "")
    assert job["title"] == "Data Engineer" and "x()" not in job["description_text"]
    assert jd_matcher.from_text("Backend Engineer at Acme\nPython")["company"] == "Acme"


def test_drafts_lead_with_the_closest_proof(profile, config):
    job = {
        "title": "Python Backend Engineer",
        "company": "X",
        "description_text": "Remote. FastAPI, pytest, Docker, CI/CD, Python.",
    }
    assert "FastAPI service" in email_draft(evaluate(job, profile, config), profile)


def test_hacker_news_link_reads_only_that_post(monkeypatch):
    item = {"text": "Acme | Backend Engineer | Remote<p>Python", "author": "ann"}
    monkeypatch.setattr("shared.job_boards._get", lambda url, timeout: item)
    job = jd_matcher.load_jd("https://news.ycombinator.com/item?id=9")
    assert (job["company"], job["title"]) == ("Acme", "Backend Engineer")
