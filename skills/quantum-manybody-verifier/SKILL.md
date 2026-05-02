---
name: quantum-manybody-verifier
description: Adds checks for Hermiticity, symmetries, known limits, finite-size convergence.
applies_to:
  - experiment
  - verification
default_enabled: true
priority: 20
---

# Quantum Many-Body Verifier

Use this when experiments involve Hamiltonians, symmetry operators, finite-size spectra, exact diagonalization, or tensor-network contractions.

## Prompt Guidance

- Check matrix dimensions before diagonalization or contraction.
- Check Hermiticity for Hamiltonians and positive semidefiniteness for density matrices when relevant.
- Check conservation laws by reporting commutator norms with claimed symmetry operators.
- Include at least one known analytical limit.
- Include finite-size or grid convergence when the claim depends on scaling.
- Treat failed verification as a scientific result to fix or explain.
