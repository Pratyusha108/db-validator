.PHONY: install dev-install test test-cov lint format run

install:
	pip install .

dev-install:
	pip install -e ".[dev]"

test:
	pytest tests/ -v

test-cov:
	pytest tests/ -v --cov=db_validator --cov-report=term-missing --cov-report=html

lint:
	ruff check db_validator/ tests/
	mypy db_validator/

format:
	ruff format db_validator/ tests/

run:
	db-validate run --config example_config.yaml
