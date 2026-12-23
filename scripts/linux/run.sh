#!/usr/bin/env bash
# One entry point on Linux (also works on macOS).
#   scripts/linux/run.sh            React UI on http://127.0.0.1:4300
#   scripts/linux/run.sh streamlit  Streamlit UI on http://localhost:8501
#   scripts/linux/run.sh docker     build and run the container
set -euo pipefail
cd "$(dirname "$0")/../.."

case "${1:-web}" in
  web) RJA_UI=react exec ./run_local.sh ;;
  streamlit) RJA_UI=streamlit exec ./run_local.sh ;;
  docker)
    docker build -t remote-job-agent .
    mkdir -p results
    env_file=()
    [ -f .env ] && env_file=(--env-file .env)
    # --user keeps the results folder owned by you.
    exec docker run --rm -p 127.0.0.1:4300:4300 --user "$(id -u):$(id -g)" \
      -v "$PWD/results:/app/results" ${env_file[@]+"${env_file[@]}"} remote-job-agent
    ;;
  *)
    echo "Usage: $0 [web|streamlit|docker]" >&2
    exit 2
    ;;
esac
