import json
import os
import os.path as osp
import shutil
import subprocess
import time

from ai_scientist.experiment_tree import ExperimentNode, ExperimentStage

STAGE_ORDER = [
    ExperimentStage.PRELIMINARY,
    ExperimentStage.PARAMETER_TUNING,
    ExperimentStage.RESEARCH_AGENDA,
    ExperimentStage.ABLATION,
    ExperimentStage.REPLICATION,
    ExperimentStage.AGGREGATION,
]

NODE_PURPOSES = {
    ExperimentStage.PRELIMINARY: "Establish a working implementation and one physically meaningful signal.",
    ExperimentStage.PARAMETER_TUNING: "Sweep numerical or physical parameters and identify stable settings.",
    ExperimentStage.RESEARCH_AGENDA: "Execute the main research comparison or model variation.",
    ExperimentStage.ABLATION: "Remove or vary one component to test causal importance.",
    ExperimentStage.REPLICATION: "Repeat the best run with changed seeds or equivalent deterministic perturbations.",
    ExperimentStage.AGGREGATION: "Aggregate previous runs into summary tables and figures.",
}

NODE_TIMEOUT = 7200
MAX_STDERR_OUTPUT = 1500


def stage_acceptance_rule(stage, nodes):
    non_buggy = [node for node in nodes if node.stage == stage and node.status == "non_buggy"]
    if stage == ExperimentStage.PRELIMINARY:
        return len(non_buggy) >= 1
    if stage == ExperimentStage.PARAMETER_TUNING:
        return len(non_buggy) >= 2
    if stage in {ExperimentStage.REPLICATION, ExperimentStage.AGGREGATION}:
        return len(non_buggy) >= 1
    return len(non_buggy) >= 2


def select_best_node(nodes):
    candidates = [node for node in nodes if node.status == "non_buggy"]
    if not candidates:
        return None
    return max(candidates, key=lambda node: _node_score(node))


def _node_score(node):
    has_specialized = any(
        key in node.metrics
        for key in ("physics_signal_score", "verification_score", "plot_score", "runtime_penalty")
    )
    if has_specialized:
        return (
            node.metrics.get("physics_signal_score", 0.0)
            + node.metrics.get("verification_score", 0.0)
            + node.metrics.get("plot_score", 0.0)
            - node.metrics.get("runtime_penalty", 0.0)
        )
    return node.metrics.get("score", 0.0)


def _best_in_stage(nodes, stage):
    stage_nodes = [n for n in nodes if n.stage == stage and n.status == "non_buggy"]
    if not stage_nodes:
        return None
    return max(stage_nodes, key=lambda n: _node_score(n))


def _find_best_parent(all_nodes, stage):
    """Find the best node from previous stages to use as parent."""
    stage_idx = STAGE_ORDER.index(stage)
    prev_stages = STAGE_ORDER[:stage_idx]
    for prev_stage in reversed(prev_stages):
        parent = _best_in_stage(all_nodes, prev_stage)
        if parent:
            return parent.node_id
    return None


def _build_stage_prompt(stage, idea, baseline_results, all_nodes):
    """Build an LLM prompt for the current stage."""
    purpose = NODE_PURPOSES.get(stage, "Run experiment.")
    prev_summaries = ""
    if all_nodes:
        prev_summaries = "\n".join(
            f"Node {n.node_id} [{n.stage.value}]: status={n.status}, "
            f"verification_passed={n.verification_passed}, metrics={n.metrics}"
            for n in all_nodes[-5:]
        )
    return f"""## Stage: {stage.value.upper()}
**Purpose:** {purpose}

**Research Idea:**
Title: {idea['Title']}
Experiment: {idea['Experiment']}

**Baseline Results:** {baseline_results}

**Previous Nodes:**
{prev_summaries if prev_summaries else 'No previous nodes.'}

Modify `experiment.py` to fulfill this stage's purpose. After your changes, we will run:
  python experiment.py --out_dir=run_0

Important rules:
- If your implementation has bugs, start your response with 'BUGGY:' and explain why.
- Keep changes focused on the current stage's purpose.
- Use the verification checks in `ai_scientist.physics_verifier` to validate results.
- After running, check that `run_0/verification.json` shows all checks passed.
"""


