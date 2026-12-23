PY := .venv/bin/python

.PHONY: install run test lint check web-install web web-check desktop desktop-test docker-build docker-run all-checks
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

web-install:
	npm ci
web:
	RJA_UI=react ./run_local.sh
web-check:
	npm run build && npm run typecheck && npm test && npm run test:e2e
desktop:
	npm run desktop
desktop-test:
	npm run build && npm run test:desktop
docker-build:
	docker build -t remote-job-agent .
docker-run:
	./scripts/linux/run.sh docker
all-checks: check web-check desktop-test
