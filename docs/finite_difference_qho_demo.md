# Finite-Difference Quantum Harmonic Oscillator Demo

This demo is intended to be the simplest reliable numerical-notes task for AI-Physicist.

## Frontend Settings

- Topic: `一维量子谐振子的有限差分数值求解，并与解析能级对比。`
- Execution: `Real LLM run`
- Task type: `numerical`
- Skill: keep `finite-difference-qho-notes` selected
- Runner: `linear`

## Expected Method

The selected skill steers the experiment stage toward a deterministic NumPy-only script:

- Use dimensionless units with hbar = m = omega = 1.
- Discretize `H = -0.5 d^2/dx^2 + 0.5 x^2` on a uniform grid.
- Diagonalize the finite-difference Hamiltonian with `numpy.linalg.eigh`.
- Compare the first five numerical levels with `E_n = n + 0.5`.
- Run a small grid convergence check.

## Expected Artifacts

A successful run should produce:

- `experiment.py`
- `run_0/final_info.json`
- `run_0/verification.json`
- `run_0/notes.md`
- `qho_energy_comparison.png`
- `qho_error_convergence.png`
- `paper_draft.tex`

The generated notes/paper should avoid novelty claims and should present the task as a standard benchmark.
