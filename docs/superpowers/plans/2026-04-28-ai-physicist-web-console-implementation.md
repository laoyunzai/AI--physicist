# AI-Physicist Web Console Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the approved local single-user AI-Physicist Web console while splitting the work across five AI implementers and leaving final integration to the human lead.

**Architecture:** The implementation is divided into five mostly independent workstreams: pipeline repair, backend API/run manager, skill system, observable runner, and frontend console. Shared API/event contracts are frozen in this plan so each AI can work in its own branch with minimal merge conflicts. The human lead integrates branches in dependency order and runs the cross-stream acceptance suite.

**Tech Stack:** Python 3.11, FastAPI, Pydantic, Uvicorn, PyTest, React, Vite, TypeScript, CSS modules or plain CSS, existing AI-Scientist Python pipeline, local JSON/JSONL persistence.

---

## Team Split

There are six people total: five AI implementers plus the human lead.

| Role | Branch | Primary Ownership | Must Not Touch |
| --- | --- | --- | --- |
| AI-1 Pipeline Repair | `ai1/pipeline-repair` | Existing pipeline fixes, regression tests, template smoke tests | `web/frontend/**`, new Web UI layout |
| AI-2 Backend API | `ai2/backend-api` | FastAPI app, run manager, event store, session keys, artifact API | `ai_scientist/web_runner.py`, frontend components |
| AI-3 Skills & Prompting | `ai3/skills-prompting` | `skills/`, skill parser, prompt composer, skill API wiring tests | Pipeline experiment logic, frontend layout |
| AI-4 Observable Runner | `ai4/observable-runner` | `ai_scientist/web_runner.py`, pipeline adapters, feedback checkpoints | Frontend UI, FastAPI route definitions except adapter hook |
| AI-5 Frontend Console | `ai5/frontend-console` | React/Vite UI, typed API client, responsive console | Python pipeline internals |
| Human Lead | `main` integration | Merge order, conflict resolution, end-to-end verification | Direct feature development before reviewing branches |

## Integration Order

The human lead should merge in this order:

1. AI-1: fixes the broken foundation.
2. AI-2: creates backend skeleton with mocked runner.
3. AI-3: adds skills and prompt composition to backend contracts.
4. AI-4: replaces mocked runner with observable pipeline adapter.
5. AI-5: connects the UI to the stable backend API.

After each merge, run:

```bash
python -m pytest tests -q
python -m py_compile launch_scientist.py ai_scientist/*.py
git status --short
```

After AI-5, also run:

```bash
cd web/frontend
npm install
npm run build
```

## Shared Contracts

All five AIs must use these exact values.

### Run Status

```python
RUN_STATUSES = [
    "idle",
    "starting",
    "running",
    "pausing",
    "paused",
    "canceling",
    "canceled",
    "completed",
    "failed",
]
```

### Pipeline Stages

```python
RUN_STAGES = [
    "idea",
    "novelty",
    "experiment",
    "verification",
    "plot",
    "writeup",
    "review",
]
```

### Event Types

```python
EVENT_TYPES = [
    "system",
    "stage_started",
    "stage_completed",
    "stage_failed",
    "llm",
    "experiment",
    "verifier",
    "writeup",
    "review",
    "artifact",
    "human_feedback_received",
    "human_feedback_consumed",
    "skills_applied",
]
```

### RunEvent JSON Shape

```json
{
  "id": "evt_000001",
  "run_id": "run_20260428_000001",
  "timestamp": "2026-04-28T12:00:00Z",
  "type": "stage_started",
  "stage": "experiment",
  "message": "Starting experiment stage",
  "payload": {}
}
```

### Run Directory Shape

```text
runs/<run_id>/
  run.json
  events.jsonl
  feedback.jsonl
  artifacts.json
  workspace/
  outputs/
```

### API Endpoints

```text
GET  /api/health
GET  /api/models
POST /api/settings/session-keys
GET  /api/skills
GET  /api/skills/{skill_name}
POST /api/runs
GET  /api/runs
GET  /api/runs/{run_id}
POST /api/runs/{run_id}/feedback
POST /api/runs/{run_id}/pause
POST /api/runs/{run_id}/resume
POST /api/runs/{run_id}/cancel
GET  /api/runs/{run_id}/events
WS   /api/runs/{run_id}/stream
GET  /api/runs/{run_id}/artifacts
GET  /api/runs/{run_id}/artifacts/{artifact_id}
```

---

## AI-1 Workstream: Pipeline Repair And Regression Tests

**Goal:** Make the existing AI-Physicist pipeline runnable before Web integration.

**Owned Files:**
- Modify: `ai_scientist/perform_experiments.py`
- Modify: `ai_scientist/perform_writeup.py`
- Modify: `templates/theory_physics/experiment.py`
- Modify: `.gitignore`
- Create or modify: `pytest.ini`
- Create: `tests/test_pipeline_regressions.py`
- Create or finalize: `ai_scientist/physics_verifier.py`
- Create or finalize: `tests/test_physics_verifier.py`

### Task AI1.1: Restore Linear Runner Prompt

- [ ] **Step 1: Add regression test for `coder_prompt`**

Create `tests/test_pipeline_regressions.py` with:

```python
from ai_scientist import perform_experiments


def test_perform_experiments_has_coder_prompt():
    assert hasattr(perform_experiments, "coder_prompt")
    assert "Your goal is to implement the following idea" in perform_experiments.coder_prompt
    assert "python experiment.py --out_dir=run_i" in perform_experiments.coder_prompt
```

- [ ] **Step 2: Run failing test**

Run:

```bash
python -m pytest tests/test_pipeline_regressions.py::test_perform_experiments_has_coder_prompt -q
```

Expected: failure until `coder_prompt` is restored.

- [ ] **Step 3: Restore `coder_prompt`**

In `ai_scientist/perform_experiments.py`, place this constant above `load_verification_summary`:

