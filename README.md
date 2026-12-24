# fullstack

A small fullstack template: a FastAPI backend and a React frontend in one repo, run by one Docker
Compose file, deployed to one Linux server over SSH. It ships a real login (httpOnly cookie) and a
per-user todo list as the worked example.

- **Backend** (`backend/`): FastAPI, async SQLAlchemy 2 + asyncpg, Alembic, Pydantic 2, PostgreSQL,
  router → service → repository layers, uv.
- **Frontend** (`frontend/`): React 19, TypeScript, Vite, TanStack Router / Query / Table,
  Chakra UI, Tailwind CSS, React Hook Form + Zod, Zustand, i18next, Nivo, pnpm.
- **Edge**: Caddy serves the built frontend and proxies `/api` to the backend; with a domain it
  gets HTTPS certificates automatically.

## Quick start

Needs Docker with Compose v2.24+ and GNU make. For the tests and editors also uv and pnpm 12
(`npm install --global pnpm@12`).

```bash
make init        # name the project, optional server IP/domain, writes .env with fresh secrets
make up          # build, start db + backend + frontend, run migrations
open http://localhost:8080          # app; register through the API docs below, then log in
open http://localhost:8080/api/v1/docs   # Swagger UI
```

The repo also runs without `make init`: every setting has a local default. Without a `.env`,
the backend picks a random `SECRET_KEY` on each start, so restarts log everyone out.

`make dev` runs the same stack in the foreground with live reload (Compose `watch` syncs
`backend/app` and `frontend/src` into the containers).

## Make targets

`make` or `make help` lists them. `s=<service>` picks one of `db`, `backend`, `frontend`.

