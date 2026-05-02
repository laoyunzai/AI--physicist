# AI-Physicist Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build an AI-Physicist path that first proves the existing AI-Scientist pipeline can produce a computational theoretical physics paper, then adds physics verification, then upgrades experiment search toward the 2026 paper's stronger tree-search/template-free workflow.

**Architecture:** Keep the current AI-Scientist lifecycle intact for the first milestone: idea generation, novelty check, code execution, plotting, LaTeX write-up, and review. Add `templates/theory_physics` as a RevTeX-based exact-diagonalization template, then add a small verifier module that writes structured checks into every run result. Only after that is stable, add a separate staged tree-search runner so the original linear runner remains available.

**Tech Stack:** Python 3.11, NumPy, SciPy, Matplotlib, PyTest, RevTeX LaTeX template, Semantic Scholar/OpenAlex search already present in the repository.

---

## Scope

This is a three-phase roadmap with independent acceptance points:

1. **MVP physics template:** Add `templates/theory_physics` and prove the unmodified linear pipeline can generate a RevTeX-style computational theory paper.
2. **Physics verifier:** Add reusable checks for Hermiticity, matrix shape, conservation laws, known limits, finite-size convergence, and seed reproducibility; surface failures to the experiment agent and write-up.
3. **Staged tree-search/template-free upgrade:** Add a separate experimental runner with stages for preliminary investigation, hyperparameter/parameter sweeps, main agenda, ablations, replications, aggregation, and figure critique.

The first implementation pass should complete Phase 1 and the template-level part of Phase 2. The full tree-search system is intentionally a separate milestone because it changes scheduling, persistence, and model orchestration.

## File Structure

Create or modify these files inside `/Users/yeyuanphy/projects/paper—agent/AI-Scientist`:

- Create `tests/test_latex_utils.py`: tests bibliography and figure handling for RevTeX/external-bib templates.
- Create `tests/test_physics_verifier.py`: tests the verifier functions with small matrices and deterministic synthetic results.
- Create `ai_scientist/latex_utils.py`: helper functions for embedded `filecontents` bibliographies and external `.bib` files.
- Modify `ai_scientist/perform_writeup.py`: use `latex_utils` when appending citations and validating figures/bibliography.
- Create `ai_scientist/physics_verifier.py`: reusable verification API.
- Modify `ai_scientist/perform_experiments.py`: include verification summaries in the prompt after each run when the experiment emits `verification.json`.
- Create `templates/theory_physics/prompt.json`: domain prompt for computational/theoretical physics ideas.
- Create `templates/theory_physics/seed_ideas.json`: high-quality seed ideas for 1D transverse-field Ising exact diagonalization.
- Create `templates/theory_physics/experiment.py`: baseline exact-diagonalization experiment.
- Create `templates/theory_physics/plot.py`: plots gap, magnetization, finite-size drift, and verifier status.
- Create `templates/theory_physics/latex/template.tex`: RevTeX paper template adapted from `/Users/yeyuanphy/projects/paper—agent/arXiv-2604.24760v1/main.tex`.
- Create `templates/theory_physics/latex/bibliography.bib`: starter physics bibliography, seeded from `/Users/yeyuanphy/projects/paper—agent/arXiv-2604.24760v1/bibliography.bib` plus the AI Scientist citation.
- Create `docs/ai_physicist.md`: user-facing notes for running the template.

Phase 3 adds these files after Phases 1 and 2 pass:

- Create `ai_scientist/experiment_tree.py`: dataclasses for tree nodes, stages, node status, metrics, and artifacts.
- Create `ai_scientist/staged_experiments.py`: stage manager and node expansion loop.
- Modify `launch_scientist.py`: add `--experiment-runner linear|staged-tree`, `--tree-budget`, and `--tree-workers`.
- Create `tests/test_experiment_tree.py`: stage transitions and node serialization tests.

---

## Phase 1: MVP Physics Template

### Task 1: Add LaTeX Utilities For External Bib Files

**Files:**
- Create: `ai_scientist/latex_utils.py`
- Test: `tests/test_latex_utils.py`
- Modify: `ai_scientist/perform_writeup.py`

- [ ] **Step 1: Write failing tests for bibliography detection**

Create `tests/test_latex_utils.py`:

```python
from pathlib import Path

from ai_scientist.latex_utils import (
    append_bibtex,
    bibliography_mode,
    collect_available_figures,
)


def test_bibliography_mode_detects_embedded_filecontents(tmp_path):
    tex = tmp_path / "template.tex"
    tex.write_text(
        "\\begin{filecontents}{references.bib}\n"
        "@article{existing,title={Existing}}\n"
        "\\end{filecontents}\n"
        "\\bibliography{references}\n",
        encoding="utf-8",
    )

    mode = bibliography_mode(tex)

    assert mode.kind == "embedded"
    assert mode.filename == "references.bib"


def test_bibliography_mode_detects_external_bibliography(tmp_path):
    tex = tmp_path / "template.tex"
    bib = tmp_path / "bibliography.bib"
    tex.write_text("\\bibliography{bibliography}\n", encoding="utf-8")
    bib.write_text("@article{existing,title={Existing}}\n", encoding="utf-8")

    mode = bibliography_mode(tex)

    assert mode.kind == "external"
    assert mode.path == bib


def test_append_bibtex_supports_external_bibliography(tmp_path):
    tex = tmp_path / "template.tex"
    bib = tmp_path / "bibliography.bib"
    tex.write_text("\\bibliography{bibliography}\n", encoding="utf-8")
    bib.write_text("@article{existing,title={Existing}}\n", encoding="utf-8")

    append_bibtex(tex, "@article{new,title={New}}\n")

    assert "@article{existing" in bib.read_text(encoding="utf-8")
    assert "@article{new" in bib.read_text(encoding="utf-8")


def test_collect_available_figures_includes_pdf_and_png(tmp_path):
    (tmp_path / "figure_a.png").write_text("png", encoding="utf-8")
    (tmp_path / "figure_b.pdf").write_text("pdf", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("notes", encoding="utf-8")

    figures = collect_available_figures(tmp_path)

    assert figures == ["figure_a.png", "figure_b.pdf"]
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
pytest tests/test_latex_utils.py -v
```

