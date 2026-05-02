import pytest

from ai_scientist.task_router import TaskType, classify_by_keywords, route_task, task_prompt_prefix


def test_classify_by_keywords_detects_symbolic():
    profile = classify_by_keywords("Analytical solution to the quantum harmonic oscillator using perturbation theory")
    assert profile.task_type == TaskType.SYMBOLIC
    assert profile.confidence > 0


def test_classify_by_keywords_detects_numerical():
    profile = classify_by_keywords("Monte Carlo simulation of Ising model phase transition")
    assert profile.task_type == TaskType.NUMERICAL
    assert profile.confidence > 0


def test_classify_by_keywords_detects_mixed():
    profile = classify_by_keywords("Compare analytical approximation with Monte Carlo simulation for validation and benchmark")
    assert profile.task_type == TaskType.MIXED
    assert profile.confidence > 0


def test_classify_by_keywords_falls_back_to_auto():
    profile = classify_by_keywords("Physics")
    assert profile.task_type == TaskType.AUTO


def test_route_task_respects_user_override():
    profile = route_task("anything", user_task_type=TaskType.SYMBOLIC)
    assert profile.task_type == TaskType.SYMBOLIC
    assert profile.confidence == 1.0


def test_task_prompt_prefix_returns_non_empty():
    profile = classify_by_keywords("symbolic derivation")
    prefix = task_prompt_prefix(profile)
    assert len(prefix) > 0
    assert "symbolic" in prefix.lower()


def test_task_prompt_prefix_auto_has_guidance():
    profile = classify_by_keywords("xyz")
    prefix = task_prompt_prefix(profile)
    assert "choose" in prefix.lower()