| Target | What it does |
|---|---|
| `init` | Rename the project, store server IPv4/domain, write `.env` (`NAME= HOST= DOMAIN=` skip the questions) |
| `install` | Install backend and frontend dependencies on this machine |
| `up` / `up s=backend` | Start everything (and migrate) or one service, wait until healthy |
| `dev` | Foreground with live reload |
| `down` / `down s=frontend` | Stop and remove containers. **Never deletes data** |
| `restart`, `logs`, `ps`, `build`, `shell`, `psql` | Everyday container work (`s=` where it makes sense) |
| `migrate` | `alembic upgrade head` |
| `migration m="add due date"` | Autogenerate a migration into `backend/alembic/versions/` |
| `lint` / `format` | Layer 1 checks / autofix |
| `test-unit`, `test-integration`, `test-e2e`, `test-stateful` | Layers 2–5 |
| `test` | All five layers |
| `deploy HOST=…` | Deploy the committed `HEAD` to a server ([Deploy](#deploy)) |
| `backup` / `backup HOST=…` | Dump the local or the server's database |
| `restore file=backups/….dump [HOST=…]` | Restore a dump; asks first |
| `delete-data` | Delete the local database and certificate volumes; asks for the project name first |

## Layout

```
compose.yaml          the only Compose file: dev and prod, chosen by APP_ENV
Makefile              every command below runs through it, in CI too
.env.example          reference for .env (gitignored)
scripts/              init, deploy, backup, restore (bash; shellcheck-clean)
.github/workflows/    ci.yml (checks) and cd.yml (deploy main)
backend/
  app/api/v1/endpoints/   routers: parse input, call a service, shape the response
  app/services/           business rules; raise domain exceptions, know nothing about HTTP
  app/repositories/       database access
  app/models/ app/schemas/  SQLAlchemy models / Pydantic request and response models
  app/dependencies/       auth, services, rate limit (FastAPI Depends)
  app/core/               settings, security, logging
  alembic/versions/       migrations
  tests/{unit,integration,functional,stateful}/
frontend/
  src/pages/ src/routes/  pages and TanStack Router routes (routeTree.gen.ts is generated)
  src/features/<name>/    one folder per feature (todo/): components, hooks, types
  src/components/         components shared across features
  src/hooks/ src/utils/   shared hooks (useAuth) and helpers (api client)
  src/assets/             bundled assets, e.g. locales
  e2e/                    Playwright tests
  Caddyfile               production web server and /api proxy
```

Adding an endpoint: schema in `app/schemas/`, model in `app/models/` (plus `make migration`),
repository, service, router in `app/api/v1/endpoints/`, register it in `app/api/v1/api.py`.
Import-linter enforces the layer order. Frontend: a new feature gets its own folder under
`src/features/`, mirroring `src/` as needed.

## Configuration

All settings come from `.env` (see `.env.example`); real environment variables win.

| Variable | Default | Notes |
|---|---|---|
| `APP_ENV` | `development` | `production` builds the production images: uvicorn with 2 workers, Caddy, JSON logs |
| `SECRET_KEY` | random per start | Signs login tokens. Required in production |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `postgres` / `postgres` / `app` | `make init` and the first deploy generate the password |
| `SITE_ADDRESS` | `:80` | `:80` = plain HTTP on any IP. A domain = automatic HTTPS |
| `COOKIE_SECURE` | `false` | `true` only with HTTPS. Derived from `SITE_ADDRESS` by init/deploy |
| `HTTP_PORT` / `HTTPS_PORT` | `8080` / `8443` (server: `80` / `443`) | Published ports of the frontend |
| `LOG_LEVEL` | `INFO` | |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `11520` (8 days) | Cookie lifetime too |
| `LOGIN_RATE_LIMIT_ATTEMPTS` / `_WINDOW_SECONDS` | `10` / `300` | Per client IP, on register, login and token |
| `BACKEND_CORS_ORIGINS` | empty | Only for a frontend on another origin |

The database password is fixed when its volume is first created. A new `.env` (for example
after deleting it) does not change it: restore the old `.env`, or start over with `make delete-data`.

Only the frontend container publishes ports. The database and the backend are reachable only
inside the Compose network, in dev and in production.

**A bare IP means unencrypted HTTP.** Passwords and the session cookie cross the network in
clear text. Use a domain (`DOMAIN=example.com`) for anything real: Caddy then gets a Let's
Encrypt certificate (ports 80 and 443 must be open) and the cookie is marked `Secure`.

## Auth and security

- `POST /api/v1/auth/login` (JSON email + password) sets an httpOnly, `SameSite=Strict` cookie
  `access_token`; `POST /auth/logout` clears it; `GET /users/me` returns the current user. The
  frontend keeps nothing auth-related in localStorage and redirects to `/login` without a session.
- `POST /api/v1/auth/token` (OAuth2 form) returns a bearer token for Swagger's **Authorize** button.
- A normal user reads only their own profile and todos; an admin can read any user. Someone
  else's resource answers like a missing one.
- Register, login and token allow 10 attempts per client IP per 5 minutes, then answer 429
  with `Retry-After`. The counter lives in Postgres (one atomic upsert), so it holds across
  workers without Redis. The client IP is the TCP peer as Caddy sees it; Caddy overwrites any
  client-sent `X-Forwarded-For`, and the backend trusts that header only because it is
  never published. Rows are never deleted (one per IP); prune `login_attempts` if it grows.

## Logging

The backend logs one line per request: method, route template, status, duration and a request
id. The id also goes back in the `X-Request-ID` response header, and it is attached to every log
line written during that request. An incoming `X-Request-ID` is reused if it looks safe.

```
INFO    app.request [97fb0bb7…] GET /api/v1/todos/ 200 4.9ms
INFO    app.services.user_service [32f6e5a1…] login failed: wrong password
INFO    app.request [32f6e5a1…] POST /api/v1/auth/login 401 218.8ms
INFO    app.exceptions.handlers [d4b9bb2c…] validation failed: body.title
INFO    app.request [d4b9bb2c…] POST /api/v1/todos/ 422 3.3ms
INFO    app.request [ac403a1a…] GET /api/v1/todos/ 500 136.4ms
ERROR   app.exceptions.handlers [ac403a1a…] unhandled gaierror on GET /api/v1/todos/
Traceback (most recent call last): …
```

- Startup and shutdown are logged, with a config summary that contains no secrets.
- Also logged: business events (todo created, login succeeded or failed, rate limit hit), auth
  rejections, database failures, and unhandled exceptions with their stack trace.
- Readable text in development; one JSON object per line in production. The level comes from
  `LOG_LEVEL`.
- Never logged: passwords, tokens, emails, request bodies.
- The frontend logs failed API calls (method, URL, status, request id) and uncaught errors to the
  browser console.

See them with `make logs s=backend`.

## Tests

| Layer | Command | What |
|---|---|---|
| 1 static | `make lint` | ruff, basedpyright, import-linter, tsc, eslint, prettier, shellcheck, actionlint |
| 2 unit | `make test-unit` | pytest + Hypothesis without a database, Vitest |
| 3 integration | `make test-integration` | API, repositories and migrations on a real Postgres 19 (Testcontainers); coverage floor |
| 4 E2E | `make test-e2e` | Playwright through a real backend and a throwaway Postgres |
| 5 stateful | `make test-stateful` | Hypothesis state machine and concurrent attempts against the login limiter |

Layers 3–5 need Docker. E2E picks its ports and database container from a hash of the checkout
path, so parallel checkouts do not collide. Coverage floors start at today's numbers (backend 91%;
frontend unit tests 10% of lines, as the UI is covered by E2E) and should only go up.
`.claude/verify.toml` declares the same layers for the Claude Code quality gate (light mode).

## Deploy

One Linux server with Docker (Compose v2.24+) and SSH. On your machine:

```bash
ssh-keyscan -p 22 203.0.113.10        # compare the fingerprint with the server's console, then
ssh root@203.0.113.10 true           # accept it once, or add it to ~/.ssh/known_hosts yourself
make deploy HOST=203.0.113.10 [SSH_USER=root] [SSH_PORT=22] [SSH_KEY=~/.ssh/id_ed25519] [DOMAIN=example.com]
```

`HOST`/`DOMAIN` default to what `make init` stored in `.env`. The deploy script:

1. Validates the inputs and connects with host key checking on (`StrictHostKeyChecking=yes`).
2. Uploads `git archive HEAD` to `~/<project>/app.new`. Uncommitted changes are not deployed.
3. First deploy only: writes `~/<project>/.env` on the server with new secrets. It never
   overwrites that file, so later `DOMAIN` changes must be edited there by hand.
4. Builds the images.
5. Backs up the database if one exists, and stops if the backup fails: no migration runs and
   the running version stays up.
6. Runs `alembic upgrade head`, swaps `app.new` into `app` (the previous one is kept as `app.old`),
   then starts and waits for every health check.
7. Exits non-zero with status and logs if anything is unhealthy.

It is safe to re-run and never deletes volumes.

Server layout: `~/<project>/{app, app.old, .env, backups/}`. Rolling back by hand:
`cd ~/<project> && mv app app.bad && mv app.old app && cd app && docker compose up -d --build --wait`
(migrations are not rolled back).

**Backups.** `make backup` writes `backups/<UTC time>.dump` (`pg_dump` custom format, mode 600,
newest 7 kept), locally or with `HOST=` on the server (kept there). `make restore
file=backups/….dump` asks for confirmation, stops the backend, restores in a single transaction
(any error leaves the database as it was) and starts the backend again.

## CI/CD

`.github/workflows/ci.yml` runs `make lint`, `test-unit`, `test-integration`, `test-stateful` and
`test-e2e` on every push and pull request. `cd.yml` runs after CI succeeds on a push to `main`
and calls `make deploy`. Without `DEPLOY_HOST` the deploy job is skipped. Both have read-only
`contents` permission.

Repository settings → Secrets and variables → Actions:

| Kind | Name | Value |
|---|---|---|
| Secret | `DEPLOY_SSH_KEY` | Private key of a key pair whose public key is in the server user's `authorized_keys` |
| Secret | `DEPLOY_KNOWN_HOSTS` | The server's line(s) from `ssh-keyscan -p <port> <ip>`, fingerprint checked |
| Variable | `DEPLOY_HOST` | Server IPv4. Leave unset to skip deploys |
| Variable | `DEPLOY_USER` | Optional, default `root` |
| Variable | `DEPLOY_PORT` | Optional, default `22` |
| Variable | `DEPLOY_DOMAIN` | Optional; only read on the first deploy (server `.env`) |

Set them at repository level: the job's skip check cannot see environment-level variables.

## Migrations

`make migration m="…"` autogenerates a revision from model changes; review it, then `make migrate`.
Other Alembic commands run the same way, e.g.
`docker compose run --rm backend alembic history --verbose`, `… alembic current`, or SQL for review:
`… alembic upgrade <from_rev>:<to_rev> --sql`.

## Dependencies

- Versions are pinned by `backend/uv.lock` and `frontend/pnpm-lock.yaml`.
- pnpm 12 refuses packages published less than a day ago (`minimumReleaseAge`) and runs no
  install scripts unless they are allowed in `frontend/pnpm-workspace.yaml`.
- Held back: Chakra UI stays on v2 (v3 is a rewrite of every component), and TypeScript stays
  on 6.0 (typescript-eslint supports < 6.1).

Devtools for TanStack Query, Router and Table and for React Hook Form are wired through
`src/components/utils/development-tools/`; they render only in development.

## License

The backend is MIT licensed, see `backend/LICENSE`.
