.PHONY: init test test-pandas precommit tox build docs

init:
	uv sync --locked
	uv run pre-commit install

test:
	uv run pytest ./tests

# Test each supported version of pandas, without changing the project's environment
test-pandas:
	uv run --isolated --group pandas2 pytest ./tests
	uv run --isolated --group pandas30 pytest ./tests
	uv run --isolated --group pandas31 pytest ./tests

precommit:
	uv run pre-commit run --all-files

tox:
	uv run tox

build:
	uv build

docs:
	uv run --group docs $(MAKE) -C docs html
