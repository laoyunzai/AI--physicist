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