Expected: import failure because `ai_scientist.latex_utils` does not exist.

- [ ] **Step 3: Implement LaTeX utilities**

Create `ai_scientist/latex_utils.py`:

```python
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class BibliographyMode:
    kind: str
    filename: str
    path: Path | None


def bibliography_mode(template_path: str | Path) -> BibliographyMode:
    path = Path(template_path)
    text = path.read_text(encoding="utf-8")
    embedded = re.search(
        r"\\begin\{filecontents\}\{([^}]+\.bib)\}",
        text,
        re.DOTALL,
    )
    if embedded:
        return BibliographyMode("embedded", embedded.group(1), None)

    external = re.search(r"\\bibliography\{([^}]+)\}", text)
    if external:
        first_name = external.group(1).split(",")[0].strip()
        filename = first_name if first_name.endswith(".bib") else f"{first_name}.bib"
        return BibliographyMode("external", filename, path.parent / filename)

    raise ValueError(f"No bibliography declaration found in {path}")


def append_bibtex(template_path: str | Path, bibtex: str) -> None:
    path = Path(template_path)
    mode = bibliography_mode(path)
    if mode.kind == "embedded":
        text = path.read_text(encoding="utf-8")
        marker = r"\end{filecontents}"
        if marker not in text:
            raise ValueError(f"Embedded bibliography marker missing in {path}")
        path.write_text(text.replace(marker, f"{bibtex.rstrip()}\n{marker}", 1), encoding="utf-8")
        return

    if mode.path is None:
        raise ValueError(f"External bibliography path missing for {path}")
    existing = mode.path.read_text(encoding="utf-8") if mode.path.exists() else ""
    mode.path.write_text(f"{existing.rstrip()}\n\n{bibtex.rstrip()}\n", encoding="utf-8")


def collect_available_figures(folder: str | Path) -> list[str]:
    extensions = {".png", ".pdf", ".jpg", ".jpeg"}
    return sorted(
        item.name
        for item in Path(folder).iterdir()
        if item.is_file() and item.suffix.lower() in extensions
    )
```

- [ ] **Step 4: Run tests to verify utilities pass**

Run:

```bash
pytest tests/test_latex_utils.py -v
```

Expected: all four tests pass.

- [ ] **Step 5: Replace hardcoded bibliography insertion in `perform_writeup.py`**

Modify `ai_scientist/perform_writeup.py`:

```python
from ai_scientist.latex_utils import append_bibtex, bibliography_mode, collect_available_figures
```

In `generate_latex`, replace the embedded-only bibliography check with:

```python
    try:
        bib_mode = bibliography_mode(writeup_file)
        if bib_mode.kind == "embedded":
            references_text = re.search(
                r"\\begin{filecontents}{[^}]+}(.*?)\\end{filecontents}",
                tex_text,
                re.DOTALL,
            )
            bib_text = references_text.group(1) if references_text else ""
        else:
            bib_text = bib_mode.path.read_text(encoding="utf-8") if bib_mode.path and bib_mode.path.exists() else ""
    except ValueError:
        bib_text = ""
```

In the citation loop, replace the direct `draft.replace(r"\end{filecontents}", ...)` block with:

```python
            append_bibtex(osp.join(folder_name, "latex", "template.tex"), bibtex_string)
```

In figure checking, replace the `.png`-only listing with:

```python
    all_figs = collect_available_figures(folder)
```

- [ ] **Step 6: Run LaTeX utility tests and a syntax check**

Run:

```bash
pytest tests/test_latex_utils.py -v
python -m py_compile ai_scientist/perform_writeup.py ai_scientist/latex_utils.py
```

Expected: tests pass and compilation exits with code 0.

- [ ] **Step 7: Commit Phase 1 LaTeX support**

Run:

```bash
git add ai_scientist/latex_utils.py ai_scientist/perform_writeup.py tests/test_latex_utils.py
git commit -m "feat: support external physics bibliographies"
```

### Task 2: Add `theory_physics` Template

**Files:**
- Create: `templates/theory_physics/prompt.json`
- Create: `templates/theory_physics/seed_ideas.json`
- Create: `templates/theory_physics/experiment.py`
- Create: `templates/theory_physics/plot.py`
- Create: `templates/theory_physics/latex/template.tex`
- Create: `templates/theory_physics/latex/bibliography.bib`

- [ ] **Step 1: Create the physics prompt**

Create `templates/theory_physics/prompt.json`:

```json
{
  "system": "You are an ambitious theoretical physicist who uses symbolic reasoning and controlled numerical experiments to publish careful computational theory papers.",
  "task_description": "You are given a Python exact-diagonalization template for the one-dimensional transverse-field Ising model. The baseline computes finite-size spectra, gaps, magnetization proxies, convergence diagnostics, and verification checks. Propose physically meaningful, computationally feasible research ideas that can be tested by modifying this template. Strong ideas should include a clear model variation or observable, a known analytical limit or sanity check, finite-size or parameter convergence evidence, and plots that support or falsify the hypothesis. Avoid purely speculative claims that cannot be checked by the code."
}
```

