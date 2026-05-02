import asyncio
import json
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable


EmitFn = Callable[[str, str, str | None, dict | None], None]
FeedbackSourceFn = Callable[[str], list[str]]
SetStatusFn = Callable[[str, str | None], None]


@dataclass
class FeedbackItem:
    target_stage: str | None
    text: str
    consumed: bool = False


class FeedbackBuffer:
    def __init__(self):
        self.items: list[FeedbackItem] = []

    def add(self, target_stage: str | None, text: str) -> None:
        self.items.append(FeedbackItem(target_stage=target_stage, text=text))

    def consume_for_stage(self, stage: str) -> list[str]:
        consumed = []
        for item in self.items:
            if not item.consumed and (item.target_stage is None or item.target_stage == stage):
                item.consumed = True
                consumed.append(item.text)
        return consumed


@dataclass
class ObservableRunContext:
    run_id: str
    topic: str
    workspace_dir: Path
    selected_skills: list[str]
    emit: EmitFn
    task_type: str = "auto"
    feedback: FeedbackBuffer = field(default_factory=FeedbackBuffer)
    cancel_requested: Callable[[], bool] = lambda: False
    pause_requested: Callable[[], bool] = lambda: False
    feedback_source: FeedbackSourceFn | None = None
    set_status: SetStatusFn | None = None
    _external_feedback_stages: set[str] = field(default_factory=set)

    def checkpoint(self, stage: str) -> bool:
        if self.cancel_requested():
            self.emit("stage_failed", "Run canceled", stage, {})
            return False
        return True

    def consume_feedback(self, stage: str) -> list[str]:
        if self.feedback_source and stage not in self._external_feedback_stages:
            for item in self.feedback_source(stage):
                self.feedback.add(stage, item)
            self._external_feedback_stages.add(stage)
        return self.feedback.consume_for_stage(stage)

    async def wait_if_paused(self, stage: str, poll_interval: float = 0.25) -> bool:
        if not self.pause_requested():
            return True
        if self.set_status:
            self.set_status("paused", stage)
        self.emit("system", "Run paused", stage, {})
        while self.pause_requested():
            if self.cancel_requested():
                self.emit("stage_failed", "Run canceled while paused", stage, {})
                return False
            await asyncio.sleep(poll_interval)
        if self.set_status:
            self.set_status("running", stage)
        self.emit("system", "Run resumed", stage, {})
        return True

    async def enter_stage(self, stage: str) -> bool:
        if not self.checkpoint(stage):
            return False
        return await self.wait_if_paused(stage)


async def run_fake_observable_pipeline(context: ObservableRunContext) -> None:
    for stage in ["idea", "novelty", "experiment", "verification", "plot", "writeup", "review"]:
        if not await context.enter_stage(stage):
            return
        context.emit("stage_started", f"Starting {stage}", stage, {})
        feedback = context.consume_feedback(stage)
        if feedback:
            context.emit("human_feedback_consumed", "Consumed human feedback", stage, {"feedback": feedback})
        await asyncio.sleep(0)
        context.emit("stage_completed", f"Completed {stage}", stage, {})


def append_human_feedback(prompt: str, feedback_items: list[str]) -> str:
    if not feedback_items:
        return prompt
    feedback = "\n".join(f"- {item}" for item in feedback_items)
    return (
        prompt
        + "\n\nHuman steering feedback received during this run:\n"
        + feedback
        + "\n\nIncorporate this feedback if it is scientifically valid, compatible with verified results, and within the current run budget."
    )


async def run_observable_ai_scientist_pipeline(context: ObservableRunContext) -> None:
    await _run_stage(context, "idea", _write_topic_idea)
    await _run_stage(context, "novelty", _write_novelty_note)
    await _run_stage(context, "experiment", _run_template_experiment)
    await _run_stage(context, "verification", _summarize_verification)
    await _run_stage(context, "plot", _run_template_plotting)
    await _run_stage(context, "writeup", _write_paper_draft)
    await _run_stage(context, "review", _write_review_note)
    artifacts = discover_artifacts(context.workspace_dir)
    context.emit("artifact", f"Discovered {len(artifacts)} artifacts", "review", {"artifacts": artifacts})


