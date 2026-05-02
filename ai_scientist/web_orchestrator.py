import asyncio
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from ai_scientist.prompting import compose_stage_prompt
from ai_scientist.skills import SkillRegistry
from ai_scientist.web_runner import (
    ObservableRunContext,
    _copy_template,
    _run_template_experiment,
    _run_template_plotting,
    _summarize_verification,
    _write_novelty_note,
    _write_paper_draft,
    _write_review_note,
    discover_artifacts,
)

StageAdapter = Callable[[ObservableRunContext, list[str]], None]


@dataclass(frozen=True)
class WebRunAdapters:
    idea: StageAdapter
    novelty: StageAdapter
    experiment: StageAdapter
    verification: StageAdapter
    plot: StageAdapter
    writeup: StageAdapter
    review: StageAdapter


def _default_skill_registry() -> SkillRegistry:
    return SkillRegistry(Path(__file__).resolve().parents[1] / "skills")


def _skill_blocks(context: ObservableRunContext, stage: str, registry: SkillRegistry | None = None) -> list[str]:
    registry = registry or _default_skill_registry()
    blocks = []
    for skill_name in context.selected_skills:
        try:
            skill = registry.get_skill(skill_name)
        except KeyError:
            continue
        if stage in skill.applies_to:
            blocks.append(f"## Skill: {skill.name}\n{skill.body}")
    return blocks


def _parse_idea_json(raw: str) -> dict:
    candidates = re.findall(r"```json(.*?)```", raw, re.DOTALL) or re.findall(r"\{.*\}", raw, re.DOTALL) or [raw]
    for candidate in candidates:
        try:
            return json.loads(candidate.strip())
        except json.JSONDecodeError:
            continue
    raise ValueError("LLM did not return valid idea JSON")


def _wrap_latex_if_needed(body: str, title: str) -> str:
    if "\\documentclass" in body:
        return body
    return (
        "\\documentclass{article}\n"
        "\\usepackage{graphicx,amsmath,hyperref}\n"
        f"\\title{{{title}}}\n"
        "\\author{AI-Physicist}\n"
        "\\date{}\n"
        "\\begin{document}\n"
        "\\maketitle\n"
        f"{body}\n"
        "\\end{document}\n"
    )


async def run_real_llm_pipeline(context: ObservableRunContext, adapters: WebRunAdapters) -> None:
    for stage_name, adapter in [
        ("idea", adapters.idea),
        ("novelty", adapters.novelty),
        ("experiment", adapters.experiment),
        ("verification", adapters.verification),
        ("plot", adapters.plot),
        ("writeup", adapters.writeup),
        ("review", adapters.review),
    ]:
        if not await context.enter_stage(stage_name):
            return
        context.emit("stage_started", f"Starting {stage_name}", stage_name, {})
        feedback = context.consume_feedback(stage_name)
        if feedback:
            context.emit("human_feedback_consumed", "Consumed human feedback", stage_name, {"feedback": feedback})
        await asyncio.to_thread(adapter, context, feedback)
        context.emit("stage_completed", f"Completed {stage_name}", stage_name, {})
    artifacts = discover_artifacts(context.workspace_dir)
    context.emit("artifact", f"Discovered {len(artifacts)} artifacts", "review", {"artifacts": artifacts})


def make_idea_adapter(llm_call):
    def adapter(context: ObservableRunContext, feedback: list[str]) -> None:
        prompt = compose_stage_prompt(
            base_prompt="Create one feasible theoretical physics research idea as strict JSON.",
            topic=context.topic,
            stage="idea",
            skill_blocks=_skill_blocks(context, "idea"),
            feedback=feedback,
        )
        raw = llm_call(prompt, "You are AI-Physicist. Return only JSON.")
        idea = _parse_idea_json(raw)
        context.workspace_dir.mkdir(parents=True, exist_ok=True)
        (context.workspace_dir / "idea.json").write_text(json.dumps(idea, indent=2), encoding="utf-8")
        context.emit("llm", "Generated idea JSON", "idea", {"idea": idea})
    return adapter


