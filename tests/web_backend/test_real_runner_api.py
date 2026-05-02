from unittest.mock import patch
from types import SimpleNamespace
import builtins

from fastapi.testclient import TestClient

from web.backend.app import app
from web.backend.runner_adapter import ObservableLLMCall, make_llm_call


client = TestClient(app)


def test_create_run_accepts_explicit_local_execution_mode():
    client.post("/api/settings/session-keys", json={"keys": {"openai": "sk-test"}})
    response = client.post(
        "/api/runs",
        json={
            "topic": "ising",
            "model_provider": "openai",
            "model_name": "gpt-4o",
            "execution_mode": "local-smoke",
        },
    )

    assert response.status_code == 200
    assert response.json()["execution_mode"] == "local-smoke"


def test_real_llm_execution_mode_branches_to_real_pipeline():
    client.post("/api/settings/session-keys", json={"keys": {"openai": "sk-test"}})
    with patch("web.backend.runner_adapter.make_llm_call") as mock_make_llm_call, patch("web.backend.runner_adapter.run_universal_pipeline") as mock_pipeline:
        mock_make_llm_call.return_value = lambda prompt, system_message: (
            '{"Name":"ising","Title":"Ising","Experiment":"Run ED","Interestingness":6,"Feasibility":8,"Novelty":4}'
        )
        response = client.post(
            "/api/runs",
            json={
                "topic": "ising",
                "model_provider": "openai",
                "model_name": "gpt-4o",
                "execution_mode": "real-llm",
            },
        )
        assert response.status_code == 200
        assert response.json()["execution_mode"] == "real-llm"
        import time
        for _ in range(50):
            if mock_pipeline.called:
                break
            time.sleep(0.05)
        assert mock_pipeline.called, "run_universal_pipeline should be called for real-llm mode"


def test_real_llm_execution_mode_builds_real_llm_call():
    client.post("/api/settings/session-keys", json={"keys": {"openai": "sk-test"}})
    with patch("web.backend.runner_adapter.make_llm_call") as mock_make_llm_call, patch("web.backend.runner_adapter.run_universal_pipeline"):
        mock_make_llm_call.return_value = lambda prompt, system_message: (
            '{"Name":"ising","Title":"Ising","Experiment":"Run ED","Interestingness":6,"Feasibility":8,"Novelty":4}'
        )
        response = client.post(
            "/api/runs",
            json={
                "topic": "ising",
                "model_provider": "openai",
                "model_name": "gpt-4o",
                "execution_mode": "real-llm",
            },
        )
        assert response.status_code == 200

        import time
        for _ in range(50):
            if mock_make_llm_call.called:
                break
            time.sleep(0.05)

        mock_make_llm_call.assert_called()
        assert mock_make_llm_call.call_args.args[:3] == ("openai", "gpt-4o", "sk-test")


def test_create_run_persists_custom_model_settings():
    client.post("/api/settings/session-keys", json={"keys": {"custom": "sk-test"}})
    response = client.post(
        "/api/runs",
        json={
            "topic": "ising",
            "model_provider": "custom",
            "provider_label": "DeepSeek Custom",
            "api_mode": "openai-compatible",
            "base_url": "https://api.deepseek.com",
            "model_name": "deepseek-v4-pro",
            "execution_mode": "real-llm",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["provider_label"] == "DeepSeek Custom"
    assert body["api_mode"] == "openai-compatible"
    assert body["base_url"] == "https://api.deepseek.com"
    assert "sk-test" not in str(body)


def test_real_llm_uses_custom_base_url():
    client.post("/api/settings/session-keys", json={"keys": {"custom": "sk-test"}})
    with patch("web.backend.runner_adapter.make_llm_call") as mock_make_llm_call, patch("web.backend.runner_adapter.run_universal_pipeline"):
        mock_make_llm_call.return_value = lambda prompt, system_message: (
            '{"Name":"ising","Title":"Ising","Experiment":"Run ED","Interestingness":6,"Feasibility":8,"Novelty":4}'
        )
        response = client.post(
            "/api/runs",
            json={
                "topic": "ising",
                "model_provider": "custom",
                "provider_label": "DeepSeek Custom",
                "api_mode": "openai-compatible",
                "base_url": "https://api.deepseek.com",
                "model_name": "deepseek-v4-pro",
                "execution_mode": "real-llm",
            },
        )
        assert response.status_code == 200

        import time
        for _ in range(50):
            if mock_make_llm_call.called:
                break
            time.sleep(0.05)

        assert mock_make_llm_call.call_args.kwargs["base_url"] == "https://api.deepseek.com"
        assert mock_make_llm_call.call_args.kwargs["api_mode"] == "openai-compatible"


def test_custom_openai_compatible_call_does_not_import_legacy_llm():
    original_import = builtins.__import__
    events = []

    class FakeOpenAI:
        def __init__(self, **kwargs):
            self.kwargs = kwargs
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=lambda **_: []))

    def guarded_import(name, *args, **kwargs):
        if name == "ai_scientist.llm":
            raise AssertionError("custom OpenAI-compatible calls must not import ai_scientist.llm")
        return original_import(name, *args, **kwargs)

    with patch("builtins.__import__", side_effect=guarded_import), patch("openai.OpenAI", FakeOpenAI):
        llm_call = make_llm_call(
            "custom",
            "deepseek-v4-pro",
            "sk-test",
            api_mode="openai-compatible",
            base_url="https://api.deepseek.com",
            emit_event=lambda *event: events.append(event),
        )

    assert llm_call.model_name == "deepseek-v4-pro"
    assert llm_call.client.kwargs["base_url"] == "https://api.deepseek.com"


def test_reasoning_event_type_is_supported():
    from web.backend.models import RunEvent

    event = RunEvent.create(
        "run_1",
        "llm_reasoning",
        "Reasoning captured",
        stage="idea",
        payload={"reasoning": "derive finite-size scaling first"},
    )

    assert event.type == "llm_reasoning"
    assert event.payload["reasoning"].startswith("derive")


def test_observable_llm_call_streams_chunks_to_events():
    events = []

    class FakeCompletions:
        def create(self, **kwargs):
            assert kwargs["stream"] is True
            return [
                SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content="alpha ", reasoning_content=None))]),
                SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content="beta", reasoning_content="derive"))]),
            ]

    client_stub = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
    call = ObservableLLMCall(client_stub, "gpt-test", lambda *args: events.append(args))

    result = call("Current stage: idea\nWrite something", "system")

    assert result == "alpha beta"
    assert [event[0] for event in events] == ["llm_started", "llm_stream", "llm_reasoning", "llm_stream", "llm"]
    assert events[0][2] == "idea"
    assert events[1][3]["delta"] == "alpha "
    assert events[-1][3]["content_preview"] == "alpha beta"


def test_observable_llm_call_emits_stage_failed_on_error():
    events = []

    class FakeCompletions:
        def create(self, **kwargs):
            raise RuntimeError("provider timed out")

    client_stub = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
    call = ObservableLLMCall(client_stub, "gpt-test", lambda *args: events.append(args))

    try:
        call("Current stage: writeup\nWrite paper", "system")
    except RuntimeError:
        pass

    assert events[-1][0] == "stage_failed"
    assert events[-1][2] == "writeup"
    assert "provider timed out" in events[-1][3]["error"]
