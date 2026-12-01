# Setora development commands. Run `make help` for the list.
#
# The long-running pieces (chain, api, web) each hold a terminal, so start them in
# separate terminals in this order: make chain, make deploy, make api, make web.
# Every target is a thin wrapper; README.md shows the same commands without make.

ifeq ($(OS),Windows_NT)
  PY := $(CURDIR)/.venv/Scripts/python.exe
else
  PY := $(CURDIR)/.venv/bin/python
endif
PYTHON ?= python3

.DEFAULT_GOAL := help
.PHONY: help setup env venv install db db-down chain deploy migrate seed reseed api web \
        test test-backend test-chain test-web typecheck build train

help: ## List the targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  %-14s %s\n", $$1, $$2}'

# --------------------------------------------------------------------------- one-time setup
setup: env install db ## Everything that only needs doing once: .env, dependencies, database

env: ## Write .env with a random JWT secret and demo password (keeps an existing .env)
	$(PYTHON) scripts/setup_env.py

venv:
	$(PYTHON) -m venv .venv

install: venv ## Install Python and Node dependencies
	$(PY) -m pip install -r backend/requirements.txt
	cd blockchain && npm ci
	cd frontend && npm ci

db: ## Start PostgreSQL 16 in Docker (creates setora and setora_test)
	docker compose up -d --wait

db-down: ## Stop PostgreSQL (data is kept; `docker compose down -v` deletes it)
	docker compose down

# --------------------------------------------------------------------------- running
chain: ## Terminal A: local Hardhat chain on :8545 (starts empty every time)
	cd blockchain && npx hardhat node

deploy: ## Deploy LoanAuditRegistry to the running chain
	cd blockchain && npm run deploy

migrate: ## Apply database migrations
	cd backend && $(PY) -m alembic upgrade head

seed: migrate ## Load the demo accounts and loans
	cd backend && $(PY) -m scripts.seed

reseed: migrate ## Wipe and reload the demo data (after restarting the chain)
	cd backend && $(PY) -m scripts.seed --reset

api: ## Terminal B: FastAPI on :8000 (start after deploy; docs at /api/docs)
	cd backend && $(PY) -m uvicorn app.main:app --host 127.0.0.1 --port 8000

web: ## Terminal C: Next.js dev server on :3000
	cd frontend && npm run dev

# --------------------------------------------------------------------------- checks
test: test-backend test-chain test-web ## Run every test suite

test-backend: ## Pytest against setora_test (the 2 chain tests need `make chain deploy`)
	cd backend && $(PY) -m pytest

test-chain: ## Hardhat contract tests
	cd blockchain && npx hardhat test

test-web: typecheck ## Frontend typecheck and vitest unit tests
	cd frontend && npm test

typecheck:
	cd frontend && npm run typecheck

build: ## Production build of the frontend
	cd frontend && npm run build

train: ## Retrain the risk model from ml/data/raw/loan.csv (rewrites ml/artifacts/)
	$(PY) ml/train.py
