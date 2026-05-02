"""Universal AI-Physicist: Universal Verifier

Generic verification framework for LLM-generated experiments.
Checks code executability, output format, and heuristic physical plausibility.
Failed checks are fed back to LLM for correction.
"""

from __future__ import annotations

import json
import subprocess
import sys
import traceback
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np


@dataclass(frozen=True)
class VerificationCheck:
    name: str
    passed: bool
    value: float | None
    tolerance: float | None
    message: str


@dataclass(frozen=True)
class VerificationReport:
    passed: bool
    checks: list[VerificationCheck]
    stdout: str
    stderr: str
    error: str | None


# ---------------------------------------------------------------------------
# Core checks
# ---------------------------------------------------------------------------

def check_code_executes(workspace: Path, timeout: float = 120.0) -> VerificationCheck:
    """Run experiment.py and check if it exits with code 0."""
    exp_path = workspace / "experiment.py"
    if not exp_path.exists():
        return VerificationCheck("code_executes", False, None, None, "experiment.py not found")

    result = subprocess.run(
        [sys.executable, "experiment.py", "--out_dir=run_0"],
        cwd=workspace,
        capture_output=True,
        text=True,
        timeout=timeout,
    )

    if result.returncode == 0:
        return VerificationCheck("code_executes", True, None, None, "experiment.py exited cleanly")
    else:
        stderr_tail = result.stderr[-800:] if result.stderr else ""
        return VerificationCheck("code_executes", False, float(result.returncode), 0.0, f"exit code {result.returncode}: {stderr_tail}")


def check_output_json_exists(workspace: Path) -> VerificationCheck:
    """Check if final_info.json was produced."""
    path = workspace / "run_0" / "final_info.json"
    if path.exists():
        return VerificationCheck("output_json_exists", True, None, None, "final_info.json found")
    return VerificationCheck("output_json_exists", False, None, None, "final_info.json missing")


def check_output_json_valid(workspace: Path) -> VerificationCheck:
    """Check if final_info.json is valid JSON with expected structure."""
    path = workspace / "run_0" / "final_info.json"
    if not path.exists():
        return VerificationCheck("output_json_valid", False, None, None, "final_info.json missing")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        # Very loose structure check: must be a dict with at least one key
        if isinstance(data, dict) and len(data) > 0:
            return VerificationCheck("output_json_valid", True, float(len(data)), 1.0, f"top-level keys: {list(data.keys())}")
        return VerificationCheck("output_json_valid", False, None, None, "JSON is not a non-empty dict")
    except json.JSONDecodeError as e:
        return VerificationCheck("output_json_valid", False, None, None, f"JSON parse error: {e}")


def check_verification_json_exists(workspace: Path) -> VerificationCheck:
    """Check if verification.json was produced (optional but recommended)."""
    path = workspace / "run_0" / "verification.json"
    if path.exists():
        return VerificationCheck("verification_json_exists", True, None, None, "verification.json found")
    return VerificationCheck("verification_json_exists", False, None, None, "verification.json missing (optional)")


def check_finite_values(workspace: Path) -> VerificationCheck:
    """Heuristic: all numeric values in final_info.json should be finite."""
    path = workspace / "run_0" / "final_info.json"
    if not path.exists():
        return VerificationCheck("finite_values", False, None, None, "final_info.json missing")

    def _collect_numbers(obj):
        if isinstance(obj, (int, float)):
            yield obj
        elif isinstance(obj, dict):
            for v in obj.values():
                yield from _collect_numbers(v)
        elif isinstance(obj, list):
            for item in obj:
                yield from _collect_numbers(item)

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        numbers = list(_collect_numbers(data))
        if not numbers:
            return VerificationCheck("finite_values", True, None, None, "No numeric values to check")

        bad = [x for x in numbers if not np.isfinite(x)]
        if bad:
            return VerificationCheck("finite_values", False, float(len(bad)), 0.0, f"{len(bad)} non-finite values found")
        return VerificationCheck("finite_values", True, float(len(numbers)), 0.0, f"All {len(numbers)} numeric values are finite")
    except Exception as e:
        return VerificationCheck("finite_values", False, None, None, f"Error checking values: {e}")


