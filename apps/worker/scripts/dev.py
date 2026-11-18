"""Lance en local l'API (uvicorn) et le worker Celery, arrêtés ensemble par Ctrl+C.

Sous Windows, Celery n'accepte pas son mode par défaut (prefork) : on utilise des threads.
En production (Linux, Docker), Celery est lancé à part avec son mode par défaut.
"""

import subprocess
import sys
import time
from urllib.parse import urlparse

from app.config import get_settings


def _api_port() -> str:
    # Le port vient de WORKER_URL : l'application web et le worker restent d'accord.
    return str(urlparse(get_settings().worker_url).port or 8000)


def _commands() -> list[list[str]]:
    pool = "threads" if sys.platform == "win32" else "prefork"
    api = [sys.executable, "-m", "uvicorn", "app.main:app", "--port", _api_port(), "--reload"]
    worker = [
        sys.executable,
        *("-m", "celery", "-A", "app.celery_app", "worker"),
        *("--queues", "llm", "--pool", pool, "--concurrency", "4", "--loglevel", "INFO"),
    ]
    return [api, worker]


def main() -> int:
    processes = [subprocess.Popen(command) for command in _commands()]  # noqa: S603
    try:
        while all(process.poll() is None for process in processes):
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            process.wait(timeout=10)
    return max((process.returncode or 0) for process in processes)


if __name__ == "__main__":
    sys.exit(main())
