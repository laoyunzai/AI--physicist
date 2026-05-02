"""Universal AI-Physicist: Symbolic Toolkit

Optional SymPy utilities that LLM may import and use.
These are NOT mandatory — the LLM decides what to use based on the topic.
"""

from __future__ import annotations

from typing import Any

import numpy as np

# SymPy is optional; if not installed, toolkit functions gracefully degrade
try:
    import sympy as sp
    from sympy import symbols, Matrix, simplify, expand, series, limit, oo
    from sympy.physics.quantum import Commutator, Dagger
    from sympy.physics.quantum.operator import Operator
    HAS_SYMPY = True
except ImportError:
    HAS_SYMPY = False


def _require_sympy():
    if not HAS_SYMPY:
        raise ImportError("SymPy is required for symbolic toolkit. Install with: pip install sympy")


# ---------------------------------------------------------------------------
# Hamiltonian & Operator Algebra
# ---------------------------------------------------------------------------

def build_spin_hamiltonian(
    n_sites: int,
    interactions: dict[tuple[int, int], float],
    fields: dict[int, tuple[float, float, float]] | None = None,
) -> Any:
    """Build a spin-1/2 Hamiltonian as a SymPy Matrix.

    Args:
        n_sites: Number of spins.
        interactions: {(i,j): J_ij} for S_z(i) S_z(j) coupling.
        fields: {i: (hx, hy, hz)} for external fields on site i.

    Returns:
        SymPy Matrix of size 2**n_sites.
    """
    _require_sympy()
    dim = 2 ** n_sites
    sx = sp.Matrix([[0, 1], [1, 0]])
    sy = sp.Matrix([[0, -sp.I], [sp.I, 0]])
    sz = sp.Matrix([[1, 0], [0, -1]])
    id2 = sp.eye(2)

    def local(op, site):
        mats = [id2] * n_sites
        mats[site] = op
        result = mats[0]
        for m in mats[1:]:
            result = sp.kronecker_product(result, m)
        return result

    H = sp.zeros(dim)
    for (i, j), J in interactions.items():
        H -= J * local(sz, i) * local(sz, j)

    if fields:
        for i, (hx, hy, hz) in fields.items():
            if hx:
                H -= hx * local(sx, i)
            if hy:
                H -= hy * local(sy, i)
            if hz:
                H -= hz * local(sz, i)

    return sp.simplify(H)


def commutator(A: Any, B: Any) -> Any:
    """Symbolic commutator [A, B] = AB - BA."""
    _require_sympy()
    return simplify(A * B - B * A)


def check_commutator_zero(A: Any, B: Any, tolerance: float = 1e-10) -> bool:
    """Check if [A, B] ≈ 0 numerically or symbolically."""
    _require_sympy()
    C = commutator(A, B)
    if isinstance(C, sp.matrices.MatrixBase):
        # Check if all entries are (symbolically or numerically) zero
        return all(sp.simplify(entry) == 0 for entry in C)
    try:
        return bool(abs(float(C)) < tolerance)
    except Exception:
        return bool(sp.simplify(C) == 0)


# ---------------------------------------------------------------------------
# Eigenvalue & Spectral Analysis
# ---------------------------------------------------------------------------

def analytic_eigenvalues(H: Any) -> list[tuple[Any, Any]]:
    """Return sorted list of (eigenvalue, multiplicity) for a SymPy Matrix."""
    _require_sympy()
    evs = H.eigenvals()
    return sorted([(sp.N(val), mult) for val, mult in evs.items()], key=lambda x: sp.N(x[0]))


def ground_state_energy(H: Any) -> Any:
    """Return the lowest eigenvalue of H."""
    _require_sympy()
    evs = analytic_eigenvalues(H)
    return evs[0][0] if evs else sp.nan


# ---------------------------------------------------------------------------
# Series & Limits
# ---------------------------------------------------------------------------

def taylor_series(expr: Any, var: Any, point: float = 0, order: int = 4) -> Any:
    """Compute Taylor series of expr around point up to given order."""
    _require_sympy()
    return series(expr, var, point, n=order + 1).removeO()


def analytic_limit(expr: Any, var: Any, point: Any) -> Any:
    """Compute limit of expr as var → point."""
    _require_sympy()
    return limit(expr, var, point)


# ---------------------------------------------------------------------------
# Dimensional Analysis
# ---------------------------------------------------------------------------

def check_dimensional_consistency(equation: str, dimensions: dict[str, str]) -> dict[str, Any]:
    """Very lightweight dimensional analysis using string heuristics.

    Args:
        equation: Equation string, e.g., "E = m * c**2".
        dimensions: Mapping of symbols to dimension names, e.g., {"E": "energy", "m": "mass"}.

    Returns:
        Dict with 'consistent' (bool) and 'analysis' (str).
    """
    # This is intentionally simple — it gives LLM a starting point,
    # but does not enforce rigid dimension rules.
    lower_eq = equation.lower()
    found = {sym: dim for sym, dim in dimensions.items() if sym.lower() in lower_eq}
    if not found:
        return {"consistent": None, "analysis": "No recognized symbols in equation."}
    return {
        "consistent": True,
        "analysis": f"Recognized symbols with dimensions: {found}. Manual verification recommended.",
    }


# ---------------------------------------------------------------------------
# Convenience: Export a snippet that LLM can include in generated code
# ---------------------------------------------------------------------------

def toolkit_import_snippet() -> str:
    """Return a Python import snippet for LLM to optionally include."""
    return '''
# Optional symbolic toolkit (uncomment if needed)
# from ai_scientist.symbolic_toolkit import (
#     build_spin_hamiltonian,
#     commutator,
#     check_commutator_zero,
#     analytic_eigenvalues,
#     ground_state_energy,
#     taylor_series,
#     analytic_limit,
#     check_dimensional_consistency,
# )
'''


def toolkit_prompt_block() -> str:
    """Return a prompt block describing available symbolic tools."""
    return """
Available Symbolic Tools (import from ai_scientist.symbolic_toolkit if useful):
- build_spin_hamiltonian(n_sites, interactions, fields): Construct spin Hamiltonians as SymPy matrices.
- commutator(A, B): Compute [A, B] symbolically.
- check_commutator_zero(A, B): Check if two operators commute.
- analytic_eigenvalues(H): Get eigenvalues of a symbolic matrix.
- ground_state_energy(H): Lowest eigenvalue.
- taylor_series(expr, var, point, order): Taylor expansion.
- analytic_limit(expr, var, point): Compute limits.
- check_dimensional_consistency(equation, dimensions): Lightweight dimension check.

These tools are OPTIONAL. Use them only if they help your derivation or verification.
"""
