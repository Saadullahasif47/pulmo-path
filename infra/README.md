# infra

Local and deployment infrastructure (Master Plan Section 9). Coolify configuration, backups and
monitoring are added when deployment starts (Stage 6).

## Local development (Step 0.12)

`docker-compose.yml` runs three services for local development only (no real patient data). Every
port binds to `127.0.0.1`, so nothing is reachable from the network. Images are pinned by digest.

| Service | Image | Port | Purpose |
| --- | --- | --- | --- |
| `postgres` | `postgis/postgis:16-3.6` | 5432 | Main database (PostgreSQL 16 + PostGIS) |
| `postgres-research` | `postgis/postgis:16-3.6` | 5433 | Separate research database (schema design SD-1) |
| `redis` | `redis:7.4.12-alpine` | 6379 | Cache and Celery broker (password required) |

```bash
cp infra/.env.example infra/.env   # then replace every password with your own
docker compose -f infra/docker-compose.yml --env-file infra/.env up -d --wait
```

`infra/.env` is git-ignored. CI starts the same stack with fresh random passwords on every run and
runs the `api-integration` tests against it.

## API image (Section 15.4 item 10)

`services/api/Dockerfile` builds the main API from the committed `uv.lock` (no development
tools), on base images pinned by digest, running as an unprivileged user. Build it from the
repository root; `.dockerignore` lets only the API's files into the build:

```bash
docker build -f services/api/Dockerfile -t lungguard-api .
```

CI's `api-docker` job builds it on every pull request and smoke-tests it (DEC-02). No server is
hosted yet; a staging server is chosen before gate G5.
