.PHONY: up down logs ps test lint health

up:
	sh scripts/up.sh

down:
	docker compose down

logs:
	docker compose logs -f --tail=100

ps:
	docker compose ps

health:
	curl -fsS http://localhost:8000/health

test:
	python -m pytest tests/backend -q
	cd src/frontend && npx tsc --noEmit && npm run test:e2e

lint:
	python -m ruff check src/backend tests scripts