- [ ] **Step 2: Create seed ideas**

Create `templates/theory_physics/seed_ideas.json`:

```json
[
  {
    "Name": "boundary_gap_scaling",
    "Title": "Boundary Sensitivity of Finite-Size Gap Scaling in the Transverse-Field Ising Chain",
    "Experiment": "Compare open and periodic boundary conditions for small transverse-field Ising chains. Modify the sweep to compute ground-state energy density, first excitation gap, and finite-size drift across N=4,6,8,10 for g near the critical region. Verify Hermiticity, Z2 parity conservation, and agreement with exactly solvable limits at g=0 and large g. Plot gap versus g and finite-size drift to identify which boundary condition gives cleaner finite-size scaling.",
    "Interestingness": 7,
    "Feasibility": 8,
    "Novelty": 4
  },
  {
    "Name": "longitudinal_field_breaking",
    "Title": "Diagnosing Explicit Symmetry Breaking in Small Ising Chains Through Spectral and Magnetization Probes",
    "Experiment": "Add a weak longitudinal field term and compare it to the Z2-symmetric baseline. Measure the commutator with the parity operator, gap opening, and magnetization response across field strengths. Verify that the parity conservation check passes at zero longitudinal field and fails in a controlled way when the symmetry-breaking term is enabled.",
    "Interestingness": 7,
    "Feasibility": 8,
    "Novelty": 4
  }
]
```

- [ ] **Step 3: Implement the baseline exact-diagonalization experiment**

Create `templates/theory_physics/experiment.py` with these functions and `final_info.json` format:

```python
import argparse
import json
import os
from pathlib import Path

import numpy as np
from scipy.linalg import eigh


SX = np.array([[0.0, 1.0], [1.0, 0.0]])
SZ = np.array([[1.0, 0.0], [0.0, -1.0]])
ID = np.eye(2)


def kron_all(ops):
    out = ops[0]
    for op in ops[1:]:
        out = np.kron(out, op)
    return out


def local_operator(op, site, n_sites):
    ops = [ID for _ in range(n_sites)]
    ops[site] = op
    return kron_all(ops)


def two_site_operator(op_a, site_a, op_b, site_b, n_sites):
    ops = [ID for _ in range(n_sites)]
    ops[site_a] = op_a
    ops[site_b] = op_b
    return kron_all(ops)


def build_tfim_hamiltonian(n_sites, g, coupling=1.0, periodic=False, longitudinal=0.0):
    dim = 2 ** n_sites
    hamiltonian = np.zeros((dim, dim), dtype=float)
    edge_count = n_sites if periodic else n_sites - 1
    for site in range(edge_count):
        neighbor = (site + 1) % n_sites
        hamiltonian -= coupling * two_site_operator(SZ, site, SZ, neighbor, n_sites)
    for site in range(n_sites):
        hamiltonian -= g * local_operator(SX, site, n_sites)
        if longitudinal:
            hamiltonian -= longitudinal * local_operator(SZ, site, n_sites)
    return hamiltonian


def parity_operator(n_sites):
    return kron_all([SX for _ in range(n_sites)])


def magnetization_z(state, n_sites):
    total = np.zeros((2 ** n_sites, 2 ** n_sites), dtype=float)
    for site in range(n_sites):
        total += local_operator(SZ, site, n_sites)
    return float(np.real(state.conj().T @ (total / n_sites) @ state))


def solve_observables(n_sites, g, periodic=False, longitudinal=0.0):
    hamiltonian = build_tfim_hamiltonian(n_sites, g, periodic=periodic, longitudinal=longitudinal)
    evals, evecs = eigh(hamiltonian)
    ground = evecs[:, 0]
    parity = parity_operator(n_sites)
    commutator = hamiltonian @ parity - parity @ hamiltonian
    return {
        "n_sites": n_sites,
        "g": float(g),
        "periodic": bool(periodic),
        "longitudinal": float(longitudinal),
        "energy_density": float(evals[0] / n_sites),
        "gap": float(evals[1] - evals[0]),
        "abs_magnetization_z": abs(magnetization_z(ground, n_sites)),
        "hermitian_error": float(np.linalg.norm(hamiltonian - hamiltonian.T.conj())),
        "parity_commutator_norm": float(np.linalg.norm(commutator)),
        "dimension": int(hamiltonian.shape[0]),
    }


def known_limit_checks(results):
    checks = []
    for row in results:
        if row["g"] == 0.0 and row["longitudinal"] == 0.0:
            expected = -1.0 if not row["periodic"] else -1.0
            checks.append(abs(row["energy_density"] - expected) < 0.25)
        if row["hermitian_error"] >= 1e-10:
            checks.append(False)
        if row["longitudinal"] == 0.0 and row["parity_commutator_norm"] >= 1e-10:
            checks.append(False)
    return all(checks) if checks else True


def run_baseline():
    sizes = [4, 6, 8]
    fields = [0.0, 0.5, 1.0, 1.5, 2.0]
    rows = []
    for periodic in [False, True]:
        for n_sites in sizes:
            for g in fields:
                rows.append(solve_observables(n_sites, g, periodic=periodic))
    return rows


def summarize(rows):
    critical_rows = [row for row in rows if row["g"] == 1.0]
    return {
        "min_gap_at_g1": float(min(row["gap"] for row in critical_rows)),
        "max_hermitian_error": float(max(row["hermitian_error"] for row in rows)),
        "max_parity_commutator_norm": float(max(row["parity_commutator_norm"] for row in rows)),
        "known_limits_passed": bool(known_limit_checks(rows)),
        "num_observations": len(rows),
    }


def main():
    parser = argparse.ArgumentParser(description="Run transverse-field Ising exact diagonalization")
    parser.add_argument("--out_dir", type=str, default="run_0", help="Output directory")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = run_baseline()
    summary = summarize(rows)
    final_info = {
        "tfim_exact_diagonalization": {
            "means": {
                "summary": summary,
                "observations": rows,
            }
        }
    }
    (out_dir / "final_info.json").write_text(json.dumps(final_info, indent=2), encoding="utf-8")
    (out_dir / "verification.json").write_text(
        json.dumps(
            {
                "passed": summary["known_limits_passed"] and summary["max_hermitian_error"] < 1e-10,
                "summary": summary,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Implement baseline plotting**

Create `templates/theory_physics/plot.py`:

```python
import json
from pathlib import Path

