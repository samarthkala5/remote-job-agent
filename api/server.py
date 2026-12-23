"""Local HTTP adapter for the React UI and the desktop shell.

Thin on purpose: each route calls a function in agents/ or shared/ the same way
app.py does and returns the result. No scoring or filtering happens here.

It listens on 127.0.0.1 only and needs a bearer token (RJA_API_TOKEN). The BFF
and the desktop shell start it for you. It prints {"port": N} once it is ready.
"""

from __future__ import annotations

import hmac
import json
import os
import sys
import threading
import traceback
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlsplit

from agents import email_matcher, github_auditor, jd_matcher, lead_sourcer, orchestrator, research
from api import views
from shared import tracker
from shared.io_utils import DATA, load_config, load_env, load_profile
from shared.security import redact

MAX_BODY = 256 * 1024
MAX_JD_TEXT = 100_000
KINDS = ("run_all", "leads", "email", "github", "research")


class Service:
    """The operations, apart from HTTP so they can be tested directly."""

    def __init__(self, data_dir: Path | None = None) -> None:
        self.data = data_dir or DATA
        self.lock = threading.Lock()  # one writer at a time

    def meta(self, _: dict[str, Any]) -> dict[str, Any]:
        profile, config = load_profile(), load_config()
        return {
            "roles": [{"id": k, "label": profile["lanes"][k]["label"]} for k in config["source_roles"]],
            "default_days": config["email"]["days"],
            "email_configured": bool(os.environ.get("IMAP_PASS")),
            "github_token_configured": bool(os.environ.get("GITHUB_TOKEN")),
            "tracker_statuses": tracker.STATUSES,
        }

    def profile(self, _: dict[str, Any]) -> dict[str, Any]:
        return views.profile_summary(load_profile())

    def run(self, body: dict[str, Any]) -> dict[str, Any]:
        profile, config = load_profile(), load_config()
        kind, offline = body.get("kind"), body.get("offline")
        if kind not in KINDS or not isinstance(offline, bool):
            raise ValueError("Say what to run and whether it is offline.")
        roles = body.get("roles") or list(config["source_roles"])
        if not isinstance(roles, list) or not set(roles) <= set(config["source_roles"]):
            raise ValueError("Unknown role.")
        days = body.get("days") or config["email"]["days"]
        if not isinstance(days, int) or not 1 <= days <= 60:
            raise ValueError("Days must be between 1 and 60.")
        config["source_roles"] = roles

        base = self.data
        offline_out = base / "out" if offline else None
        out: dict[str, Any] = {"kind": kind, "offline": offline, "leads": [], "sources": {}, "notes": []}
        out |= {"files": [], "packages": [], "document": None, "scanned": None}

        def refs(*paths: Path) -> list[dict[str, Any]]:
            return [views.file_ref(p, base) for p in paths if p.is_relative_to(base)]

        with self.lock:
            if kind == "run_all":
                config["email"]["days"] = days
                result = orchestrator.run_all(profile, config, offline, out=base, log=lambda _: None)
                out["notes"] = result["notes"]
                if "Leads" in result:
                    out["leads"] = [views.lead(j, profile) for j in result["Leads"]["leads"]]
                    out["sources"] = result["Leads"]["status"]
                out["packages"] = refs(*result["packages"])
                out["files"] = refs(result["summary"])
            elif kind == "leads":
                result = lead_sourcer.run(profile, config, offline, base / "leads")
                out["leads"] = [views.lead(j, profile) for j in result["leads"]]
                out["sources"] = result["status"]
                out["files"] = refs(result["csv"], result["md"])
            elif kind == "email":
                result = email_matcher.run(profile, config, offline, days=days, out=base / "email")
                out["leads"] = [views.lead(j, profile) for j in result["matches"]]
                out["scanned"] = result["scanned"]
                out["files"] = refs(result["csv"], result["md"])
            else:
                if kind == "github":
                    result = github_auditor.run(profile, config, offline, offline_out)
                else:
                    jobs = lead_sourcer.run(profile, config, offline, base / "leads")["jobs"]
                    result = research.run(jobs, config, offline, offline_out)
                out["files"] = refs(result["md"])
                out["document"] = result["md"].read_text(encoding="utf-8")
        return out

    def jd(self, body: dict[str, Any]) -> dict[str, Any]:
        url, text = body.get("url") or "", body.get("text") or ""
        if not isinstance(url, str) or not isinstance(text, str) or len(text) > MAX_JD_TEXT:
            raise ValueError("The job text is too long or not text.")
        url = url.strip()
        if not url and not text.strip():
            raise ValueError("Paste the job text or add a link first.")
        profile, config = load_profile(), load_config()
        with self.lock:
            result = jd_matcher.run(jd_matcher.load_jd(url, text), profile, config, out=self.data / "out")
        documents = [
            {
                "label": label,
                "file": views.file_ref(result[key], self.data),
                "content": result[key].read_text(encoding="utf-8"),
            }
            for label, key in (
                ("Fit report", "fit"),
                ("LinkedIn copy", "linkedin"),
                ("Resume notes", "resume"),
            )
        ]
        return {"job": views.lead(result["job"], profile), "documents": documents}

    def history(self, _: dict[str, Any]) -> dict[str, Any]:
        return {"files": views.history(self.data)}

    def file(self, query: dict[str, Any]) -> dict[str, Any]:
        for ref in views.history(self.data):  # only listed files can be read
            if ref["id"] == query.get("id"):
                # Bytes, not text mode, so a downloaded CSV keeps its line endings.
                return {**ref, "content": (self.data / ref["id"]).read_bytes().decode("utf-8", "replace")}
        raise tracker.NotFound("No saved result has that name.")

    # Sample runs keep their own tracker, so made-up jobs never mix with real ones.
    def _tracker_path(self, body: dict[str, Any]) -> Path:
        offline = body.get("offline")
        if offline not in (True, False, "true", "false"):
            raise ValueError("Say whether this is the sample tracker.")
        return self.data / ("tracker_offline.csv" if offline in (True, "true") else "tracker.csv")

    @staticmethod
    def _values(body: dict[str, Any]) -> dict[str, str]:
        values = body.get("values")
        if not isinstance(values, dict) or not all(isinstance(v, str) for v in values.values()):
            raise ValueError("Tracker values must be text.")
        return values

    def tracker_list(self, query: dict[str, Any]) -> dict[str, Any]:
        return {"rows": tracker.load(self._tracker_path(query))}

    def tracker_add(self, body: dict[str, Any]) -> dict[str, Any]:
        with self.lock:
            return {"row": tracker.add(self._tracker_path(body), self._values(body))}

    def tracker_update(self, body: dict[str, Any]) -> dict[str, Any]:
        with self.lock:
            return {"row": tracker.update(self._tracker_path(body), str(body.get("id")), self._values(body))}

    def tracker_delete(self, body: dict[str, Any]) -> dict[str, Any]:
        with self.lock:
            tracker.remove(self._tracker_path(body), str(body.get("id")))
        return {"deleted": True}

    def tracker_csv(self, query: dict[str, Any]) -> dict[str, Any]:
        path = self._tracker_path(query)
        if path.exists():
            content = path.read_bytes().decode("utf-8-sig")
        else:
            content = ",".join(f'"{h}"' if "," in h else h for h in tracker.FIELDS.values()) + "\r\n"
        return {"filename": path.name, "content": content}

    def routes(self) -> dict[tuple[str, str], Callable[[dict[str, Any]], dict[str, Any]]]:
        return {
            ("GET", "/meta"): self.meta,
            ("GET", "/profile"): self.profile,
            ("POST", "/run"): self.run,
            ("POST", "/jd"): self.jd,
            ("GET", "/history"): self.history,
            ("GET", "/history/file"): self.file,
            ("GET", "/tracker"): self.tracker_list,
            ("POST", "/tracker/add"): self.tracker_add,
            ("POST", "/tracker/update"): self.tracker_update,
            ("POST", "/tracker/delete"): self.tracker_delete,
            ("GET", "/tracker/export"): self.tracker_csv,
        }


