# Development

With `docker compose up` running:

```bash
docker compose exec app pytest -n auto                     # tests
docker compose exec app python -m app.seed                 # demo data
docker compose exec app alembic revision --autogenerate -m "Add something"
docker compose exec app alembic upgrade head
docker compose restart worker                              # after changing a task
docker compose down -v                                     # delete all data
```

The API reloads when you save. After changing dependencies, run `docker compose up --build`.

### If a port is already in use

Choose other ports in a file named `.env`:

```ini
APP_PORT=8001
DB_PORT=5433
REDIS_PORT=6380
MAIL_PORT=8026
```

If you run Python outside Docker, also point it at the new ports:

```ini
DATABASE_URL=postgresql+asyncpg://app:app@localhost:5433/app
REDIS_URL=redis://localhost:6380/0
```

### Monitoring

```bash
docker compose -f compose.yaml -f docker/monitoring/compose.yaml up --build
```

Grafana is at <http://localhost:3001> and Prometheus at <http://localhost:9090>. Change the ports with `GRAFANA_PORT` and `PROMETHEUS_PORT`.

### Without Docker for the app

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), which also installs Python 3.14 if you do not have it.

```bash
docker compose up -d db redis
uv sync
uv run alembic upgrade head
uv run uvicorn --factory app.main:create_app --reload
uv run python -m app.worker        # second terminal
```

### Before you commit

```bash
uv run ruff format . && uv run ruff check --fix .
uv run mypy
uv run pytest -n auto --cov
```

`uv run pre-commit install` runs formatting and linting on every commit.

## Conventions

- **Filter by owner in the query.** Other people's data then gives 404, not 403.
- **Raise `Problem`** for expected failures. It becomes the standard error format, and its `code` must stay the same.
- **Put rules in database constraints** when the data must never break them.
- **Pass ids to tasks**, call `enqueue` before the commit, and check what is already done.
- **Never keep a transaction open** while waiting for the model, email or a file.
- **Log ids, not personal data.** That includes messages of unexpected errors.

## Tests

| Where | What | When |
|---|---|---|
| `tests/` | The code, with a stand-in for the model | Every push |
| `docker/test/smoke.py` | The production stack, from outside | Every push |
| `docker/test/load.js` | Speed. The commands are in `docker/test/test.env` | By hand |
| `evals/` | The judgement of a real model, see [How the AI is used](ai.md#test-results) | After changing a prompt or the model |

Each test process gets its own database. Background tasks run when a test calls `run_tasks()`. More generated input for the API: `FUZZ_EXAMPLES=200 pytest tests/test_schema.py`.
