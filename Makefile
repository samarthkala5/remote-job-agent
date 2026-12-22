PY := .venv/bin/python

.PHONY: install run test lint check
install:
	python3 -m venv .venv
	$(PY) -m pip install -q -r requirements-dev.txt
run:
	./run_local.sh
test:
	$(PY) -m pytest -q
lint:
	$(PY) -m ruff check . && $(PY) -m ruff format --check .
check: lint test
	$(PY) cli.py run-all --offline
