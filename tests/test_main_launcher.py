import sys
from pathlib import Path

import main


def test_default_urls_use_localhost_ports():
    config = main.LaunchConfig()

    assert config.backend_url == "http://127.0.0.1:8000"
    assert config.frontend_url == "http://127.0.0.1:5173"


def test_backend_command_uses_current_python_interpreter():
    config = main.LaunchConfig(host="0.0.0.0", backend_port=8123)

    assert main.backend_command(config) == [
        sys.executable,
        "-m",
        "uvicorn",
        "web.backend.app:app",
        "--host",
        "0.0.0.0",
        "--port",
        "8123",
    ]


def test_frontend_command_uses_vite_host_and_port():
    config = main.LaunchConfig(host="127.0.0.1", frontend_port=5300)

    assert main.frontend_command(config) == [
        "npm",
        "run",
        "dev",
        "--",
        "--host",
        "127.0.0.1",
        "--port",
        "5300",
    ]


def test_project_paths_are_root_relative():
    root = Path("/tmp/ai-physicist")
    config = main.LaunchConfig(project_root=root)

    assert config.frontend_dir == root / "web" / "frontend"
