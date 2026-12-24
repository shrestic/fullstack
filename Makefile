SHELL := bash
.SHELLFLAGS := -eu -o pipefail -c
.DEFAULT_GOAL := help

COMPOSE := docker compose
BACKEND := uv run --directory backend
FRONTEND := npm --prefix frontend run
PROJECT := $(shell sed -n 's/^name: *//p' compose.yaml)
# `make init` stores the server here; HOST= / DOMAIN= on the command line win
DEPLOY_HOST := $(shell sed -n 's/^DEPLOY_HOST=//p' .env 2>/dev/null)
DEPLOY_DOMAIN := $(shell sed -n 's/^DEPLOY_DOMAIN=//p' .env 2>/dev/null)

.PHONY: help init install up dev down restart logs ps build shell psql migrate migration \
	lint format test test-unit test-integration test-e2e test-stateful \
	deploy backup restore delete-data

help: ## Show this help
	@echo "Usage: make <target> [s=<service>]   services: db, backend, frontend"
	@awk 'BEGIN {FS = ":.*## "} /^[a-z0-9-]+:.*## / {printf "  \033[36m%-17s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

## Setup
init: ## Name the project, set server IPv4/domain, write .env (NAME= HOST= DOMAIN= skip the questions)
	@scripts/init.sh

install: ## Install dependencies on this machine for tests and editors (uv, pnpm 12)
	uv sync --directory backend --locked
	pnpm --dir frontend install --frozen-lockfile

## Stack
up: ## Start everything (and migrate), or one service: make up s=backend
	$(COMPOSE) up -d --build --wait $(s)
	$(if $(s),,$(MAKE) --no-print-directory migrate)

dev: ## Start everything in the foreground with live reload; Ctrl-C stops
	$(COMPOSE) up --build --watch

down: ## Stop everything, or one service: make down s=frontend. Keeps all data
	$(COMPOSE) down $(s)

restart: ## Restart everything or s=<service>
	$(COMPOSE) restart $(s)

logs: ## Follow logs of everything or s=<service>
	$(COMPOSE) logs -f --tail 100 $(s)

ps: ## Show services and their health
	$(COMPOSE) ps

build: ## Build images, all or s=<service>
	$(COMPOSE) build $(s)

shell: ## Open a shell in a running service (default s=backend)
	$(COMPOSE) exec $(or $(s),backend) sh

psql: ## Open psql in the database
	$(COMPOSE) exec db sh -c 'psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'

migrate: ## Apply database migrations
	$(COMPOSE) run --rm backend alembic upgrade head

migration: ## Create a migration from model changes: make migration m="add due date to todos"
	@test -n "$(m)" || { echo 'usage: make migration m="what changed"' >&2; exit 1; }
	$(COMPOSE) run --rm --user "$$(id -u):$$(id -g)" -v "$(CURDIR)/backend/alembic/versions:/app/alembic/versions" \
		backend alembic revision --autogenerate -m "$(m)"

## Checks (the same commands run in CI)
lint: ## Layer 1: ruff, basedpyright, import-linter, tsc, eslint, prettier, shellcheck, actionlint
	$(BACKEND) ruff check .
	$(BACKEND) ruff format --check .
	$(BACKEND) basedpyright
	$(BACKEND) lint-imports
	$(FRONTEND) typecheck
	$(FRONTEND) lint
	$(FRONTEND) format:check
	docker run --rm -v "$(CURDIR):/repo:ro" -w /repo koalaman/shellcheck:v0.12.0 scripts/*.sh
	docker run --rm -v "$(CURDIR):/repo:ro" -w /repo rhysd/actionlint:1.7.12

format: ## Format and autofix backend and frontend code
	$(BACKEND) ruff check --fix .
	$(BACKEND) ruff format .
	$(FRONTEND) lint:fix
	$(FRONTEND) format

test-unit: ## Layer 2: unit and property tests, no database
	$(BACKEND) pytest tests/unit -q
	$(FRONTEND) test -- --coverage

test-integration: ## Layer 3: API and migrations on a real Postgres (Docker), with coverage floor
	$(BACKEND) pytest tests/unit tests/integration tests/functional -q --cov

test-e2e: ## Layer 4: Playwright through the real backend and a throwaway Postgres (Docker)
	$(FRONTEND) e2e

test-stateful: ## Layer 5: Hypothesis stateful and concurrency tests of the login limiter
	$(BACKEND) pytest tests/stateful -q

test: lint test-unit test-integration test-e2e test-stateful ## All five layers

## Server
deploy: ## Deploy HEAD: make deploy HOST=203.0.113.10 [SSH_USER=root SSH_PORT=22 SSH_KEY=file DOMAIN=example.com]
	@HOST="$${HOST:-$(DEPLOY_HOST)}" DOMAIN="$${DOMAIN:-$(DEPLOY_DOMAIN)}" scripts/deploy.sh

backup: ## Back up the database: local, or the server with HOST=<ipv4>
	@scripts/backup.sh

restore: ## Restore a backup, asks first: make restore file=backups/<file>.dump [HOST=<ipv4>]
	@scripts/restore.sh "$(file)"

delete-data: ## DELETE the local database and certificate volumes, asks first
	@read -r -p "Delete ALL local data of '$(PROJECT)' (database and certificate volumes)? Type the project name to confirm: " answer; \
		[[ $$answer == "$(PROJECT)" ]] || { echo "cancelled, nothing deleted"; exit 1; }
	$(COMPOSE) down --volumes
