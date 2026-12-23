"""Print what the Python core returns for the sample data.

The Node and browser parity tests compare their own output with this, so it calls
the agents directly and not through the adapter.
"""

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agents import email_matcher, jd_matcher, lead_sourcer
from shared.io_utils import FIXTURES, load_config, load_profile

KEYS = ("title", "company", "score", "verdict", "matched_skills", "missing_skills", "flags", "parts")


def row(job):
    return {key: job[key] for key in KEYS} | {
        "location": job.get("location_text") or "",
        "action": job.get("action"),
        "contact": job.get("contact_email_or_url"),
    }


def main():
    profile, config = load_profile(), load_config()
    with tempfile.TemporaryDirectory() as out:
        leads = lead_sourcer.run(profile, config, offline=True, out=Path(out))
        mail = email_matcher.run(profile, config, offline=True, out=Path(out))
        text = (FIXTURES / "jd.txt").read_text(encoding="utf-8")
        jd = jd_matcher.run(jd_matcher.load_jd("", text), profile, config, out=Path(out))
        print(
            json.dumps(
                {
                    "leads": [row(j) for j in leads["leads"]],
                    "email": [row(j) for j in mail["matches"]],
                    "leads_csv": leads["csv"].read_bytes().decode(),
                    "email_csv": mail["csv"].read_bytes().decode(),
                    "jd": row(jd["job"]),
                    "jd_documents": [jd[k].read_bytes().decode() for k in ("fit", "linkedin", "resume")],
                }
            )
        )


if __name__ == "__main__":
    main()
