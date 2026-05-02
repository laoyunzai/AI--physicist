from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ai_scientist.prompting import compose_stage_prompt


@dataclass(frozen=True)
class SkillSpec:
    name: str
    description: str
    applies_to: list[str]
    default_enabled: bool
    priority: int
    body: str
    path: str


def _parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    if not text.startswith("---\n"):
        raise ValueError("SKILL.md must start with frontmatter")
    _, raw_meta, body = text.split("---", 2)
    meta: dict[str, Any] = {}
    current_list_key: str | None = None
    for raw_line in raw_meta.strip().splitlines():
        line = raw_line.rstrip()
        if not line:
            continue
        if line.startswith("  - ") and current_list_key:
            meta.setdefault(current_list_key, []).append(line[4:].strip())
            continue
        current_list_key = None
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        if value == "":
            meta[key] = []
            current_list_key = key
        elif value.lower() in {"true", "false"}:
            meta[key] = value.lower() == "true"
        elif value.isdigit():
            meta[key] = int(value)
        else:
            meta[key] = value
    return meta, body.strip()


class SkillRegistry:
    def __init__(self, root: str | Path = "skills"):
        self.root = Path(root)

    def list_skills(self) -> list[SkillSpec]:
        if not self.root.exists():
            return []
        skills = []
        for path in sorted(self.root.glob("*/SKILL.md")):
            meta, body = _parse_frontmatter(path.read_text(encoding="utf-8"))
            skills.append(
                SkillSpec(
                    name=meta["name"],
                    description=meta.get("description", ""),
                    applies_to=meta.get("applies_to", []),
                    default_enabled=bool(meta.get("default_enabled", False)),
                    priority=int(meta.get("priority", 100)),
                    body=body,
                    path=str(path),
                )
            )
        return sorted(skills, key=lambda skill: (skill.priority, skill.name))

    def get_skill(self, name: str) -> SkillSpec:
        for skill in self.list_skills():
            if skill.name == name:
                return skill
        raise KeyError(name)


class PromptComposer:
    def __init__(self, registry: SkillRegistry):
        self.registry = registry

    def compose(
        self,
        base_prompt: str,
        stage: str,
        selected_skill_names: list[str],
        human_feedback: list[str] | None = None,
        topic: str | None = None,
    ) -> str:
        selected = [self.registry.get_skill(name) for name in selected_skill_names]
        applicable = [skill for skill in selected if stage in skill.applies_to]
        skill_blocks = [f"## Skill: {skill.name}\n{skill.body}" for skill in applicable]
        feedback_items = human_feedback or []
        return compose_stage_prompt(
            base_prompt=base_prompt,
            topic=topic,
            stage=stage,
            skill_blocks=skill_blocks if skill_blocks else None,
            feedback=feedback_items if feedback_items else None,
        )


def skill_to_dict(skill: SkillSpec, include_body: bool = False) -> dict:
    data = {
        "name": skill.name,
        "description": skill.description,
        "applies_to": skill.applies_to,
        "default_enabled": skill.default_enabled,
        "priority": skill.priority,
        "path": skill.path,
    }
    if include_body:
        data["body"] = skill.body
    return data
