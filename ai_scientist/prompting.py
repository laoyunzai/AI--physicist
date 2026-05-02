def compose_stage_prompt(
    base_prompt: str,
    topic: str | None = None,
    stage: str | None = None,
    skill_blocks: list[str] | None = None,
    feedback: list[str] | None = None,
) -> str:
    parts = [base_prompt]
    if topic:
        parts.append(f"Research topic: {topic}")
    if stage:
        parts.append(f"Current stage: {stage}")
    if skill_blocks:
        parts.append("Selected skill guidance:\n" + "\n\n".join(skill_blocks))
    if feedback:
        parts.append("Human steering feedback:\n" + "\n".join(f"- {item}" for item in feedback))
        parts.append(
            "Incorporate this feedback only if it is scientifically valid, compatible with verified results, and within the current run budget."
        )
    return "\n\n".join(parts)