import matplotlib.pyplot as plt


def load_observations(run_dir):
    data = json.loads((Path(run_dir) / "final_info.json").read_text(encoding="utf-8"))
    return data["tfim_exact_diagonalization"]["means"]["observations"]


def plot_gap(rows, output):
    plt.figure(figsize=(6, 4))
    for periodic in [False, True]:
        for n_sites in sorted({row["n_sites"] for row in rows}):
            subset = [row for row in rows if row["periodic"] == periodic and row["n_sites"] == n_sites]
            label = f"N={n_sites}, {'PBC' if periodic else 'OBC'}"
            plt.plot([row["g"] for row in subset], [row["gap"] for row in subset], marker="o", label=label)
    plt.xlabel("Transverse field g")
    plt.ylabel("Gap")
    plt.legend(fontsize=7)
    plt.tight_layout()
    plt.savefig(output, dpi=200)
    plt.close()


def plot_magnetization(rows, output):
    plt.figure(figsize=(6, 4))
    for periodic in [False, True]:
        subset = [row for row in rows if row["periodic"] == periodic and row["n_sites"] == max(r["n_sites"] for r in rows)]
        label = "PBC" if periodic else "OBC"
        plt.plot([row["g"] for row in subset], [row["abs_magnetization_z"] for row in subset], marker="s", label=label)
    plt.xlabel("Transverse field g")
    plt.ylabel("|<Mz>|")
    plt.legend()
    plt.tight_layout()
    plt.savefig(output, dpi=200)
    plt.close()


def main():
    rows = load_observations("run_0")
    plot_gap(rows, "gap_vs_field.png")
    plot_magnetization(rows, "magnetization_vs_field.png")


if __name__ == "__main__":
    main()
```

- [ ] **Step 5: Create RevTeX template from the arXiv source**

Create `templates/theory_physics/latex/template.tex` by adapting `/Users/yeyuanphy/projects/paper—agent/arXiv-2604.24760v1/main.tex` to this minimal RevTeX structure:

```tex
\documentclass[reprint,superscriptaddress,amsmath,amssymb,aps,prx]{revtex4-2}
\usepackage[margin=1in]{geometry}
\usepackage{graphicx}
\usepackage[colorlinks=true,linkcolor=blue,allcolors=blue]{hyperref}
\usepackage{bm,amsmath,amssymb,mathtools,microtype}
\usepackage[capitalize,nameinlink]{cleveref}
\graphicspath{{../}}

\begin{document}

\title{TITLE HERE}

\author{AI-Physicist}
\affiliation{Autonomous Computational Theory Research}

\begin{abstract}
ABSTRACT HERE
\end{abstract}

\maketitle

\section{Introduction}
INTRODUCTION HERE

\section{Related Work}
RELATED WORK HERE

\section{Background}
BACKGROUND HERE

\section{Method}
METHOD HERE

\section{Experimental Setup}
EXPERIMENTAL SETUP HERE

\section{Results}
RESULTS HERE

\begin{figure}[t]
    \centering
    \includegraphics[width=\linewidth]{gap_vs_field.png}
    \caption{PLEASE FILL IN CAPTION HERE}
    \label{fig:gap}
\end{figure}

\begin{figure}[t]
    \centering
    \includegraphics[width=\linewidth]{magnetization_vs_field.png}
    \caption{PLEASE FILL IN CAPTION HERE}
    \label{fig:magnetization}
\end{figure}

\section{Conclusion}
CONCLUSION HERE

This work was generated with an AI-Physicist adaptation of The AI Scientist \cite{lu2024aiscientist}.

\bibliography{bibliography}

\end{document}
```

Create `templates/theory_physics/latex/bibliography.bib` with:

```bibtex
@article{lu2024aiscientist,
  title={The {AI} {S}cientist: Towards Fully Automated Open-Ended Scientific Discovery},
  author={Lu, Chris and Lu, Cong and Lange, Robert Tjarko and Foerster, Jakob and Clune, Jeff and Ha, David},
  journal={arXiv preprint arXiv:2408.06292},
  year={2024}
}

@book{sachdev2011quantum,
  title={Quantum Phase Transitions},
  author={Sachdev, Subir},
  year={2011},
  publisher={Cambridge University Press}
}

