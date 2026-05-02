"""Universal AI-Physicist: Universal Runner

Replaces template-based execution with LLM-generated code.
The LLM writes complete experiment.py from scratch; we execute it,
capture results, and feed back errors for correction.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import traceback
from dataclasses import asdict
from pathlib import Path
from typing import Callable

from ai_scientist.universal_verifier import (
    VerificationReport,
    report_to_feedback,
    verify_experiment,
    write_verification_report,
)
from ai_scientist.symbolic_toolkit import toolkit_prompt_block


MAX_CODE_GENERATION_RETRIES = 3
CODE_GENERATION_TIMEOUT = 120.0


def _experiment_generation_prompt(
    topic: str,
    idea: dict,
    task_prefix: str,
    previous_attempt: str | None = None,
    previous_error: str | None = None,
) -> str:
    """Compose the prompt that asks LLM to write a complete experiment.py."""
    prompt_parts = [
        f"{task_prefix}",
        "",
        f"Research Topic: {topic}",
        f"Idea: {json.dumps(idea, indent=2)}",
        "",
        "Your task: Write a COMPLETE, self-contained Python script named experiment.py that:",
        "1. Investigates the above topic/idea using appropriate physics methods.",
        "2. Is fully runnable with: python experiment.py --out_dir=run_0",
        "3. Saves its main results to run_0/final_info.json with this structure:",
        "   { '<experiment_name>': { 'means': { 'summary': {...}, 'observations': [...] } } }",
        "4. Optionally saves physical verification checks to run_0/verification.json:",
        "   { 'passed': bool, 'checks': [ { 'name': str, 'passed': bool, 'value': float|null, 'tolerance': float|null, 'message': str } ] }",
        "5. Uses only standard scientific libraries (numpy, scipy, matplotlib, sympy if needed).",
        "6. Includes comments explaining the physics and methodology.",
        "7. Runs deterministically (set random seeds if using stochastic methods).",
        "",
        toolkit_prompt_block(),
        "",
        "Return ONLY the complete Python code for experiment.py. Do NOT include markdown fences (```python). Start directly with 'import'.",
    ]

    if previous_attempt and previous_error:
        prompt_parts.extend([
            "",
            "--- PREVIOUS ATTEMPT FAILED ---",
            f"Previous code:\n{previous_attempt[:2000]}",
            f"Error/Feedback:\n{previous_error[:2000]}",
            "",
            "Please fix the issues and return a corrected complete experiment.py.",
        ])

    return "\n".join(prompt_parts)


def _plot_generation_prompt(
    topic: str,
    idea: dict,
    task_prefix: str,
    final_info_summary: str,
) -> str:
    """Compose prompt for LLM to write plot.py."""
    return (
        f"{task_prefix}\n\n"
        f"Research Topic: {topic}\n"
        f"Idea: {json.dumps(idea, indent=2)}\n\n"
        "The experiment has already run and produced results.\n"
        f"Summary of final_info.json:\n{final_info_summary}\n\n"
        "Your task: Write a COMPLETE Python script named plot.py that:\n"
        "1. Reads run_0/final_info.json and creates publication-quality figures.\n"
        "2. Saves figures as PNG files in the current directory.\n"
        "3. Uses matplotlib.\n"
        "4. Is fully runnable with: python plot.py\n\n"
        "Return ONLY the complete Python code. Start directly with 'import'."
    )


def generate_experiment_code(
    llm_call: Callable[[str, str], str],
    topic: str,
    idea: dict,
    task_prefix: str,
    workspace: Path,
) -> None:
    """Ask LLM to write experiment.py and save it to workspace."""
    prompt = _experiment_generation_prompt(topic, idea, task_prefix)
    code = llm_call(prompt, "You are an expert computational physicist. Write clean, correct Python code.")
    code = code.strip()
    if code.startswith("```"):
        code = code.split("\n", 1)[1] if "\n" in code else ""
    if code.endswith("```"):
        code = code.rsplit("\n", 1)[0]
    code = code.strip()

    exp_path = workspace / "experiment.py"
    exp_path.write_text(code, encoding="utf-8")


def generate_plot_code(
    llm_call: Callable[[str, str], str],
    topic: str,
    idea: dict,
    task_prefix: str,
    workspace: Path,
) -> None:
    """Ask LLM to write plot.py based on experiment results."""
    final_info_path = workspace / "run_0" / "final_info.json"
    summary = ""
    if final_info_path.exists():
        try:
            data = json.loads(final_info_path.read_text(encoding="utf-8"))
            summary = json.dumps(data, indent=2)[:4000]
        except Exception:
            summary = "(could not parse final_info.json)"

    prompt = _plot_generation_prompt(topic, idea, task_prefix, summary)
    code = llm_call(prompt, "You are an expert scientific visualizer. Write clean matplotlib code.")
    code = code.strip()
    if code.startswith("```"):
        code = code.split("\n", 1)[1] if "\n" in code else ""
    if code.endswith("```"):
        code = code.rsplit("\n", 1)[0]
    code = code.strip()

    plot_path = workspace / "plot.py"
    plot_path.write_text(code, encoding="utf-8")


def run_generated_experiment(workspace: Path, timeout: float = CODE_GENERATION_TIMEOUT) -> VerificationReport:
    """Execute the generated experiment.py and return verification report."""
    return verify_experiment(workspace, timeout=timeout)


def run_generated_plots(workspace: Path, timeout: float = CODE_GENERATION_TIMEOUT) -> tuple[bool, str]:
    """Execute the generated plot.py."""
    plot_path = workspace / "plot.py"
    if not plot_path.exists():
        return True, "No plot.py generated (optional)"

    result = subprocess.run(
        [sys.executable, "plot.py"],
        cwd=workspace,
        capture_output=True,
        text=True,
        timeout=timeout,
    )

    if result.returncode == 0:
        return True, result.stdout[-1000:]
    else:
        return False, result.stderr[-1500:]


def generate_and_run_experiment(
    llm_call: Callable[[str, str], str],
    topic: str,
    idea: dict,
    task_prefix: str,
    workspace: Path,
    emit: Callable[[str, str, str | None, dict | None], None],
    max_retries: int = MAX_CODE_GENERATION_RETRIES,
) -> bool:
    """Main entry: generate experiment code, run it, retry on failure."""
    workspace.mkdir(parents=True, exist_ok=True)

    previous_code: str | None = None
    previous_error: str | None = None

    for attempt in range(1, max_retries + 1):
        emit("stage_started", f"Generating experiment code (attempt {attempt}/{max_retries})", "experiment", {})

        # Generate code
        if previous_code and previous_error:
            prompt = _experiment_generation_prompt(topic, idea, task_prefix, previous_code, previous_error)
            code = llm_call(prompt, "You are an expert computational physicist. Fix the previous code.")
        else:
            generate_experiment_code(llm_call, topic, idea, task_prefix, workspace)
            code = (workspace / "experiment.py").read_text(encoding="utf-8")

        code = code.strip()
        if code.startswith("```"):
            code = code.split("\n", 1)[1] if "\n" in code else ""
        if code.endswith("```"):
            code = code.rsplit("\n", 1)[0]
        code = code.strip()
        if not code:
            exp_path = workspace / "experiment.py"
            if exp_path.exists():
                exp_path.unlink()
            previous_code = ""
            previous_error = (
                "The LLM returned an empty experiment.py. Return a complete Python script that "
                "parses --out_dir, executes the numerical method, and writes run_0/final_info.json."
            )
            emit("verifier", f"Experiment code generation returned empty output (attempt {attempt})", "experiment", {"feedback": previous_error})
            continue

        exp_path = workspace / "experiment.py"
        exp_path.write_text(code, encoding="utf-8")
        previous_code = code

        emit("llm", f"Generated experiment.py (attempt {attempt})", "experiment", {"attempt": attempt})

        # Run and verify
        report = run_generated_experiment(workspace)
        write_verification_report(workspace / "run_0" / "verification.json", report)

        if report.passed:
            emit("verifier", "Experiment verification passed", "experiment", {"checks": [asdict(c) for c in report.checks]})
            return True

        # Prepare feedback for next attempt
        previous_error = report_to_feedback(report)
        emit("verifier", f"Experiment verification failed (attempt {attempt})", "experiment", {"feedback": previous_error[:500]})

    emit("stage_failed", f"Experiment failed after {max_retries} attempts", "experiment", {})
    return False


def generate_and_run_plots(
    llm_call: Callable[[str, str], str],
    topic: str,
    idea: dict,
    task_prefix: str,
    workspace: Path,
    emit: Callable[[str, str, str | None, dict | None], None],
) -> bool:
    """Generate and run plot.py. Best-effort; failure is not fatal."""
    emit("stage_started", "Generating plot code", "plot", {})

    try:
        generate_plot_code(llm_call, topic, idea, task_prefix, workspace)
    except Exception as e:
        emit("stage_failed", f"Plot generation failed: {e}", "plot", {})
        return False

    emit("llm", "Generated plot.py", "plot", {})

    success, output = run_generated_plots(workspace)
    if success:
        emit("experiment", "Plots generated successfully", "plot", {"stdout": output})
        return True
    else:
        emit("stage_failed", f"Plot execution failed: {output}", "plot", {})
        return False
