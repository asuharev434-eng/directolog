from __future__ import annotations

import argparse
import os
import subprocess


def main() -> None:
    parser = argparse.ArgumentParser(description="Directolog local entrypoint")
    parser.add_argument(
        "target", choices=["api", "bot", "worker", "beat"], nargs="?", default="api"
    )
    args = parser.parse_args()

    if args.target == "api":
        import uvicorn

        port = int(os.getenv("PORT", "8000"))
        uvicorn.run("directolog.api.app:create_app", factory=True, host="0.0.0.0", port=port)
        return

    if args.target == "bot":
        from directolog.bot.runner import run_bot

        run_bot()
        return

    celery_args = ["celery", "-A", "directolog.workers.celery_app"]
    celery_args += ["worker", "-l", "info"] if args.target == "worker" else ["beat", "-l", "info"]
    raise SystemExit(subprocess.call(celery_args))


if __name__ == "__main__":
    main()