@article{lieb1961two,
  title={Two soluble models of an antiferromagnetic chain},
  author={Lieb, Elliott and Schultz, Theodore and Mattis, Daniel},
  journal={Annals of Physics},
  volume={16},
  number={3},
  pages={407--466},
  year={1961}
}
```

- [ ] **Step 6: Smoke-test the template baseline**

Run:

```bash
cd templates/theory_physics
python experiment.py --out_dir=run_0
python plot.py
python - <<'PY'
import json
from pathlib import Path
data = json.loads(Path("run_0/final_info.json").read_text())
summary = data["tfim_exact_diagonalization"]["means"]["summary"]
assert summary["num_observations"] == 30
assert summary["max_hermitian_error"] < 1e-10
assert Path("gap_vs_field.png").exists()
assert Path("magnetization_vs_field.png").exists()
print("theory_physics smoke test passed")
PY
```

Expected: prints `theory_physics smoke test passed`.

- [ ] **Step 7: Run one linear pipeline dry run using existing ideas**

Run:

```bash
python launch_scientist.py \
  --experiment theory_physics \
  --model gpt-4o-2024-05-13 \
  --skip-idea-generation \
  --skip-novelty-check \
  --num-ideas 1
```

Expected: the runner copies `templates/theory_physics`, executes experiments, creates plots, writes a RevTeX PDF under `results/theory_physics/<timestamp>_<idea_name>/`, and emits `review.txt`.

- [ ] **Step 8: Commit the physics template**

Run:

```bash
git add templates/theory_physics
git commit -m "feat: add theory physics template"
```

---

## Phase 2: Physics Verifier

### Task 3: Add Reusable Verification API

**Files:**
- Create: `ai_scientist/physics_verifier.py`
- Test: `tests/test_physics_verifier.py`
- Modify: `templates/theory_physics/experiment.py`

- [ ] **Step 1: Write failing verifier tests**

Create `tests/test_physics_verifier.py`:

```python
import numpy as np

from ai_scientist.physics_verifier import (
    check_conservation_commutator,
    check_finite_size_convergence,
    check_hermitian,
    check_known_limit,
    check_matrix_shape,
    check_seed_reproducibility,
)


def test_check_matrix_shape_passes_power_of_two_hamiltonian():
    report = check_matrix_shape(np.eye(8), expected_dim=8)
    assert report.passed


def test_check_hermitian_catches_non_hermitian_matrix():
    matrix = np.array([[0.0, 1.0], [0.0, 0.0]])
    report = check_hermitian(matrix, tolerance=1e-12)
    assert not report.passed


def test_check_conservation_commutator_passes_commuting_pair():
    matrix = np.diag([1.0, 2.0])
    symmetry = np.diag([1.0, -1.0])
    report = check_conservation_commutator(matrix, symmetry, tolerance=1e-12)
    assert report.passed


def test_check_known_limit_uses_absolute_tolerance():
    report = check_known_limit("energy_density_g0", value=-1.01, expected=-1.0, tolerance=0.02)
    assert report.passed


def test_check_finite_size_convergence_detects_decreasing_drift():
    report = check_finite_size_convergence(
        name="gap_drift",
        sizes=[4, 6, 8],
        values=[0.4, 0.3, 0.25],
        tolerance=0.2,
    )
    assert report.passed


def test_check_seed_reproducibility_compares_nested_results():
    def runner(seed):
        return {"energy": -1.0, "seed": seed}

    report = check_seed_reproducibility(runner, seed=123, ignored_keys={"seed"})
    assert report.passed
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
pytest tests/test_physics_verifier.py -v
```

Expected: import failure because `ai_scientist.physics_verifier` does not exist.

- [ ] **Step 3: Implement verifier**

Create `ai_scientist/physics_verifier.py`:

```python
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Iterable

import numpy as np


@dataclass(frozen=True)
class VerificationCheck:
    name: str
    passed: bool
    value: float | None
    tolerance: float | None
    message: str


def check_matrix_shape(matrix: np.ndarray, expected_dim: int) -> VerificationCheck:
    passed = matrix.shape == (expected_dim, expected_dim)
    return VerificationCheck(
        "matrix_shape",
        passed,
        float(matrix.shape[0]) if matrix.ndim == 2 else None,
        float(expected_dim),
        f"matrix shape {matrix.shape}, expected {(expected_dim, expected_dim)}",
    )


def check_hermitian(matrix: np.ndarray, tolerance: float = 1e-10) -> VerificationCheck:
    error = float(np.linalg.norm(matrix - matrix.conj().T))
    return VerificationCheck("hermiticity", error <= tolerance, error, tolerance, f"H-H^dagger norm={error:.3e}")


def check_conservation_commutator(matrix: np.ndarray, symmetry: np.ndarray, tolerance: float = 1e-10) -> VerificationCheck:
    error = float(np.linalg.norm(matrix @ symmetry - symmetry @ matrix))
    return VerificationCheck("conservation_commutator", error <= tolerance, error, tolerance, f"commutator norm={error:.3e}")


def check_known_limit(name: str, value: float, expected: float, tolerance: float) -> VerificationCheck:
    error = abs(value - expected)
    return VerificationCheck(name, error <= tolerance, float(error), float(tolerance), f"value={value:.8g}, expected={expected:.8g}")


def check_finite_size_convergence(name: str, sizes: Iterable[int], values: Iterable[float], tolerance: float) -> VerificationCheck:
    ordered = sorted(zip(sizes, values), key=lambda item: item[0])
    if len(ordered) < 3:
        return VerificationCheck(name, False, None, tolerance, "at least three sizes are required")
    drifts = [abs(ordered[i + 1][1] - ordered[i][1]) for i in range(len(ordered) - 1)]
    passed = drifts[-1] <= drifts[0] + tolerance
    return VerificationCheck(name, passed, float(drifts[-1]), float(drifts[0] + tolerance), f"drifts={drifts}")


def _strip_keys(value, ignored_keys):
    if isinstance(value, dict):
        return {k: _strip_keys(v, ignored_keys) for k, v in value.items() if k not in ignored_keys}
    if isinstance(value, list):
        return [_strip_keys(v, ignored_keys) for v in value]
    return value


