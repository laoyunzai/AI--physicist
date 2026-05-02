"""Universal AI-Physicist: Universal Orchestrator

Replaces web_orchestrator.py with a fully LLM-driven pipeline.
No fixed templates. No hard-coded Ising references.
Task type influences prompt style only.
"""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from ai_scientist.prompting import compose_stage_prompt
from ai_scientist.skills import SkillRegistry
from ai_scientist.task_router import TaskProfile, TaskType, route_task, task_prompt_prefix
from ai_scientist.universal_runner import (
    generate_and_run_experiment,
    generate_and_run_plots,
)
from ai_scientist.web_runner import (
    ObservableRunContext,
    discover_artifacts,
)

StageAdapter = Callable[[ObservableRunContext, list[str]], None]


@dataclass(frozen=True)
class UniversalRunAdapters:
    idea: StageAdapter
    novelty: StageAdapter
    plan: StageAdapter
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


def _prefix_with_skill_blocks(context: ObservableRunContext, stage: str, prefix: str) -> str:
    blocks = _skill_blocks(context, stage)
    if not blocks:
        return prefix
    return "\n\n".join([prefix, "Selected skill guidance for this stage:", *blocks])


def _parse_json(raw: str) -> dict:
    """Extract JSON from LLM response."""
    candidates = re.findall(r"```json(.*?)```", raw, re.DOTALL) or re.findall(r"\{.*\}", raw, re.DOTALL) or [raw]
    for candidate in candidates:
        try:
            return json.loads(candidate.strip())
        except json.JSONDecodeError:
            continue
    raise ValueError("LLM did not return valid JSON")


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


def _load_task_profile(context: ObservableRunContext, llm_call: Callable[[str, str], str] | None = None) -> TaskProfile:
    """Load or infer task profile for this run."""
    context.workspace_dir.mkdir(parents=True, exist_ok=True)
    profile_path = context.workspace_dir / "task_profile.json"
    if profile_path.exists():
        data = json.loads(profile_path.read_text(encoding="utf-8"))
        return TaskProfile(TaskType(data.get("task_type", "auto")), data.get("confidence", 0.5), data.get("reasoning", ""))

    user_task_type = TaskType(getattr(context, "task_type", "auto") or "auto")
    profile = route_task(context.topic, user_task_type=user_task_type, llm_call=llm_call)
    profile_path.write_text(json.dumps({
        "task_type": profile.task_type.value,
        "confidence": profile.confidence,
        "reasoning": profile.reasoning,
    }, indent=2), encoding="utf-8")
    return profile


# ---------------------------------------------------------------------------
# Stage adapters
# ---------------------------------------------------------------------------

def make_idea_adapter(llm_call):
    def adapter(context: ObservableRunContext, feedback: list[str]) -> None:
        profile = _load_task_profile(context, llm_call)
        prefix = task_prompt_prefix(profile)

        prompt = compose_stage_prompt(
            base_prompt=f"{prefix}\n\nCreate one feasible physics research idea as strict JSON.",
            topic=context.topic,
            stage="idea",
            skill_blocks=_skill_blocks(context, "idea"),
            feedback=feedback,
        )
        raw = llm_call(prompt, "You are AI-Physicist. Return only JSON.")
        idea = _parse_json(raw)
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
            note = (
                "# Novelty note\n\n"
                f"Topic: {context.topic}\n\n"
                "Conservative assessment: treat as exploratory unless literature search supports novelty claims.\n"
            )
            (context.workspace_dir / "novelty_note.md").write_text(note, encoding="utf-8")
        context.emit("llm", "Wrote novelty assessment", "novelty", {})
    return adapter


def make_plan_adapter(llm_call):
    def adapter(context: ObservableRunContext, feedback: list[str]) -> None:
        profile = _load_task_profile(context, llm_call)
        prefix = task_prompt_prefix(profile)
        idea_path = context.workspace_dir / "idea.json"
        idea = json.loads(idea_path.read_text(encoding="utf-8")) if idea_path.exists() else {}

        prompt = compose_stage_prompt(
            base_prompt=(
                f"{prefix}\n\n"
                "Write a concise research plan for the following idea. "
                "Include: (1) methodology, (2) key equations or models, (3) expected observables, "
                "(4) verification strategy, (5) anticipated figures.\n\n"
                f"Idea: {json.dumps(idea, indent=2)}"
            ),
            topic=context.topic,
            stage="plan",
            skill_blocks=_skill_blocks(context, "plan"),
            feedback=feedback,
        )
        plan = llm_call(prompt, "You are a physics research planner.")
        (context.workspace_dir / "research_plan.md").write_text(plan, encoding="utf-8")
        context.emit("llm", "Wrote research plan", "plan", {})
    return adapter


