"""Universal AI-Physicist: Task Router

Light-weight topic classification that only influences prompt style,
never constrains the code LLM generates.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Callable


class TaskType(str, Enum):
    AUTO = "auto"
    SYMBOLIC = "symbolic"
    NUMERICAL = "numerical"
    MIXED = "mixed"
    LITERATURE = "literature"


@dataclass(frozen=True)
class TaskProfile:
    task_type: TaskType
    confidence: float  # 0.0-1.0
    reasoning: str


# Keyword heuristics for fast classification
_SYMBOLIC_KEYWORDS = {
    "analytical", "exact solution", "closed form", "series expansion",
    "perturbation", "commutator", "eigenstate", "wavefunction",
    "schrodinger", "hamiltonian", "lagrangian", "path integral",
    "operator", "creation", "annihilation", "bogoliubov",
    "transform", "fourier", "laplace", "green function",
    "gauge", "symmetry", "lie algebra", "group theory",
    "topology", "berry phase", "chern number",
}

_NUMERICAL_KEYWORDS = {
    "monte carlo", "mcmc", "metropolis", "sampling",
    "exact diagonalization", "ed", "dmrg", "tensor network",
    "finite difference", "finite element", "fem", "spectral method",
    "molecular dynamics", "md", "langevin", "brownian",
    "lattice", "discretization", "grid", "mesh",
    "convergence", "finite size scaling", "extrapolation",
    "integration", "ode", "pde", "runge-kutta",
    "density functional", "dft", "hartree-fock",
    "neural network", "machine learning", "regression",
    "simulation", "dynamics", "evolution", "relaxation",
}

_MIXED_KEYWORDS = {
    "verify", "validation", "compare", "benchmark",
    "hybrid", "semi-analytical", "approximation",
    "asymptotic", "limit", "scaling", "crossover",
}

_LITERATURE_KEYWORDS = {
    "review", "survey", "overview", "state of the art",
    "historical", "comparison", "critique", "perspective",
    "meta-analysis", "systematic review",
}


def classify_by_keywords(topic: str) -> TaskProfile:
    """Fast rule-based classification using keyword matching."""
    lower = topic.lower()
    words = set(re.findall(r"[a-z]+", lower))

    sym_score = sum(1 for kw in _SYMBOLIC_KEYWORDS if kw in lower or kw in words)
    num_score = sum(1 for kw in _NUMERICAL_KEYWORDS if kw in lower or kw in words)
    mix_score = sum(1 for kw in _MIXED_KEYWORDS if kw in lower or kw in words)
    lit_score = sum(1 for kw in _LITERATURE_KEYWORDS if kw in lower or kw in words)

    scores = {
        TaskType.SYMBOLIC: sym_score,
        TaskType.NUMERICAL: num_score,
        TaskType.MIXED: mix_score,
        TaskType.LITERATURE: lit_score,
    }

    total = sum(scores.values())
    if total == 0:
        return TaskProfile(TaskType.AUTO, 0.0, "No keywords matched; defer to LLM.")

    best_type = max(scores, key=scores.get)  # type: ignore[arg-type]
    confidence = scores[best_type] / (total + 2)  # +2 regularization
    return TaskProfile(best_type, min(confidence, 0.9), f"Keyword scores: {scores}")


def classify_by_llm(topic: str, llm_call: Callable[[str, str], str]) -> TaskProfile:
    """Use LLM to classify when keyword confidence is low or user wants precision."""
    prompt = (
        f"Topic: '{topic}'\n\n"
        "Classify this physics research topic into one of:\n"
        "- symbolic: primarily analytical derivation, exact solutions, algebra\n"
        "- numerical: primarily simulation, computation, data generation\n"
        "- mixed: both symbolic derivation and numerical verification\n"
        "- literature: review, survey, or conceptual analysis without original computation\n\n"
        "Return ONLY a JSON object with keys: 'task_type', 'confidence' (0.0-1.0), 'reasoning'."
    )
    raw = llm_call(prompt, "You are a physics research classifier.")
    # Parse JSON from response
    import json
    try:
        data = json.loads(raw.strip().replace("```json", "").replace("```", "").strip())
        return TaskProfile(
            TaskType(data.get("task_type", "auto")),
            float(data.get("confidence", 0.5)),
            data.get("reasoning", "LLM classification"),
        )
    except Exception:
        return TaskProfile(TaskType.AUTO, 0.0, f"LLM parse failed; raw: {raw[:200]}")


def route_task(
    topic: str,
    user_task_type: TaskType = TaskType.AUTO,
    llm_call: Callable[[str, str], str] | None = None,
) -> TaskProfile:
    """Main entry point. Respects user override; falls back to keyword or LLM classification."""
    if user_task_type != TaskType.AUTO:
        return TaskProfile(user_task_type, 1.0, "User-specified task type.")

    keyword_profile = classify_by_keywords(topic)
    if keyword_profile.confidence >= 0.6:
        return keyword_profile

    if llm_call is not None:
        return classify_by_llm(topic, llm_call)

    return keyword_profile


def task_prompt_prefix(profile: TaskProfile) -> str:
    """Returns a prompt prefix that gently guides LLM style without constraining content."""
    prefixes = {
        TaskType.SYMBOLIC: (
            "This is a symbolic/analytical physics task. "
            "Focus on exact derivations, algebraic manipulations, and analytical insights. "
            "You may use SymPy for symbolic computation. "
            "Numerical verification is optional but welcome."
        ),
        TaskType.NUMERICAL: (
            "This is a numerical/computational physics task. "
            "Focus on writing clean, efficient simulation or computation code. "
            "Use NumPy, SciPy, or other standard scientific libraries. "
            "Include convergence checks and reproducibility measures."
        ),
        TaskType.MIXED: (
            "This is a mixed symbolic-numerical physics task. "
            "Begin with analytical derivation or symbolic simplification where possible, "
            "then verify with numerical experiments. "
            "Use SymPy for symbolic work and NumPy/SciPy for numerics."
        ),
        TaskType.LITERATURE: (
            "This is a literature-focused physics task. "
            "Focus on conceptual clarity, connections between existing work, and critical analysis. "
            "Original computation is optional; depth of understanding is paramount."
        ),
        TaskType.AUTO: (
            "Analyze this physics topic and choose the most appropriate methodology. "
            "You may use symbolic tools, numerical simulation, or a combination. "
            "Justify your chosen approach."
        ),
    }
    return prefixes.get(profile.task_type, prefixes[TaskType.AUTO])