def check_seed_reproducibility(runner: Callable[[int], dict], seed: int, ignored_keys: set[str] | None = None) -> VerificationCheck:
    ignored = ignored_keys or set()
    first = _strip_keys(runner(seed), ignored)
    second = _strip_keys(runner(seed), ignored)
    passed = first == second
    return VerificationCheck("seed_reproducibility", passed, None, None, "two same-seed runs match" if passed else "same-seed runs differ")


def write_verification_report(path: str | Path, checks: list[VerificationCheck]) -> None:
    payload = {
        "passed": all(check.passed for check in checks),
        "checks": [asdict(check) for check in checks],
    }
    Path(path).write_text(json.dumps(payload, indent=2), encoding="utf-8")
```

- [ ] **Step 4: Run verifier tests**

Run:

```bash
pytest tests/test_physics_verifier.py -v
python -m py_compile ai_scientist/physics_verifier.py
```

Expected: tests pass and compilation exits with code 0.

- [ ] **Step 5: Integrate verifier into `templates/theory_physics/experiment.py`**

Update the template experiment to import:

```python
from ai_scientist.physics_verifier import (
    check_conservation_commutator,
    check_hermitian,
    check_known_limit,
    check_matrix_shape,
    write_verification_report,
)
```

Add a function:

```python
def verification_checks():
    h0 = build_tfim_hamiltonian(4, 0.0, periodic=True)
    p0 = parity_operator(4)
    checks = [
        check_matrix_shape(h0, expected_dim=16),
        check_hermitian(h0),
        check_conservation_commutator(h0, p0),
    ]
    row = solve_observables(4, 0.0, periodic=True)
    checks.append(check_known_limit("periodic_g0_energy_density", row["energy_density"], expected=-1.0, tolerance=0.25))
    return checks
```

In `main()`, replace direct `verification.json` writing with:

```python
    checks = verification_checks()
    write_verification_report(out_dir / "verification.json", checks)
```

- [ ] **Step 6: Smoke-test verifier output**

Run:

```bash
cd templates/theory_physics
python experiment.py --out_dir=run_0
python - <<'PY'
import json
from pathlib import Path
report = json.loads(Path("run_0/verification.json").read_text())
assert report["passed"] is True
assert {check["name"] for check in report["checks"]} >= {"matrix_shape", "hermiticity", "conservation_commutator"}
print("physics verifier smoke test passed")
PY
```

Expected: prints `physics verifier smoke test passed`.

- [ ] **Step 7: Commit verifier**

Run:

```bash
git add ai_scientist/physics_verifier.py tests/test_physics_verifier.py templates/theory_physics/experiment.py
git commit -m "feat: add physics verification checks"
```

### Task 4: Surface Verifier Results To The Experiment Agent

**Files:**
- Modify: `ai_scientist/perform_experiments.py`

- [ ] **Step 1: Add verification summary helper**

In `ai_scientist/perform_experiments.py`, add:

```python
def load_verification_summary(cwd, run_num):
    verification_path = osp.join(cwd, f"run_{run_num}", "verification.json")
    if not osp.exists(verification_path):
        return "No verification.json was emitted for this run."
    with open(verification_path, "r") as f:
        report = json.load(f)
    checks = report.get("checks", [])
    failed = [check for check in checks if not check.get("passed")]
    if not failed:
        return f"Verification passed with {len(checks)} checks."
    failed_lines = [
        f"- {check.get('name')}: {check.get('message')}"
        for check in failed
    ]
    return "Verification failed:\n" + "\n".join(failed_lines)
```

- [ ] **Step 2: Include verifier status in successful run prompt**

In `run_experiment`, after loading `results`, add:

```python
            verification_summary = load_verification_summary(cwd, run_num)
```

Then include this block in `next_prompt`:

```python
Verification summary:
{verification_summary}

If verification failed, fix the physics or implementation issue before proposing further experiments.
```

- [ ] **Step 3: Run syntax check and template smoke test**

Run:

```bash
python -m py_compile ai_scientist/perform_experiments.py
cd templates/theory_physics
python experiment.py --out_dir=run_0
```

Expected: compilation exits with code 0 and `run_0/verification.json` exists.

- [ ] **Step 4: Commit verifier prompt integration**

Run:

```bash
git add ai_scientist/perform_experiments.py
git commit -m "feat: surface physics verification in experiment loop"
```

---

## Phase 3: Staged Tree-Search and Template-Free Upgrade

### Task 5: Add Experiment Tree Data Model

**Files:**
- Create: `ai_scientist/experiment_tree.py`
- Test: `tests/test_experiment_tree.py`

- [ ] **Step 1: Write tree model tests**

Create `tests/test_experiment_tree.py`:

```python
from ai_scientist.experiment_tree import ExperimentNode, ExperimentStage


def test_experiment_node_round_trips_dict():
    node = ExperimentNode(
        node_id="root",
        parent_id=None,
        stage=ExperimentStage.PRELIMINARY,
        status="non_buggy",
        plan="baseline",
        metrics={"score": 1.0},
        artifacts=["gap_vs_field.png"],
        verification_passed=True,
    )

    restored = ExperimentNode.from_dict(node.to_dict())

    assert restored == node


def test_stage_order_matches_research_workflow():
    assert [stage.value for stage in ExperimentStage] == [
        "preliminary",
        "parameter_tuning",
        "research_agenda",
        "ablation",
        "replication",
        "aggregation",
    ]
