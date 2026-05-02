import asyncio

from ai_scientist.web_orchestrator import (
    WebRunAdapters,
    make_idea_adapter,
    make_novelty_adapter,
    make_experiment_adapter,
    make_verification_adapter,
    make_plot_adapter,
    make_writeup_adapter,
    make_review_adapter,
    run_real_llm_pipeline,
)
from ai_scientist.web_runner import ObservableRunContext


def test_real_pipeline_calls_adapters_in_stage_order(tmp_path):
    calls = []

    def adapter(name):
        def inner(context, feedback):
            calls.append((name, list(feedback)))
        return inner

    adapters = WebRunAdapters(
        idea=adapter("idea"),
        novelty=adapter("novelty"),
        experiment=adapter("experiment"),
        verification=adapter("verification"),
        plot=adapter("plot"),
        writeup=adapter("writeup"),
        review=adapter("review"),
    )
    context = ObservableRunContext(
        run_id="run_test",
        topic="ising",
        workspace_dir=tmp_path,
        selected_skills=[],
        emit=lambda event_type, message, stage=None, payload=None: None,
    )

    asyncio.run(run_real_llm_pipeline(context, adapters))

    assert [name for name, _ in calls] == [
        "idea", "novelty", "experiment", "verification", "plot", "writeup", "review"
    ]


def test_idea_adapter_writes_idea_json(tmp_path):
    prompts = []
    context = ObservableRunContext(
        run_id="run_test",
        topic="Ising scaling",
        workspace_dir=tmp_path,
        selected_skills=["physics-novelty-search"],
        emit=lambda event_type, message, stage=None, payload=None: None,
    )

    adapter = make_idea_adapter(
        llm_call=lambda prompt, system_message: prompts.append(prompt) or '{"Name":"ising_scaling","Title":"Ising Scaling","Experiment":"Run ED sweeps","Interestingness":6,"Feasibility":8,"Novelty":4}'
    )
    adapter(context, ["prefer OBC"])

    assert (tmp_path / "idea.json").exists()
    assert "ising_scaling" in (tmp_path / "idea.json").read_text()
    assert "Physics Novelty Search" in prompts[0]
    assert "prefer OBC" in prompts[0]


def test_experiment_adapter_uses_local_runner_when_aider_disabled(tmp_path):
    context = ObservableRunContext(
        run_id="run_test",
        topic="ising",
        workspace_dir=tmp_path,
        selected_skills=[],
        emit=lambda event_type, message, stage=None, payload=None: None,
    )
    (tmp_path / "idea.json").write_text('{"Title":"Ising","Experiment":"Run baseline"}')

    adapter = make_experiment_adapter(use_aider=False)
    adapter(context, [])

    assert (tmp_path / "run_0" / "final_info.json").exists()
    assert (tmp_path / "run_0" / "verification.json").exists()


def test_writeup_adapter_writes_tex_from_llm(tmp_path):
    prompts = []
    context = ObservableRunContext(
        run_id="run_test",
        topic="ising",
        workspace_dir=tmp_path,
        selected_skills=["revtex-physics-writer"],
        emit=lambda event_type, message, stage=None, payload=None: None,
    )
    (tmp_path / "run_0").mkdir()
    (tmp_path / "run_0" / "final_info.json").write_text('{"tfim_exact_diagonalization":{"means":{"summary":{"num_observations":1,"min_gap_at_g1":0.1,"max_hermitian_error":1e-12,"max_parity_commutator_norm":1e-12,"known_limits_passed":true}}}}')
    (tmp_path / "verification_summary.json").write_text('{"passed": true, "num_checks": 4}')

    adapter = make_writeup_adapter(llm_call=lambda prompt, system: prompts.append(prompt) or "\\section{Results} Verified.")
    adapter(context, [])

    assert (tmp_path / "paper_draft.tex").exists()
    assert "Verified" in (tmp_path / "paper_draft.tex").read_text()
    assert "RevTeX Physics Writer" in prompts[0]
    assert "verification_summary" in prompts[0]


def test_review_adapter_writes_review_txt(tmp_path):
    context = ObservableRunContext(
        run_id="run_test",
        topic="ising",
        workspace_dir=tmp_path,
        selected_skills=["theoretical-physics-reviewer"],
        emit=lambda event_type, message, stage=None, payload=None: None,
    )
    (tmp_path / "paper_draft.tex").write_text("\\section{Results} Verified.")

    adapter = make_review_adapter(llm_call=lambda prompt, system: "Physics soundness: acceptable MVP.")
    adapter(context, [])

    assert "acceptable MVP" in (tmp_path / "review.txt").read_text()


def test_experiment_adapter_aider_mode_fails_explicitly(tmp_path):
    context = ObservableRunContext(
        run_id="run_test",
        topic="ising",
        workspace_dir=tmp_path,
        selected_skills=[],
        emit=lambda event_type, message, stage=None, payload=None: None,
    )

    adapter = make_experiment_adapter(use_aider=True)

    import pytest
    with pytest.raises(NotImplementedError):
        adapter(context, [])
