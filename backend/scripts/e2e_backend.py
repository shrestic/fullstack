"""The backend Playwright starts for E2E (frontend/playwright.config.ts).

Starts a throwaway Postgres container, migrates it, then serves the app against it, so
`make test-e2e` needs nothing but Docker: no dev database, no manual setup.
frontend/e2e/global-teardown.ts removes the container after the run; a leftover from a killed
run is replaced on the next start.
"""

import os
import subprocess
import sys
import time

from alembic.config import Config

from alembic import command

APP_IMPORT = "app.main:app"
IMAGE = "postgres:19-alpine"  # the version compose.yaml runs
CONTAINER = os.environ.get("E2E_DB_CONTAINER", "e2e-postgres")
DB_PORT = os.environ.get("E2E_DB_PORT", "55432")  # not 5432: leave the dev database alone
READY_TIMEOUT_SECONDS = 60


def start_database() -> None:
    subprocess.run(["docker", "rm", "-f", CONTAINER], check=False, capture_output=True)
    subprocess.run(
        [
            "docker", "run", "-d", "--rm", "--name", CONTAINER,
            "-e", "POSTGRES_USER=e2e", "-e", "POSTGRES_PASSWORD=e2e", "-e", "POSTGRES_DB=e2e",
            "-p", f"127.0.0.1:{DB_PORT}:5432", IMAGE,
        ],
        check=True,
        capture_output=True,
    )  # fmt: skip
    # -h 127.0.0.1: during first-boot init Postgres listens on the socket only, then restarts;
    # a TCP check passes only once the real server is up.
    ready_check = ["docker", "exec", CONTAINER, "pg_isready", "-h", "127.0.0.1", "-U", "e2e"]
    deadline = time.monotonic() + READY_TIMEOUT_SECONDS
    while subprocess.run(ready_check, check=False, capture_output=True).returncode != 0:
        if time.monotonic() > deadline:
            sys.exit(f"{CONTAINER}: Postgres not ready after {READY_TIMEOUT_SECONDS}s")
        time.sleep(0.5)


def main() -> int:
    start_database()
    os.environ.update(
        POSTGRES_SERVER="127.0.0.1",
        POSTGRES_PORT=DB_PORT,
        POSTGRES_USER="e2e",
        POSTGRES_PASSWORD="e2e",  # noqa: S106 - throwaway test database
        POSTGRES_DB="e2e",
        SECRET_KEY="e2e-only-secret",  # noqa: S106 - throwaway test backend
        # Every test logs in from 127.0.0.1; the limiter itself is covered by backend tests.
        LOGIN_RATE_LIMIT_ATTEMPTS="10000",
    )
    alembic_config = Config("alembic.ini")
    alembic_config.set_main_option(
        "sqlalchemy.url", f"postgresql+asyncpg://e2e:e2e@127.0.0.1:{DB_PORT}/e2e"
    )
    command.upgrade(alembic_config, "head")
    port = sys.argv[1] if len(sys.argv) > 1 else "8000"
    return subprocess.call([sys.executable, "-m", "uvicorn", APP_IMPORT, "--port", port])


if __name__ == "__main__":
    sys.exit(main())