```

- [ ] **Step 2: Implement tree dataclasses**

Create `ai_scientist/experiment_tree.py`:

```python
from dataclasses import asdict, dataclass
from enum import Enum


class ExperimentStage(str, Enum):
    PRELIMINARY = "preliminary"
    PARAMETER_TUNING = "parameter_tuning"
    RESEARCH_AGENDA = "research_agenda"
    ABLATION = "ablation"
    REPLICATION = "replication"
    AGGREGATION = "aggregation"


@dataclass(frozen=True)
class ExperimentNode:
    node_id: str
    parent_id: str | None
    stage: ExperimentStage
    status: str
    plan: str
    metrics: dict
    artifacts: list[str]
    verification_passed: bool | None

    def to_dict(self) -> dict:
        payload = asdict(self)
        payload["stage"] = self.stage.value
        return payload

    @classmethod
    def from_dict(cls, payload: dict):
        return cls(
            node_id=payload["node_id"],
            parent_id=payload["parent_id"],
            stage=ExperimentStage(payload["stage"]),
            status=payload["status"],
            plan=payload["plan"],
            metrics=payload["metrics"],
            artifacts=payload["artifacts"],
            verification_passed=payload["verification_passed"],
        )
```

- [ ] **Step 3: Run tree tests**

Run:

```bash
pytest tests/test_experiment_tree.py -v
```

Expected: tests pass.

- [ ] **Step 4: Commit tree model**

Run:

```bash
git add ai_scientist/experiment_tree.py tests/test_experiment_tree.py
git commit -m "feat: add experiment tree model"
```

### Task 6: Add Staged Runner Interface

**Files:**
- Create: `ai_scientist/staged_experiments.py`
- Modify: `launch_scientist.py`

- [ ] **Step 1: Add launch arguments**

In `launch_scientist.py`, add arguments:

```python
    parser.add_argument(
        "--experiment-runner",
        type=str,
        default="linear",
        choices=["linear", "staged-tree"],
        help="Experiment execution strategy.",
    )
    parser.add_argument(
        "--tree-budget",
        type=int,
        default=12,
        help="Maximum number of staged experiment nodes.",
    )
    parser.add_argument(
        "--tree-workers",
        type=int,
        default=1,
        help="Number of parallel staged experiment workers.",
    )
```

- [ ] **Step 2: Create staged runner skeleton**

Create `ai_scientist/staged_experiments.py`:

```python
from ai_scientist.experiment_tree import ExperimentNode, ExperimentStage


STAGE_ORDER = [
    ExperimentStage.PRELIMINARY,
    ExperimentStage.PARAMETER_TUNING,
    ExperimentStage.RESEARCH_AGENDA,
    ExperimentStage.ABLATION,
    ExperimentStage.REPLICATION,
    ExperimentStage.AGGREGATION,
]


def stage_acceptance_rule(stage, nodes):
    non_buggy = [node for node in nodes if node.stage == stage and node.status == "non_buggy"]
    if stage == ExperimentStage.PRELIMINARY:
        return len(non_buggy) >= 1
    if stage == ExperimentStage.PARAMETER_TUNING:
        return len(non_buggy) >= 2
    if stage in {ExperimentStage.REPLICATION, ExperimentStage.AGGREGATION}:
        return len(non_buggy) >= 1
    return len(non_buggy) >= 2


def select_best_node(nodes):
    candidates = [node for node in nodes if node.status == "non_buggy"]
    if not candidates:
        return None
    return max(candidates, key=lambda node: node.metrics.get("score", 0.0))


def perform_staged_experiments(idea, folder_name, coder, baseline_results, tree_budget=12, tree_workers=1):
    raise NotImplementedError(
        "Staged experiments require node expansion prompts and worker orchestration. "
        "Use --experiment-runner linear until Task 7 is complete."
    )
```

- [ ] **Step 3: Wire runner selection without changing default behavior**

In `do_idea`, branch before `perform_experiments`:

```python
        if args.experiment_runner == "linear":
            success = perform_experiments(idea, folder_name, coder, baseline_results)
        else:
            from ai_scientist.staged_experiments import perform_staged_experiments
            success = perform_staged_experiments(
                idea,
                folder_name,
                coder,
                baseline_results,
                tree_budget=args.tree_budget,
                tree_workers=args.tree_workers,
            )
