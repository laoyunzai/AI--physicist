import shutil

from fastapi.testclient import TestClient

from web.backend.app import app, manager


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


def test_history_artifacts_resolve_from_run_json_directory():
    run_dir = manager.runs_dir / "run_history_artifacts_test"
    workspace = run_dir / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    (workspace / "paper_draft.tex").write_text("history paper", encoding="utf-8")
    (workspace / "research_plan.md").write_text("history plan", encoding="utf-8")
    (run_dir / "run.json").write_text(
        """
{
  "id": "run_history_artifacts_test",
  "topic": "history artifacts",
  "template": "universal",
  "runner_mode": "linear",
  "model_provider": "custom",
  "model_name": "demo",
  "status": "completed",
  "created_at": "2026-05-02T00:00:00Z",
  "updated_at": "2026-05-02T00:00:01Z",
  "selected_skills": [],
  "artifact_dir": "runs/run_history_artifacts_test",
  "current_stage": "review",
  "cancel_requested": false,
  "pause_requested": false,
  "execution_mode": "local-smoke",
  "api_mode": "openai-compatible",
  "provider_label": "Custom",
  "base_url": null,
  "task_type": "auto"
}
""",
        encoding="utf-8",
    )
    manager.runs.pop("run_history_artifacts_test", None)

    response = client.get("/api/runs/run_history_artifacts_test/artifacts")

    assert response.status_code == 200
    labels = [item["label"] for item in response.json()]
    assert labels.index("paper_draft.tex") < labels.index("research_plan.md")
    assert "research_plan.md" in labels


def test_file_endpoint_serves_artifact_file():
    client.post("/api/settings/session-keys", json={"keys": {"openai": "sk-test"}})
    response = client.post("/api/runs", json={"topic": "file smoke", "model_provider": "openai", "model_name": "gpt-4o"})
    run_path = response.json()["artifact_dir"] + "/run.json"

    artifact = client.get("/api/files", params={"path": run_path})

    assert artifact.status_code == 200
    assert "file smoke" in artifact.text


def test_run_history_loads_runs_from_disk(tmp_path):
    run_dir = manager.runs_dir / "run_history_test"
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "run.json").write_text(
        """
{
  "id": "run_history_test",
  "topic": "loaded from disk",
  "template": "universal",
  "runner_mode": "linear",
  "model_provider": "custom",
  "model_name": "demo",
  "status": "completed",
  "created_at": "2026-05-02T00:00:00Z",
  "updated_at": "2026-05-02T00:00:01Z",
  "selected_skills": [],
  "artifact_dir": "runs/run_history_test",
  "current_stage": "review",
  "cancel_requested": false,
  "pause_requested": false,
  "execution_mode": "local-smoke",
  "api_mode": "openai-compatible",
  "provider_label": "Custom",
  "base_url": null,
  "task_type": "auto"
}
""",
        encoding="utf-8",
    )
    manager.runs.pop("run_history_test", None)

    response = client.get("/api/runs/history")

    assert response.status_code == 200
    assert any(item["id"] == "run_history_test" and item["topic"] == "loaded from disk" for item in response.json())


def test_history_run_events_load_from_disk():
    run_dir = manager.runs_dir / "run_history_events_test"
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "run.json").write_text(
        """
{
  "id": "run_history_events_test",
  "topic": "events from disk",
  "template": "universal",
  "runner_mode": "linear",
  "model_provider": "custom",
  "model_name": "demo",
  "status": "completed",
  "created_at": "2026-05-02T00:00:00Z",
  "updated_at": "2026-05-02T00:00:01Z",
  "selected_skills": [],
  "artifact_dir": "runs/run_history_events_test",
  "current_stage": "review",
  "cancel_requested": false,
  "pause_requested": false,
  "execution_mode": "local-smoke",
  "api_mode": "openai-compatible",
  "provider_label": "Custom",
  "base_url": null,
  "task_type": "auto"
}
""",
        encoding="utf-8",
    )
    (run_dir / "events.jsonl").write_text(
        '{"id":"evt_history","run_id":"run_history_events_test","timestamp":"2026-05-02T00:00:00Z","type":"system","stage":null,"message":"loaded event","payload":{}}\n',
        encoding="utf-8",
    )
    manager.runs.pop("run_history_events_test", None)
    manager.events.pop("run_history_events_test", None)

    response = client.get("/api/runs/run_history_events_test/events")

    assert response.status_code == 200
    assert response.json()[0]["message"] == "loaded event"


def test_delete_run_removes_record_and_directory():
    client.post("/api/settings/session-keys", json={"keys": {"openai": "sk-test"}})
    response = client.post("/api/runs", json={"topic": "delete me", "model_provider": "openai", "model_name": "gpt-4o"})
    run_id = response.json()["id"]
    manager.set_status(run_id, "completed", stage="review")
    run_dir = manager.runs_dir / run_id

    deleted = client.delete(f"/api/runs/{run_id}")

    assert deleted.status_code == 200
    assert deleted.json() == {"deleted": run_id}
    assert run_id not in manager.runs
    assert not run_dir.exists()


def test_upload_skill_writes_skill_file_and_lists_it():
    body = (
        "---\n"
        "name: uploaded-test-skill\n"
        "description: Uploaded from test.\n"
        "applies_to:\n"
        "  - experiment\n"
        "default_enabled: false\n"
        "priority: 99\n"
        "---\n"
        "# Uploaded Test Skill\n\nUse this uploaded skill.\n"
    )

    skill_dir = manager.runs_dir.parent / "skills" / "uploaded-test-skill"
    shutil.rmtree(skill_dir, ignore_errors=True)
    try:
        response = client.post(
            "/api/skills/upload",
            files={"file": ("SKILL.md", body.encode("utf-8"), "text/markdown")},
        )

        assert response.status_code == 200
        assert response.json()["name"] == "uploaded-test-skill"
        names = {item["name"] for item in client.get("/api/skills").json()}
        assert "uploaded-test-skill" in names
    finally:
        shutil.rmtree(skill_dir, ignore_errors=True)