def make_server(token: str, port: int = 0, data_dir: Path | None = None) -> ThreadingHTTPServer:
    if len(token) < 16:
        raise ValueError("RJA_API_TOKEN must be at least 16 characters.")
    routes = Service(data_dir).routes()
    expected = f"Bearer {token}".encode()

    class Handler(BaseHTTPRequestHandler):
        server_version = "remote-job-agent"
        sys_version = ""
        timeout = 30  # a stalled client cannot hold a thread for ever

        def log_message(self, *args: Any) -> None:  # keep job data and names out of logs
            pass

        def reply(self, status: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload, default=str).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def handle_request(self) -> None:
            parts = urlsplit(self.path)
            if self.command == "GET" and parts.path == "/health":
                return self.reply(200, {"status": "ok"})
            if not hmac.compare_digest(self.headers.get("Authorization", "").encode(), expected):
                return self.reply(401, {"error": "Not allowed."})
            operation = routes.get((self.command, parts.path))
            if operation is None:
                return self.reply(404, {"error": "No such operation."})
            try:
                if self.command == "GET":
                    data: Any = dict(parse_qsl(parts.query))
                else:
                    length = int(self.headers.get("Content-Length") or 0)
                    if not 0 <= length <= MAX_BODY:
                        return self.reply(413, {"error": "That request is too large."})
                    data = json.loads(self.rfile.read(length) or b"{}")
                    if not isinstance(data, dict):
                        raise ValueError("The request must be a JSON object.")
                self.reply(200, operation(data))
            except tracker.NotFound as exc:
                self.reply(404, {"error": str(exc)})
            except json.JSONDecodeError:
                self.reply(400, {"error": "The request is not valid JSON."})
            except ValueError as exc:
                self.reply(400, {"error": redact(str(exc))})
            except RuntimeError as exc:  # the agents raise these with messages meant for people
                self.reply(422, {"error": redact(str(exc))})
            except Exception as exc:
                if os.environ.get("RJA_DEBUG"):
                    traceback.print_exc()
                self.reply(500, {"error": f"The agent failed ({type(exc).__name__})."})

        do_GET = do_POST = handle_request

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    return server


def main() -> int:
    load_env()
    data_dir = os.environ.get("RJA_DATA_DIR")
    try:
        server = make_server(
            os.environ.get("RJA_API_TOKEN", ""),
            int(os.environ.get("RJA_API_PORT") or 0),
            Path(data_dir).resolve() if data_dir else None,
        )
    except (ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"port": server.server_address[1]}), flush=True)
    sys.stdout = sys.stderr  # nothing else may fill the parent's pipe
    if os.environ.get("RJA_EXIT_WITH_PARENT"):
        threading.Thread(target=lambda: (sys.stdin.read(), server.shutdown()), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