def _collect_artifacts(node_dir):
    """Collect figure artifacts from a node directory."""
    artifacts = []
    for ext in (".png", ".pdf", ".jpg", ".jpeg"):
        for f in os.listdir(node_dir):
            if f.endswith(ext):
                artifacts.append(f)
    run_dir = osp.join(node_dir, "run_0")
    if osp.isdir(run_dir):
        for f in os.listdir(run_dir):
            if any(f.endswith(ext) for ext in (".png", ".pdf", ".jpg", ".jpeg")):
                artifacts.append(f"run_0/{f}")
    return sorted(artifacts)


def _save_node(tree_dir, node, stdout_tail, stderr_tail, runtime_seconds):
    """Persist node data as JSON."""
    node_payload = node.to_dict()
    node_payload["stdout_tail"] = stdout_tail
    node_payload["stderr_tail"] = stderr_tail
    node_payload["runtime_seconds"] = runtime_seconds
    json_path = osp.join(tree_dir, f"node_{node.node_id}.json")
    with open(json_path, "w") as f:
        json.dump(node_payload, f, indent=2)


def _restore_experiment(source_dir, folder_name):
    """Restore experiment.py from a source node directory."""
    src_exp = osp.join(source_dir, "experiment.py")
    dst_exp = osp.join(folder_name, "experiment.py")
    if osp.exists(src_exp):
        shutil.copy(src_exp, dst_exp)


def _promote_best_node(tree_dir, best_node, folder_name):
    """Copy the best node's artifacts to the main experiment folder for write-up."""
    node_dir = osp.join(tree_dir, f"node_{best_node.node_id}")
    # Copy experiment.py snapshot
    src_exp = osp.join(node_dir, "experiment.py")
    if osp.exists(src_exp):
        shutil.copy(src_exp, osp.join(folder_name, "experiment.py"))
    # Copy plot.py snapshot
    src_plot = osp.join(node_dir, "plot.py")
    if osp.exists(src_plot):
        shutil.copy(src_plot, osp.join(folder_name, "plot.py"))
    # Copy figures from node directory
    for fname in best_node.artifacts:
        src = osp.join(node_dir, fname)
        dst = osp.join(folder_name, fname)
        if osp.exists(src) and not osp.exists(dst):
            shutil.copy(src, dst)
    # Copy run data
    src_run = osp.join(node_dir, "run_0")
    dst_run = osp.join(folder_name, "run_0")
    if osp.isdir(src_run) and not osp.isdir(dst_run):
        shutil.copytree(src_run, dst_run)
    print(f"Promoted best node {best_node.node_id} [{best_node.stage.value}] to experiment root.")