def make_experiment_adapter(llm_call):
    def adapter(context: ObservableRunContext, feedback: list[str]) -> None:
        profile = _load_task_profile(context)
        prefix = _prefix_with_skill_blocks(context, "experiment", task_prompt_prefix(profile))
        idea_path = context.workspace_dir / "idea.json"
        idea = json.loads(idea_path.read_text(encoding="utf-8")) if idea_path.exists() else {}

        success = generate_and_run_experiment(
            llm_call=llm_call,
            topic=context.topic,
            idea=idea,
            task_prefix=prefix,
            workspace=context.workspace_dir,
            emit=context.emit,
        )
        if not success:
            raise RuntimeError("Experiment generation failed after all retries")
        context.emit("experiment", "Experiment completed", "experiment", {})
    return adapter


def make_verification_adapter():
    def adapter(context: ObservableRunContext, feedback: list[str]) -> None:
        from ai_scientist.universal_verifier import verify_experiment, write_verification_report
        report = verify_experiment(context.workspace_dir)
        write_verification_report(context.workspace_dir / "verification_summary.json", report)

        failed = [c for c in report.checks if not c.passed]
        summary = {
            "passed": report.passed,
            "num_checks": len(report.checks),
            "failed": [{"name": c.name, "message": c.message} for c in failed],
            "human_feedback": feedback,
        }
        (context.workspace_dir / "verification_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        context.emit("verifier", "Verification passed" if report.passed else "Verification failed", "verification", summary)
        if failed and not report.passed:
            raise RuntimeError("Physics verification failed")
    return adapter


def make_plot_adapter(llm_call):
    def adapter(context: ObservableRunContext, feedback: list[str]) -> None:
        profile = _load_task_profile(context)
        prefix = _prefix_with_skill_blocks(context, "plot", task_prompt_prefix(profile))
        idea_path = context.workspace_dir / "idea.json"
        idea = json.loads(idea_path.read_text(encoding="utf-8")) if idea_path.exists() else {}

        generate_and_run_plots(
            llm_call=llm_call,
            topic=context.topic,
            idea=idea,
            task_prefix=prefix,
            workspace=context.workspace_dir,
            emit=context.emit,
        )
    return adapter


def make_writeup_adapter(llm_call):
    def adapter(context: ObservableRunContext, feedback: list[str]) -> None:
        profile = _load_task_profile(context)
        prefix = task_prompt_prefix(profile)

        final_info_path = context.workspace_dir / "run_0" / "final_info.json"
        verification_path = context.workspace_dir / "verification_summary.json"
        plan_path = context.workspace_dir / "research_plan.md"

        final_info = final_info_path.read_text(encoding="utf-8") if final_info_path.exists() else "{}"
        verification = verification_path.read_text(encoding="utf-8") if verification_path.exists() else "{}"
        plan = plan_path.read_text(encoding="utf-8") if plan_path.exists() else "No plan available."

        # Collect available figures
        figures = []
        for path in context.workspace_dir.iterdir():
            if path.is_file() and path.suffix.lower() in {".png", ".pdf", ".jpg", ".jpeg"}:
                figures.append(path.name)

        # Adaptive prompt based on task type
        if profile.task_type == TaskType.SYMBOLIC:
            structure_hint = (
                "Structure: Abstract → Introduction → Analytical Derivation → Key Results → "
                "Verification → Discussion → Conclusion. Focus on equations and derivations."
            )
        elif profile.task_type == TaskType.NUMERICAL:
            structure_hint = (
                "Structure: Abstract → Introduction → Model & Method → Results → "
                "Convergence Analysis → Discussion → Conclusion. Focus on data and figures."
            )
        elif profile.task_type == TaskType.MIXED:
            structure_hint = (
                "Structure: Abstract → Introduction → Analytical Derivation → Numerical Verification → "
                "Results → Discussion → Conclusion. Connect theory and numerics explicitly."
            )
        elif profile.task_type == TaskType.LITERATURE:
            structure_hint = (
                "Structure: Abstract → Introduction → Background & Related Work → "
                "Critical Analysis → Synthesis → Conclusion. Focus on conceptual depth."
            )
        else:
            structure_hint = (
                "Structure: Abstract → Introduction → Method → Results → Discussion → Conclusion. "
                "Choose the most appropriate structure for your topic."
            )

        prompt = compose_stage_prompt(
            base_prompt=(
                f"{prefix}\n\n"
                "Write a physics paper in LaTeX based on the actual experimental results.\n\n"
                f"{structure_hint}\n\n"
                f"Research Plan:\n{plan}\n\n"
                f"final_info.json:\n{final_info}\n\n"
                f"verification_summary.json:\n{verification}\n\n"
                f"Available figures: {figures}\n\n"
                "Use ONLY numerical values and figures present in the artifacts. "
                "If you return only sections instead of a full document, they will be wrapped in a minimal LaTeX document."
            ),
            topic=context.topic,
            stage="writeup",
            skill_blocks=_skill_blocks(context, "writeup"),
            feedback=feedback,
        )
        raw_tex = llm_call(prompt, "You are a theoretical physics paper writer. Return LaTeX only.")
        if raw_tex.strip():
            tex = _wrap_latex_if_needed(raw_tex, f"Study of {context.topic}")
            (context.workspace_dir / "paper_draft.tex").write_text(tex, encoding="utf-8")
        else:
            # Fallback minimal draft
            tex = _fallback_paper(context, final_info, verification)
            (context.workspace_dir / "paper_draft.tex").write_text(tex, encoding="utf-8")
        context.emit("writeup", "Wrote paper_draft.tex", "writeup", {"path": str(context.workspace_dir / "paper_draft.tex")})
    return adapter


def make_review_adapter(llm_call):
    def adapter(context: ObservableRunContext, feedback: list[str]) -> None:
        profile = _load_task_profile(context)
        prefix = task_prompt_prefix(profile)

        draft_path = context.workspace_dir / "paper_draft.tex"
        draft = draft_path.read_text(encoding="utf-8") if draft_path.exists() else ""

        prompt = compose_stage_prompt(
            base_prompt=(
                f"{prefix}\n\n"
                "Review the generated physics paper for soundness. Check:\n"
                "1. Consistency between claims and actual numerical results\n"
                "2. Dimensional consistency of equations (if present)\n"
                "3. Validity of analytical limits or approximations\n"
                "4. Figure support for key claims\n"
                "5. Reproducibility of methods described\n"
                "6. Scope and limitations are honestly stated\n\n"
                f"Paper draft:\n{draft[:8000]}"
            ),
            topic=context.topic,
            stage="review",
            skill_blocks=_skill_blocks(context, "review"),
            feedback=feedback,
        )
        review = llm_call(prompt, "You are a rigorous physics reviewer.")
        if review.strip():
            (context.workspace_dir / "review.txt").write_text(review, encoding="utf-8")
        else:
            review = (
                "# Automated review\n\n"
                "The draft is suitable as an exploratory study. "
                "It needs independent replication and literature comparison before being treated as a research contribution.\n"
            )
            (context.workspace_dir / "review.txt").write_text(review, encoding="utf-8")
        context.emit("review", "Wrote review note", "review", {})
    return adapter


def _fallback_paper(context: ObservableRunContext, final_info: str, verification: str) -> str:
    """Minimal fallback if LLM writeup fails completely."""
    return rf"""\documentclass{{article}}
\usepackage{{graphicx,amsmath,hyperref}}
\title{{Study of {context.topic}}}
\author{{AI-Physicist}}
\date{{}}
\begin{{document}}
\maketitle
\begin{{abstract}}
We present an automated study of ``{context.topic}'' generated by the Universal AI-Physicist system.
The research was conducted through LLM-driven code generation, execution, and verification.
\end{{abstract}}
\section{{Introduction}}
This paper explores {context.topic} using computational methods.
\section{{Method}}
The experiment was generated automatically and executed to produce observational data.
\section{{Results}}
The automated run produced the following results:
\begin{{verbatim}}
{final_info[:3000]}
\end{{verbatim}}
\section{{Verification}}
Verification summary: {verification[:1000]}
\section{{Conclusion}}
This work demonstrates the capability of automated AI-driven physics research.
Further validation through independent replication and peer review is needed.
\end{{document}}
"""


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

async def run_universal_pipeline(context: ObservableRunContext, adapters: UniversalRunAdapters) -> None:
    """Run the full universal AI-Physicist pipeline."""
    stages = [
        ("idea", adapters.idea),
        ("novelty", adapters.novelty),
        ("plan", adapters.plan),
        ("experiment", adapters.experiment),
        ("verification", adapters.verification),
        ("plot", adapters.plot),
        ("writeup", adapters.writeup),
        ("review", adapters.review),
    ]

    for stage_name, adapter in stages:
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
