import numpy as np
import pytest

from ai_scientist.symbolic_toolkit import (
    HAS_SYMPY,
    build_spin_hamiltonian,
    check_commutator_zero,
    check_dimensional_consistency,
    commutator,
    toolkit_import_snippet,
    toolkit_prompt_block,
)


@pytest.mark.skipif(not HAS_SYMPY, reason="SymPy not installed")
def test_build_spin_hamiltonian_2_site():
    H = build_spin_hamiltonian(
        n_sites=2,
        interactions={(0, 1): 1.0},
        fields={0: (0.5, 0.0, 0.0)},
    )
    assert H.shape == (4, 4)


@pytest.mark.skipif(not HAS_SYMPY, reason="SymPy not installed")
def test_commutator_identity():
    import sympy as sp
    A = sp.Matrix([[1, 0], [0, -1]])
    B = sp.Matrix([[0, 1], [1, 0]])
    C = commutator(A, B)
    expected = A * B - B * A
    assert C == expected


@pytest.mark.skipif(not HAS_SYMPY, reason="SymPy not installed")
def test_check_commutator_zero_for_diagonal_matrices():
    import sympy as sp
    A = sp.diag(1, 2, 3)
    B = sp.diag(4, 5, 6)
    assert check_commutator_zero(A, B, tolerance=1e-12)


def test_check_dimensional_consistency_basic():
    result = check_dimensional_consistency("E = m * c**2", {"E": "energy", "m": "mass", "c": "velocity"})
    assert result["consistent"] is True
    assert "energy" in result["analysis"]


def test_check_dimensional_consistency_no_match():
    result = check_dimensional_consistency("x = y + z", {"a": "length"})
    assert result["consistent"] is None


def test_toolkit_import_snippet_non_empty():
    snippet = toolkit_import_snippet()
    assert "ai_scientist.symbolic_toolkit" in snippet


def test_toolkit_prompt_block_non_empty():
    block = toolkit_prompt_block()
    assert "build_spin_hamiltonian" in block
    assert "commutator" in block
