.PHONY: help db-up db-down backend-install backend frontend-install frontend test seed-pdfs eval

PY := python3
VENV := backend/.venv
BIN := $(VENV)/bin

help:
	@echo "Bilim AI — common commands"
	@echo ""
	@echo "  make db-up            Start PostgreSQL + pgvector (Docker)"
	@echo "  make db-down          Stop the database"
	@echo "  make backend-install  Create venv and install backend deps"
	@echo "  make backend          Run FastAPI on http://localhost:8000"
	@echo "  make frontend-install Install frontend deps"
	@echo "  make frontend         Run Vite on http://localhost:5173"
	@echo "  make test             Run backend test suite"
	@echo "  make seed-pdfs        Generate sample PDFs into eval/sample_pdfs"
	@echo "  make eval             Run retrieval evaluation (needs indexed docs)"

db-up:
	docker compose up -d db

db-down:
	docker compose down

backend-install:
	$(PY) -m venv $(VENV)
	$(BIN)/pip install --upgrade pip
	$(BIN)/pip install -r backend/requirements.txt -r backend/requirements-dev.txt

backend:
	cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000

frontend-install:
	cd frontend && npm install

frontend:
	cd frontend && npm run dev

test:
	cd backend && .venv/bin/pytest -q

seed-pdfs:
	cd backend && .venv/bin/python scripts/make_sample_pdfs.py

eval:
	cd backend && .venv/bin/python scripts/evaluate_retrieval.py
