"""Small process supervisor for the single-instance Render demo deployment."""

# built-in
import os
import signal
import subprocess
import sys
import time
from collections.abc import Sequence


def _terminate(processes: Sequence[subprocess.Popen[bytes]]) -> None:
    for process in processes:
        if process.poll() is None:
            process.terminate()
    deadline = time.monotonic() + 20
    for process in processes:
        if process.poll() is not None:
            continue
        try:
            process.wait(timeout=max(0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            process.kill()


def run_demo() -> int:
    """Run migrations, the worker, and API in one free Render instance.

    A paid production deployment should run the worker as a separate service.
    """
    port = os.environ.get("PORT", "10000")
    if not port.isdigit():
        raise ValueError("PORT must be an integer")

    subprocess.run(["alembic", "upgrade", "head"], check=True)
    processes = [
        subprocess.Popen(["dramatiq", "relayrun.worker"]),
        subprocess.Popen(
            [
                "uvicorn",
                "relayrun.main:app",
                "--host",
                "0.0.0.0",
                "--port",
                port,
                "--proxy-headers",
                "--forwarded-allow-ips=*",
            ]
        ),
    ]

    def stop(_signum: int, _frame: object) -> None:
        _terminate(processes)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    try:
        while all(process.poll() is None for process in processes):
            time.sleep(0.5)
    finally:
        _terminate(processes)
    return next(
        (process.returncode for process in processes if process.returncode),
        0,
    )


if __name__ == "__main__":
    sys.exit(run_demo())