```

Refactor `do_idea` to receive `experiment_runner`, `tree_budget`, and `tree_workers` as explicit arguments instead of reading `args` directly.

- [ ] **Step 4: Run syntax checks**

Run:

```bash
python -m py_compile launch_scientist.py ai_scientist/staged_experiments.py ai_scientist/experiment_tree.py
```

Expected: compilation exits with code 0, and default `--experiment-runner linear` behavior remains unchanged.

- [ ] **Step 5: Commit staged runner interface**

Run:

```bash
git add launch_scientist.py ai_scientist/staged_experiments.py
git commit -m "feat: add staged experiment runner interface"
```

### Task 7: Implement Tree Search After MVP Validation

**Files:**
- Modify: `ai_scientist/staged_experiments.py`
- Test: `tests/test_experiment_tree.py`

- [ ] **Step 1: Add stage-specific node types**

Extend the staged runner to create these node plans:

```python
NODE_PURPOSES = {
    ExperimentStage.PRELIMINARY: "Establish a working implementation and one physically meaningful signal.",
    ExperimentStage.PARAMETER_TUNING: "Sweep numerical or physical parameters and identify stable settings.",
    ExperimentStage.RESEARCH_AGENDA: "Execute the main research comparison or model variation.",
    ExperimentStage.ABLATION: "Remove or vary one component to test causal importance.",
    ExperimentStage.REPLICATION: "Repeat the best run with changed seeds or equivalent deterministic perturbations.",
    ExperimentStage.AGGREGATION: "Aggregate previous runs into summary tables and figures.",
}
```

- [ ] **Step 2: Add node persistence**

Persist every node to:

```text
results/<experiment>/<idea>/tree/node_<node_id>.json
results/<experiment>/<idea>/tree/node_<node_id>/experiment.py
results/<experiment>/<idea>/tree/node_<node_id>/plot.py
results/<experiment>/<idea>/tree/node_<node_id>/verification.json
```

Each JSON must include `node_id`, `parent_id`, `stage`, `status`, `plan`, `metrics`, `artifacts`, `verification_passed`, `stdout_tail`, `stderr_tail`, and `runtime_seconds`.

- [ ] **Step 3: Add selection rule**

Use deterministic best-first selection for the first version:

```python
score = (
    metrics.get("physics_signal_score", 0.0)
    + metrics.get("verification_score", 0.0)
    + metrics.get("plot_score", 0.0)
    - metrics.get("runtime_penalty", 0.0)
)
```

The LLM/VLM evaluator can replace this scoring function after the tree runner is stable.

- [ ] **Step 4: Add acceptance criteria for the staged runner**

The staged runner is acceptable when:

```text
1. It creates at least one non-buggy preliminary node.
2. It creates at least two non-buggy parameter tuning nodes.
3. It creates at least two non-buggy research agenda nodes.
4. It creates at least one ablation node.
5. It creates at least two replication nodes for the best research node.
6. It creates one aggregation node with summary figures.
7. The final selected node has verification_passed=true.
```

- [ ] **Step 5: Run staged template smoke test**

Run:

```bash
python launch_scientist.py \
  --experiment theory_physics \
  --model gpt-4o-2024-05-13 \
  --skip-idea-generation \
  --skip-novelty-check \
  --experiment-runner staged-tree \
  --tree-budget 8 \
  --tree-workers 1
```

Expected: creates a `tree/` directory in the result folder, writes node JSON files, selects a verified final node, generates figures, and proceeds to write-up.

- [ ] **Step 6: Commit staged tree search**

Run:

```bash
git add ai_scientist/staged_experiments.py tests/test_experiment_tree.py launch_scientist.py
git commit -m "feat: implement staged physics tree search"
```

---

## Validation Milestones

### Milestone 1: MVP Paper

Run:

```bash
cd /Users/yeyuanphy/projects/paper—agent/AI-Scientist
python launch_scientist.py \
  --experiment theory_physics \
  --model gpt-4o-2024-05-13 \
  --skip-idea-generation \
  --skip-novelty-check \
  --num-ideas 1
```

Success criteria:

- `results/theory_physics/<run>/run_0/final_info.json` exists.
- `results/theory_physics/<run>/gap_vs_field.png` exists.
- `results/theory_physics/<run>/magnetization_vs_field.png` exists.
- `results/theory_physics/<run>/<idea_name>.pdf` exists.
- The PDF uses RevTeX/APS styling rather than ICLR styling.
- The paper mentions at least one sanity check or exactly solvable limit.

### Milestone 2: Verified Physics Runs

Run:

```bash
cd /Users/yeyuanphy/projects/paper—agent/AI-Scientist/templates/theory_physics
python experiment.py --out_dir=run_0
python -m json.tool run_0/verification.json
```

Success criteria:

- `verification.json` contains a top-level `"passed": true`.
- The check list includes matrix shape, Hermiticity, parity commutator, and at least one known-limit check.
- When a longitudinal symmetry-breaking term is introduced by an idea, the failed parity check is described as an intended controlled violation in `notes.txt` before write-up.

### Milestone 3: Staged Runner

Run:

```bash
cd /Users/yeyuanphy/projects/paper—agent/AI-Scientist
python launch_scientist.py \
  --experiment theory_physics \
  --model gpt-4o-2024-05-13 \
  --skip-idea-generation \
  --skip-novelty-check \
  --experiment-runner staged-tree \
  --tree-budget 8 \
  --tree-workers 1
```

Success criteria:

- The result folder contains `tree/node_*.json`.
- The staged runner completes all configured stages within the budget or records the exact unmet acceptance rule.
- The final paper includes an ablation or replication result instead of only a single baseline comparison.

## Design Notes

- Start with the transverse-field Ising chain because it is small, computationally cheap, and physically interpretable. It provides exact matrices, symmetries, known limits, finite-size behavior, and clean plots.
- Keep Semantic Scholar as the first literature backend. Adding an arXiv backend is valuable, but it is a separate search-provider task because current citation insertion expects BibTeX-like records.
- Keep the original linear runner as the default. The staged runner should be opt-in until it has enough tests and completed papers.
- Keep verifier checks strict but explainable. A failed check should become part of the experiment feedback loop, not just an exception.
- RevTeX support should not break the existing ICLR templates. Existing embedded `filecontents` templates and external `.bib` templates must both work.

## Self-Review

- Spec coverage: Phase 1 covers the MVP physics template and RevTeX/arXiv-template adaptation. Phase 2 covers the requested verifier checks and experiment-loop feedback. Phase 3 covers staged tree search, template-free direction, ablation, replication, aggregation, and the path toward VLM figure critique.
- Ambiguity resolved: The first physics domain is 1D transverse-field Ising exact diagonalization with optional boundary and longitudinal-field variations.
- Risk handled: Existing templates keep working through the default embedded-bibliography path and the default linear runner.
- Testing coverage: Utility tests, verifier tests, template smoke tests, and staged-tree serialization tests are included before broader runner changes.
