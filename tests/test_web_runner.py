import asyncio
from pathlib import Path

from ai_scientist.web_runner import FeedbackBuffer, ObservableRunContext, run_fake_observable_pipeline


def test_feedback_buffer_consumes_once():
    buffer = FeedbackBuffer()
    buffer.add("experiment", "compare open boundaries")

    first = buffer.consume_for_stage("experiment")
    second = buffer.consume_for_stage("experiment")

    assert first == ["compare open boundaries"]
    assert second == []


def test_fake_observable_pipeline_emits_events(tmp_path):
    events = []
    context = ObservableRunContext(
        run_id="run_test",
        topic="ising",
        workspace_dir=tmp_path,
        selected_skills=[],
        emit=lambda event_type, message, stage=None, payload=None: events.append((event_type, stage, message)),
    )

    asyncio.run(run_fake_observable_pipeline(context))

    assert ("stage_started", "idea", "Starting idea") in events
    assert ("stage_completed", "review", "Completed review") in events


from ai_scientist.web_runner import append_human_feedback


def test_append_human_feedback_adds_guardrail():
    prompt = append_human_feedback("Base", ["add finite-size scaling"])
    assert "add finite-size scaling" in prompt
    assert "scientifically valid" in prompt


def test_context_consumes_external_feedback_once(tmp_path):
    calls = []
    context = ObservableRunContext(
        run_id="run_test",
        topic="ising",
        workspace_dir=tmp_path,
        selected_skills=[],
        emit=lambda event_type, message, stage=None, payload=None: None,
        feedback_source=lambda stage: calls.append(stage) or ["external note"],
    )

    assert context.consume_feedback("experiment") == ["external note"]
    assert context.consume_feedback("experiment") == []
    assert calls == ["experiment"]


def test_pause_wait_sets_paused_until_resumed(tmp_path):
    paused = True
    statuses = []

    async def scenario():
        nonlocal paused
        context = ObservableRunContext(
            run_id="run_test",
            topic="ising",
            workspace_dir=tmp_path,
            selected_skills=[],
            emit=lambda event_type, message, stage=None, payload=None: None,
            pause_requested=lambda: paused,
            set_status=lambda status, stage=None: statuses.append((status, stage)),
        )
        task = asyncio.create_task(context.wait_if_paused("experiment", poll_interval=0.001))
        await asyncio.sleep(0.01)
        assert not task.done()
        paused = False
        await task

    asyncio.run(scenario())

    assert ("paused", "experiment") in statuses
    assert ("running", "experiment") in statuses


def test_real_observable_pipeline_creates_paper_artifacts(tmp_path):
    from ai_scientist.web_runner import run_observable_ai_scientist_pipeline

    events = []
    context = ObservableRunContext(
        run_id="run_test",
        topic="finite-size scaling in the transverse-field Ising chain",
        workspace_dir=tmp_path,
        selected_skills=["quantum-manybody-verifier"],
        emit=lambda event_type, message, stage=None, payload=None: events.append((event_type, stage, message, payload)),
    )

    asyncio.run(run_observable_ai_scientist_pipeline(context))

    assert (tmp_path / "paper_draft.tex").exists()
    assert (tmp_path / "run_0" / "verification.json").exists()
    assert any(event_type == "artifact" for event_type, _, _, _ in events)
