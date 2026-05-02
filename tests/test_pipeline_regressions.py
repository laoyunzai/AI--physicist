from ai_scientist import perform_experiments


def test_perform_experiments_has_coder_prompt():
    assert hasattr(perform_experiments, "coder_prompt")
    assert "Your goal is to implement the following idea" in perform_experiments.coder_prompt
    assert "python experiment.py --out_dir=run_i" in perform_experiments.coder_prompt


from pathlib import Path

from ai_scientist.latex_utils import append_bibtex, collect_available_figures


def test_collect_available_figures_returns_strings(tmp_path):
    (tmp_path / "a.png").write_text("x", encoding="utf-8")
    figures = collect_available_figures(tmp_path)
    assert figures == ["a.png"]
    assert isinstance(figures[0], str)


def test_append_bibtex_signature_template_then_bibtex(tmp_path):
    tex = tmp_path / "template.tex"
    bib = tmp_path / "bibliography.bib"
    tex.write_text("\\bibliography{bibliography}\n", encoding="utf-8")
    bib.write_text("", encoding="utf-8")

    append_bibtex(tex, "@article{sample,title={Sample}}\n")

    assert "@article{sample" in bib.read_text(encoding="utf-8")


import json
import subprocess
import sys


def test_theory_physics_template_runs_from_template_directory():
    template_dir = Path(__file__).parent.parent / "templates" / "theory_physics"
    result = subprocess.run(
        [sys.executable, "experiment.py", "--out_dir=run_0_test"],
        cwd=str(template_dir),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    report_path = template_dir / "run_0_test" / "verification.json"
    assert report_path.exists()
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["passed"] is True
