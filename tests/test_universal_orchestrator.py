"""Integration test for the universal AI-Physicist pipeline.

Verifies that the new universal orchestrator runs without errors
in local-smoke mode and produces expected artifacts.
"""

import asyncio
from pathlib import Path

import pytest

from ai_scientist.universal_orchestrator import (
    UniversalRunAdapters,
    _load_task_profile,
    make_idea_adapter,
    make_novelty_adapter,
    make_plan_adapter,
    make_experiment_adapter,
    make_verification_adapter,
    make_plot_adapter,
    make_writeup_adapter,
    make_review_adapter,
    run_universal_pipeline,
)
from ai_scientist.task_router import TaskType
from ai_scientist.web_runner import ObservableRunContext


def _fake_llm_call(prompt: str, system_message: str) -> str:
    """Minimal fake LLM that returns deterministic responses."""
    lower = prompt.lower()
    # For experiment/plot generation, return minimal valid Python (check first)
    if "experiment.py" in lower and "return only the complete python" in lower:
        return (
            "import json\n"
            "from pathlib import Path\n"
            "Path('run_0').mkdir(exist_ok=True)\n"
            "data = {'test': {'means': {'summary': {'x': 1.0}, 'observations': [{'x': 1.0}]}}}\n"
            "Path('run_0/final_info.json').write_text(json.dumps(data))\n"
            "verif = {'passed': True, 'checks': []}\n"
            "Path('run_0/verification.json').write_text(json.dumps(verif))\n"
        )
    if "plot.py" in lower and "return only the complete python" in lower:
        return (
            "import matplotlib\n"
            "matplotlib.use('Agg')\n"
            "import matplotlib.pyplot as plt\n"
            "plt.figure(); plt.plot([1, 2], [3, 4]); plt.savefig('figure.png')\n"
        )
    if "classify" in lower and "json" in lower:
        return '{"task_type": "numerical", "confidence": 0.8, "reasoning": "test"}'
    if "create one feasible physics research idea" in lower:
        return (
            '{"Name": "test_idea", "Title": "Test", "Experiment": "Run test", '
            '"Interestingness": 5, "Feasibility": 7, "Novelty": 3}'
        )
    if "novelty" in lower:
        return "# Novelty note\n\nConservative assessment."
    if "research plan" in lower or "write a concise research plan" in lower:
        return "# Research Plan\n\n1. Method: ED\n2. Observables: gap"
    if "paper" in lower or "latex" in lower:
        return "\\section{Introduction}\nTest paper."
    if "review" in lower:
        return "# Review\n\nSound."
    return "# Response\n\nOK"


def test_universal_pipeline_local_smoke(tmp_path):
    """Run the universal pipeline in local-smoke mode (no real LLM)."""
    events = []

    def emit(event_type, message, stage=None, payload=None):
        events.append({"type": event_type, "message": message, "stage": stage})

    context = ObservableRunContext(
        run_id="test_run",
        topic="Test physics topic",
        workspace_dir=tmp_path / "workspace",
        selected_skills=[],
        emit=emit,
    )

    adapters = UniversalRunAdapters(
        idea=make_idea_adapter(_fake_llm_call),
        novelty=make_novelty_adapter(_fake_llm_call),
        plan=make_plan_adapter(_fake_llm_call),
        experiment=make_experiment_adapter(_fake_llm_call),
        verification=make_verification_adapter(),
        plot=make_plot_adapter(_fake_llm_call),
        writeup=make_writeup_adapter(_fake_llm_call),
        review=make_review_adapter(_fake_llm_call),
    )

    asyncio.run(run_universal_pipeline(context, adapters))

    # Check expected artifacts exist
    workspace = context.workspace_dir
    assert (workspace / "idea.json").exists()
    assert (workspace / "novelty_note.md").exists()
    assert (workspace / "research_plan.md").exists()
    assert (workspace / "experiment.py").exists()
    assert (workspace / "run_0" / "final_info.json").exists()
    assert (workspace / "verification_summary.json").exists()
    assert (workspace / "paper_draft.tex").exists()
    assert (workspace / "review.txt").exists()

    # Check events cover all stages
    stages = [e["stage"] for e in events if e["type"] == "stage_completed"]
    assert "idea" in stages
    assert "novelty" in stages
    assert "plan" in stages
    assert "experiment" in stages
    assert "verification" in stages
    assert "plot" in stages
    assert "writeup" in stages
    assert "review" in stages


def test_task_profile_respects_frontend_task_type(tmp_path):
    def forbidden_llm_call(prompt: str, system_message: str) -> str:
        raise AssertionError("user-selected task_type should not require LLM classification")

    context = ObservableRunContext(
        run_id="test_run",
        topic="2D-ising模型蒙特卡洛模拟",
        workspace_dir=tmp_path / "workspace",
        selected_skills=[],
        emit=lambda *args, **kwargs: None,
        task_type="numerical",
    )

    profile = _load_task_profile(context, forbidden_llm_call)

    assert profile.task_type == TaskType.NUMERICAL
    assert profile.confidence == 1.0


def test_experiment_adapter_injects_selected_skill_guidance(tmp_path, monkeypatch):
    captured = {}

    def fake_generate_and_run_experiment(**kwargs):
        captured["task_prefix"] = kwargs["task_prefix"]
        return True

    monkeypatch.setattr(
        "ai_scientist.universal_orchestrator.generate_and_run_experiment",
        fake_generate_and_run_experiment,
    )

    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "idea.json").write_text(
        '{"Title": "Finite-difference QHO", "Experiment": "Compare numerical and exact levels."}',
        encoding="utf-8",
    )
    context = ObservableRunContext(
        run_id="test_run",
        topic="一维量子谐振子的有限差分数值求解，并与解析能级对比。",
        workspace_dir=workspace,
        selected_skills=["finite-difference-qho-notes"],
        emit=lambda *args, **kwargs: None,
        task_type="numerical",
    )

    make_experiment_adapter(_fake_llm_call)(context, [])

    assert "Finite Difference Quantum Harmonic Oscillator Notes" in captured["task_prefix"]
    assert "numpy.linalg.eigh" in captured["task_prefix"]
