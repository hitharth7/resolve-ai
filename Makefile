PYTHON ?= .venv/bin/python

.PHONY: up test bench live frontend rag
up:
	docker compose up -d --build

test:
	$(PYTHON) -m pytest -q

bench:
	HF_HOME="$(CURDIR)/.model-cache" $(PYTHON) -m evaluation.benchmark --runs 40

live:
	$(PYTHON) -m scripts.live_check

frontend:
	cd frontend && npm run dev

rag:
	HF_HOME="$(CURDIR)/.model-cache" $(PYTHON) -m knowledge_base.index
