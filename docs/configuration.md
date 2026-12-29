# Configuration

Settings come from environment variables, or from `.env` in the project folder. Real environment variables win. With Docker, `compose.yaml` passes only the ports and the `LLM_` settings to the containers, and `compose.prod.yaml` passes everything.

## Required in production

The app does not start without these.

| Variable | Description |
|---|---|
| `SECRET_KEY` | At least 32 random characters. Changing it makes sign-in codes that were already sent invalid. |
| `LLM_PROVIDER` | `openai`. The stand-in must not judge real people. |
| `LLM_MODEL` | The name of the model. |

`compose.prod.yaml` also needs `DOMAIN` and `POSTGRES_PASSWORD`. It sets `ENVIRONMENT=production`, `DATABASE_URL` and `REDIS_URL` itself.

## Language model

`LLM_PROVIDER=openai` means every service with an OpenAI-compatible API that supports structured outputs.

| Variable | Default | Description |
|---|---|---|
| `LLM_API_KEY` | none | Not needed for most local servers. |
| `LLM_BASE_URL` | OpenAI | Such as `http://ollama:11434/v1`. |
| `LLM_REASONING_EFFORT` | the model's own | For models that think before they answer. `none` turns it off if the model allows that. |
| `LLM_TEMPERATURE` | the model's own | `0` gives the steadiest results. Some models refuse this setting. |
| `LLM_TIMEOUT_SECONDS` | `120` | For one request. |
| `LLM_CONCURRENCY` | `4` | Simultaneous requests from each worker process. |

[ollama.env](../docker/ollama.env) shows the settings for a local model.

## Email

| Variable | Default |
|---|---|
| `SMTP_HOST`, `SMTP_PORT` | `localhost`, `1025` |
| `SMTP_USERNAME`, `SMTP_PASSWORD` | none |
| `SMTP_STARTTLS` | `false` |
| `MAIL_FROM` | `no-reply@example.com` |

## Everything else

| Variable | Default | Description |
|---|---|---|
| `SESSION_DAYS` | `30` | How long a sign-in lasts. |
| `CODE_MINUTES` | `10` | How long a sign-in code works. |
| `WORKER_CONCURRENCY` | `4` | Simultaneous tasks in each worker process. |
| `DB_POOL_SIZE` | `10` | Database connections of each process. |
| `RATE_LIMITS` | `true` | Turn off only for load tests. |
| `LOG_LEVEL` | `INFO` | |
| `FORWARDED_ALLOW_IPS` | `127.0.0.1` | Proxies whose `X-Forwarded-For` is trusted. `compose.prod.yaml` sets it to private networks. If it is wrong, all users share one rate limit, or can avoid theirs. |
