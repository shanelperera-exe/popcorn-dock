.DEFAULT_GOAL := help

UV ?= uv
COMPOSE ?= docker compose
BACKEND_IMAGE ?= popcorn-dock-backend:dev

.PHONY: help install infra-up infra-down infra-status compose-check docker-build format format-check lint typecheck test check

help:
	@printf '%s\n' \
		'install        Install backend and development dependencies' \
		'infra-up       Start local PostgreSQL and Redis' \
		'infra-down     Stop local services without removing database data' \
		'infra-status   Show local service status' \
		'compose-check  Validate the Compose configuration' \
		'docker-build   Build the backend image' \
		'format         Format Python files' \
		'format-check   Check Python formatting' \
		'lint           Run Ruff lint checks' \
		'typecheck      Run strict Mypy checks' \
		'test           Run Pytest' \
		'check          Run formatting, lint, type, and test checks'

install:
	cd backend && $(UV) sync --all-groups

infra-up:
	$(COMPOSE) up -d postgres redis

infra-down:
	$(COMPOSE) down

infra-status:
	$(COMPOSE) ps

compose-check:
	$(COMPOSE) config --quiet

docker-build:
	docker build --tag $(BACKEND_IMAGE) --file backend/Dockerfile backend

format:
	cd backend && $(UV) run ruff format .

format-check:
	cd backend && $(UV) run ruff format --check .

lint:
	cd backend && $(UV) run ruff check .

typecheck:
	cd backend && $(UV) run mypy src tests

test:
	cd backend && $(UV) run pytest --cov=popcorn_dock --cov-fail-under=85
	cd backend && $(UV) run coverage report --include='src/popcorn_dock/infrastructure/security/*' --fail-under=95

check: format-check lint typecheck test