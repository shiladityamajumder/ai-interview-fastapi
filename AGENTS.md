# Instructions for coding agents

FastAPI, SQLAlchemy 2 (async), PostgreSQL 18, Python 3.14. Read `docs/development.md` for conventions, `docs/architecture.md` for the reasons, and `docs/ai.md` before touching a prompt.

## Commands

```bash
uv run ruff format . && uv run ruff check --fix .
uv run mypy
uv run pytest -n auto --cov      # needs docker compose up -d db redis
```

All three must pass before a change is finished.

## Rules

- `api.py` handles HTTP, `service.py` holds behaviour, `models.py` holds tables and constraints.
- Filter by owner or company in every query, and test it with someone else's session.
- Tasks can run twice. Check the state before saving a result.
- The model never sets a score or a decision. Text from users goes into `data`, never into instructions.
- After changing a prompt, run `python -m evals.run` with a real model and report the result.
- Never log personal data, tokens or request bodies.
- Every fix gets a test that fails without it.
- Do not edit applied migrations or weaken a test to make it pass.
