.PHONY: check test ci run

check:
	.venv/bin/ruff format --check .
	.venv/bin/ruff check .
	.venv/bin/mypy

test:
	.venv/bin/pytest

ci: check test

run: check
	.venv/bin/python run.py
