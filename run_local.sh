#!/usr/bin/env bash
# Sets up Python the first time, then opens the dashboard in your browser.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -x .venv/bin/python ]; then
  for candidate in python3.13 python3.12 python3.11 python3; do
    if command -v "$candidate" >/dev/null && "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
      PYTHON="$candidate"
      break
    fi
  done
  if [ -z "${PYTHON:-}" ]; then
    echo "Python 3.11 or newer is needed. Get it at https://www.python.org/downloads/"
    exit 1
  fi
  echo "First run: setting up. This takes a minute or two."
  "$PYTHON" -m venv .venv
fi
if [ ! -f .venv/.installed ] || [ requirements.txt -nt .venv/.installed ]; then
  .venv/bin/python -m pip install -q -r requirements.txt
  touch .venv/.installed
fi
[ -f .env ] || { cp .env.example .env && chmod 600 .env; }
exec .venv/bin/python -m streamlit run app.py "$@"
