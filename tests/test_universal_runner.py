from ai_scientist.universal_runner import generate_and_run_experiment


def test_generate_and_run_experiment_retries_empty_llm_code_without_execution(tmp_path, monkeypatch):
    calls = []
    events = []

    def llm_call(prompt: str, system_message: str) -> str:
        calls.append(prompt)
        return ""

    def forbidden_run(workspace):
        raise AssertionError("empty experiment.py should not be executed")

    monkeypatch.setattr("ai_scientist.universal_runner.run_generated_experiment", forbidden_run)

    success = generate_and_run_experiment(
        llm_call=llm_call,
        topic="一维量子谐振子有限差分",
        idea={},
        task_prefix="numerical",
        workspace=tmp_path,
        emit=lambda event_type, message, stage=None, payload=None: events.append((event_type, message, payload or {})),
        max_retries=1,
    )

    assert success is False
    assert not (tmp_path / "experiment.py").exists()
    assert any("empty experiment.py" in event[2].get("feedback", "") for event in events)
