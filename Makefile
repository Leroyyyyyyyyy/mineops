PYTHON ?= .venv/bin/python

.PHONY: setup demo test lint full down

setup:
	/Users/dld/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3 -m venv .venv
	$(PYTHON) -m pip install --upgrade pip
	$(PYTHON) -m pip install -e ".[dev]"

demo:
	MINEOPS_PROFILE=demo $(PYTHON) -m uvicorn mineops.api:app --reload

test:
	$(PYTHON) -m pytest

lint:
	$(PYTHON) -m ruff check .

full:
	docker compose up --build

down:
	docker compose down
