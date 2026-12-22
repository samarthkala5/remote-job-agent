import csv

from agents import lead_sourcer
from agents.lead_sourcer import company_site, find_contact
from shared import job_boards
from shared.job_boards import parse_hn, parse_rss

JOB = {
    "company": "Acme Labs",
    "description_text": "Remote Python job.",
    "url": "https://board.example.com/1",
    "links": ["https://jobs.lever.co/acme", "https://www.acme.com/product"],
}
PAGES = ["/contact", "/careers"]


def test_offline_run_writes_ranked_files(tmp_path, profile, config):
    result = lead_sourcer.run(profile, config, offline=True, out=tmp_path)
    rows = list(csv.DictReader(result["csv"].open()))
    assert list(rows[0]) == lead_sourcer.COLUMNS
    assert result["csv"].name.startswith("leads_")
    assert rows[0]["company"] == "Sample Supply Co"
    assert rows[0]["verdict"] == "apply"
    assert rows[0]["contact_email_or_url"] == "careers@sample-supply.example.com"
    titles = [r["role"] for r in rows]
    assert "Account Executive" not in titles
    assert titles.count("Junior Python Backend Engineer") == 1
    assert {r["company"] for r in rows if r["verdict"] == "skip"} == {
        "Bigname Example",
        "Office Example GmbH",
    }
    text = result["md"].read_text()
    assert "Sample data" in text and "Bigname Example" not in text


def test_company_site_is_found_never_guessed():
    assert company_site(JOB) == "https://www.acme.com/product"
    assert company_site({**JOB, "links": ["https://jobs.lever.co/acme"]}) == ""
    assert company_site({**JOB, "links": ["https://unrelated.com"]}) == ""


def test_shared_inbox_beats_a_named_person():
    pages = {"https://www.acme.com/contact": "ceo.jane@acme.com hello@acme.com hello@other.com"}
    found = find_contact(JOB, PAGES, lambda u: (u, pages[u]) if u in pages else None)
    assert found["contact_email_or_url"] == "hello@acme.com"
    assert found["contact_source_url"] == "https://www.acme.com/contact"


def test_named_person_is_left_alone():
    found = find_contact(JOB, PAGES, lambda u: (u, "jane.doe@acme.com"))
    assert found["contact_email_or_url"] == "https://www.acme.com/contact"


def test_falls_back_to_the_job_post():
    found = find_contact(JOB, PAGES, lambda u: None)
    assert (found["contact_email_or_url"], found["confidence"]) == (JOB["url"], "low")
    assert found["contact_name"] == ""


def test_hacker_news_comment():
    raw = 'Acme | Backend Engineer | Remote (US) | Full-time<p>Python. <a href="https:&#x2F;&#x2F;acme.com">x</a>'
    job = parse_hn({"objectID": "9", "comment_text": raw, "author": "ann"})
    assert (job["company"], job["title"], job["location_text"]) == ("Acme", "Backend Engineer", "US")
    assert job["links"] == ["https://acme.com"]
    assert parse_hn({"objectID": "9", "comment_text": "Acme | Engineer | Berlin | On-site"}) is None


def test_rss_feed():
    feed = b"""<rss><channel><item><title>Acme: Python Developer</title><region>Anywhere in the World</region>
    <description>&lt;strong&gt;URL:&lt;/strong&gt; &lt;a href="https://acme.com"&gt;x&lt;/a&gt; Python</description>
    <link>https://b.com/1</link></item></channel></rss>"""
    job = parse_rss(feed)[0]
    assert (job["company"], job["title"], job["company_site"]) == (
        "Acme",
        "Python Developer",
        "https://acme.com",
    )


def test_one_dead_source_does_not_stop_the_rest(monkeypatch):
    def down(limit, timeout):
        raise OSError

    monkeypatch.setattr(job_boards, "BOARDS", {"up": lambda *_: [{"id": "1"}], "down": down})
    jobs, status = job_boards.fetch_all({"boards": True})
    assert len(jobs) == 1
    assert status == {"up": "1 listings", "down": "failed (OSError)"}
