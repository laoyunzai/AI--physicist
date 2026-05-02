---
name: finite-difference-qho-notes
description: Stable demo path for 1D quantum harmonic oscillator finite-difference notes with analytic energy comparison.
applies_to:
  - idea
  - plan
  - experiment
  - plot
  - writeup
  - review
default_enabled: true
priority: 10
---

# Finite Difference Quantum Harmonic Oscillator Notes

Use this skill when the topic asks for a one-dimensional quantum harmonic oscillator, finite differences, numerical eigenvalues, or comparison against analytic energy levels.

If the topic is unrelated, do not force this method; only mention it as a possible analogy when useful.

## Demo Contract

Produce a concise notes-style result, not a novelty claim. The goal is to solve a standard benchmark cleanly in the available Python environment.

Use dimensionless units with hbar = m = omega = 1:

- Hamiltonian: H = -0.5 d^2/dx^2 + 0.5 x^2.
- Analytic energy levels: E_n = n + 0.5, so the first levels are 0.5, 1.5, 2.5, 3.5, 4.5.
- Use a uniform grid on [-L, L], for example L = 8 and N around 400.
- Use the second-order centered finite-difference Laplacian.
- Build the dense tridiagonal Hamiltonian with NumPy arrays.
- Prefer numpy.linalg.eigh so the demo does not depend on SciPy.
- Compare at least the first five numerical eigenvalues against analytic levels.
- Report absolute errors and one grid-convergence check, such as N = 100, 200, 400.

Recommended matrix construction:

- Let x = linspace(-L, L, N) and dx = x[1] - x[0].
- Use interior grid points x[1:-1] so the wavefunction is effectively zero at the boundaries.
- The kinetic stencil for -0.5 d^2/dx^2 has diagonal 1/dx^2 and off-diagonal -0.5/dx^2.
- The potential diagonal is 0.5 * x_interior**2.
- Therefore:
  - main_diag = 1/dx**2 + 0.5 * x_interior**2
  - off_diag = -0.5/dx**2
  - H = diag(main_diag) + diag(off_diag, 1) + diag(off_diag, -1)
- Use evals, evecs = numpy.linalg.eigh(H).
- Compare evals[:5] to numpy.arange(5) + 0.5.

## experiment.py Requirements

The generated experiment.py must:

- Parse --out_dir and create that directory.
- Save run_0/final_info.json using this shape:
  { "finite_difference_qho": { "means": { "summary": {...}, "observations": [...] } } }
- Put the first five energy rows in observations with keys n, numerical_energy, analytic_energy, abs_error.
- Put grid convergence information in summary, including max_abs_error_first5 and convergence_observations.
- Save run_0/verification.json with checks for:
  - code executed
  - Hamiltonian Hermiticity residual below 1e-10
  - max absolute error of first five levels below a reasonable tolerance, e.g. 5e-3 for N about 400
  - errors decrease as the grid is refined
- Write a small markdown notes file, e.g. run_0/notes.md, explaining the finite-difference discretization.

## plot.py Requirements

The generated plot.py should read run_0/final_info.json and save:

- qho_energy_comparison.png: numerical vs analytic first energy levels.
- qho_error_convergence.png: error versus grid size or grid spacing.

## Writeup Requirements

Write the final output as simple notes:

- State the dimensionless Hamiltonian.
- Derive or state the finite-difference matrix form.
- Show a table comparing numerical and analytic energies.
- Explain why boundary size L and grid spacing control the error.
- Avoid claiming research novelty.
- Tie every numerical statement to final_info.json or verification_summary.json.
