"""Secret scanning, log redaction and polite, safe web requests."""

from __future__ import annotations

import ipaddress
import re
import socket
import subprocess
import sys
import threading
import time
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

import requests

USER_AGENT = "remote-job-agent/1.0"
MAX_BYTES = 2_000_000
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")

SECRET_PATTERNS = {
    "GitHub token": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"),
    "AWS key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "API key": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    "Google key": re.compile(r"\bAIza[0-9A-Za-z_-]{35}"),
    "Slack token": re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    # Same line only, and a plain value: `token = token.strip()` is code, not a secret.
    "password": re.compile(
        r"""(?im)^[ \t]*["']?(?:\w*(?:PASS(?:WORD)?|SECRET|TOKEN|API_KEY))["']?[ \t]*[=:][ \t]*"""
        r"""["']?(?!os\.|env|\$|\{|None|str\b|string\b|\[)[^\s"'#()]{6,}(?=[\s"',]|$)"""
    ),
    "Gmail app password": re.compile(r"(?<![a-z] )\b(?:[a-z]{4} ){3}[a-z]{4}\b(?=\s*[\"'\n])"),
}
_BLOCKED_FILES = re.compile(
    r"(^|/)(\.env(?!\.example$)(\..*)?|secrets\.toml)$|\.log$|^data/email/(?!\.gitkeep$)"
    r"|^data/leads/(?!\.gitkeep$)|^data/tracker|(?<!tests/fixtures/eml/)(?<=/)[^/]+\.mbox$"
)


def redact(text: str) -> str:
    """Hide email addresses and anything that looks like a secret before printing."""
    for pattern in SECRET_PATTERNS.values():
        text = pattern.sub("[hidden]", text)
    return _EMAIL.sub("[email]", text)


def scan_text(text: str) -> list[str]:
    """Names of the secret types found. Never returns the secret itself."""
    return [name for name, pattern in SECRET_PATTERNS.items() if pattern.search(text)]


def scan_staged() -> list[str]:
    """Check every staged file. Returns problems as 'path: what was found'."""

    def git(*args: str) -> str:
        return subprocess.run(
            ["git", *args], capture_output=True, text=True, errors="replace", check=True
        ).stdout

    problems = []
    for path in git("diff", "--cached", "--name-only", "--diff-filter=ACMR").splitlines():
        if _BLOCKED_FILES.search(path):
            problems.append(f"{path}: this file must not be committed")
        problems += [f"{path}: looks like a {hit}" for hit in scan_text(git("show", f":{path}"))]
    return problems


def strip_tracking(url: str) -> str:
    """Drop the query and fragment. Job-alert links can carry login tokens there."""
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))


def is_public_url(url: str) -> bool:
    """True only for http(s) hosts that resolve to public addresses."""
    try:
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            return False
        infos = socket.getaddrinfo(parts.hostname, parts.port or 443, proto=socket.IPPROTO_TCP)
        return bool(infos) and all(ipaddress.ip_address(i[4][0]).is_global for i in infos)
    except (OSError, ValueError):
        return False


class PoliteFetcher:
    """GET pages with robots.txt checks and at most one request a second per domain."""

    def __init__(self, delay: float = 1.0, timeout: float = 10.0) -> None:
        self.delay, self.timeout = delay, timeout
        self._robots: dict[str, RobotFileParser] = {}
        self._last: dict[str, float] = {}
        self._locks: dict[str, threading.Lock] = {}
        self._guard = threading.Lock()

    def _request(self, url: str) -> requests.Response | None:
        host = urlsplit(url).netloc
        with self._guard:
            lock = self._locks.setdefault(host, threading.Lock())
        with lock:
            wait = self._last.get(host, 0) + self.delay - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            try:
                if not is_public_url(url):
                    return None
                resp = requests.get(
                    url,
                    headers={"User-Agent": USER_AGENT},
                    timeout=self.timeout,
                    allow_redirects=False,
                    stream=True,
                )
                resp._content = resp.raw.read(MAX_BYTES, decode_content=True)
                return resp
            except (requests.RequestException, OSError, ValueError):
                return None
            except Exception:  # urllib3 errors while reading the body
                return None
            finally:
                self._last[host] = time.monotonic()

    def allowed(self, url: str) -> bool:
        parts = urlsplit(url)
        base = f"{parts.scheme}://{parts.netloc}"
        if base not in self._robots:
            rules, target = RobotFileParser(), f"{base}/robots.txt"
            resp = self._request(target)
            for _ in range(3):
                if resp is None or resp.status_code not in (301, 302, 303, 307, 308):
                    break
                target = urljoin(target, resp.headers.get("location", ""))
                resp = self._request(target)
            if resp is not None and resp.status_code == 200:
                rules.parse(resp.text.splitlines())
            elif resp is not None and 400 <= resp.status_code < 500:
                rules.parse([])  # no robots.txt: no rules
            else:
                rules.parse(["User-agent: *", "Disallow: /"])  # unreachable: stay out
            self._robots[base] = rules
        return self._robots[base].can_fetch(USER_AGENT, url)

    def get(self, url: str) -> tuple[str, str] | None:
        """Return (final_url, text), or None if blocked, missing or not text."""
        for _ in range(4):
            if not self.allowed(url):
                return None
            resp = self._request(url)
            if resp is None:
                return None
            if resp.status_code in (301, 302, 303, 307, 308):
                url = urljoin(url, resp.headers.get("location", ""))
                continue
            if resp.status_code != 200 or "text" not in resp.headers.get("content-type", ""):
                return None
            return url, resp.text
        return None


if __name__ == "__main__":
    found = scan_staged()
    for line in found:
        print(line, file=sys.stderr)
    print("Secret scan: " + (f"{len(found)} problem(s), do not commit" if found else "clean"))
    raise SystemExit(1 if found else 0)
