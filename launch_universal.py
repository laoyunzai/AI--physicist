#!/usr/bin/env python3
"""Launch Universal AI-Physicist from command line.

Example:
    python launch_universal.py --topic "Quantum harmonic oscillator" --model gpt-4o
    python launch_universal.py --topic "Monte Carlo simulation of 2D Ising model" --task-type numerical
"""

import argparse
import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path

from ai_scientist.llm import create_client
from ai_scientist.task_router import TaskType, route_task
from ai_scientist.universal_orchestrator import (
    UniversalRunAdapters,
    make_idea_adapter,
    make_novelty_adapter,
    make_plan_adapter,
    make_experiment_adapter,
    make_verification_adapter,
    make_plot_adapter,
    make_writeup_adapter,
    make_review_adapter,
    run_universal_pipeline,
)
from ai_scientist.web_runner import ObservableRunContext


def print_time():
    print(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


def parse_arguments():
    parser = argparse.ArgumentParser(description="Run Universal AI-Physicist")
    parser.add_argument(
        "--topic",
        type=str,
        required=True,
        help="Physics research topic. Example: 'Quantum harmonic oscillator energy levels'",
    )
    parser.add_argument(
        "--task-type",
        type=str,
        default="auto",
        choices=["auto", "symbolic", "numerical", "mixed", "literature"],
        help="Task type. Default: auto (inferred from topic).",
    )
    parser.add_argument(
        "--model",
        type=str,
        default="gpt-4o-2024-05-13",
        help="LLM model to use.",
    )
    parser.add_argument(
        "--results-dir",
        type=str,
        default="results/universal",
        help="Directory to save results.",
    )
    parser.add_argument(
        "--max-retries",
        type=int,
        default=3,
        help="Max retries for experiment code generation.",
    )
    return parser.parse_args()


def make_llm_call(client, model_name):
    from ai_scientist.llm import get_response_from_llm
    def call(prompt: str, system_message: str) -> str:
        text, _ = get_response_from_llm(
            prompt,
            client=client,
            model=model_name,
            system_message=system_message,
            msg_history=[],
        )
        return text
    return call


def run_cli():
    args = parse_arguments()

    print_time()
    print(f"*Starting Universal AI-Physicist*")
    print(f"  Topic: {args.topic}")
    print(f"  Task Type: {args.task_type}")
    print(f"  Model: {args.model}")
    print(f"  Results Dir: {args.results_dir}")

    # Create results directory
    results_dir = Path(args.results_dir)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = results_dir / f"{timestamp}_{args.topic.replace(' ', '_')[:40]}"
    run_dir.mkdir(parents=True, exist_ok=True)
    workspace_dir = run_dir / "workspace"
    workspace_dir.mkdir(parents=True, exist_ok=True)

    # Save task profile
    user_task_type = TaskType(args.task_type)
    profile = route_task(args.topic, user_task_type=user_task_type)
    (workspace_dir / "task_profile.json").write_text(json.dumps({
        "task_type": profile.task_type.value,
        "confidence": profile.confidence,
        "reasoning": profile.reasoning,
    }, indent=2), encoding="utf-8")
    print(f"  Routed task type: {profile.task_type.value} (confidence: {profile.confidence:.2f})")

    # Create LLM client
    client, client_model = create_client(args.model)
    llm_call = make_llm_call(client, client_model)

    # Setup context and adapters
    events = []

    def emit(event_type, message, stage=None, payload=None):
        events.append({"type": event_type, "message": message, "stage": stage, "payload": payload or {}})
        # Print key events to console
        if event_type in {"stage_started", "stage_completed", "stage_failed", "verifier"}:
            prefix = "[OK]" if "pass" in message.lower() or "completed" in message.lower() else "[INFO]"
            if "fail" in message.lower():
                prefix = "[FAIL]"
            print(f"  {prefix} [{stage}] {message}")

    context = ObservableRunContext(
        run_id=f"cli_{timestamp}",
        topic=args.topic,
        workspace_dir=workspace_dir,
        selected_skills=[],
        emit=emit,
    )

    adapters = UniversalRunAdapters(
        idea=make_idea_adapter(llm_call),
        novelty=make_novelty_adapter(llm_call),
        plan=make_plan_adapter(llm_call),
        experiment=make_experiment_adapter(llm_call),
        verification=make_verification_adapter(),
        plot=make_plot_adapter(llm_call),
        writeup=make_writeup_adapter(llm_call),
        review=make_review_adapter(llm_call),
    )

    print_time()
    print("*Running pipeline*")

    try:
        asyncio.run(run_universal_pipeline(context, adapters))
    except Exception as e:
        print(f"[ERROR] Pipeline failed: {e}")
        import traceback
        print(traceback.format_exc())
        sys.exit(1)

    print_time()
    print("*Pipeline completed*")
    print(f"  Results saved to: {run_dir}")
    print(f"  Artifacts:")
    for path in sorted(workspace_dir.rglob("*")):
        if path.is_file() and path.suffix in {".json", ".tex", ".txt", ".png", ".pdf", ".md"}:
            rel = path.relative_to(workspace_dir)
            print(f"    - {rel}")

    # Copy final artifacts to results root for convenience
    for artifact in ["paper_draft.tex", "review.txt"]:
        src = workspace_dir / artifact
        if src.exists():
            shutil.copy2(src, run_dir / artifact)

    print("\nDone.")


if __name__ == "__main__":
    run_cli()