def perform_staged_experiments(idea, folder_name, coder, baseline_results, tree_budget=12, tree_workers=1):
    exp_file = osp.join(folder_name, "experiment.py")
    plot_file = osp.join(folder_name, "plot.py")
    tree_dir = osp.join(folder_name, "tree")
    os.makedirs(tree_dir, exist_ok=True)

    all_nodes = []
    node_counter = 0

    for stage in STAGE_ORDER:
        if node_counter >= tree_budget:
            print(f"Tree budget ({tree_budget}) exhausted before stage {stage.value}.")
            break

        # Restore experiment.py from the best parent before starting this stage
        parent_id = _find_best_parent(all_nodes, stage)
        if parent_id:
            parent_dir = osp.join(tree_dir, f"node_{parent_id}")
            _restore_experiment(parent_dir, folder_name)
            print(f"Stage {stage.value}: restored experiment.py from node {parent_id}.")

        while not stage_acceptance_rule(stage, all_nodes) and node_counter < tree_budget:
            node_id = f"{node_counter:04d}"
            node_counter += 1

            print(f"\n{'='*60}")
            print(f"Stage: {stage.value} | Node: {node_id} | Budget: {node_counter}/{tree_budget}")
            print(f"{'='*60}")

            # 1. Prompt coder
            prompt_text = _build_stage_prompt(stage, idea, baseline_results, all_nodes)
            try:
                coder_out = coder.run(prompt_text)
            except Exception as e:
                print(f"Coder failed for node {node_id}: {e}")
                coder_out = f"BUGGY: coder error: {e}"

            # 2. Snapshot experiment.py and plot.py to node directory
            node_dir = osp.join(tree_dir, f"node_{node_id}")
            os.makedirs(node_dir, exist_ok=True)
            shutil.copy(exp_file, osp.join(node_dir, "experiment.py"))
            if osp.exists(plot_file):
                shutil.copy(plot_file, osp.join(node_dir, "plot.py"))

            # 3. Run experiment in node directory
            t0 = time.time()
            try:
                result = subprocess.run(
                    ["python", "experiment.py", "--out_dir=run_0"],
                    cwd=node_dir,
                    capture_output=True,
                    text=True,
                    timeout=NODE_TIMEOUT,
                )
                runtime = time.time() - t0
                returncode = result.returncode
                stdout_tail = result.stdout[-2000:] if len(result.stdout) > 2000 else result.stdout
                stderr_tail = result.stderr[-MAX_STDERR_OUTPUT:] if len(result.stderr) > MAX_STDERR_OUTPUT else result.stderr
                if len(result.stderr) > MAX_STDERR_OUTPUT:
                    stderr_tail = "..." + stderr_tail
            except subprocess.TimeoutExpired:
                runtime = time.time() - t0
                returncode = 1
                stdout_tail = ""
                stderr_tail = f"Experiment timed out after {NODE_TIMEOUT} seconds."

            print(f"Run completed in {runtime:.1f}s, returncode={returncode}")

            # 3b. Run plotting if experiment succeeded
            if returncode == 0 and osp.exists(osp.join(node_dir, "plot.py")):
                try:
                    plot_result = subprocess.run(
                        ["python", "plot.py"],
                        cwd=node_dir,
                        capture_output=True,
                        text=True,
                        timeout=600,
                    )
                    if plot_result.returncode != 0:
                        print(f"Plotting failed: {plot_result.stderr[:200]}")
                except subprocess.TimeoutExpired:
                    print("Plotting timed out after 600 seconds.")

            # 4. Parse results
            verification_passed = False
            metrics = {"score": 0.0}

            if returncode == 0:
                results_path = osp.join(node_dir, "run_0", "final_info.json")
                verification_path = osp.join(node_dir, "run_0", "verification.json")

                if osp.exists(results_path):
                    with open(results_path) as f:
                        results = json.load(f)
                    for k, v in results.items():
                        if isinstance(v, dict) and "means" in v:
                            metrics[k] = v["means"]
                        elif isinstance(v, dict):
                            metrics[k] = v

                if osp.exists(verification_path):
                    with open(verification_path) as f:
                        verification = json.load(f)
                    verification_passed = verification.get("passed", False)
                    # Calculate verification score from passed checks
                    checks = verification.get("checks", [])
                    if checks:
                        passed_checks = sum(1 for c in checks if c.get("passed"))
                        metrics["verification_score"] = passed_checks / len(checks)
                else:
                    verification_passed = False
            else:
                if stderr_tail.strip():
                    print(f"Stderr: {stderr_tail[:500]}")

            is_buggy = "BUGGY" in coder_out[:200] or returncode != 0
            status = "non_buggy" if not is_buggy else "buggy"

            # 5. Create and persist node
            node = ExperimentNode(
                node_id=node_id,
                parent_id=_find_best_parent(all_nodes, stage),
                stage=stage,
                status=status,
                plan=NODE_PURPOSES.get(stage, "Run experiment."),
                metrics=metrics,
                artifacts=_collect_artifacts(node_dir),
                verification_passed=verification_passed if not is_buggy else None,
            )
            _save_node(tree_dir, node, stdout_tail, stderr_tail, runtime)
            all_nodes.append(node)

            status_icon = "+" if status == "non_buggy" else "x"
            print(f"Node {node_id} [{status_icon}]: status={status}, "
                  f"verification_passed={verification_passed}, "
                  f"stage_acceptance={stage_acceptance_rule(stage, all_nodes)}")

    # After all stages: select best and promote
    best = select_best_node(all_nodes)
    if best:
        _promote_best_node(tree_dir, best, folder_name)
    else:
        print("WARNING: No non-buggy node found across all stages.")

    # Write tree summary
    summary_path = osp.join(tree_dir, "tree_summary.json")
    summary = {
        "total_nodes": len(all_nodes),
        "budget_used": node_counter,
        "stages_completed": list(set(n.stage.value for n in all_nodes)),
        "best_node_id": best.node_id if best else None,
        "best_node_stage": best.stage.value if best else None,
    }
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2)

    return best is not None