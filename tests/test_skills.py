from pathlib import Path

from ai_scientist.skills import PromptComposer, SkillRegistry


def test_skill_registry_loads_frontmatter(tmp_path):
    skill_dir = tmp_path / "sample"
    skill_dir.mkdir()
    (skill_dir / "SKILL.md").write_text(
        "---\n"
        "name: sample\n"
        "description: Sample skill.\n"
        "applies_to:\n"
        "  - experiment\n"
        "default_enabled: true\n"
        "priority: 5\n"
        "---\n"
        "# Sample\n\nUse this skill.\n",
        encoding="utf-8",
    )

    registry = SkillRegistry(tmp_path)
    skills = registry.list_skills()

    assert skills[0].name == "sample"
    assert skills[0].applies_to == ["experiment"]
    assert skills[0].default_enabled is True


def test_prompt_composer_orders_skills_by_selected_order(tmp_path):
    for name in ["a", "b"]:
        skill_dir = tmp_path / name
        skill_dir.mkdir()
        (skill_dir / "SKILL.md").write_text(
            f"---\nname: {name}\ndescription: {name}\napplies_to:\n  - writeup\ndefault_enabled: true\npriority: 1\n---\n# {name}\n\nBody {name}.\n",
            encoding="utf-8",
        )
    registry = SkillRegistry(tmp_path)
    composer = PromptComposer(registry)

    prompt = composer.compose("Base", stage="writeup", selected_skill_names=["b", "a"], human_feedback=["Be concise"], topic="Ising scaling")

    assert prompt.index("# b") < prompt.index("# a")
    assert "Be concise" in prompt
    assert "Ising scaling" in prompt


def test_finite_difference_qho_skill_is_available_by_default():
    registry = SkillRegistry(Path("skills"))

    skill = registry.get_skill("finite-difference-qho-notes")

    assert skill.default_enabled is True
    assert "experiment" in skill.applies_to
    assert "writeup" in skill.applies_to
    assert "0.5, 1.5, 2.5" in skill.body