async def _run_stage(context: ObservableRunContext, stage: str, fn: Callable[[ObservableRunContext, list[str]], None]) -> None:
    if not await context.enter_stage(stage):
        raise asyncio.CancelledError(f"Run canceled before {stage}")
    context.emit("stage_started", f"Starting {stage}", stage, {})
    feedback = context.consume_feedback(stage)
    if feedback:
        context.emit("human_feedback_consumed", "Consumed human feedback", stage, {"feedback": feedback})
    await asyncio.to_thread(fn, context, feedback)
    context.emit("stage_completed", f"Completed {stage}", stage, {})


def _template_dir() -> Path:
    return Path(__file__).resolve().parents[1] / "templates" / "theory_physics"


def _copy_template(context: ObservableRunContext) -> None:
    context.workspace_dir.mkdir(parents=True, exist_ok=True)
    template_dir = _template_dir()
    for path in template_dir.iterdir():
        destination = context.workspace_dir / path.name
        if path.name.startswith("run_") or path.name == "__pycache__" or path.suffix == ".png":
            continue
        if destination.exists():
            continue
        if path.is_dir():
            shutil.copytree(path, destination)
        else:
            shutil.copy2(path, destination)


def _write_topic_idea(context: ObservableRunContext, feedback: list[str]) -> None:
    context.workspace_dir.mkdir(parents=True, exist_ok=True)
    idea = {
        "Name": "web_theory_physics_draft",
        "Title": f"Computational Study of {context.topic}",
        "Experiment": "Run the theory_physics transverse-field Ising exact-diagonalization template and verify matrix shape, Hermiticity, symmetry conservation, analytical limits, and finite-size observables.",
        "Interestingness": 6,
        "Feasibility": 8,
        "Novelty": 3,
        "SelectedSkills": context.selected_skills,
        "HumanFeedback": feedback,
    }
    (context.workspace_dir / "idea.json").write_text(json.dumps(idea, indent=2), encoding="utf-8")
    context.emit("llm", "Prepared physics idea brief from the requested topic", "idea", {"idea": idea})


def _write_novelty_note(context: ObservableRunContext, feedback: list[str]) -> None:
    note = (
        "# Novelty note\n\n"
        f"Topic: {context.topic}\n\n"
        "This MVP treats the run as a computational theory-paper smoke test rather than a novelty claim. "
        "The draft must avoid claiming a new physical discovery unless later literature search and replication nodes support it.\n"
    )
    if feedback:
        note += "\nHuman steering incorporated:\n" + "\n".join(f"- {item}" for item in feedback) + "\n"
    (context.workspace_dir / "novelty_note.md").write_text(note, encoding="utf-8")
    context.emit("llm", "Wrote conservative novelty note", "novelty", {})


