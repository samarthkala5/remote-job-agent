import subprocess

import pytest

from shared import security
from shared.io_utils import md_link, write_csv
from shared.security import PoliteFetcher, is_public_url, redact, scan_staged, scan_text, strip_tracking

# Built from pieces so the scanner does not flag this file.
TOKEN = "gh" + "p_" + "a1B2" * 9
APP_PASSWORD = " ".join(["abcd", "efgh", "ijkl", "mnop"])


@pytest.mark.parametrize(
    "text",
    [
        TOKEN,
        "IMAP_PASS" + "=hunter2hunter2",
        'password: "' + "correcthorse" + '"',
        "x = '" + APP_PASSWORD + "'",
    ],
)
def test_finds_secrets(text):
    assert scan_text(text)


@pytest.mark.parametrize(
    "text",
    [
        "IMAP_PASS=" + "\nIMAP_FOLDER=INBOX\n",
        "token = token.strip()",
        'password = os.environ.get("IMAP_PASS")',
        "GITHUB_TOKEN=",
        "a token with no scopes",
    ],
)
def test_ignores_normal_text(text):
    assert not scan_text(text)


def test_type_annotations_are_not_secrets():
    assert scan_text("  token: string;\n  password: str\n") == []
    assert "password" in scan_text("  token: " + "stringsecret99")


def test_redact_hides_address_and_token():
    out = redact(f"login failed for me@example.com {TOKEN}")
    assert "me@example.com" not in out and TOKEN not in out


def test_scan_staged_blocks_env_mail_and_leads(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q"], check=True)
    for name in (
        ".env",
        ".env.example",
        "data/leads/leads_1.csv",
        "data/email/m.md",
        "data/leads/.gitkeep",
        "data/tracker.csv",
        "ok.py",
    ):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x\n")
    (tmp_path / "bad.txt").write_text(TOKEN)
    subprocess.run(["git", "add", "-f", "."], check=True)
    problems = scan_staged()
    assert {p.split(":")[0] for p in problems} == {
        ".env",
        "data/leads/leads_1.csv",
        "data/email/m.md",
        "data/tracker.csv",
        "bad.txt",
    }
    assert TOKEN not in " ".join(problems)


def test_private_addresses_are_refused(monkeypatch):
    monkeypatch.setattr(security.socket, "getaddrinfo", lambda *a, **k: [(0, 0, 0, "", ("127.0.0.1", 80))])
    assert not is_public_url("http://innocent.example.com/")
    assert not is_public_url("file:///etc/passwd")


def test_strip_tracking():
    assert strip_tracking("https://a.com/jobs/1?otpToken=x#y") == "https://a.com/jobs/1"


class Page:
    def __init__(self, text="", status=200, headers=None):
        self.text, self.status_code = text, status
        self.headers = headers or {"content-type": "text/html"}


def test_fetcher_obeys_robots_and_redirect_rules(monkeypatch):
    pages = {
        "https://a.com/robots.txt": Page("User-agent: *\nDisallow: /private"),
        "https://a.com/contact": Page("hello"),
        "https://a.com/go": Page(status=302, headers={"location": "/private/x"}),
    }
    asked = []
    fetcher = PoliteFetcher()
    monkeypatch.setattr(fetcher, "_request", lambda url: asked.append(url) or pages.get(url))
    assert fetcher.get("https://a.com/contact") == ("https://a.com/contact", "hello")
    assert fetcher.get("https://a.com/private/x") is None
    assert fetcher.get("https://a.com/go") is None
    assert "https://a.com/private/x" not in asked
    assert fetcher.get("https://down.com/contact") is None  # robots.txt unreachable


def test_one_request_a_second_per_domain(monkeypatch):
    slept, clock = [], [100.0]
    monkeypatch.setattr(security.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(security.time, "sleep", slept.append)
    monkeypatch.setattr(security, "is_public_url", lambda url: False)
    fetcher = PoliteFetcher()
    fetcher._request("https://a.com/1")
    fetcher._request("https://b.com/1")
    fetcher._request("https://a.com/2")
    assert slept == [1.0]


def test_csv_cells_cannot_run_as_formulas(tmp_path):
    path = write_csv(tmp_path / "x.csv", ["a"], [{"a": '=HYPERLINK("http://x")'}])
    assert "'=HYPERLINK" in path.read_text()


def test_markdown_links_only_take_web_urls():
    assert md_link("x", "javascript:alert(1)") == "x"
    assert md_link("a](b", "https://a.com/(1)") == r"[a\](b](https://a.com/%281%29)"
