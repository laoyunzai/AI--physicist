from ai_scientist.prompting import compose_stage_prompt


def test_compose_stage_prompt_includes_topic_skills_and_feedback():
    prompt = compose_stage_prompt(
        base_prompt="Write a physics idea.",
        topic="Ising finite-size scaling",
        stage="idea",
        skill_blocks=["Use exact diagonalization checks."],
        feedback=["focus on open boundary conditions"],
    )

    assert "Ising finite-size scaling" in prompt
    assert "Use exact diagonalization checks." in prompt
    assert "focus on open boundary conditions" in prompt
    assert "scientifically valid" in prompt
