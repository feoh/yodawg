# AGENTS.md

## Tools

### Python
- Use `uv` for all Python version and dependency management.
- Use `uv` to create and manage virtual environments.
- Use `uv add` / `uv remove` for dependency changes.
- Use `uv run` for Python commands, tests, scripts, and project tooling.
- Do not use system `pip`, `python -m venv`, Poetry, Pipenv, or Conda for this repository unless explicitly requested.

### Linting
- All Python code should run cleanly through the `ruff` linter.
- Run `uv run ruff check` before considering Python changes complete.
