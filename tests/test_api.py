"""The adapter over real HTTP on loopback, in offline mode."""

import http.client
import json
import socket
import threading

import pytest

from agents import lead_sourcer
from api.server import make_server
from shared.io_utils import FIXTURES

TOKEN = "t" * 32
REAL_CONNECT, REAL_GETADDRINFO = socket.socket.connect, socket.getaddrinfo


@pytest.fixture
def api(tmp_path, monkeypatch):
    """A running adapter that writes to a temporary folder. Only loopback is reachable."""

    def loopback_only(real):
        def guard(*args, **kwargs):
            target = args[1] if isinstance(args[0], socket.socket) else args
            if target[0] != "127.0.0.1":
                raise OSError("network is blocked in tests")
            return real(*args, **kwargs)

        return guard

    monkeypatch.setattr(socket.socket, "connect", loopback_only(REAL_CONNECT))
    monkeypatch.setattr(socket, "getaddrinfo", loopback_only(REAL_GETADDRINFO))
    server = make_server(TOKEN, data_dir=tmp_path)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def call(method, path, body=None, token=TOKEN, raw=None):
        conn = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=60)
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        conn.request(method, path, raw if raw is not None else json.dumps(body) if body else None, headers)
        response = conn.getresponse()
        data = json.loads(response.read())
        conn.close()
        return response.status, data

    call.data = tmp_path
    yield call
    server.shutdown()
    server.server_close()


def test_health_is_open_and_the_rest_needs_the_token(api):
    assert api("GET", "/health", token="wrong") == (200, {"status": "ok"})
    assert api("GET", "/meta", token="wrong")[0] == 401
    assert api("POST", "/run", {"kind": "leads", "offline": True}, token="")[0] == 401
    status, meta = api("GET", "/meta")
    assert status == 200 and len(meta["roles"]) == 4 and meta["email_configured"] is False


def test_short_tokens_are_refused():
    with pytest.raises(ValueError):
        make_server("short")


def test_leads_match_the_core(api, profile, config, tmp_path):
    status, body = api("POST", "/run", {"kind": "leads", "offline": True})
    assert status == 200
    core = lead_sourcer.run(profile, config, offline=True, out=tmp_path / "core")
    assert [(r["company"], r["score"], r["verdict"]) for r in body["leads"]] == [
        (r["company"], r["score"], r["verdict"]) for r in core["leads"]
    ]
    top = body["leads"][0]
    assert [b["part"] for b in top["breakdown"]] == ["skills", "meaning", "experience", "title"]
    assert top["proof"] and top["contact"]["confidence"] == "high"
    assert (tmp_path / body["files"][0]["id"]).read_bytes() == core["csv"].read_bytes()


def test_run_all_email_and_history(api):
    status, body = api("POST", "/run", {"kind": "run_all", "offline": True})
    assert status == 200 and len(body["packages"]) == 5 and "did not finish" not in "".join(body["notes"])
    status, mail = api("POST", "/run", {"kind": "email", "offline": True, "days": 7})
    assert status == 200 and mail["scanned"] == 3 and len(mail["leads"]) == 3
    files = api("GET", "/history")[1]["files"]
    assert len(files) >= 10 and all(f["sample"] for f in files)
    status, one = api("GET", f"/history/file?id={body['packages'][0]['id']}")
    assert status == 200 and "Email draft (not sent)" in one["content"]


def test_saved_csv_is_returned_unchanged(api):
    ref = api("POST", "/run", {"kind": "leads", "offline": True})[1]["files"][0]
    content = api("GET", f"/history/file?id={ref['id']}")[1]["content"]
    assert content.encode() == (api.data / ref["id"]).read_bytes() and "\r\n" in content


@pytest.mark.parametrize("kind", ["github", "research"])
def test_documents(api, kind):
    status, body = api("POST", "/run", {"kind": kind, "offline": True})
    assert status == 200 and body["document"].startswith("# ")


def test_history_reads_only_listed_files(api):
    (api.data / "secret.txt").write_text("no")
    for name in ("secret.txt", "../secret.txt", "out/../secret.txt", "/etc/passwd", ""):
        assert api("GET", f"/history/file?id={name}")[0] == 404


def test_jd(api):
    status, body = api("POST", "/jd", {"text": (FIXTURES / "jd.txt").read_text()})
    assert status == 200 and body["job"]["company"] == "Sample Supply Co"
    assert [d["label"] for d in body["documents"]] == ["Fit report", "LinkedIn copy", "Resume notes"]
    assert api("POST", "/jd", {})[0] == 400


def test_bad_requests_get_short_errors(api):
    assert api("POST", "/run", {"kind": "nope", "offline": True})[0] == 400
    assert api("POST", "/run", {"kind": "leads", "offline": True, "roles": ["x"]})[0] == 400
    assert api("POST", "/run", {"kind": "email", "offline": True, "days": 999})[0] == 400
    assert api("POST", "/run", raw="{bad")[0] == 400
    assert api("POST", "/run", raw="[1]")[0] == 400
    assert api("POST", "/run", raw="x" * 300_000)[0] == 413
    assert api("GET", "/nope")[0] == 404
    status, body = api("POST", "/run", {"kind": "email", "offline": False})
    assert status == 422 and "IMAP_HOST" in body["error"]


def test_unexpected_errors_do_not_leak(api, monkeypatch):
    def boom(*a, **k):
        raise KeyError("/private/path and me@example.com")

    monkeypatch.setattr(lead_sourcer, "run", boom)
    status, body = api("POST", "/run", {"kind": "leads", "offline": True})
    assert (status, body) == (500, {"error": "The agent failed (KeyError)."})


def test_tracker(api):
    status, added = api("POST", "/tracker/add", {"offline": True, "values": {"company": "A", "role": "B"}})
    assert status == 200
    row_id = added["row"]["id"]
    assert api("GET", "/tracker?offline=true")[1]["rows"][0]["company"] == "A"
    assert api("GET", "/tracker?offline=false")[1]["rows"] == []
    change = {"offline": True, "id": row_id, "values": {"status": "applied"}}
    assert api("POST", "/tracker/update", change)[1]["row"]["status"] == "applied"
    export = api("GET", "/tracker/export?offline=true")[1]
    assert export["filename"] == "tracker_offline.csv" and "applied" in export["content"]
    assert api("GET", "/tracker/export?offline=false")[1]["content"].startswith("ID,Date,Company")
    assert api("POST", "/tracker/delete", {"offline": True, "id": row_id})[0] == 200
    assert api("POST", "/tracker/delete", {"offline": True, "id": row_id})[0] == 404


def test_profile_leaves_out_contact_details(api, profile):
    text = json.dumps(api("GET", "/profile")[1])
    assert profile["email"] not in text and "availability.full_time_from" in text
