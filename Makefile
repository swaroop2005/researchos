.PHONY: up down seed test lint web-build

up:
	docker compose up --build

down:
	docker compose down

seed:
	docker compose run --rm api python -m server.seed

test:
	pytest

lint:
	ruff check server tests

web-build:
	cd apps/web && npm run build
