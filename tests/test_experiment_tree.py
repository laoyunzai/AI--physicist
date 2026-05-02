import pytest

from ai_scientist.experiment_tree import ExperimentNode, ExperimentStage
from ai_scientist.staged_experiments import (
    STAGE_ORDER,
    NODE_PURPOSES,
    _best_in_stage,
    _find_best_parent,
    _node_score,
    select_best_node,
    stage_acceptance_rule,
)


def test_experiment_node_round_trips_dict():
    node = ExperimentNode(
        node_id="root",
        parent_id=None,
        stage=ExperimentStage.PRELIMINARY,
        status="non_buggy",
        plan="baseline",
        metrics={"score": 1.0},
        artifacts=["gap_vs_field.png"],
        verification_passed=True,
    )

    restored = ExperimentNode.from_dict(node.to_dict())

    assert restored == node


def test_stage_order_matches_research_workflow():
    assert [stage.value for stage in ExperimentStage] == [
        "preliminary",
        "parameter_tuning",
        "research_agenda",
        "ablation",
        "replication",
        "aggregation",
    ]


def test_node_purposes_cover_all_stages():
    for stage in STAGE_ORDER:
        assert stage in NODE_PURPOSES
        assert isinstance(NODE_PURPOSES[stage], str)
        assert len(NODE_PURPOSES[stage]) > 10


def test_preliminary_accepts_one_non_buggy():
    nodes = [
        ExperimentNode("0", None, ExperimentStage.PRELIMINARY, "non_buggy", "p", {}, [], True),
    ]
    assert stage_acceptance_rule(ExperimentStage.PRELIMINARY, nodes) is True


def test_preliminary_rejects_buggy_only():
    nodes = [
        ExperimentNode("0", None, ExperimentStage.PRELIMINARY, "buggy", "p", {}, [], None),
    ]
    assert stage_acceptance_rule(ExperimentStage.PRELIMINARY, nodes) is False


def test_parameter_tuning_accepts_two_non_buggy():
    nodes = [
        ExperimentNode("0", None, ExperimentStage.PARAMETER_TUNING, "non_buggy", "p", {}, [], True),
        ExperimentNode("1", None, ExperimentStage.PARAMETER_TUNING, "non_buggy", "p", {}, [], True),
    ]
    assert stage_acceptance_rule(ExperimentStage.PARAMETER_TUNING, nodes) is True


def test_parameter_tuning_rejects_only_one_non_buggy():
    nodes = [
        ExperimentNode("0", None, ExperimentStage.PARAMETER_TUNING, "non_buggy", "p", {}, [], True),
        ExperimentNode("1", None, ExperimentStage.PARAMETER_TUNING, "buggy", "p", {}, [], None),
    ]
    assert stage_acceptance_rule(ExperimentStage.PARAMETER_TUNING, nodes) is False


def test_select_best_node_prefers_higher_score():
    nodes = [
        ExperimentNode("0", None, ExperimentStage.RESEARCH_AGENDA, "non_buggy", "p", {"score": 0.5}, [], True),
        ExperimentNode("1", None, ExperimentStage.RESEARCH_AGENDA, "non_buggy", "p", {"score": 0.9}, [], True),
    ]
    best = select_best_node(nodes)
    assert best.node_id == "1"


def test_select_best_node_skips_buggy():
    nodes = [
        ExperimentNode("0", None, ExperimentStage.RESEARCH_AGENDA, "buggy", "p", {"score": 2.0}, [], None),
        ExperimentNode("1", None, ExperimentStage.RESEARCH_AGENDA, "non_buggy", "p", {"score": 0.1}, [], True),
    ]
    best = select_best_node(nodes)
    assert best.node_id == "1"


def test_select_best_node_returns_none_when_all_buggy():
    nodes = [
        ExperimentNode("0", None, ExperimentStage.RESEARCH_AGENDA, "buggy", "p", {}, [], None),
    ]
    assert select_best_node(nodes) is None


def test_node_score_combines_metrics():
    node = ExperimentNode(
        "0", None, ExperimentStage.RESEARCH_AGENDA, "non_buggy", "p",
        {"physics_signal_score": 0.5, "verification_score": 0.3, "plot_score": 0.2, "runtime_penalty": 0.1},
        [], True,
    )
    assert _node_score(node) == pytest.approx(0.9)


def test_find_best_parent_returns_nearest_previous_stage():
    nodes = [
        ExperimentNode("0", None, ExperimentStage.PRELIMINARY, "non_buggy", "p", {"score": 1.0}, [], True),
        ExperimentNode("1", "0", ExperimentStage.PARAMETER_TUNING, "non_buggy", "p", {"score": 2.0}, [], True),
    ]
    parent = _find_best_parent(nodes, ExperimentStage.RESEARCH_AGENDA)
    assert parent == "1"


def test_find_best_parent_skips_empty_stages():
    nodes = [
        ExperimentNode("0", None, ExperimentStage.PRELIMINARY, "non_buggy", "p", {"score": 1.0}, [], True),
        # No PARAMETER_TUNING nodes
    ]
    parent = _find_best_parent(nodes, ExperimentStage.RESEARCH_AGENDA)
    assert parent == "0"


def test_best_in_stage_filters_correctly():
    nodes = [
        ExperimentNode("0", None, ExperimentStage.PRELIMINARY, "non_buggy", "p", {"score": 1.0}, [], True),
        ExperimentNode("1", None, ExperimentStage.PRELIMINARY, "buggy", "p", {"score": 5.0}, [], None),
        ExperimentNode("2", None, ExperimentStage.PARAMETER_TUNING, "non_buggy", "p", {"score": 3.0}, [], True),
    ]
    best = _best_in_stage(nodes, ExperimentStage.PRELIMINARY)
    assert best.node_id == "0"


def test_replication_accepts_one_non_buggy():
    nodes = [
        ExperimentNode("0", None, ExperimentStage.REPLICATION, "non_buggy", "p", {}, [], True),
    ]
    assert stage_acceptance_rule(ExperimentStage.REPLICATION, nodes) is True


def test_aggregation_accepts_one_non_buggy():
    nodes = [
        ExperimentNode("0", None, ExperimentStage.AGGREGATION, "non_buggy", "p", {}, [], True),
    ]
    assert stage_acceptance_rule(ExperimentStage.AGGREGATION, nodes) is True