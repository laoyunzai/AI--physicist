from web.backend.models import RunEvent


def test_run_event_create_has_contract_fields():
    event = RunEvent.create("run_1", "stage_started", "hello", stage="idea")

    assert event.run_id == "run_1"
    assert event.type == "stage_started"
    assert event.stage == "idea"
    assert event.id.startswith("evt_")
    assert event.timestamp.endswith("Z")


from web.backend.session_keys import SessionKeyStore


def test_session_keys_redact_values():
    store = SessionKeyStore()
    store.set_keys({"openai": "sk-secret"})

    assert store.has_key("openai") is True
    assert store.redacted_status()["openai"] is True
    assert "sk-secret" not in str(store.redacted_status())


from web.backend.models import FeedbackCreate, RunCreate
from web.backend.run_manager import RunManager


def test_run_manager_creates_run_and_feedback(tmp_path):
    manager = RunManager(tmp_path)
    run = manager.create_run(RunCreate(topic="ising", model_provider="openai", model_name="gpt-4o"))
    feedback = manager.add_feedback(run.id, FeedbackCreate(text="add finite size scaling"))

    assert run.status == "starting"
    assert feedback["text"] == "add finite size scaling"
    assert (tmp_path / run.id / "run.json").exists()
    assert (tmp_path / run.id / "events.jsonl").exists()


def test_stage_events_update_run_status_and_stage(tmp_path):
    manager = RunManager(tmp_path)
    run = manager.create_run(RunCreate(topic="ising", model_provider="openai", model_name="gpt-4o"))

    manager.emit(run.id, "stage_started", "Starting experiment", stage="experiment")

    updated = manager.get_run(run.id)
    assert updated.status == "running"
    assert updated.current_stage == "experiment"


def test_feedback_consumed_once_for_matching_stage(tmp_path):
    manager = RunManager(tmp_path)
    run = manager.create_run(RunCreate(topic="ising", model_provider="openai", model_name="gpt-4o"))
    manager.add_feedback(run.id, FeedbackCreate(text="check finite-size scaling", target_stage="experiment"))
    manager.add_feedback(run.id, FeedbackCreate(text="global note"))

    first = manager.consume_feedback(run.id, "experiment")
    second = manager.consume_feedback(run.id, "experiment")

    assert first == ["check finite-size scaling", "global note"]
    assert second == []
