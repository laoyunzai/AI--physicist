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