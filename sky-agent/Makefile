.PHONY: sync dev up down test lint rag-ingest docker-validate
sync:
	uv sync --frozen
dev:
	uv run --frozen uvicorn app.main:app --reload
up:
	docker compose up -d db qdrant
down:
	docker compose down
test:
	uv run --frozen pytest
lint:
	uv run --frozen ruff check app tests scripts
	uv run --frozen ruff format --check app tests scripts
rag-ingest:
	uv run --frozen python -m scripts.rag_ingest
docker-validate:
	docker compose config --quiet
	docker build --tag sky-agent:local .
