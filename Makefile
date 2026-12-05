.PHONY: run test lint format typecheck

# Build the API image, start it, and execute the bundled sample bond-pricing request.
run:
	timeout 180s bash scripts/run_sample.sh

test:
	pytest -q

lint:
	ruff check src/bondforge tests

format:
	ruff format --check src/bondforge tests

typecheck:
	mypy --strict src/bondforge
	mypy --config-file mypy-api.ini src/bondforge/api
