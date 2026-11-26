"""Migrate under Alembic's advisory lock before replacing this process with Uvicorn."""

import os
import subprocess
from pathlib import Path


def main() -> None:
    config = Path(__file__).resolve().parents[2] / "alembic.ini"
    # Never emit raw database failures or URLs from migration subprocess output.
    outcome = subprocess.run(
        ["alembic", "-c", str(config), "upgrade", "head"], capture_output=True, timeout=120
    )
    if outcome.returncode:
        raise SystemExit("Database migration failed; backend startup stopped.")
    os.execvp(
        "uvicorn",
        [
            "uvicorn",
            "app.main:create_app",
            "--factory",
            "--host",
            "0.0.0.0",
            "--port",
            "8000",
            "--no-access-log",
        ],
    )


if __name__ == "__main__":
    main()
