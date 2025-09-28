# Repository Guidelines

## Project Structure & Module Organization
The CLI lives in `src/myworkflow` with Typer entrypoints under `cli/`, cross-cutting plumbing in `bootstrap.py`, and domain modules `core/`, `events/`, `integrations/`, `workflows/`. Shared task definitions live in `core/tasks/` and must be imported in `core/__init__.py` for decorator registration. Configuration samples sit in `configs/`, and developer notes reside in `docs/` (English & Chinese variants). Dependencies are tracked in `pyproject.toml` and locked with `uv.lock`.

## Build, Test, and Development Commands
Run `uv sync` to recreate the Python 3.12 virtual environment. Use `uv run myworkflow --help` or the alias `uv run mw` to explore Typer commands locally; common flows include `uv run myworkflow task list` and `uv run myworkflow interpret "echo hello" --execute`. For fast syntax checks run `uv run python -m compileall src`. Execute the test suite with `uv run pytest` once tests are added; the repo assumes `pytest` conventions.

## Coding Style & Naming Conventions
Code follows Pydantic-forward, fully type-annotated functions with 4-space indents. Prefer dataclasses for configuration bundles and keep public APIs documented with concise bilingual (EN/ZH) docstrings when touching modules that already do so. Modules and files use snake_case; classes use PascalCase; Typer commands favour dashed CLI options mapped from snake_case parameters. Keep logging via `logging.getLogger("myworkflow.*")` and route new tasks through registries exposed in `core`.

## Testing Guidelines
Add tests under `tests/` mirroring the package layout (e.g., `tests/core/test_tasks.py`). Name test functions `test_<feature>` and group behavioural scenarios with `pytest` markers if needed. Use `TaskContext` factories from `bootstrap.py` to stub integrations, and rely on fake MCP/LLM clients for deterministic assertions. Ensure CLI changes include at least one integration test or example in docs, and keep coverage sufficient to exercise new workflows end-to-end.

## Commit & Pull Request Guidelines
Adopt the existing Conventional Commit style (`feat(core): ...`, `docs(configs): ...`), allowing English or Chinese summaries but keeping verbs in the imperative. Each PR should describe motivation, list commands run, and reference related issues or docs. Provide screenshots or log excerpts when altering interactive flows. Confirm `.env` secrets are excluded from diffs, and request review from owners of the affected module.

## Configuration & Security Tips
Store secrets in `.env` only; never commit credentials. Mirror sample configuration files (`configs/*.example.json`) before editing, and document new keys in `docs/开发指南.md`. When integrating external MCP servers or LLM endpoints, prefer passing base URLs via environment variables and update bootstrap logging if additional warnings are necessary.
