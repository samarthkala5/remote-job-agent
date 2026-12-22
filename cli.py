"""Command line for the remote job agent. Run with --help to see the commands."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from agents import email_matcher, github_auditor, jd_matcher, lead_sourcer, orchestrator, research
from shared.io_utils import load_config, load_env, load_profile
from shared.security import redact


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cli.py", description="Remote job agent. Never sends or applies.")
    sub = parser.add_subparsers(dest="command", required=True)
    offline = argparse.ArgumentParser(add_help=False)
    offline.add_argument("--offline", action="store_true", help="use sample data, no network or logins")
    sub.add_parser("research", parents=[offline], help="refresh the market numbers in the playbook")
    sub.add_parser("source-leads", parents=[offline], help="collect and score remote jobs")
    mail = sub.add_parser("scan-email", parents=[offline], help="find job mail (read-only)")
    mail.add_argument("--eml-dir", type=Path, help="read .eml files from a folder instead of a mailbox")
    mail.add_argument("--days", type=int, help="how many days back to look")
    sub.add_parser("audit-github", parents=[offline], help="score your public READMEs")
    jd = sub.add_parser("optimize-jd", help="compare one job with your profile")
    source = jd.add_mutually_exclusive_group(required=True)
    source.add_argument("--url", help="link to the job post")
    source.add_argument("--file", type=Path, help="text file with the job description, or - for stdin")
    sub.add_parser("run-all", parents=[offline], help="do everything and build job packages")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    load_env()
    profile, config = load_profile(), load_config()
    try:
        if args.command == "run-all":
            result = orchestrator.run_all(profile, config, args.offline)
            return 0 if "Leads" in result else 1
        if args.command == "source-leads":
            result = lead_sourcer.run(profile, config, args.offline)
            for name, state in result["status"].items():
                print(f"{name}: {state}")
        elif args.command == "research":
            jobs = lead_sourcer.run(profile, config, args.offline)["jobs"]
            result = research.run(jobs, config, args.offline)
        elif args.command == "scan-email":
            result = email_matcher.run(profile, config, args.offline, args.eml_dir, args.days)
        elif args.command == "audit-github":
            result = github_auditor.run(profile, config, args.offline)
        else:
            text = ""
            if args.file:
                text = sys.stdin.read() if str(args.file) == "-" else args.file.read_text("utf-8")
            result = jd_matcher.run(jd_matcher.load_jd(args.url or "", text), profile, config)
            print(f"{result['job']['score']}/100, {result['job']['verdict']}")
    except (RuntimeError, OSError) as exc:
        print(f"Error: {redact(str(exc))}", file=sys.stderr)
        return 1
    for key in ("csv", "md", "fit", "linkedin", "resume"):
        if key in result:
            print(f"Saved {result[key]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
