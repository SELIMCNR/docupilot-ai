.PHONY: install test lint api ui

install:
	python -m pip install -e ".[dev]"

test:
	pytest -q

lint:
	ruff check .

api:
	uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

ui:
	streamlit run app/streamlit_app.py
