.PHONY: check run

check:
	.venv/bin/ruff format --check .
	.venv/bin/ruff check .
	.venv/bin/mypy

run: check
	.venv/bin/python run.py
