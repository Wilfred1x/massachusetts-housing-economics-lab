.PHONY: install pipeline test lint web-install web-test web-build all

install:
	python -m pip install -e ".[dev]"

pipeline:
	python -m scripts.run_pipeline

test:
	python -m pytest

lint:
	python -m ruff check scripts tests

web-install:
	cd web-react && npm install

web-test:
	cd web-react && npm test

web-build:
	cd web-react && npm run build

publications:
	python -m paper.publications.build_publications

all: pipeline publications test lint web-test web-build
