"""One-command launcher for the AI-Physicist web console."""

from __future__ import annotations

import argparse
import signal
import subprocess
import sys
import time
import webbrowser
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence
from urllib.request import urlopen


PROJECT_ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class LaunchConfig:
    project_root: Path = PROJECT_ROOT
    host: str = "127.0.0.1"
    backend_port: int = 8000
    frontend_port: int = 5173
    install_frontend: bool = True
    open_browser: bool = True

    @property
    def frontend_dir(self) -> Path:
        return self.project_root / "web" / "frontend"

    @property
    def backend_url(self) -> str:
        return f"http://{self.host}:{self.backend_port}"

    @property
    def frontend_url(self) -> str:
        return f"http://{self.host}:{self.frontend_port}"


def backend_command(config: LaunchConfig) -> list[str]:
    return [
        sys.executable,
        "-m",
        "uvicorn",
        "web.backend.app:app",
        "--host",
        config.host,
        "--port",
        str(config.backend_port),
    ]


def frontend_command(config: LaunchConfig) -> list[str]:
    return [
        "npm",
        "run",
        "dev",
        "--",
        "--host",
        config.host,
        "--port",
        str(config.frontend_port),
    ]


def wait_for_url(url: str, timeout: float = 30.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urlopen(url, timeout=1.5) as response:
                if 200 <= response.status < 500:
                    return True
        except Exception:
            time.sleep(0.4)
    return False


def run_checked(command: Sequence[str], cwd: Path) -> None:
    subprocess.run(list(command), cwd=cwd, check=True)


def maybe_install_frontend(config: LaunchConfig) -> None:
    node_modules = config.frontend_dir / "node_modules"
    if config.install_frontend and not node_modules.exists():
        print("Installing frontend dependencies with npm install...")
        run_checked(["npm", "install"], cwd=config.frontend_dir)


def launch_processes(config: LaunchConfig) -> list[subprocess.Popen]:
    maybe_install_frontend(config)
    backend = subprocess.Popen(backend_command(config), cwd=config.project_root)
    frontend = subprocess.Popen(frontend_command(config), cwd=config.frontend_dir)
    return [backend, frontend]


def terminate_processes(processes: list[subprocess.Popen]) -> None:
    for process in processes:
        if process.poll() is None:
            process.terminate()
    for process in processes:
        if process.poll() is None:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()


def parse_args(argv: Sequence[str] | None = None) -> LaunchConfig:
    parser = argparse.ArgumentParser(description="Launch AI-Physicist backend and frontend together.")
    parser.add_argument("--host", default="127.0.0.1", help="Host for both backend and frontend servers.")
    parser.add_argument("--backend-port", type=int, default=8000, help="FastAPI backend port.")
    parser.add_argument("--frontend-port", type=int, default=5173, help="Vite frontend port.")
    parser.add_argument("--no-browser", action="store_true", help="Do not open the frontend in a browser.")
    parser.add_argument("--no-install", action="store_true", help="Do not run npm install when node_modules is missing.")
    args = parser.parse_args(argv)
    return LaunchConfig(
        host=args.host,
        backend_port=args.backend_port,
        frontend_port=args.frontend_port,
        install_frontend=not args.no_install,
        open_browser=not args.no_browser,
    )


def main(argv: Sequence[str] | None = None) -> int:
    config = parse_args(argv)
    processes: list[subprocess.Popen] = []

    def handle_signal(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, handle_signal)
    try:
        processes = launch_processes(config)
        print(f"Backend:  {config.backend_url}")
        print(f"Frontend: {config.frontend_url}")
        if wait_for_url(f"{config.backend_url}/api/health"):
            print("Backend is ready.")
        else:
            print("Backend did not become ready before the timeout.")
        if wait_for_url(config.frontend_url):
            print("Frontend is ready.")
            if config.open_browser:
                webbrowser.open(config.frontend_url)
        else:
            print("Frontend did not become ready before the timeout.")

        print("AI-Physicist is running. Press Ctrl-C to stop both servers.")
        while all(process.poll() is None for process in processes):
            time.sleep(0.5)
        return 1 if any(process.returncode for process in processes) else 0
    except KeyboardInterrupt:
        print("\nStopping AI-Physicist servers...")
        return 0
    finally:
        terminate_processes(processes)


if __name__ == "__main__":
    raise SystemExit(main())
