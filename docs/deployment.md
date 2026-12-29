# Deployment

## One server

`compose.prod.yaml` runs everything on one machine: Caddy, the app, a worker, PostgreSQL and Redis. The model runs elsewhere.

1. Point your domain's DNS at the server, and open ports 80 and 443.
2. Copy `.env.example` to `.env` and fill it in.
3. Start it:

   ```bash
   docker compose -f compose.prod.yaml up --build -d
   ```

Caddy gets a certificate on first start. To deploy a new version, pull the code and run the same command. Migrations run before the new version starts, and requests fail for a few seconds while containers are replaced. The worker finishes its running tasks first, for up to two minutes. Unfinished ones run again later.

### Before real users arrive

- [ ] Run the [test set for the model](ai.md#test-results) with the model you chose.
- [ ] Read [Before using it for real](ai.md#before-using-it-for-real).
- [ ] Set up backups, and restore one to prove that it works.
- [ ] Sign in once, to test email.
- [ ] Connect the alerts below to something you read.

## Other platforms

The image runs on any container platform:

| Process | Command | Copies |
|---|---|---|
| API | the image's default, port 8000 | any number |
| Worker | `python -m app.worker` | any number |
| Migrations | `alembic upgrade head` | once per release, before the others |

The proxy in front must replace `X-Forwarded-For`, and keep `/health/` and `/metrics` private.

## Backups

```bash
docker compose -f compose.prod.yaml exec -T db pg_dump -U app -Fc app > backup.dump
```

To restore into an empty database:

```bash
docker compose -f compose.prod.yaml exec -T db pg_restore -U app -d app --clean --if-exists < backup.dump
```

Backups contain CVs, so protect them, and delete old ones: a deleted account lives on in them. Redis holds nothing that needs a backup.

## Monitoring

| Path | Purpose |
|---|---|
| `/health/live` on port 8000 | The process responds. Restart it if this fails. |
| `/health/ready` on port 8000 | The database and Redis respond. Stop sending traffic if this fails. |
| `/metrics` on port 8000, and on port 9000 of the worker | Prometheus metrics. |

Caddy does not publish these. To run Prometheus and Grafana on the same server:

```bash
docker compose -f compose.prod.yaml -f docker/monitoring/compose.yaml up --build -d
```

Grafana needs no login, so it listens on the server itself only. Open <http://localhost:3001> through an SSH tunnel: `ssh -L 3001:localhost:3001 your-server`.

[alerts.yml](../docker/monitoring/alerts.yml) defines five alerts: the app is down, requests fail, tasks are not processed, the model fails, and tasks were given up. To be notified, connect Prometheus to [Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/).

Tasks that failed for good stay in the `tasks` table, with `failed_at` and the kind of error.

## Scaling

- **API:** `docker compose -f compose.prod.yaml up -d --scale app=4`. Caddy finds new containers within a minute.
- **Evaluation:** `--scale worker=2`, or raise `WORKER_CONCURRENCY` and `LLM_CONCURRENCY`. The model is usually the limit.
- **Database:** each process uses up to `DB_POOL_SIZE` connections, and PostgreSQL allows 100 by default.

## Load testing

The commands in [test.env](../docker/test/test.env) start the production stack on your own computer with throwaway data, and measure it for about a minute. Requests per second and response times with 16 simultaneous clients, on a desktop PC (Intel i3-10105) that also ran the database and the load generator:

| Request | 1 container | 95% faster than | 4 containers | 95% faster than |
|---|---|---|---|---|
| List jobs | 265 | 91 ms | 526 | 57 ms |
| Show my account | 389 | 98 ms | 752 | 46 ms |
| Publish a job | 219 | 146 ms | 523 | 61 ms |
| List candidates | 192 | 172 ms | 401 | 85 ms |

No request failed.
