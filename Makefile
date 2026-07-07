.PHONY: help setup check-connections dbt-run dbt-test dbt-docs py-test lint ci clean

PYTHON := python
DBT := dbt
DBT_DIR := dbt

help:
	@echo "AI-SDLC Development Commands"
	@echo "============================="
	@echo "  setup              Install dependencies and configure environment"
	@echo "  check-connections  Verify Snowflake/Databricks connectivity"
	@echo "  dbt-run            Run all DBT models"
	@echo "  dbt-test           Run DBT tests"
	@echo "  dbt-compile        Compile DBT without running"
	@echo "  dbt-docs           Generate and serve DBT docs"
	@echo "  dbt-freshness      Check source freshness"
	@echo "  py-test            Run Python unit tests"
	@echo "  py-test-cov        Run tests with coverage report"
	@echo "  lint               Run all linters (sqlfluff + flake8)"
	@echo "  format             Auto-format Python (black + isort)"
	@echo "  ci                 Full local CI check"
	@echo "  clean              Remove build artifacts"

setup:
	pip install -r requirements.txt
	cp -n .env.example .env || true
	@echo "Done. Edit .env with your credentials, then copy dbt/profiles.yml.example to ~/.dbt/profiles.yml"

check-connections:
	$(PYTHON) scripts/check_connections.py

# ── DBT ──────────────────────────────────────────────────────────────────────
dbt-run:
	cd $(DBT_DIR) && $(DBT) run --profiles-dir ~/.dbt --target dev

dbt-test:
	cd $(DBT_DIR) && $(DBT) test --profiles-dir ~/.dbt --target dev

dbt-compile:
	cd $(DBT_DIR) && $(DBT) compile --profiles-dir ~/.dbt --target dev

dbt-docs:
	cd $(DBT_DIR) && $(DBT) docs generate --profiles-dir ~/.dbt && $(DBT) docs serve

dbt-freshness:
	cd $(DBT_DIR) && $(DBT) source freshness --profiles-dir ~/.dbt

dbt-seed:
	cd $(DBT_DIR) && $(DBT) seed --profiles-dir ~/.dbt --target dev

# ── Python ───────────────────────────────────────────────────────────────────
py-test:
	$(PYTHON) -m pytest python/tests/ -v

py-test-cov:
	$(PYTHON) -m pytest python/tests/ -v --cov=python --cov-report=html --cov-report=term-missing

# ── Lint ─────────────────────────────────────────────────────────────────────
lint:
	flake8 python/ workflow/ scripts/ --max-line-length=120
	sqlfluff lint dbt/models/ --dialect snowflake

lint-fix:
	sqlfluff fix dbt/models/ --dialect snowflake

format:
	black python/ workflow/ scripts/
	isort python/ workflow/ scripts/

# ── CI ───────────────────────────────────────────────────────────────────────
ci: lint py-test dbt-compile
	@echo "✓ All CI checks passed"

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	rm -rf .pytest_cache htmlcov .coverage
	rm -rf dbt/target dbt/logs
