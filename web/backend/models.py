from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

RunStatus = Literal["idle", "starting", "running", "pausing", "paused", "canceling", "canceled", "completed", "failed"]
RunStage = Literal["idea", "novelty", "plan", "experiment", "verification", "plot", "writeup", "review"]
TaskType = Literal["auto", "symbolic", "numerical", "mixed", "literature"]
ExecutionMode = Literal["local-smoke", "real-llm"]
ApiMode = Literal["openai-compatible", "anthropic", "gemini"]
EventType = Literal[
    "system",
    "llm_started",
    "llm_stream",
    "stage_started",
    "stage_completed",
    "stage_failed",
    "llm",
    "llm_reasoning",
    "experiment",
    "verifier",
    "writeup",
    "review",
    "artifact",
    "human_feedback_received",
    "human_feedback_consumed",
    "skills_applied",
]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class RunCreate(BaseModel):
    topic: str = Field(min_length=1)
    template: str = "universal"
    runner_mode: Literal["linear", "staged-tree"] = "linear"
    model_provider: str
    model_name: str
    selected_skills: list[str] = Field(default_factory=list)
    execution_mode: ExecutionMode = "local-smoke"
    api_mode: ApiMode = "openai-compatible"
    provider_label: str = "Custom"
    base_url: str | None = None
    task_type: TaskType = "auto"


class RunRecord(BaseModel):
    id: str
    topic: str
    template: str
    runner_mode: str
    model_provider: str
    model_name: str
    status: RunStatus
    created_at: str
    updated_at: str
    selected_skills: list[str]
    artifact_dir: str
    current_stage: str | None = None
    cancel_requested: bool = False
    pause_requested: bool = False
    execution_mode: str = "local-smoke"
    api_mode: str = "openai-compatible"
    provider_label: str = "Custom"
    base_url: str | None = None
    task_type: str = "auto"


class RunEvent(BaseModel):
    id: str
    run_id: str
    timestamp: str
    type: EventType
    stage: str | None
    message: str
    payload: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def create(cls, run_id: str, type: EventType, message: str, stage: str | None = None, payload: dict[str, Any] | None = None):
        return cls(
            id=f"evt_{uuid4().hex[:12]}",
            run_id=run_id,
            timestamp=utc_now(),
            type=type,
            stage=stage,
            message=message,
            payload=payload or {},
        )


class FeedbackCreate(BaseModel):
    text: str = Field(min_length=1)
    target_stage: str | None = None


class ArtifactRecord(BaseModel):
    id: str
    run_id: str
    kind: str
    path: str
    label: str
    created_at: str


class SessionKeys(BaseModel):
    keys: dict[str, str]
