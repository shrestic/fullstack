import os
import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]


def run_with_env(code: str, **env: str) -> subprocess.CompletedProcess[str]:
    # Settings read the environment at import, so each case needs a fresh interpreter
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=BACKEND_DIR,
        env={**os.environ, **env},
        capture_output=True,
        text=True,
        check=False,
    )


def test_production_refuses_an_empty_secret_key():
    result = run_with_env("import app.core.config", APP_ENV="production", SECRET_KEY="")

    assert result.returncode != 0
    assert "SECRET_KEY must be set in production" in result.stderr


def test_development_replaces_an_empty_secret_key_with_a_random_one():
    result = run_with_env(
        "from app.core.config import settings; print(len(settings.SECRET_KEY))",
        APP_ENV="development",
        SECRET_KEY="",
    )

    assert result.returncode == 0, result.stderr
    assert int(result.stdout) >= 32
