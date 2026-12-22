"""Local dashboard. Start it with ./run_local.sh or: streamlit run app.py"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

import streamlit as st

from agents import email_matcher, github_auditor, jd_matcher, lead_sourcer, orchestrator, research
from shared.io_utils import load_config, load_env, load_profile
from shared.security import redact

st.set_page_config(page_title="Samarth Remote Job Agent", layout="wide")
load_env()
profile, config = load_profile(), load_config()
labels = {k: profile["lanes"][k]["label"] for k in config["source_roles"]}

with st.sidebar:
    st.header("Settings")
    offline = st.toggle(
        "Offline sample mode", key="offline", help="Uses made-up jobs and emails. No internet, no logins."
    )
    roles = st.multiselect("Roles", list(labels), default=list(labels), format_func=labels.get, key="roles")
    hide_skips = st.toggle("Hide jobs to skip", value=True, key="hide_skips")
    days = st.slider("Days of email to read", 1, 60, config["email"]["days"], key="days")
    st.divider()
    st.caption(
        "Email login: " + ("found in .env" if os.environ.get("IMAP_PASS") else "not set up yet")
        + "  \nGitHub token: " + ("found" if os.environ.get("GITHUB_TOKEN") else "not set, not required")
    )  # fmt: skip
config["source_roles"] = roles or list(labels)

st.title("Samarth Remote Job Agent")
st.write(
    "Finds remote jobs, scores them against your real experience and drafts the messages. "
    "It never sends, applies or posts. You do that."
)


def attempt(key: str, label: str, fn: Callable[[], dict[str, Any]]) -> None:
    """Run one agent and keep its result on screen."""
    try:
        with status, st.spinner(f"{label}..."):
            st.session_state["result"] = (key, fn())
        status.success(f"{label}: done")
    except (RuntimeError, OSError) as exc:
        st.session_state.pop("result", None)
        status.error(redact(str(exc)) or type(exc).__name__)


def downloads(result: dict[str, Any], *keys: str) -> None:
    columns = st.columns(max(len(keys), 3))
    for column, key in zip(columns, keys, strict=False):
        path: Path = result[key]
        column.download_button(
            f"Download {path.suffix[1:].upper()}" if len(keys) < 3 else f"Download {key}",
            path.read_bytes(), path.name, key=f"dl_{path.name}", width="stretch",
        )  # fmt: skip
    st.caption(f"Saved in {result[keys[0]].parent}")


def table(rows: list[dict[str, Any]], who: str = "company") -> None:
    if hide_skips:
        rows = [r for r in rows if r["verdict"] != "skip"]
    if not rows:
        st.info("Nothing to show. Try again tomorrow, or turn off 'Hide jobs to skip'.")
        return
    st.dataframe(
        [
            {
                "Score": r["score"],
                "Verdict": r.get("action") or r["verdict"],
                "Role": r["title"],
                "Company": r[who],
                "Location": r.get("location_text") or "not stated",
                "You have": ", ".join(r["matched_skills"]),
                "Missing": ", ".join(r["missing_skills"]),
                "Check first": "; ".join(f["text"] for f in r["flags"]),
                "Contact": r.get("contact_email_or_url", ""),
                "Link": r["url"] or None,
            }
            for r in rows
        ],
        column_config={
            "Link": st.column_config.LinkColumn(display_text="Open"),
            "Score": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%d"),
        },
        hide_index=True,
        width="stretch",
    )


today, one_job = st.tabs(["Daily run", "Check one job"])
status = st.container()  # messages go below the buttons, so nothing jumps
with today:
    if st.button("Run all", type="primary", key="run_all", width="stretch"):
        config["email"]["days"] = days
        attempt("run_all", "Full run", lambda: orchestrator.run_all(profile, config, offline))
    cols = st.columns(4)
    if cols[0].button("Source leads", key="leads", width="stretch"):
        attempt("leads", "Leads", lambda: lead_sourcer.run(profile, config, offline))
    if cols[1].button("Scan email", key="email", width="stretch"):
        attempt("email", "Email", lambda: email_matcher.run(profile, config, offline, days=days))
    if cols[2].button("Audit GitHub", key="github", width="stretch"):
        attempt("github", "GitHub audit", lambda: github_auditor.run(profile, config, offline))
    if cols[3].button("Research playbook", key="research", width="stretch"):

        def refresh() -> dict[str, Any]:
            jobs = lead_sourcer.run(profile, config, offline)["jobs"]
            return research.run(jobs, config, offline)

        attempt("research", "Market numbers", refresh)

with one_job:
    st.write("Paste a job description, or give a link. Pasting works on every site.")
    jd_url = st.text_input("Link to the job", key="jd_url", placeholder="https://")
    jd_text = st.text_area("Job description", key="jd_text", height=220)
    if st.button("Optimize for this job", type="primary", key="optimize"):
        if jd_url.strip() or jd_text.strip():
            attempt(
                "jd", "Fit report",
                lambda: jd_matcher.run(jd_matcher.load_jd(jd_url.strip(), jd_text), profile, config),
            )  # fmt: skip
        else:
            st.session_state.pop("result", None)
            status.warning("Paste the job text or add a link first.")

kind, result = st.session_state.get("result", (None, {}))
if kind:
    st.divider()
if kind == "leads":
    table(result["leads"])
    st.caption("Sources: " + ", ".join(f"{k} ({v})" for k, v in result["status"].items()))
    downloads(result, "csv", "md")
elif kind == "email":
    table(result["matches"])
    downloads(result, "csv", "md")
elif kind == "jd":
    for name, key in (("Fit report", "fit"), ("LinkedIn copy", "linkedin"), ("Resume notes", "resume")):
        with st.expander(name, expanded=key == "fit"):
            st.markdown(result[key].read_text(encoding="utf-8"))
    downloads(result, "fit", "linkedin", "resume")
elif kind in ("github", "research"):
    downloads(result, "md")
    st.markdown(result["md"].read_text(encoding="utf-8"))
elif kind == "run_all":
    st.markdown("\n".join(result["notes"]))
    if "Leads" in result:
        table(result["Leads"]["leads"])
    for path in result["packages"]:
        with st.expander(path.stem.removeprefix("job_package_").replace("_", ": ").replace("-", " ")):
            st.download_button("Download", path.read_bytes(), path.name, key=f"dl_{path.name}")
            st.markdown(path.read_text(encoding="utf-8"))
