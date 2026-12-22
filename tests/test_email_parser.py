import imaplib

import pytest

from agents import email_matcher
from shared.io_utils import FIXTURES


def parse(name, config):
    return email_matcher.parse_message((FIXTURES / "eml" / f"{name}.eml").read_bytes(), config)


def test_alert_jobs_and_tokens_removed(config):
    jobs = parse("alert", config)
    assert [(j["title"], j["company"]) for j in jobs] == [
        ("Junior Python Developer", "Sample Supply Co"),
        ("Senior Backend Engineer", "Bigname Example"),
    ]
    assert jobs[0]["url"] == "https://www.linkedin.com/comm/jobs/view/1111"
    assert "India" in jobs[0]["location_text"]


def test_recruiter_mail(config):
    (job,) = parse("recruiter", config)
    assert (job["kind"], job["title"], job["company"]) == ("recruiter", "Product Engineer", "Demo Desk")
    assert job["url"] == "https://demo-desk.example.com/careers/product-engineer"


def test_other_mail_is_ignored(config):
    assert parse("newsletter", config) == []


def test_run_saves_matches_but_no_bodies(tmp_path, profile, config):
    result = email_matcher.run(profile, config, offline=True, out=tmp_path)
    saved = "".join(p.read_text() for p in tmp_path.iterdir())
    assert result["scanned"] == 3 and len(result["matches"]) == 3
    assert result["matches"][-1]["action"] == "ignore"
    assert "not sent" in saved
    for private in ("PRIVATE-BODY-MARKER", "SAMPLETOKEN", "Are you free for a call", "recruiter@"):
        assert private not in saved


class FakeBox:
    def __init__(self, host):
        self.calls = []
        FakeBox.last = self

    def login(self, user, password):
        pass

    def select(self, folder, readonly=False):
        self.readonly = readonly
        return "OK", [b"2"]

    def search(self, *args):
        return "OK", [b"1 2"]

    def fetch(self, num, what):
        self.calls.append(what)
        name = {b"1": "alert", b"2": "newsletter"}[num]
        return "OK", [(b"", (FIXTURES / "eml" / f"{name}.eml").read_bytes())]

    def logout(self):
        pass


def set_login(monkeypatch):
    monkeypatch.setenv("IMAP_HOST", "mail.example.com")
    monkeypatch.setenv("IMAP_USER", "someone@example.com")
    monkeypatch.setenv("IMAP_PASS", "x")


def test_mailbox_is_read_only(monkeypatch):
    set_login(monkeypatch)
    assert len(email_matcher.fetch_imap(14, 50, FakeBox)) == 1
    assert FakeBox.last.readonly is True
    assert all("BODY.PEEK" in c for c in FakeBox.last.calls)
    assert FakeBox.last.calls.count("(BODY.PEEK[])") == 1  # full text only for job mail


def test_login_error_hides_details(monkeypatch):
    set_login(monkeypatch)

    class Refuses(FakeBox):
        def login(self, user, password):
            raise imaplib.IMAP4.error(f"bad login {user}")

    with pytest.raises(RuntimeError) as err:
        email_matcher.fetch_imap(14, 50, Refuses)
    assert "someone@example.com" not in str(err.value)


def test_missing_login_says_what_to_do():
    with pytest.raises(RuntimeError, match="IMAP_HOST"):
        email_matcher.fetch_imap(14, 50, FakeBox)
