import json
from pathlib import Path

import pytest

from ai_scientist.universal_verifier import (
    VerificationCheck,
    VerificationReport,
    check_code_executes,
    check_finite_values,
    check_output_json_exists,
    check_output_json_valid,
    check_reasonable_magnitude,
    report_to_feedback,
    write_verification_report,
)


def test_check_code_executes_fails_when_no_experiment_py(tmp_path):
    result = check_code_executes(tmp_path)
    assert not result.passed
    assert "not found" in result.message


def test_check_code_executes_succeeds_with_hello_world(tmp_path):
    exp = tmp_path / "experiment.py"
    script = (
        "import json\n"
        "from pathlib import Path\n"
        "Path('run_0').mkdir()\n"
        "data = {'test': {'means': {'summary': {}, 'observations': []}}}\n"
        "Path('run_0/final_info.json').write_text(json.dumps(data))\n"
    )
    exp.write_text(script, encoding="utf-8")
    result = check_code_executes(tmp_path)
    assert result.passed


def test_check_output_json_exists_finds_file(tmp_path):
    run_dir = tmp_path / "run_0"
    run_dir.mkdir()
    (run_dir / "final_info.json").write_text("{}", encoding="utf-8")
    result = check_output_json_exists(tmp_path)
    assert result.passed


def test_check_output_json_valid_rejects_empty_dict(tmp_path):
    run_dir = tmp_path / "run_0"
    run_dir.mkdir()
    (run_dir / "final_info.json").write_text("{}", encoding="utf-8")
    result = check_output_json_valid(tmp_path)
    assert not result.passed


def test_check_output_json_valid_accepts_nonempty_dict(tmp_path):
    run_dir = tmp_path / "run_0"
    run_dir.mkdir()
    payload = '{"key": {"means": {"summary": {}, "observations": []}}}'
    (run_dir / "final_info.json").write_text(payload, encoding="utf-8")
    result = check_output_json_valid(tmp_path)
    assert result.passed


def test_check_finite_values_passes_with_finite_numbers(tmp_path):
    run_dir = tmp_path / "run_0"
    run_dir.mkdir()
    (run_dir / "final_info.json").write_text('{"a": 1.0, "b": [2.0, 3.0]}', encoding="utf-8")
    result = check_finite_values(tmp_path)
    assert result.passed


def test_check_finite_values_fails_with_inf(tmp_path):
    run_dir = tmp_path / "run_0"
    run_dir.mkdir()
    (run_dir / "final_info.json").write_text('{"a": 1.0, "b": Infinity}', encoding="utf-8")
    result = check_finite_values(tmp_path)
    assert not result.passed


def test_check_reasonable_magnitude_passes(tmp_path):
    run_dir = tmp_path / "run_0"
    run_dir.mkdir()
    (run_dir / "final_info.json").write_text('{"energy": -1.5, "gap": 0.3}', encoding="utf-8")
    result = check_reasonable_magnitude(tmp_path)
    assert result.passed


def test_report_to_feedback_includes_failed_checks():
    report = VerificationReport(
        passed=False,
        checks=[
            VerificationCheck("a", False, None, None, "failed a"),
            VerificationCheck("b", True, None, None, "passed b"),
        ],
        stdout="",
        stderr="error",
        error="execution error",
    )
    feedback = report_to_feedback(report)
    assert "failed a" in feedback
    assert "passed b" not in feedback
    assert "execution error" in feedback


def test_write_verification_report_creates_json(tmp_path):
    report = VerificationReport(
        passed=True,
        checks=[VerificationCheck("test", True, 0.0, 0.0, "ok")],
        stdout="",
        stderr="",
        error=None,
    )
    path = tmp_path / "report.json"
    write_verification_report(path, report)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["passed"] is True
    assert len(data["checks"]) == 1
