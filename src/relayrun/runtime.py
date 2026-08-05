"""Small process supervisor for the single-instance Render demo deployment."""

# built-in
import os
import shutil
import signal
import subprocess  # nosec B404 - fixed process supervisor commands only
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


def _executable(name: str) -> str:
    path = shutil.which(name)
    if path is None:
        raise RuntimeError(f"Required executable is unavailable: {name}")
    return path


def run_demo() -> int:
    """Run migrations, the worker, and API in one free Render instance.

    A paid production deployment should run the worker as a separate service.
    """
    port = os.environ.get("PORT", "10000")
    if not port.isdigit():
        raise ValueError("PORT must be an integer")

    subprocess.run(  # nosec B603 - fixed arguments and resolved executable
        [_executable("alembic"), "upgrade", "head"], check=True
    )
    processes = [
        subprocess.Popen(  # nosec B603 - fixed arguments and resolved executable
            [
                _executable("dramatiq"),
                "--processes",
                "1",
                "--threads",
                "2",
                "relayrun.worker",
            ]
        ),
        subprocess.Popen(  # nosec B603 - fixed arguments and resolved executable
            [
                _executable("uvicorn"),
                "relayrun.main:app",
                "--host",
                "0.0.0.0",  # nosec B104 - Render requires the public bind address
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
