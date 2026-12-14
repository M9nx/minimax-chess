.PHONY: test perft lint play data

test:
	pytest

perft:
	pytest -m perft

lint:
	ruff check .

play:
	python main.py

data:
	python scripts/fetch_test_data.py