```python
coder_prompt = """Your goal is to implement the following idea: {title}.
The proposed experiment is as follows: {idea}.
You are given a total of up to {max_runs} runs to complete the necessary experiments. You do not need to use all {max_runs}.

First, plan the list of experiments you would like to run. For example, if you are sweeping over a specific hyperparameter, plan each value you would like to test for each run.

Note that we already provide the vanilla baseline results, so you do not need to re-run it.

For reference, the baseline results are as follows:

{baseline_results}

After you complete each change, we will run the command `python experiment.py --out_dir=run_i' where i is the run number and evaluate the results.
YOUR PROPOSED CHANGE MUST USE THIS COMMAND FORMAT, DO NOT ADD ADDITIONAL COMMAND LINE ARGS.
You can then implement the next thing on your list."""
```

- [ ] **Step 4: Verify**

Run:

```bash
python -m pytest tests/test_pipeline_regressions.py::test_perform_experiments_has_coder_prompt -q
```

Expected: pass.

### Task AI1.2: Fix Write-Up Utilities

- [ ] **Step 1: Add regression tests for figure and BibTeX calls**

Append to `tests/test_pipeline_regressions.py`:

```python
from pathlib import Path

from ai_scientist.latex_utils import append_bibtex, collect_available_figures


def test_collect_available_figures_returns_strings(tmp_path):
    (tmp_path / "a.png").write_text("x", encoding="utf-8")
    figures = collect_available_figures(tmp_path)
    assert figures == ["a.png"]
    assert isinstance(figures[0], str)


def test_append_bibtex_signature_template_then_bibtex(tmp_path):
    tex = tmp_path / "template.tex"
    bib = tmp_path / "bibliography.bib"
    tex.write_text("\\bibliography{bibliography}\n", encoding="utf-8")
    bib.write_text("", encoding="utf-8")

    append_bibtex(tex, "@article{sample,title={Sample}}\n")

    assert "@article{sample" in bib.read_text(encoding="utf-8")
```

- [ ] **Step 2: Fix `perform_writeup.py`**

In `ai_scientist/perform_writeup.py`, replace:

```python
all_figs = [f.name for f in collect_available_figures(folder)]
```

with:

```python
all_figs = collect_available_figures(folder)
```

Replace:

```python
append_bibtex(bibtex_string, osp.join(folder_name, "latex", "template.tex"))
```

with:

```python
append_bibtex(osp.join(folder_name, "latex", "template.tex"), bibtex_string)
```

- [ ] **Step 3: Verify**

Run:

```bash
python -m pytest tests/test_latex_utils.py tests/test_pipeline_regressions.py -q
python -m py_compile ai_scientist/perform_writeup.py
```

Expected: pass.

### Task AI1.3: Make Theory Physics Template Self-Contained

- [ ] **Step 1: Add smoke test for real execution directory**

Append to `tests/test_pipeline_regressions.py`:

```python
import json
import subprocess
import sys


def test_theory_physics_template_runs_from_template_directory():
    result = subprocess.run(
        [sys.executable, "experiment.py", "--out_dir=run_0_test"],
        cwd="templates/theory_physics",
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    report_path = Path("templates/theory_physics/run_0_test/verification.json")
    assert report_path.exists()
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["passed"] is True
```

- [ ] **Step 2: Make verifier import robust**

Preferred fix: keep `templates/theory_physics/experiment.py` self-contained by adding a local fallback when `ai_scientist.physics_verifier` is unavailable:

```python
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
```

- [ ] **Step 3: Fix known-limit consistency**

In `templates/theory_physics/experiment.py`, change `known_limit_checks()` so open boundaries at `g=0` use the correct finite-size energy density:

```python
if row["g"] == 0.0 and row["longitudinal"] == 0.0:
    n_sites = row["n_sites"]
    expected = -1.0 if row["periodic"] else -(n_sites - 1) / n_sites
    checks.append(abs(row["energy_density"] - expected) < 0.05)
```

- [ ] **Step 4: Verify template**

Run:

```bash
python -m pytest tests/test_pipeline_regressions.py::test_theory_physics_template_runs_from_template_directory -q
cd templates/theory_physics
python experiment.py --out_dir=run_0
python plot.py
```

Expected: `run_0/verification.json` has `"passed": true`, `final_info.json` has `"known_limits_passed": true`, and plots are created.

### Task AI1.4: Make Test Discovery Stable

- [ ] **Step 1: Add `pytest.ini`**

Create `pytest.ini`:

```ini
[pytest]
pythonpath = .
testpaths = tests
```

- [ ] **Step 2: Update `.gitignore`**

Add these entries:

```gitignore
.superpowers/
runs/
web/frontend/node_modules/
web/frontend/dist/
templates/*/run_0_test/
```

- [ ] **Step 3: Verify with plain pytest**

Run:

```bash
pytest tests/test_latex_utils.py tests/test_experiment_tree.py tests/test_physics_verifier.py tests/test_pipeline_regressions.py -q
```

Expected: tests pass without manually setting `PYTHONPATH`.

### AI-1 Handoff

AI-1 final response must include:

- Files changed.
- Test commands and results.
- Confirmation that no Web UI files were touched.
- Any remaining generated files that are intentionally ignored.

---

## AI-2 Workstream: FastAPI Backend, Run Manager, Events, Artifacts

**Goal:** Provide a local backend with mocked run execution, stable API contracts, session API keys, event persistence, and artifact listing.

**Owned Files:**
- Create: `web/backend/__init__.py`
- Create: `web/backend/app.py`
- Create: `web/backend/models.py`
- Create: `web/backend/run_manager.py`
- Create: `web/backend/session_keys.py`
- Create: `web/backend/artifacts.py`
- Create: `web/backend/mock_runner.py`
- Create: `tests/web_backend/test_run_manager.py`
- Create: `tests/web_backend/test_api.py`
- Modify: `requirements.txt`

### Task AI2.1: Add Backend Dependencies

- [ ] **Step 1: Append dependencies to `requirements.txt`**

Add:

```text
fastapi
uvicorn
pydantic
python-multipart
```

- [ ] **Step 2: Verify imports**

Run:

```bash
python - <<'PY'
import fastapi
import uvicorn
import pydantic
print("backend deps available")
PY
```

Expected: imports succeed after dependencies are installed.

### Task AI2.2: Define Backend Models

- [ ] **Step 1: Create `web/backend/models.py`**

```python
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

RunStatus = Literal["idle", "starting", "running", "pausing", "paused", "canceling", "canceled", "completed", "failed"]
RunStage = Literal["idea", "novelty", "experiment", "verification", "plot", "writeup", "review"]
EventType = Literal[
    "system",
    "stage_started",
    "stage_completed",
    "stage_failed",
    "llm",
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
    template: str = "theory_physics"
    runner_mode: Literal["linear", "staged-tree"] = "linear"
    model_provider: str
    model_name: str
    selected_skills: list[str] = Field(default_factory=list)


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
```

- [ ] **Step 2: Add model tests**

Create `tests/web_backend/test_run_manager.py` with:

```python
from web.backend.models import RunEvent


def test_run_event_create_has_contract_fields():
    event = RunEvent.create("run_1", "stage_started", "hello", stage="idea")

    assert event.run_id == "run_1"
    assert event.type == "stage_started"
    assert event.stage == "idea"
    assert event.id.startswith("evt_")
    assert event.timestamp.endswith("Z")
```

- [ ] **Step 3: Verify**

Run:

```bash
python -m pytest tests/web_backend/test_run_manager.py -q
```

Expected: pass.

### Task AI2.3: Implement Session Key Store

- [ ] **Step 1: Create `web/backend/session_keys.py`**

```python
import os

ENV_BY_PROVIDER = {
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "deepseek": "DEEPSEEK_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
    "gemini": "GEMINI_API_KEY",
}


class SessionKeyStore:
    def __init__(self):
        self._keys: dict[str, str] = {}

    def set_keys(self, keys: dict[str, str]) -> None:
        for provider, key in keys.items():
            if key:
                self._keys[provider] = key

    def has_key(self, provider: str) -> bool:
        env_name = ENV_BY_PROVIDER.get(provider)
        return bool(self._keys.get(provider) or (env_name and os.environ.get(env_name)))

    def get_key(self, provider: str) -> str | None:
        if provider in self._keys:
            return self._keys[provider]
        env_name = ENV_BY_PROVIDER.get(provider)
        return os.environ.get(env_name) if env_name else None

    def redacted_status(self) -> dict[str, bool]:
        return {provider: self.has_key(provider) for provider in ENV_BY_PROVIDER}
```

- [ ] **Step 2: Add tests**

Append:

```python
from web.backend.session_keys import SessionKeyStore


def test_session_keys_redact_values():
    store = SessionKeyStore()
    store.set_keys({"openai": "sk-secret"})

    assert store.has_key("openai") is True
    assert store.redacted_status()["openai"] is True
    assert "sk-secret" not in str(store.redacted_status())
```

- [ ] **Step 3: Verify**

Run:

```bash
python -m pytest tests/web_backend/test_run_manager.py -q
```

Expected: pass.

### Task AI2.4: Implement RunManager With Mock Runner

- [ ] **Step 1: Create `web/backend/run_manager.py`**

```python
import asyncio
import json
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
        return self.runs[run_id]

    def list_runs(self) -> list[RunRecord]:
        return list(self.runs.values())

    def set_status(self, run_id: str, status: str, stage: str | None = None) -> None:
        record = self.runs[run_id].model_copy(update={"status": status, "current_stage": stage, "updated_at": utc_now()})
        self.runs[run_id] = record
        if status in {"completed", "failed", "canceled"} and self.active_run_id == run_id:
            self.active_run_id = None
        self._persist_run(record)

    def emit(self, run_id: str, type: str, message: str, stage: str | None = None, payload: dict | None = None) -> RunEvent:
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
```

- [ ] **Step 2: Add RunManager tests**

Append:

```python
from web.backend.models import FeedbackCreate, RunCreate
from web.backend.run_manager import RunManager


def test_run_manager_creates_run_and_feedback(tmp_path):
    manager = RunManager(tmp_path)
    run = manager.create_run(RunCreate(topic="ising", model_provider="openai", model_name="gpt-4o"))
    feedback = manager.add_feedback(run.id, FeedbackCreate(text="add finite size scaling"))

    assert run.status == "starting"
    assert feedback["text"] == "add finite size scaling"
    assert (tmp_path / run.id / "run.json").exists()
    assert (tmp_path / run.id / "events.jsonl").exists()
```

- [ ] **Step 3: Verify**

Run:

```bash
python -m pytest tests/web_backend/test_run_manager.py -q
```

Expected: pass.

### Task AI2.5: Implement FastAPI Routes With Mock Runner

- [ ] **Step 1: Create `web/backend/mock_runner.py`**

```python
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
```

- [ ] **Step 2: Create `web/backend/app.py`**

```python
import asyncio

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect

from web.backend.mock_runner import run_mock_pipeline
from web.backend.models import FeedbackCreate, RunCreate, SessionKeys
from web.backend.run_manager import RunManager
from web.backend.session_keys import SessionKeyStore

app = FastAPI(title="AI-Physicist Web Console")
manager = RunManager()
session_keys = SessionKeyStore()


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/models")
def models():
    return {
        "providers": [
            {"id": "openai", "models": ["gpt-4o-2024-05-13", "gpt-4o-mini-2024-07-18"]},
            {"id": "anthropic", "models": ["claude-3-5-sonnet-20240620"]},
            {"id": "deepseek", "models": ["deepseek-chat", "deepseek-reasoner"]},
            {"id": "openrouter", "models": ["llama3.1-405b"]},
            {"id": "gemini", "models": ["gemini-1.5-pro", "gemini-1.5-flash"]},
        ],
        "key_status": session_keys.redacted_status(),
    }


@app.post("/api/settings/session-keys")
def set_session_keys(payload: SessionKeys):
    session_keys.set_keys(payload.keys)
    return {"key_status": session_keys.redacted_status()}


@app.post("/api/runs")
async def create_run(payload: RunCreate):
    if not session_keys.has_key(payload.model_provider):
        raise HTTPException(status_code=400, detail=f"Missing API key for provider {payload.model_provider}")
    try:
        run = manager.create_run(payload)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail={"active_run_id": str(exc)}) from exc
    asyncio.create_task(run_mock_pipeline(manager, run.id))
    return run


@app.get("/api/runs")
def list_runs():
    return manager.list_runs()


@app.get("/api/runs/{run_id}")
def get_run(run_id: str):
    return manager.get_run(run_id)


@app.post("/api/runs/{run_id}/feedback")
def add_feedback(run_id: str, payload: FeedbackCreate):
    return manager.add_feedback(run_id, payload)


@app.post("/api/runs/{run_id}/pause")
def pause(run_id: str):
    return manager.request_pause(run_id)


@app.post("/api/runs/{run_id}/resume")
def resume(run_id: str):
    return manager.request_resume(run_id)


@app.post("/api/runs/{run_id}/cancel")
def cancel(run_id: str):
    return manager.request_cancel(run_id)


@app.get("/api/runs/{run_id}/events")
def events(run_id: str):
    return manager.events.get(run_id, [])


@app.websocket("/api/runs/{run_id}/stream")
async def stream(websocket: WebSocket, run_id: str):
    await websocket.accept()
    queue = manager.subscribe(run_id)
    try:
        for event in manager.events.get(run_id, []):
            await websocket.send_json(event.model_dump())
        while True:
            event = await queue.get()
            await websocket.send_json(event.model_dump())
    except WebSocketDisconnect:
        manager.unsubscribe(run_id, queue)
```

- [ ] **Step 3: Add API tests**

Create `tests/web_backend/test_api.py`:

```python
from fastapi.testclient import TestClient

from web.backend.app import app


client = TestClient(app)


def test_health():
    assert client.get("/api/health").json() == {"ok": True}


def test_create_run_requires_key():
    response = client.post("/api/runs", json={"topic": "ising", "model_provider": "openai", "model_name": "gpt-4o"})
    assert response.status_code == 400


def test_create_run_with_session_key():
    client.post("/api/settings/session-keys", json={"keys": {"openai": "sk-test"}})
    response = client.post("/api/runs", json={"topic": "ising", "model_provider": "openai", "model_name": "gpt-4o"})
    assert response.status_code == 200
    assert response.json()["topic"] == "ising"
```

- [ ] **Step 4: Verify**

Run:

```bash
python -m pytest tests/web_backend -q
uvicorn web.backend.app:app --port 8000
```

Expected: tests pass; Uvicorn starts. Stop Uvicorn after checking `/api/health`.

### AI-2 Handoff

AI-2 final response must include:

- API endpoints implemented.
- Mock-run behavior.
- Whether requirements were installed locally.
- Test commands and results.
- Confirmation that real pipeline integration remains owned by AI-4.

---

## AI-3 Workstream: Skills, Prompt Composer, Skill API

**Goal:** Implement local skill discovery and prompt composition without depending on real pipeline execution.

**Owned Files:**
- Create: `ai_scientist/skills.py`
- Create: `skills/quantum-manybody-verifier/SKILL.md`
- Create: `skills/revtex-physics-writer/SKILL.md`
- Create: `skills/physics-novelty-search/SKILL.md`
- Create: `skills/theoretical-physics-reviewer/SKILL.md`
- Create: `tests/test_skills.py`
- Modify: `web/backend/app.py` only for `/api/skills` endpoints if AI-2 backend has landed; otherwise create `web/backend/skills_api.py`

### Task AI3.1: Create Default Skills

- [ ] **Step 1: Create `skills/quantum-manybody-verifier/SKILL.md`**

```markdown
---
name: quantum-manybody-verifier
description: Adds checks for Hermiticity, symmetries, known limits, finite-size convergence.
applies_to:
  - experiment
  - verification
default_enabled: true
priority: 20
---

# Quantum Many-Body Verifier

Use this when experiments involve Hamiltonians, symmetry operators, finite-size spectra, exact diagonalization, or tensor-network contractions.

## Prompt Guidance

- Check matrix dimensions before diagonalization or contraction.
- Check Hermiticity for Hamiltonians and positive semidefiniteness for density matrices when relevant.
- Check conservation laws by reporting commutator norms with claimed symmetry operators.
- Include at least one known analytical limit.
- Include finite-size or grid convergence when the claim depends on scaling.
- Treat failed verification as a scientific result to fix or explain.
```

- [ ] **Step 2: Create writer, novelty, and reviewer skills**

Create `skills/revtex-physics-writer/SKILL.md`:

```markdown
---
name: revtex-physics-writer
description: Guides write-up toward concise RevTeX-style theoretical physics papers.
applies_to:
  - writeup
default_enabled: true
priority: 30
---

# RevTeX Physics Writer

Use this when writing or revising the generated paper.

## Prompt Guidance

- Prefer model, assumptions, observables, checks, and limitations over generic benchmark language.
- Explain physical intuition before detailed numerics.
- Keep results tied to generated figures and verified outputs.
- Do not invent numerical values that are not present in logs or JSON artifacts.
```

Create `skills/physics-novelty-search/SKILL.md`:

```markdown
---
name: physics-novelty-search
description: Makes novelty checks use physics-specific search terms and overlap criteria.
applies_to:
  - novelty
  - idea
default_enabled: true
priority: 10
---

# Physics Novelty Search

Use this during idea generation and novelty checking.

## Prompt Guidance

- Search by model name, observable, phase, approximation method, and known exact result.
- Treat rediscovery of textbook limits as not novel unless the contribution is a new diagnostic or automation method.
- Prefer narrow queries before broad survey queries.
```

Create `skills/theoretical-physics-reviewer/SKILL.md`:

```markdown
---
name: theoretical-physics-reviewer
description: Reviews generated papers for physics soundness rather than ML conference style.
applies_to:
  - review
default_enabled: true
priority: 40
---

# Theoretical Physics Reviewer

Use this when reviewing or improving a generated physics paper.

## Prompt Guidance

- Check whether claims follow from equations, simulations, or cited results.
- Penalize unclear assumptions, missing limits, and unsupported extrapolations.
- Ask whether the method would convince a computational/theoretical physics reader.
```

### Task AI3.2: Implement Skill Registry And Prompt Composer

- [ ] **Step 1: Create tests**

Create `tests/test_skills.py`:

```python
from pathlib import Path

from ai_scientist.skills import PromptComposer, SkillRegistry


def test_skill_registry_loads_frontmatter(tmp_path):
    skill_dir = tmp_path / "sample"
    skill_dir.mkdir()
    (skill_dir / "SKILL.md").write_text(
        "---\n"
        "name: sample\n"
        "description: Sample skill.\n"
        "applies_to:\n"
        "  - experiment\n"
        "default_enabled: true\n"
        "priority: 5\n"
        "---\n"
        "# Sample\n\nUse this skill.\n",
        encoding="utf-8",
    )

    registry = SkillRegistry(tmp_path)
    skills = registry.list_skills()

    assert skills[0].name == "sample"
    assert skills[0].applies_to == ["experiment"]
    assert skills[0].default_enabled is True


def test_prompt_composer_orders_skills_by_selected_order(tmp_path):
    for name in ["a", "b"]:
        skill_dir = tmp_path / name
        skill_dir.mkdir()
        (skill_dir / "SKILL.md").write_text(
            f"---\nname: {name}\ndescription: {name}\napplies_to:\n  - writeup\ndefault_enabled: true\npriority: 1\n---\n# {name}\n\nBody {name}.\n",
            encoding="utf-8",
        )
    registry = SkillRegistry(tmp_path)
    composer = PromptComposer(registry)

    prompt = composer.compose("Base", stage="writeup", selected_skill_names=["b", "a"], human_feedback=["Be concise"])

    assert prompt.index("# b") < prompt.index("# a")
    assert "Be concise" in prompt
```

- [ ] **Step 2: Create `ai_scientist/skills.py`**

```python
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class SkillSpec:
    name: str
    description: str
    applies_to: list[str]
    default_enabled: bool
    priority: int
    body: str
    path: str


def _parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    if not text.startswith("---\n"):
        raise ValueError("SKILL.md must start with frontmatter")
    _, raw_meta, body = text.split("---", 2)
    meta: dict[str, Any] = {}
    current_list_key: str | None = None
    for raw_line in raw_meta.strip().splitlines():
        line = raw_line.rstrip()
        if not line:
            continue
        if line.startswith("  - ") and current_list_key:
            meta.setdefault(current_list_key, []).append(line[4:].strip())
            continue
        current_list_key = None
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        if value == "":
            meta[key] = []
            current_list_key = key
        elif value.lower() in {"true", "false"}:
            meta[key] = value.lower() == "true"
        elif value.isdigit():
            meta[key] = int(value)
        else:
            meta[key] = value
    return meta, body.strip()


class SkillRegistry:
    def __init__(self, root: str | Path = "skills"):
        self.root = Path(root)

    def list_skills(self) -> list[SkillSpec]:
        if not self.root.exists():
            return []
        skills = []
        for path in sorted(self.root.glob("*/SKILL.md")):
            meta, body = _parse_frontmatter(path.read_text(encoding="utf-8"))
            skills.append(
                SkillSpec(
                    name=meta["name"],
                    description=meta.get("description", ""),
                    applies_to=meta.get("applies_to", []),
                    default_enabled=bool(meta.get("default_enabled", False)),
                    priority=int(meta.get("priority", 100)),
                    body=body,
                    path=str(path),
                )
            )
        return sorted(skills, key=lambda skill: (skill.priority, skill.name))

    def get_skill(self, name: str) -> SkillSpec:
        for skill in self.list_skills():
            if skill.name == name:
                return skill
        raise KeyError(name)


class PromptComposer:
    def __init__(self, registry: SkillRegistry):
        self.registry = registry

    def compose(self, base_prompt: str, stage: str, selected_skill_names: list[str], human_feedback: list[str] | None = None) -> str:
        selected = [self.registry.get_skill(name) for name in selected_skill_names]
        applicable = [skill for skill in selected if stage in skill.applies_to]
        skill_blocks = "\n\n".join(f"## Skill: {skill.name}\n{skill.body}" for skill in applicable)
        feedback = "\n".join(f"- {item}" for item in (human_feedback or []))
        parts = [base_prompt]
        if skill_blocks:
            parts.append("Selected skill guidance:\n" + skill_blocks)
        if feedback:
            parts.append("Human steering feedback received during this run:\n" + feedback)
            parts.append("Incorporate this feedback if it is scientifically valid, compatible with verified results, and within the current run budget.")
        return "\n\n".join(parts)
```

- [ ] **Step 3: Verify**

Run:

```bash
python -m pytest tests/test_skills.py -q
```

Expected: pass.

### Task AI3.3: Add Skill API Support

- [ ] **Step 1: Add skill serializer**

In `ai_scientist/skills.py`, add:

```python
def skill_to_dict(skill: SkillSpec, include_body: bool = False) -> dict:
    data = {
        "name": skill.name,
        "description": skill.description,
        "applies_to": skill.applies_to,
        "default_enabled": skill.default_enabled,
        "priority": skill.priority,
        "path": skill.path,
    }
    if include_body:
        data["body"] = skill.body
    return data
```

- [ ] **Step 2: Wire FastAPI routes**

If AI-2 has landed, modify `web/backend/app.py`:

```python
from ai_scientist.skills import SkillRegistry, skill_to_dict

skill_registry = SkillRegistry()


@app.get("/api/skills")
def list_skills():
    return [skill_to_dict(skill) for skill in skill_registry.list_skills()]


@app.get("/api/skills/{skill_name}")
def get_skill(skill_name: str):
    try:
        return skill_to_dict(skill_registry.get_skill(skill_name), include_body=True)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"Skill not found: {skill_name}") from exc
```

If AI-2 has not landed, create `web/backend/skills_api.py` containing a function `register_skill_routes(app)` with the same two route definitions.

- [ ] **Step 3: Add API test**

Append to `tests/web_backend/test_api.py` if AI-2 has landed:

```python
def test_list_skills():
    response = client.get("/api/skills")
    assert response.status_code == 200
    names = {item["name"] for item in response.json()}
    assert "quantum-manybody-verifier" in names
```

- [ ] **Step 4: Verify**

Run:

```bash
python -m pytest tests/test_skills.py tests/web_backend/test_api.py -q
```

Expected: pass after integration with AI-2.

### AI-3 Handoff

AI-3 final response must include:

- Skill names created.
- Prompt composition behavior.
- API route changes or the standalone route registration module.
- Test commands and results.

---

## AI-4 Workstream: Observable Runner And Pipeline Adapters

**Goal:** Connect real AI-Scientist pipeline stages to the backend event model while supporting feedback injection checkpoints.

**Owned Files:**
- Create: `ai_scientist/web_runner.py`
- Create: `tests/test_web_runner.py`
- Modify: `ai_scientist/perform_experiments.py` only to add optional feedback/prompt composition hooks.
- Modify: `ai_scientist/perform_writeup.py` only to add optional feedback/prompt composition hooks.
- Modify: `web/backend/mock_runner.py` or create `web/backend/runner_adapter.py` after AI-2 lands.

### Task AI4.1: Define Runner Protocol And Fake Runner Test

- [ ] **Step 1: Create `tests/test_web_runner.py`**

```python
import asyncio

from ai_scientist.web_runner import FeedbackBuffer, ObservableRunContext, run_fake_observable_pipeline


def test_feedback_buffer_consumes_once():
    buffer = FeedbackBuffer()
    buffer.add("experiment", "compare open boundaries")

    first = buffer.consume_for_stage("experiment")
    second = buffer.consume_for_stage("experiment")

    assert first == ["compare open boundaries"]
    assert second == []


def test_fake_observable_pipeline_emits_events(tmp_path):
    events = []
    context = ObservableRunContext(
        run_id="run_test",
        topic="ising",
        workspace_dir=tmp_path,
        selected_skills=[],
        emit=lambda event_type, message, stage=None, payload=None: events.append((event_type, stage, message)),
    )

    asyncio.run(run_fake_observable_pipeline(context))

    assert ("stage_started", "idea", "Starting idea") in events
    assert ("stage_completed", "review", "Completed review") in events
```

- [ ] **Step 2: Create `ai_scientist/web_runner.py`**

```python
import asyncio
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable


EmitFn = Callable[[str, str, str | None, dict | None], None]


@dataclass
class FeedbackItem:
    target_stage: str | None
    text: str
    consumed: bool = False


class FeedbackBuffer:
    def __init__(self):
        self.items: list[FeedbackItem] = []

    def add(self, target_stage: str | None, text: str) -> None:
        self.items.append(FeedbackItem(target_stage=target_stage, text=text))

    def consume_for_stage(self, stage: str) -> list[str]:
        consumed = []
        for item in self.items:
            if not item.consumed and (item.target_stage is None or item.target_stage == stage):
                item.consumed = True
                consumed.append(item.text)
        return consumed


@dataclass
class ObservableRunContext:
    run_id: str
    topic: str
    workspace_dir: Path
    selected_skills: list[str]
    emit: EmitFn
    feedback: FeedbackBuffer = field(default_factory=FeedbackBuffer)
    cancel_requested: Callable[[], bool] = lambda: False
    pause_requested: Callable[[], bool] = lambda: False

    def checkpoint(self, stage: str) -> bool:
        if self.cancel_requested():
            self.emit("stage_failed", "Run canceled", stage, {})
            return False
        return True


async def run_fake_observable_pipeline(context: ObservableRunContext) -> None:
    for stage in ["idea", "novelty", "experiment", "verification", "plot", "writeup", "review"]:
        if not context.checkpoint(stage):
            return
        context.emit("stage_started", f"Starting {stage}", stage, {})
        feedback = context.feedback.consume_for_stage(stage)
        if feedback:
            context.emit("human_feedback_consumed", "Consumed human feedback", stage, {"feedback": feedback})
        await asyncio.sleep(0)
        context.emit("stage_completed", f"Completed {stage}", stage, {})
```

- [ ] **Step 3: Verify**

Run:

```bash
python -m pytest tests/test_web_runner.py -q
```

Expected: pass.

### Task AI4.2: Add Prompt Injection Helper

- [ ] **Step 1: Add helper to `ai_scientist/web_runner.py`**

```python
def append_human_feedback(prompt: str, feedback_items: list[str]) -> str:
    if not feedback_items:
        return prompt
    feedback = "\n".join(f"- {item}" for item in feedback_items)
    return (
        prompt
        + "\n\nHuman steering feedback received during this run:\n"
        + feedback
        + "\n\nIncorporate this feedback if it is scientifically valid, compatible with verified results, and within the current run budget."
    )
```

- [ ] **Step 2: Add test**

Append:

```python
from ai_scientist.web_runner import append_human_feedback


def test_append_human_feedback_adds_guardrail():
    prompt = append_human_feedback("Base", ["add finite-size scaling"])
    assert "add finite-size scaling" in prompt
    assert "scientifically valid" in prompt
```

- [ ] **Step 3: Verify**

Run:

```bash
python -m pytest tests/test_web_runner.py -q
```

Expected: pass.

### Task AI4.3: Connect Backend To Observable Runner

- [ ] **Step 1: Create `web/backend/runner_adapter.py` after AI-2 lands**

```python
from pathlib import Path

from ai_scientist.web_runner import ObservableRunContext, run_fake_observable_pipeline
from web.backend.run_manager import RunManager


async def run_observable_pipeline(manager: RunManager, run_id: str) -> None:
    run = manager.get_run(run_id)

    def emit(event_type, message, stage=None, payload=None):
        manager.emit(run_id, event_type, message, stage=stage, payload=payload or {})

    context = ObservableRunContext(
        run_id=run_id,
        topic=run.topic,
        workspace_dir=Path(run.artifact_dir) / "workspace",
        selected_skills=run.selected_skills,
        emit=emit,
        cancel_requested=lambda: manager.get_run(run_id).cancel_requested,
        pause_requested=lambda: manager.get_run(run_id).pause_requested,
    )
    await run_fake_observable_pipeline(context)
    if manager.get_run(run_id).cancel_requested:
        manager.set_status(run_id, "canceled", stage=manager.get_run(run_id).current_stage)
    else:
        manager.set_status(run_id, "completed", stage="review")
```

- [ ] **Step 2: Replace mock runner call in `web/backend/app.py`**

Change import:

```python
from web.backend.runner_adapter import run_observable_pipeline
```

Change task creation:

```python
asyncio.create_task(run_observable_pipeline(manager, run.id))
```

- [ ] **Step 3: Verify backend still passes**

Run:

```bash
python -m pytest tests/web_backend tests/test_web_runner.py -q
```

Expected: pass.

### Task AI4.4: Real Pipeline Adapter Skeleton

- [ ] **Step 1: Add explicit real runner entry point**

In `ai_scientist/web_runner.py`, add a non-mock function with real stage events and existing-function calls guarded by checkpoints:

```python
async def run_observable_ai_scientist_pipeline(context: ObservableRunContext) -> None:
    for stage in ["idea", "novelty", "experiment", "verification", "plot", "writeup", "review"]:
        if not context.checkpoint(stage):
            return
        context.emit("stage_started", f"Starting {stage}", stage, {})
        feedback = context.feedback.consume_for_stage(stage)
        if feedback:
            context.emit("human_feedback_consumed", "Consumed human feedback", stage, {"feedback": feedback})
        context.emit("system", f"Real {stage} adapter boundary reached", stage, {})
        context.emit("stage_completed", f"Completed {stage}", stage, {})
```

This keeps the first integration runnable while the next branch replaces each boundary with real calls.

- [ ] **Step 2: Add artifact scan helper**

```python
def discover_artifacts(run_dir: Path) -> list[dict]:
    artifacts = []
    for path in run_dir.rglob("*"):
        if path.is_file() and path.suffix.lower() in {".pdf", ".tex", ".png", ".jpg", ".jpeg", ".json", ".txt"}:
            artifacts.append({"path": str(path), "label": path.name, "kind": path.suffix.lower().lstrip(".")})
    return artifacts
```

- [ ] **Step 3: Verify**

Run:

```bash
python -m pytest tests/test_web_runner.py -q
python -m py_compile ai_scientist/web_runner.py
```

Expected: pass.

### AI-4 Handoff

AI-4 final response must include:

- Event stages emitted.
- Feedback consumption behavior.
- Whether backend adapter uses fake or real boundary runner.
- Places where existing monolithic AI-Scientist functions still need deeper refactor.

---

## AI-5 Workstream: React/Vite Research Console

**Goal:** Build the one-screen local research console against the backend API, using mocked backend responses when necessary.

**Owned Files:**
- Create: `web/frontend/package.json`
- Create: `web/frontend/index.html`
- Create: `web/frontend/vite.config.ts`
- Create: `web/frontend/tsconfig.json`
- Create: `web/frontend/src/main.tsx`
- Create: `web/frontend/src/App.tsx`
- Create: `web/frontend/src/api.ts`
- Create: `web/frontend/src/types.ts`
- Create: `web/frontend/src/styles.css`
- Create: `web/frontend/src/components/*.tsx`

### Task AI5.1: Scaffold Vite App

- [ ] **Step 1: Create package files**

Create `web/frontend/package.json`:

```json
{
  "scripts": {
    "dev": "vite",
    "build": "tsc && vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "@vitejs/plugin-react": "latest",
    "vite": "latest",
    "typescript": "latest",
    "react": "latest",
    "react-dom": "latest",
    "lucide-react": "latest"
  },
  "devDependencies": {}
}
```

Create `web/frontend/index.html`:

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>AI-Physicist Console</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
```

Create `web/frontend/vite.config.ts`:

```ts
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://localhost:8000"
    }
  }
});
```

Create `web/frontend/tsconfig.json`:

```json
{
  "compilerOptions": {
    "target": "ES2020",
    "useDefineForClassFields": true,
    "lib": ["DOM", "DOM.Iterable", "ES2020"],
    "allowJs": false,
    "skipLibCheck": true,
    "esModuleInterop": true,
    "allowSyntheticDefaultImports": true,
    "strict": true,
    "forceConsistentCasingInFileNames": true,
    "module": "ESNext",
    "moduleResolution": "Node",
    "resolveJsonModule": true,
    "isolatedModules": true,
    "noEmit": true,
    "jsx": "react-jsx"
  },
  "include": ["src"]
}
```

- [ ] **Step 2: Create app entry**

Create `web/frontend/src/main.tsx`:

```tsx
import React from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./styles.css";

createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
```

- [ ] **Step 3: Verify scaffold**

Run:

```bash
cd web/frontend
npm install
npm run build
```

Expected: build succeeds after components are added in later tasks.

### Task AI5.2: Define Frontend Types And API Client

- [ ] **Step 1: Create `web/frontend/src/types.ts`**

```ts
export type RunStatus = "idle" | "starting" | "running" | "pausing" | "paused" | "canceling" | "canceled" | "completed" | "failed";

export type RunStage = "idea" | "novelty" | "experiment" | "verification" | "plot" | "writeup" | "review";

export interface RunRecord {
  id: string;
  topic: string;
  template: string;
  runner_mode: "linear" | "staged-tree";
  model_provider: string;
  model_name: string;
  status: RunStatus;
  selected_skills: string[];
  artifact_dir: string;
  current_stage: string | null;
}

export interface RunEvent {
  id: string;
  run_id: string;
  timestamp: string;
  type: string;
  stage: string | null;
  message: string;
  payload: Record<string, unknown>;
}

export interface SkillSummary {
  name: string;
  description: string;
  applies_to: string[];
  default_enabled: boolean;
  priority: number;
  path: string;
}

export interface ArtifactRecord {
  id: string;
  run_id: string;
  kind: string;
  path: string;
  label: string;
  created_at: string;
}
```

- [ ] **Step 2: Create `web/frontend/src/api.ts`**

```ts
import type { ArtifactRecord, RunEvent, RunRecord, SkillSummary } from "./types";

async function json<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    ...init
  });
  if (!response.ok) {
    throw new Error(await response.text());
  }
  return response.json() as Promise<T>;
}

export const api = {
  models: () => json<{ providers: Array<{ id: string; models: string[] }>; key_status: Record<string, boolean> }>("/api/models"),
  setSessionKeys: (keys: Record<string, string>) => json<{ key_status: Record<string, boolean> }>("/api/settings/session-keys", { method: "POST", body: JSON.stringify({ keys }) }),
  skills: () => json<SkillSummary[]>("/api/skills"),
  createRun: (payload: Record<string, unknown>) => json<RunRecord>("/api/runs", { method: "POST", body: JSON.stringify(payload) }),
  getRun: (runId: string) => json<RunRecord>(`/api/runs/${runId}`),
  events: (runId: string) => json<RunEvent[]>(`/api/runs/${runId}/events`),
  feedback: (runId: string, text: string, target_stage: string | null) => json(`/api/runs/${runId}/feedback`, { method: "POST", body: JSON.stringify({ text, target_stage }) }),
  pause: (runId: string) => json<RunRecord>(`/api/runs/${runId}/pause`, { method: "POST" }),
  resume: (runId: string) => json<RunRecord>(`/api/runs/${runId}/resume`, { method: "POST" }),
  cancel: (runId: string) => json<RunRecord>(`/api/runs/${runId}/cancel`, { method: "POST" }),
  artifacts: (runId: string) => json<ArtifactRecord[]>(`/api/runs/${runId}/artifacts`)
};

export function connectRunStream(runId: string, onEvent: (event: RunEvent) => void): WebSocket {
  const protocol = window.location.protocol === "https:" ? "wss" : "ws";
  const socket = new WebSocket(`${protocol}://${window.location.host}/api/runs/${runId}/stream`);
  socket.onmessage = (message) => onEvent(JSON.parse(message.data));
  return socket;
}
```

### Task AI5.3: Build Console UI

- [ ] **Step 1: Create `web/frontend/src/App.tsx`**

```tsx
import { useEffect, useMemo, useState } from "react";
import { Pause, Play, Send, Square, RotateCcw } from "lucide-react";
import { api, connectRunStream } from "./api";
import type { RunEvent, RunRecord, SkillSummary } from "./types";

const stages = ["idea", "novelty", "experiment", "verification", "plot", "writeup", "review"];

export function App() {
  const [topic, setTopic] = useState("");
  const [provider, setProvider] = useState("openai");
  const [modelName, setModelName] = useState("gpt-4o-2024-05-13");
  const [apiKey, setApiKey] = useState("");
  const [runnerMode, setRunnerMode] = useState<"linear" | "staged-tree">("linear");
  const [skills, setSkills] = useState<SkillSummary[]>([]);
  const [selectedSkills, setSelectedSkills] = useState<string[]>([]);
  const [run, setRun] = useState<RunRecord | null>(null);
  const [events, setEvents] = useState<RunEvent[]>([]);
  const [feedback, setFeedback] = useState("");
  const canStart = topic.trim().length > 0 && provider.length > 0 && modelName.length > 0;

  useEffect(() => {
    api.skills().then((items) => {
      setSkills(items);
      setSelectedSkills(items.filter((skill) => skill.default_enabled).map((skill) => skill.name));
    }).catch(() => setSkills([]));
  }, []);

  useEffect(() => {
    if (!run) return;
    const socket = connectRunStream(run.id, (event) => setEvents((prev) => [...prev, event]));
    return () => socket.close();
  }, [run?.id]);

  const currentStageIndex = useMemo(() => stages.findIndex((stage) => stage === run?.current_stage), [run?.current_stage]);

  async function startRun() {
    if (apiKey.trim()) {
      await api.setSessionKeys({ [provider]: apiKey.trim() });
    }
    const created = await api.createRun({
      topic,
      template: "theory_physics",
      runner_mode: runnerMode,
      model_provider: provider,
      model_name: modelName,
      selected_skills: selectedSkills
    });
    setRun(created);
    setEvents([]);
  }

  async function submitFeedback() {
    if (!run || !feedback.trim()) return;
    await api.feedback(run.id, feedback.trim(), null);
    setFeedback("");
  }

  return (
    <main className="shell">
      <section className="panel config">
        <h1>AI-Physicist</h1>
        <label>研究主题</label>
        <textarea value={topic} onChange={(event) => setTopic(event.target.value)} placeholder="例如：1D 量子 Ising 链的有限尺寸标度" />

        <div className="grid2">
          <label>Runner<select value={runnerMode} onChange={(event) => setRunnerMode(event.target.value as "linear" | "staged-tree")}><option value="linear">linear</option><option value="staged-tree">staged-tree</option></select></label>
          <label>Provider<select value={provider} onChange={(event) => setProvider(event.target.value)}><option value="openai">OpenAI</option><option value="anthropic">Anthropic</option><option value="deepseek">DeepSeek</option><option value="openrouter">OpenRouter</option><option value="gemini">Gemini</option></select></label>
        </div>

        <label>模型<input value={modelName} onChange={(event) => setModelName(event.target.value)} /></label>
        <label>API key<input type="password" value={apiKey} onChange={(event) => setApiKey(event.target.value)} placeholder="仅保存在本地后端内存" /></label>

        <h2>Skills</h2>
        <div className="skillList">
          {skills.map((skill) => (
            <label key={skill.name} className="skillRow">
              <input
                type="checkbox"
                checked={selectedSkills.includes(skill.name)}
                onChange={(event) => setSelectedSkills((prev) => event.target.checked ? [...prev, skill.name] : prev.filter((name) => name !== skill.name))}
              />
              <span><strong>{skill.name}</strong><small>{skill.description}</small></span>
            </label>
          ))}
        </div>

        <div className="actions">
          <button onClick={startRun} disabled={!canStart || run?.status === "running"}><Play size={16} />开始</button>
          <button onClick={() => run && api.pause(run.id)} disabled={!run || run.status !== "running"}><Pause size={16} />暂停</button>
          <button onClick={() => run && api.resume(run.id)} disabled={!run || run.status !== "paused"}><RotateCcw size={16} />继续</button>
          <button onClick={() => run && api.cancel(run.id)} disabled={!run || ["completed", "failed", "canceled"].includes(run.status)}><Square size={16} />取消</button>
        </div>
      </section>

      <section className="panel stream">
        <div className="timeline">
          {stages.map((stage, index) => <div key={stage} className={index <= currentStageIndex ? "stage active" : "stage"}>{stage}</div>)}
        </div>
        <div className="eventList">
          {events.map((event) => <article key={event.id} className={`event ${event.type}`}><time>{event.timestamp}</time><strong>{event.stage || event.type}</strong><p>{event.message}</p></article>)}
        </div>
        <div className="feedback">
          <input value={feedback} onChange={(event) => setFeedback(event.target.value)} placeholder="运行中输入反馈，会在安全注入点进入下一轮 prompt" />
          <button onClick={submitFeedback} disabled={!run || !feedback.trim()}><Send size={16} />发送</button>
        </div>
      </section>

      <section className="panel artifacts">
        <h2>Artifacts</h2>
        <p>{run ? `Run: ${run.id}` : "还没有运行任务"}</p>
        <p>{run ? `Status: ${run.status}` : "等待开始"}</p>
      </section>
    </main>
  );
}
```

- [ ] **Step 2: Create `web/frontend/src/styles.css`**

```css
:root {
  color: #17211b;
  background: #f4f1ea;
  font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}

* { box-sizing: border-box; }
body { margin: 0; min-height: 100vh; background: #f4f1ea; }
button, input, textarea, select { font: inherit; }

.shell {
  display: grid;
  grid-template-columns: minmax(280px, 360px) minmax(360px, 1fr) minmax(260px, 340px);
  gap: 12px;
  padding: 12px;
  min-height: 100vh;
}

.panel {
  background: #fffdf8;
  border: 1px solid #d7d0c2;
  border-radius: 8px;
  padding: 16px;
  min-width: 0;
}

h1 { margin: 0 0 16px; font-size: 28px; line-height: 1.1; }
h2 { margin: 18px 0 10px; font-size: 16px; }
label { display: grid; gap: 6px; margin-bottom: 12px; font-size: 13px; font-weight: 650; }
textarea { min-height: 110px; resize: vertical; }
input, textarea, select {
  border: 1px solid #c9c0b2;
  border-radius: 6px;
  padding: 9px 10px;
  background: #fff;
  color: #17211b;
}

.grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.actions { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.actions button, .feedback button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  border: 1px solid #263d34;
  background: #263d34;
  color: white;
  border-radius: 6px;
  padding: 9px 10px;
  cursor: pointer;
}
button:disabled { opacity: 0.45; cursor: not-allowed; }

.skillList { display: grid; gap: 8px; max-height: 220px; overflow: auto; }
.skillRow {
  display: grid;
  grid-template-columns: auto 1fr;
  align-items: start;
  gap: 8px;
  border: 1px solid #e2dbcf;
  border-radius: 6px;
  padding: 8px;
  margin: 0;
}
.skillRow small { display: block; color: #70685e; font-weight: 450; margin-top: 3px; }

.timeline { display: grid; grid-template-columns: repeat(7, minmax(76px, 1fr)); gap: 6px; margin-bottom: 12px; overflow-x: auto; }
.stage { border: 1px solid #d7d0c2; border-radius: 6px; padding: 7px; font-size: 12px; text-align: center; color: #6f6a61; }
.stage.active { background: #dfeee5; border-color: #6fa27e; color: #1f4c31; }

.eventList { height: calc(100vh - 120px); overflow: auto; display: grid; align-content: start; gap: 8px; padding-right: 4px; }
.event { border-left: 3px solid #9c9181; background: #faf7f0; padding: 8px 10px; border-radius: 4px; }
.event time { display: block; color: #7d756b; font-size: 11px; margin-bottom: 3px; }
.event p { margin: 4px 0 0; line-height: 1.45; }
.event.stage_failed { border-color: #b44b4b; }
.event.artifact { border-color: #5379b8; }

.feedback { display: grid; grid-template-columns: 1fr auto; gap: 8px; margin-top: 12px; }

@media (max-width: 980px) {
  .shell { grid-template-columns: 1fr; }
  .eventList { height: 440px; }
}
```

- [ ] **Step 3: Verify build**

Run:

```bash
cd web/frontend
npm install
npm run build
```

Expected: TypeScript and Vite build pass.

### AI-5 Handoff

AI-5 final response must include:

- Frontend files created.
- Build result.
- Backend assumptions.
- Screenshots or manual browser notes if run locally.

---

## Human Lead Integration Checklist

### Before Merging

- [ ] Ask each AI to provide changed files and test results.
- [ ] Confirm no AI committed `.superpowers/`, `__pycache__/`, `templates/*/run_0/`, `templates/*/*.png`, or API keys.
- [ ] Merge AI-1 first and run its full tests.
- [ ] Merge AI-2 and run backend tests.
- [ ] Merge AI-3 and resolve route integration with AI-2.
- [ ] Merge AI-4 and switch backend from mock runner to observable runner.
- [ ] Merge AI-5 and verify frontend build.

### Final Local Run

- [ ] Start backend:

```bash
uvicorn web.backend.app:app --port 8000
```

- [ ] Start frontend:

```bash
cd web/frontend
npm run dev
```

- [ ] Open `http://localhost:5173`.
- [ ] Enter topic: `1D quantum Ising chain finite-size scaling with boundary-condition comparison`.
- [ ] Select template `theory_physics`.
- [ ] Select provider/model and enter a session API key.
- [ ] Enable default skills.
- [ ] Start run.
- [ ] Submit feedback: `下一轮实验请加入开放边界条件和周期边界条件对比。`
- [ ] Confirm a `human_feedback_received` event appears.
- [ ] Confirm a `human_feedback_consumed` event appears at a safe injection point.
- [ ] Pause and resume at a checkpoint.
- [ ] Cancel a second run and confirm partial artifacts remain visible.

### Final Acceptance

- [ ] `python -m pytest tests -q` passes.
- [ ] `python -m py_compile launch_scientist.py ai_scientist/*.py` passes.
- [ ] `cd web/frontend && npm run build` passes.
- [ ] Backend `/api/health` returns `{"ok": true}`.
- [ ] UI shows configuration, timeline, events, feedback, skills, and artifacts.
- [ ] Session API keys are not written under `runs/`.
- [ ] Failed and canceled runs preserve logs and artifacts.

## Self-Review

- Spec coverage: This plan maps every approved spec section to one or more workstreams.
- Parallelism: The five AI owners have separated write scopes. The only planned overlap is `web/backend/app.py` for skill route integration and runner adapter wiring, which is explicitly assigned to integration.
- Phase 0 coverage: All five review findings are included before Web work.
- API consistency: The frontend and backend use the same endpoint names and shared status/stage/event values.
- Security coverage: API keys stay in memory and tests verify redaction behavior.
- Testing coverage: Each workstream includes local tests and the human lead has a final end-to-end checklist.
