import asyncio

from web.backend.run_manager import RunManager


async def run_mock_pipeline(manager: RunManager, run_id: str) -> None:
    manager.set_status(run_id, "running", stage="idea")
    for stage in ["idea", "novelty", "experiment", "verification", "plot", "writeup", "review"]:
        record = manager.get_run(run_id)
        if record.cancel_requested:
            manager.set_status(run_id, "canceled", stage=stage)
            manager.emit(run_id, "stage_failed", "Run canceled", stage=stage)
            return
        manager.set_status(run_id, "running", stage=stage)
        manager.emit(run_id, "stage_started", f"Starting {stage}", stage=stage)
        await asyncio.sleep(0.05)
        manager.emit(run_id, "llm" if stage in {"idea", "writeup", "review"} else stage, f"Mock output for {stage}", stage=stage)
        manager.emit(run_id, "stage_completed", f"Completed {stage}", stage=stage)
    manager.set_status(run_id, "completed", stage="review")
