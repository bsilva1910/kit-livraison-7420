# Everything the project must pass, in one command: make check
#
# Python 3.14 everywhere, on the workstation of the bank as on the servers (decision of 28/09/2026). The environment is
# made by hand once, with uv, which installs the packages everywhere on this project:
#   uv sync --frozen -p 3.14 --extra web --extra dev
# It can be pointed somewhere else: make check VENV=/path/to/.venv

VENV ?= .venv

.PHONY: check style types tests help

check: style types tests
	@echo "All checks passed."

style:                     # ruff: style, imports, security, broad excepts (140 columns)
	$(VENV)/bin/ruff check .
	$(VENV)/bin/ruff format --check .

types:                     # mypy
	$(VENV)/bin/mypy

tests:                     # the whole suite with the coverage (the floor is in pyproject.toml)
	$(VENV)/bin/pytest --cov --cov-report=term-missing

help:
	@echo "make check    style, types and tests"
	@echo "make style    ruff only"
	@echo "make types    mypy only"
	@echo "make tests    the tests and the coverage"