def check_reasonable_magnitude(workspace: Path, max_abs: float = 1e12) -> VerificationCheck:
    """Heuristic: no single numeric value should exceed max_abs (unless explicitly physical)."""
    path = workspace / "run_0" / "final_info.json"
    if not path.exists():
        return VerificationCheck("reasonable_magnitude", False, None, None, "final_info.json missing")

    def _collect_numbers(obj):
        if isinstance(obj, (int, float)):
            yield obj
        elif isinstance(obj, dict):
            for v in obj.values():
                yield from _collect_numbers(v)
        elif isinstance(obj, list):
            for item in obj:
                yield from _collect_numbers(item)

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        numbers = [x for x in _collect_numbers(data) if isinstance(x, float)]
        if not numbers:
            return VerificationCheck("reasonable_magnitude", True, None, None, "No float values to check")

        max_val = max(abs(x) for x in numbers)
        passed = max_val <= max_abs
        return VerificationCheck(
            "reasonable_magnitude",
            passed,
            max_val,
            max_abs,
            f"Max absolute value: {max_val:.3e}" if passed else f"Max absolute value {max_val:.3e} exceeds threshold {max_abs:.3e}",
        )
    except Exception as e:
        return VerificationCheck("reasonable_magnitude", False, None, None, f"Error: {e}")


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def verify_experiment(workspace: Path, timeout: float = 120.0) -> VerificationReport:
    """Run all checks and return a report."""
    stdout = ""
    stderr = ""
    error = None

    # First, try to run the code and capture output
    exp_path = workspace / "experiment.py"
    if exp_path.exists():
        try:
            result = subprocess.run(
                [sys.executable, "experiment.py", "--out_dir=run_0"],
                cwd=workspace,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            stdout = result.stdout[-2000:]
            stderr = result.stderr[-2000:]
        except subprocess.TimeoutExpired:
            error = f"experiment.py timed out after {timeout}s"
            stderr = "Timeout"
        except Exception as e:
            error = str(e)
            stderr = traceback.format_exc()[-2000:]

    checks = [
        check_code_executes(workspace, timeout),
        check_output_json_exists(workspace),
        check_output_json_valid(workspace),
        check_verification_json_exists(workspace),
        check_finite_values(workspace),
        check_reasonable_magnitude(workspace),
    ]

    # Override code_executes check if we already ran it above
    if error and checks[0].passed:
        checks = [VerificationCheck("code_executes", False, None, None, f"execution error: {error}")] + checks[1:]

    passed = all(c.passed for c in checks)
    return VerificationReport(passed=passed, checks=checks, stdout=stdout, stderr=stderr, error=error)


def report_to_feedback(report: VerificationReport) -> str:
    """Convert a failed verification report into feedback text for LLM correction."""
    lines = ["# Experiment Verification Feedback", ""]
    if report.error:
        lines.append(f"**Execution Error**: {report.error}")
        lines.append("")
    if report.stderr:
        lines.append("**stderr tail**:")
        lines.append(f"```\n{report.stderr}\n```")
        lines.append("")

    failed = [c for c in report.checks if not c.passed]
    if failed:
        lines.append(f"**Failed Checks** ({len(failed)} of {len(report.checks)}):")
        for check in failed:
            lines.append(f"- `{check.name}`: {check.message}")
        lines.append("")
        lines.append("Please fix the issues and regenerate the experiment code.")
    else:
        lines.append("All checks passed.")

    return "\n".join(lines)


def write_verification_report(path: Path, report: VerificationReport) -> None:
    """Write verification report to JSON file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "passed": report.passed,
        "checks": [asdict(c) for c in report.checks],
        "stdout": report.stdout,
        "stderr": report.stderr,
        "error": report.error,
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