def make_novelty_adapter(llm_call):
    def adapter(context: ObservableRunContext, feedback: list[str]) -> None:
        idea_path = context.workspace_dir / "idea.json"
        idea = json.loads(idea_path.read_text(encoding="utf-8")) if idea_path.exists() else {}
        prompt = compose_stage_prompt(
            base_prompt=(
                "Assess the novelty of this physics idea conservatively. Return a brief markdown note.\n\n"
                f"Idea JSON:\n{json.dumps(idea, indent=2)}"
            ),
            topic=context.topic,
            stage="novelty",
            skill_blocks=_skill_blocks(context, "novelty"),
            feedback=feedback,
        )
        note = llm_call(prompt, "You are a physics novelty reviewer. Be conservative.")
        if note.strip():
            (context.workspace_dir / "novelty_note.md").write_text(note, encoding="utf-8")
        else:
            _write_novelty_note(context, feedback)
        context.emit("llm", "Wrote novelty assessment", "novelty", {})
    return adapter


def make_experiment_adapter(use_aider: bool = False):
    def adapter(context: ObservableRunContext, feedback: list[str]) -> None:
        if use_aider:
            raise NotImplementedError("Aider experiment path is not implemented in the web runner yet.")
        _copy_template(context)
        _run_template_experiment(context, feedback)
        context.emit("experiment", "Experiment completed", "experiment", {})
    return adapter


def make_verification_adapter():
    def adapter(context: ObservableRunContext, feedback: list[str]) -> None:
        _summarize_verification(context, feedback)
        context.emit("verifier", "Verification summarized", "verification", {})
    return adapter


def make_plot_adapter():
    def adapter(context: ObservableRunContext, feedback: list[str]) -> None:
        _run_template_plotting(context, feedback)
        context.emit("experiment", "Plotting completed", "plot", {})
    return adapter


def make_writeup_adapter(llm_call):
    def adapter(context: ObservableRunContext, feedback: list[str]) -> None:
        final_info_path = context.workspace_dir / "run_0" / "final_info.json"
        verification_path = context.workspace_dir / "verification_summary.json"
        final_info = final_info_path.read_text(encoding="utf-8") if final_info_path.exists() else "{}"
        verification = verification_path.read_text(encoding="utf-8") if verification_path.exists() else "{}"
        prompt = compose_stage_prompt(
            base_prompt=(
                "Write a concise theoretical physics paper in LaTeX. Use only the numerical values present in the artifacts. "
                "If you return only sections instead of a full document, they will be wrapped in a minimal LaTeX document.\n\n"
                f"final_info.json:\n{final_info}\n\n"
                f"verification_summary.json:\n{verification}\n\n"
                "Available figures: gap_vs_field.png, magnetization_vs_field.png"
            ),
            topic=context.topic,
            stage="writeup",
            skill_blocks=_skill_blocks(context, "writeup"),
            feedback=feedback,
        )
        raw_tex = llm_call(prompt, "You are a theoretical physics paper writer. Return LaTeX only.")
        if raw_tex.strip():
            tex = _wrap_latex_if_needed(raw_tex, f"Computational Study of {context.topic}")
            (context.workspace_dir / "paper_draft.tex").write_text(tex, encoding="utf-8")
        else:
            _write_paper_draft(context, feedback)
        context.emit("writeup", "Wrote paper_draft.tex", "writeup", {"path": str(context.workspace_dir / "paper_draft.tex")})
    return adapter


def make_review_adapter(llm_call):
    def adapter(context: ObservableRunContext, feedback: list[str]) -> None:
        prompt = compose_stage_prompt(
            base_prompt=(
                "Review the generated physics paper for soundness. Check dimensional consistency, Hermiticity, "
                "conservation claims, known limits, convergence evidence, figure support, and novelty claims.\n\n"
                f"Paper draft:\n{(context.workspace_dir / 'paper_draft.tex').read_text(encoding='utf-8') if (context.workspace_dir / 'paper_draft.tex').exists() else ''}"
            ),
            topic=context.topic,
            stage="review",
            skill_blocks=_skill_blocks(context, "review"),
            feedback=feedback,
        )
        review = llm_call(prompt, "You are a theoretical physics reviewer. Be rigorous.")
        if review.strip():
            (context.workspace_dir / "review.txt").write_text(review, encoding="utf-8")
        else:
            _write_review_note(context, feedback)
        context.emit("review", "Wrote review note", "review", {})
    return adapter