def _run_template_experiment(context: ObservableRunContext, feedback: list[str]) -> None:
    _copy_template(context)
    result = subprocess.run(
        ["python", "experiment.py", "--out_dir=run_0"],
        cwd=context.workspace_dir,
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode != 0:
        raise RuntimeError(f"experiment.py failed: {result.stderr[-1500:]}")
    context.emit("experiment", "Theory physics template experiment completed", "experiment", {"stdout": result.stdout[-1000:], "stderr": result.stderr[-1000:]})


def _summarize_verification(context: ObservableRunContext, feedback: list[str]) -> None:
    path = context.workspace_dir / "run_0" / "verification.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    failed = [check for check in report.get("checks", []) if not check.get("passed")]
    summary = {
        "passed": bool(report.get("passed")),
        "num_checks": len(report.get("checks", [])),
        "failed": failed,
        "human_feedback": feedback,
    }
    (context.workspace_dir / "verification_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    context.emit("verifier", "Physics verification passed" if summary["passed"] else "Physics verification failed", "verification", summary)
    if failed:
        raise RuntimeError("Physics verification failed")


def _run_template_plotting(context: ObservableRunContext, feedback: list[str]) -> None:
    _copy_template(context)
    result = subprocess.run(
        ["python", "plot.py"],
        cwd=context.workspace_dir,
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode != 0:
        raise RuntimeError(f"plot.py failed: {result.stderr[-1500:]}")
    context.emit("experiment", "Generated gap and magnetization figures", "plot", {"figures": ["gap_vs_field.png", "magnetization_vs_field.png"]})


def _write_paper_draft(context: ObservableRunContext, feedback: list[str]) -> None:
    final_info = json.loads((context.workspace_dir / "run_0" / "final_info.json").read_text(encoding="utf-8"))
    summary = final_info["tfim_exact_diagonalization"]["means"]["summary"]
    verification = json.loads((context.workspace_dir / "verification_summary.json").read_text(encoding="utf-8"))
    feedback_text = "\n".join(f"Human feedback: {item}" for item in feedback) or "No additional human steering was provided at writeup time."
    tex = rf"""\documentclass{{article}}
\usepackage{{graphicx,amsmath,hyperref}}
\title{{Computational Study of {context.topic}}}
\author{{AI-Physicist}}
\date{{}}
\begin{{document}}
\maketitle
\begin{{abstract}}
We report an automated theory-physics smoke test for the topic ``{context.topic}'' using exact diagonalization of a transverse-field Ising chain. The run verifies matrix dimensions, Hermiticity, parity conservation where applicable, and a known analytical limit before drafting scientific claims.
\end{{abstract}}
\section{{Model and Method}}
The calculation studies a one-dimensional transverse-field Ising Hamiltonian,
\[
H = -J\sum_i \sigma_i^z\sigma_{{i+1}}^z - g\sum_i\sigma_i^x,
\]
with open and periodic boundary conditions for small system sizes.
\section{{Results}}
The baseline sweep produced {summary["num_observations"]} observations. The minimum gap at $g=1$ was {summary["min_gap_at_g1"]:.6g}. The maximum Hermiticity residual was {summary["max_hermitian_error"]:.3e}; the maximum parity-commutator norm was {summary["max_parity_commutator_norm"]:.3e}.
\begin{{figure}}[h]
\centering
\includegraphics[width=0.82\linewidth]{{gap_vs_field.png}}
\caption{{Finite-size excitation gap as a function of transverse field.}}
\end{{figure}}
\begin{{figure}}[h]
\centering
\includegraphics[width=0.82\linewidth]{{magnetization_vs_field.png}}
\caption{{Absolute longitudinal magnetization in the largest simulated chain.}}
\end{{figure}}
\section{{Verification}}
The automated verifier reported {verification["num_checks"]} checks and overall status: {verification["passed"]}.
\section{{Limitations}}
This MVP draft demonstrates a runnable AI-Physicist paper path. It should not be read as a final novelty claim without literature search, ablations, and replicated search nodes.

{feedback_text}
\end{{document}}
"""
    (context.workspace_dir / "paper_draft.tex").write_text(tex, encoding="utf-8")
    context.emit("writeup", "Wrote paper_draft.tex", "writeup", {"path": str(context.workspace_dir / "paper_draft.tex")})
    if shutil.which("pdflatex"):
        subprocess.run(["pdflatex", "-interaction=nonstopmode", "paper_draft.tex"], cwd=context.workspace_dir, capture_output=True, text=True, timeout=120)


def _write_review_note(context: ObservableRunContext, feedback: list[str]) -> None:
    review = (
        "# Automated review\n\n"
        "The generated draft is suitable as an MVP smoke test if verification passed and figures are present. "
        "It still needs a genuine novelty search, stronger ablations, and replication nodes before being treated as a research contribution.\n"
    )
    if feedback:
        review += "\nReview-stage human feedback:\n" + "\n".join(f"- {item}" for item in feedback) + "\n"
    (context.workspace_dir / "review.txt").write_text(review, encoding="utf-8")
    context.emit("review", "Wrote automated review note", "review", {})


def discover_artifacts(run_dir: Path) -> list[dict]:
    artifact_suffixes = {".pdf", ".tex", ".png", ".jpg", ".jpeg", ".json", ".txt", ".md", ".py"}
    priority = {
        "paper_draft.pdf": 0,
        "paper_draft.tex": 1,
        "review.txt": 2,
        "verification.json": 3,
        "verification_summary.json": 4,
        "final_info.json": 5,
        "research_plan.md": 6,
        "novelty_note.md": 7,
        "experiment.py": 8,
    }
    artifacts = []
    for path in run_dir.rglob("*"):
        if path.is_file() and path.suffix.lower() in artifact_suffixes:
            artifacts.append({"path": str(path), "label": path.name, "kind": path.suffix.lower().lstrip(".")})
    return sorted(artifacts, key=lambda item: (priority.get(item["label"], 100), item["label"], item["path"]))
