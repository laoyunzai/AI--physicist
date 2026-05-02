import asyncio
import json
import shutil
from pathlib import Path
from uuid import uuid4

from web.backend.models import FeedbackCreate, RunCreate, RunEvent, RunRecord, utc_now


class RunManager:
    def __init__(self, runs_dir: str | Path = "runs"):
        self.runs_dir = Path(runs_dir)
        self.runs_dir.mkdir(parents=True, exist_ok=True)
        self.runs: dict[str, RunRecord] = {}
        self.events: dict[str, list[RunEvent]] = {}
        self.feedback: dict[str, list[dict]] = {}
        self.active_run_id: str | None = None
        self.queues: dict[str, list[asyncio.Queue]] = {}

    def create_run(self, request: RunCreate) -> RunRecord:
        if self.active_run_id and self.runs[self.active_run_id].status in {"starting", "running", "pausing", "paused", "canceling"}:
            raise RuntimeError(self.active_run_id)
        run_id = f"run_{utc_now().replace(':', '').replace('-', '').replace('.', '_').replace('Z', '')}_{uuid4().hex[:6]}"
        run_dir = self.runs_dir / run_id
        (run_dir / "workspace").mkdir(parents=True)
        (run_dir / "outputs").mkdir(parents=True)
        record = RunRecord(
            id=run_id,
            topic=request.topic,
            template=request.template,
            runner_mode=request.runner_mode,
            model_provider=request.model_provider,
            model_name=request.model_name,
            status="starting",
            created_at=utc_now(),
            updated_at=utc_now(),
            selected_skills=request.selected_skills,
            artifact_dir=str(run_dir),
            execution_mode=request.execution_mode,
            api_mode=request.api_mode,
            provider_label=request.provider_label,
            base_url=request.base_url,
            task_type=request.task_type,
        )
        self.runs[run_id] = record
        self.events[run_id] = []
        self.feedback[run_id] = []
        self.queues[run_id] = []
        self.active_run_id = run_id
        self._persist_run(record)
        self.emit(run_id, "system", "Run created")
        return record

    def get_run(self, run_id: str) -> RunRecord:
        if run_id not in self.runs:
            self._load_run_from_disk(run_id)
        return self.runs[run_id]

    def list_runs(self) -> list[RunRecord]:
        return list(self.runs.values())

    def list_history(self) -> list[RunRecord]:
        for run_json in sorted(self.runs_dir.glob("run_*/run.json")):
            try:
                self._load_run_from_file(run_json)
            except Exception:
                continue
        return sorted(self.runs.values(), key=lambda run: run.created_at, reverse=True)

    def list_events(self, run_id: str) -> list[RunEvent]:
        record = self.get_run(run_id)
        if run_id not in self.events:
            self.events[run_id] = self._load_events(record)
        return self.events[run_id]

    def delete_run(self, run_id: str) -> None:
        record = self.get_run(run_id)
        if record.status in {"starting", "running", "pausing", "paused", "canceling"}:
            raise RuntimeError("Cannot delete an active run")
        run_dir = Path(record.artifact_dir)
        self.runs.pop(run_id, None)
        self.events.pop(run_id, None)
        self.feedback.pop(run_id, None)
        self.queues.pop(run_id, None)
        if self.active_run_id == run_id:
            self.active_run_id = None
        if run_dir.exists():
            shutil.rmtree(run_dir)

    def set_status(self, run_id: str, status: str, stage: str | None = None) -> None:
        record = self.runs[run_id].model_copy(update={"status": status, "current_stage": stage, "updated_at": utc_now()})
        self.runs[run_id] = record
        if status in {"completed", "failed", "canceled"} and self.active_run_id == run_id:
            self.active_run_id = None
        self._persist_run(record)

    def emit(self, run_id: str, type: str, message: str, stage: str | None = None, payload: dict | None = None) -> RunEvent:
        if stage and type == "stage_started":
            self.set_status(run_id, "running", stage=stage)
        elif stage and type in {"stage_completed", "llm", "experiment", "verifier", "writeup", "review", "artifact", "human_feedback_consumed"}:
            record = self.runs[run_id].model_copy(update={"current_stage": stage, "updated_at": utc_now()})
            self.runs[run_id] = record
            self._persist_run(record)
        event = RunEvent.create(run_id, type, message, stage=stage, payload=payload)
        self.events[run_id].append(event)
        run_dir = Path(self.runs[run_id].artifact_dir)
        with (run_dir / "events.jsonl").open("a", encoding="utf-8") as f:
            f.write(event.model_dump_json() + "\n")
        for queue in self.queues.get(run_id, []):
            queue.put_nowait(event)
        return event

    def add_feedback(self, run_id: str, request: FeedbackCreate) -> dict:
        item = {"id": f"fb_{uuid4().hex[:12]}", "text": request.text, "target_stage": request.target_stage, "timestamp": utc_now(), "consumed_at": None}
        self.feedback[run_id].append(item)
        run_dir = Path(self.runs[run_id].artifact_dir)
        with (run_dir / "feedback.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(item) + "\n")
        self.emit(run_id, "human_feedback_received", request.text, stage=request.target_stage, payload={"feedback_id": item["id"]})
        return item

    def consume_feedback(self, run_id: str, stage: str) -> list[str]:
        consumed = []
        for item in self.feedback.get(run_id, []):
            if item["consumed_at"] is None and (item["target_stage"] is None or item["target_stage"] == stage):
                item["consumed_at"] = utc_now()
                consumed.append(item["text"])
        if consumed:
            run_dir = Path(self.runs[run_id].artifact_dir)
            with (run_dir / "feedback.jsonl").open("a", encoding="utf-8") as f:
                for item in self.feedback[run_id]:
                    if item["text"] in consumed:
                        f.write(json.dumps({"event": "consumed", **item}) + "\n")
        return consumed

    def request_pause(self, run_id: str) -> RunRecord:
        record = self.runs[run_id].model_copy(update={"pause_requested": True, "status": "pausing", "updated_at": utc_now()})
        self.runs[run_id] = record
        self._persist_run(record)
        self.emit(run_id, "system", "Pause requested")
        return record

    def request_resume(self, run_id: str) -> RunRecord:
        record = self.runs[run_id].model_copy(update={"pause_requested": False, "status": "running", "updated_at": utc_now()})
        self.runs[run_id] = record
        self._persist_run(record)
        self.emit(run_id, "system", "Resume requested")
        return record

    def request_cancel(self, run_id: str) -> RunRecord:
        record = self.runs[run_id].model_copy(update={"cancel_requested": True, "status": "canceling", "updated_at": utc_now()})
        self.runs[run_id] = record
        self._persist_run(record)
        self.emit(run_id, "system", "Cancel requested")
        return record

    def subscribe(self, run_id: str) -> asyncio.Queue:
        queue = asyncio.Queue()
        self.queues[run_id].append(queue)
        return queue

    def unsubscribe(self, run_id: str, queue: asyncio.Queue) -> None:
        self.queues.get(run_id, []).remove(queue)

    def _persist_run(self, record: RunRecord) -> None:
        run_dir = Path(record.artifact_dir)
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "run.json").write_text(record.model_dump_json(indent=2), encoding="utf-8")

    def _load_run_from_disk(self, run_id: str) -> RunRecord:
        return self._load_run_from_file(self.runs_dir / run_id / "run.json")

    def _load_run_from_file(self, path: Path) -> RunRecord:
        record = RunRecord.model_validate_json(path.read_text(encoding="utf-8"))
        artifact_dir = Path(record.artifact_dir)
        if not artifact_dir.is_absolute():
            artifact_dir = path.parent.resolve()
            record = record.model_copy(update={"artifact_dir": str(artifact_dir)})
        self.runs[record.id] = record
        self.events.setdefault(record.id, self._load_events(record))
        self.feedback.setdefault(record.id, [])
        self.queues.setdefault(record.id, [])
        return record

    def _load_events(self, record: RunRecord) -> list[RunEvent]:
        events_path = Path(record.artifact_dir) / "events.jsonl"
        if not events_path.exists():
            return []
        events = []
        for line in events_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    events.append(RunEvent.model_validate_json(line))
                except Exception:
                    continue
        return events
