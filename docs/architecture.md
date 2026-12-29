# Architecture

An interview moves through these states. The database refuses any other.

```mermaid
stateDiagram-v2
    [*] --> preparing: candidate applies
    preparing --> ready: questions written
    ready --> in_progress: candidate starts the clock
    in_progress --> evaluating: last answer, or time is up
    evaluating --> completed: all answers checked
    preparing --> failed: gave up after 5 attempts
    evaluating --> failed: gave up after 5 attempts
    failed --> preparing: recruiter retries
    failed --> evaluating: recruiter retries
```

Each part of `app/` has the same files: `models.py` for the database, `service.py` for behaviour, and `api.py` for HTTP. Services do not know about HTTP, so the worker uses them too.

## Decisions

### Background tasks live in PostgreSQL

[queue.py](../app/queue.py) is about 150 lines. A task is saved in the same transaction as the change that needs it, so neither exists without the other. With a separate broker such as Celery with Redis, a crash between the two loses the task.

Workers claim tasks with `FOR UPDATE SKIP LOCKED`. Claiming moves the due time 11 minutes ahead, and a task may take 10. If a worker dies, its task simply becomes due again.

The cost: a task can run twice, so each one checks what is already done. Idle workers look for work once a second. This suits thousands of interviews a day, not thousands of tasks per second.

### No database transaction while the model works

An answer from the model can take a minute. Holding a connection for that long would use up the pool. Tasks read, close the transaction, ask the model, and save the result in a new one, but only if the state is still the same.

### Sign-in by email code, with sessions in the database

There are no passwords to steal, forget or reset. Codes last 10 minutes, allow 5 guesses, and are stored only as a keyed hash.

A session is a random token, stored as a hash and looked up on each request. JWTs would save that lookup, but could not be revoked at once. Here, signing out works immediately.

### CV files in the database

Deleting an account then deletes every trace of the person in one transaction. Files are at most 5 MB. With hundreds of thousands of CVs, object storage would be cheaper, and deleting would need more care.

### A web page without a framework

It is one JavaScript file without a build step, which is enough for eight views. It inserts everything from the server as text, and a strict Content Security Policy blocks inline scripts.

## Security

| Risk | Protection |
|---|---|
| Guessing sign-in codes | 5 guesses for each code, counted under a lock. 5 codes an hour for each address. |
| Stolen database | Codes and session tokens are stored as hashes. |
| Seeing other people's data | Every query filters by owner or company. Other people's data answers 404, as if it did not exist. |
| Hostile CV files | Checked by content, read in a separate process with 30 seconds and 1 GB of memory. |
| Seeing the expected points | Candidates get one question at a time, without points or scores. |
| Forged client addresses | `X-Forwarded-For` is trusted only from private networks, and Caddy replaces it. |
| Private data in logs | No request bodies, no text from users, no local variables in tracebacks. |

## Known limits

- One recruiter for each company. Teams would need invitations and roles.
- Nothing proves who writes the answers, or that they do so without help.
- A sign-in token is kept in `sessionStorage`. A script injected into the page could read it, which the Content Security Policy should prevent.
- Without Redis, the API answers 503 until it is back.
- Questions are written for each candidate, so two people do not get the same ones. Scores are comparable only roughly.
