from fastapi.testclient import TestClient

from web.backend.app import app


client = TestClient(app)


def test_health():
    assert client.get("/api/health").json() == {"ok": True}


def test_create_run_requires_key():
    response = client.post("/api/runs", json={"topic": "ising", "model_provider": "openai", "model_name": "gpt-4o"})
    assert response.status_code == 400


def test_create_run_with_session_key():
    client.post("/api/settings/session-keys", json={"keys": {"openai": "sk-test"}})
    response = client.post("/api/runs", json={"topic": "ising", "model_provider": "openai", "model_name": "gpt-4o"})
    assert response.status_code == 200
    assert response.json()["topic"] == "ising"


def test_list_skills():
    response = client.get("/api/skills")
    assert response.status_code == 200
    names = {item["name"] for item in response.json()}
    assert "quantum-manybody-verifier" in names


def test_artifacts_endpoint_lists_run_files():
    client.post("/api/settings/session-keys", json={"keys": {"openai": "sk-test"}})
    response = client.post("/api/runs", json={"topic": "artifact smoke", "model_provider": "openai", "model_name": "gpt-4o"})
    assert response.status_code == 200
    run_id = response.json()["id"]

    artifacts = client.get(f"/api/runs/{run_id}/artifacts")

    assert artifacts.status_code == 200
    assert any(item["label"] == "run.json" for item in artifacts.json())


def test_file_endpoint_serves_artifact_file():
    client.post("/api/settings/session-keys", json={"keys": {"openai": "sk-test"}})
    response = client.post("/api/runs", json={"topic": "file smoke", "model_provider": "openai", "model_name": "gpt-4o"})
    run_path = response.json()["artifact_dir"] + "/run.json"

    artifact = client.get("/api/files", params={"path": run_path})

    assert artifact.status_code == 200
    assert "file smoke" in artifact.text
