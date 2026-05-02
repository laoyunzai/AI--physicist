import argparse
import json
import os
from pathlib import Path

import numpy as np
from scipy.linalg import eigh

try:
    from ai_scientist.physics_verifier import (
        check_conservation_commutator,
        check_hermitian,
        check_known_limit,
        check_matrix_shape,
        write_verification_report,
    )
except ModuleNotFoundError:
    from dataclasses import asdict, dataclass

    @dataclass(frozen=True)
    class VerificationCheck:
        name: str
        passed: bool
        value: float | None
        tolerance: float | None
        message: str

    def check_matrix_shape(matrix, expected_dim):
        passed = matrix.shape == (expected_dim, expected_dim)
        return VerificationCheck("matrix_shape", passed, float(matrix.shape[0]), float(expected_dim), f"matrix shape {matrix.shape}")

    def check_hermitian(matrix, tolerance=1e-10):
        error = float(np.linalg.norm(matrix - matrix.conj().T))
        return VerificationCheck("hermiticity", error <= tolerance, error, tolerance, f"H-H^dagger norm={error:.3e}")

    def check_conservation_commutator(matrix, symmetry, tolerance=1e-10):
        error = float(np.linalg.norm(matrix @ symmetry - symmetry @ matrix))
        return VerificationCheck("conservation_commutator", error <= tolerance, error, tolerance, f"commutator norm={error:.3e}")

    def check_known_limit(name, value, expected, tolerance):
        error = abs(value - expected)
        return VerificationCheck(name, error <= tolerance, float(error), float(tolerance), f"value={value:.8g}, expected={expected:.8g}")

    def write_verification_report(path, checks):
        payload = {"passed": all(check.passed for check in checks), "checks": [asdict(check) for check in checks]}
        Path(path).write_text(json.dumps(payload, indent=2), encoding="utf-8")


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
            n_sites = row["n_sites"]
            expected = -1.0 if row["periodic"] else -(n_sites - 1) / n_sites
            checks.append(abs(row["energy_density"] - expected) < 0.05)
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
    checks = verification_checks()
    write_verification_report(out_dir / "verification.json", checks)


if __name__ == "__main__":
    main()