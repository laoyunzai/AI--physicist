# AI-Physicist Real LLM Runner Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Upgrade the current Web MVP from a deterministic local physics-template runner into a real AI-Physicist console that uses LLM/Aider stages to generate ideas, run experiments, write a physics paper, review it, and stream progress/artifacts to the UI.

**Architecture:** Keep the existing FastAPI + React console and the current local `theory_physics` runner as the safe baseline. Add a narrow orchestration layer that adapts AI-Scientist functions into observable Web stages, injects selected skills and human feedback at stage boundaries, and emits structured events/artifacts without breaking the CLI path.

**Tech Stack:** Python 3.11+, FastAPI, Pydantic, asyncio, Aider, existing `ai_scientist` modules, Vite + React + TypeScript.

---

## Current State

The Web UI and backend already exist and pass the current test suite. The runner now produces a real local MVP draft by copying `templates/theory_physics`, running `experiment.py`, running `plot.py`, summarizing `verification.json`, and writing `paper_draft.tex`.

The remaining gap is that `idea`, `writeup`, and `review` are deterministic placeholders. The next implementation should connect them to real LLM/Aider calls while preserving the local fallback runner for cheap testing.

## Shared Contracts

Stages remain:

```text
idea -> novelty -> experiment -> verification -> plot -> writeup -> review
```

Run statuses remain:

```text
starting, running, pausing, paused, canceling, canceled, completed, failed
```

Event types remain:

```text
system, stage_started, stage_completed, stage_failed,
llm, experiment, verifier, writeup, review, artifact,
human_feedback_received, human_feedback_consumed, skills_applied
```

The Web runner must obey these rules:

- It must never silently call a fake pipeline when `runner_mode` requests a real run.
- It must consume human feedback exactly once at the next matching stage boundary.
- It must call `context.wait_if_paused(stage)` before each long stage.
- It must expose all generated `.tex`, `.pdf`, `.png`, `.json`, `.txt`, and log artifacts through `/api/runs/{run_id}/artifacts`.
- It must keep the CLI path usable.

## File Map

### New Files

- `ai_scientist/web_orchestrator.py`
  - Owns real stage orchestration for Web runs.
  - Bridges AI-Scientist CLI functions to `ObservableRunContext`.

- `ai_scientist/prompting.py`
  - Owns prompt composition for topic, skills, and human feedback.
  - Keeps skill logic out of runner implementation.

- `tests/test_web_orchestrator.py`
  - Unit tests for stage orchestration with fake LLM/coder adapters.

- `tests/web_backend/test_real_runner_api.py`
  - API-level tests that verify run modes, artifacts, feedback, and status transitions.

### Modified Files

- `ai_scientist/web_runner.py`
  - Keep low-level observable context and deterministic local fallback helpers.
  - Delegate real LLM run to `web_orchestrator.py`.

- `web/backend/runner_adapter.py`
  - Select deterministic fallback vs real LLM runner explicitly.
  - Pass provider/model/API key/session settings into the orchestrator.

- `web/backend/models.py`
  - Extend `RunCreate` with `execution_mode`.
  - Keep backward-compatible defaults.

- `web/backend/app.py`
  - Validate execution mode and expose clearer run errors.

- `web/frontend/src/App.tsx`
  - Add execution mode selector: `Local smoke test` vs `Real LLM run`.
  - Show event payload summaries and artifact links.

- `tests/test_web_runner.py`
  - Keep tests for deterministic local fallback and pause/feedback behavior.

---

## Task 1: Make Execution Mode Explicit

**Purpose:** Stop ambiguity between local smoke tests and real LLM runs.

**Files:**
- Modify: `web/backend/models.py`
- Modify: `web/backend/runner_adapter.py`
- Modify: `web/frontend/src/types.ts`
- Modify: `web/frontend/src/App.tsx`
- Test: `tests/web_backend/test_real_runner_api.py`

- [ ] **Step 1: Write failing backend test**

Create `tests/web_backend/test_real_runner_api.py`:

```python
from fastapi.testclient import TestClient

from web.backend.app import app


client = TestClient(app)


def test_create_run_accepts_explicit_local_execution_mode():
    client.post("/api/settings/session-keys", json={"keys": {"openai": "sk-test"}})
    response = client.post(
        "/api/runs",
        json={
            "topic": "ising",
            "model_provider": "openai",
            "model_name": "gpt-4o",
            "execution_mode": "local-smoke",
        },
    )

    assert response.status_code == 200
    assert response.json()["execution_mode"] == "local-smoke"
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
python -m pytest tests/web_backend/test_real_runner_api.py::test_create_run_accepts_explicit_local_execution_mode -q
```

Expected: FAIL because `execution_mode` is not part of `RunRecord`.

- [ ] **Step 3: Add execution mode to models**

In `web/backend/models.py`:

```python
ExecutionMode = Literal["local-smoke", "real-llm"]


class RunCreate(BaseModel):
    ...
    execution_mode: ExecutionMode = "local-smoke"


class RunRecord(BaseModel):
    ...
    execution_mode: str = "local-smoke"
```

In `web/backend/run_manager.py`, copy `request.execution_mode` into `RunRecord`.

- [ ] **Step 4: Run test to verify it passes**

Run:

```bash
python -m pytest tests/web_backend/test_real_runner_api.py::test_create_run_accepts_explicit_local_execution_mode -q
```

Expected: PASS.

- [ ] **Step 5: Update frontend selector**

In `web/frontend/src/types.ts`, add `execution_mode`.

In `web/frontend/src/App.tsx`, add a compact selector:

```tsx
const [executionMode, setExecutionMode] = useState<"local-smoke" | "real-llm">("local-smoke");
```

Include it in `createRun()` payload.

- [ ] **Step 6: Verify frontend build**

Run:

```bash
cd web/frontend && npm run build
```

Expected: build passes.

- [ ] **Step 7: Commit**

```bash
git add web/backend/models.py web/backend/run_manager.py web/backend/runner_adapter.py web/frontend/src/types.ts web/frontend/src/App.tsx tests/web_backend/test_real_runner_api.py
git commit -m "feat: make web runner execution mode explicit"
```

---

## Task 2: Extract Prompt Composition

**Purpose:** Put topic + skills + feedback into prompts consistently.

**Files:**
- Create: `ai_scientist/prompting.py`
- Modify: `ai_scientist/skills.py`
- Test: `tests/test_prompting.py`

- [ ] **Step 1: Write failing tests**

Create `tests/test_prompting.py`:

```python
from ai_scientist.prompting import compose_stage_prompt


def test_compose_stage_prompt_includes_topic_skills_and_feedback():
    prompt = compose_stage_prompt(
        base_prompt="Write a physics idea.",
        topic="Ising finite-size scaling",
        stage="idea",
        skill_blocks=["Use exact diagonalization checks."],
        feedback=["focus on open boundary conditions"],
    )

    assert "Ising finite-size scaling" in prompt
    assert "Use exact diagonalization checks." in prompt
    assert "focus on open boundary conditions" in prompt
    assert "scientifically valid" in prompt
```

- [ ] **Step 2: Run test to verify it fails**

```bash
python -m pytest tests/test_prompting.py -q
```

Expected: FAIL because `ai_scientist.prompting` does not exist.

- [ ] **Step 3: Implement `compose_stage_prompt`**

Create `ai_scientist/prompting.py`:

```python
def compose_stage_prompt(
    base_prompt: str,
    topic: str,
    stage: str,
    skill_blocks: list[str] | None = None,
    feedback: list[str] | None = None,
) -> str:
    parts = [
        base_prompt,
        f"Research topic: {topic}",
        f"Current stage: {stage}",
    ]
    if skill_blocks:
        parts.append("Selected skill guidance:\n" + "\n\n".join(skill_blocks))
    if feedback:
        parts.append("Human steering feedback:\n" + "\n".join(f"- {item}" for item in feedback))
        parts.append(
            "Incorporate this feedback only if it is scientifically valid, compatible with verified results, and within the current run budget."
        )
    return "\n\n".join(parts)
```

- [ ] **Step 4: Run test to verify it passes**

```bash
python -m pytest tests/test_prompting.py -q
```

Expected: PASS.

- [ ] **Step 5: Integrate with `PromptComposer`**

Refactor `ai_scientist/skills.py::PromptComposer.compose()` to call `compose_stage_prompt()` internally.

- [ ] **Step 6: Run skill tests**

```bash
python -m pytest tests/test_skills.py tests/test_prompting.py -q
```

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add ai_scientist/prompting.py ai_scientist/skills.py tests/test_prompting.py tests/test_skills.py
git commit -m "feat: centralize physics prompt composition"
```

---

## Task 3: Add Real LLM Stage Adapters

**Purpose:** Create a testable orchestration layer that can call real AI-Scientist stages but can be unit-tested with fake adapters.

**Files:**
- Create: `ai_scientist/web_orchestrator.py`
- Modify: `ai_scientist/web_runner.py`
- Test: `tests/test_web_orchestrator.py`

- [ ] **Step 1: Write failing adapter test**

Create `tests/test_web_orchestrator.py`:

```python
import asyncio

from ai_scientist.web_orchestrator import WebRunAdapters, run_real_llm_pipeline
from ai_scientist.web_runner import ObservableRunContext


def test_real_pipeline_calls_adapters_in_stage_order(tmp_path):
    calls = []

    def adapter(name):
        def inner(context, feedback):
            calls.append((name, list(feedback)))
        return inner

    adapters = WebRunAdapters(
        idea=adapter("idea"),
        novelty=adapter("novelty"),
        experiment=adapter("experiment"),
        verification=adapter("verification"),
        plot=adapter("plot"),
        writeup=adapter("writeup"),
        review=adapter("review"),
    )
    context = ObservableRunContext(
        run_id="run_test",
        topic="ising",
        workspace_dir=tmp_path,
        selected_skills=[],
        emit=lambda event_type, message, stage=None, payload=None: None,
    )

    asyncio.run(run_real_llm_pipeline(context, adapters))

    assert [name for name, _ in calls] == [
        "idea", "novelty", "experiment", "verification", "plot", "writeup", "review"
    ]
```

- [ ] **Step 2: Run test to verify it fails**

```bash
python -m pytest tests/test_web_orchestrator.py::test_real_pipeline_calls_adapters_in_stage_order -q
```

Expected: FAIL because `web_orchestrator.py` does not exist.

- [ ] **Step 3: Implement adapter dataclass and runner**

Create `ai_scientist/web_orchestrator.py`:

```python
from dataclasses import dataclass
from typing import Callable

from ai_scientist.web_runner import ObservableRunContext

StageAdapter = Callable[[ObservableRunContext, list[str]], None]


@dataclass(frozen=True)
class WebRunAdapters:
    idea: StageAdapter
    novelty: StageAdapter
    experiment: StageAdapter
    verification: StageAdapter
    plot: StageAdapter
    writeup: StageAdapter
    review: StageAdapter


async def run_real_llm_pipeline(context: ObservableRunContext, adapters: WebRunAdapters) -> None:
    for stage_name, adapter in [
        ("idea", adapters.idea),
        ("novelty", adapters.novelty),
        ("experiment", adapters.experiment),
        ("verification", adapters.verification),
        ("plot", adapters.plot),
        ("writeup", adapters.writeup),
        ("review", adapters.review),
    ]:
        if not await context.enter_stage(stage_name):
            return
        context.emit("stage_started", f"Starting {stage_name}", stage_name, {})
        feedback = context.consume_feedback(stage_name)
        if feedback:
            context.emit("human_feedback_consumed", "Consumed human feedback", stage_name, {"feedback": feedback})
        adapter(context, feedback)
        context.emit("stage_completed", f"Completed {stage_name}", stage_name, {})
```

- [ ] **Step 4: Run test to verify it passes**

```bash
python -m pytest tests/test_web_orchestrator.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add ai_scientist/web_orchestrator.py tests/test_web_orchestrator.py
git commit -m "feat: add observable real-run orchestrator"
```

---

## Task 4: Implement Real Idea + Novelty Stages

**Purpose:** Generate a physics idea from the Web topic and selected skills using the configured LLM.

**Files:**
- Modify: `ai_scientist/web_orchestrator.py`
- Modify: `web/backend/runner_adapter.py`
- Test: `tests/test_web_orchestrator.py`

- [ ] **Step 1: Write failing idea-stage test with fake LLM**

Add to `tests/test_web_orchestrator.py`:

```python
def test_idea_adapter_writes_idea_json(tmp_path):
    from ai_scientist.web_orchestrator import make_idea_adapter

    context = ObservableRunContext(
        run_id="run_test",
        topic="Ising scaling",
        workspace_dir=tmp_path,
        selected_skills=[],
        emit=lambda event_type, message, stage=None, payload=None: None,
    )

    adapter = make_idea_adapter(
        llm_call=lambda prompt, system_message: '{"Name":"ising_scaling","Title":"Ising Scaling","Experiment":"Run ED sweeps","Interestingness":6,"Feasibility":8,"Novelty":4}'
    )
    adapter(context, ["prefer OBC"])

    assert (tmp_path / "idea.json").exists()
    assert "ising_scaling" in (tmp_path / "idea.json").read_text()
```

- [ ] **Step 2: Run test to verify it fails**

```bash
python -m pytest tests/test_web_orchestrator.py::test_idea_adapter_writes_idea_json -q
```

Expected: FAIL because `make_idea_adapter` does not exist.

- [ ] **Step 3: Implement idea adapter**

In `ai_scientist/web_orchestrator.py`, add:

```python
import json

from ai_scientist.prompting import compose_stage_prompt


def make_idea_adapter(llm_call):
    def adapter(context: ObservableRunContext, feedback: list[str]) -> None:
        prompt = compose_stage_prompt(
            base_prompt="Create one feasible theoretical physics research idea as strict JSON.",
            topic=context.topic,
            stage="idea",
            skill_blocks=[],
            feedback=feedback,
        )
        raw = llm_call(prompt, "You are AI-Physicist. Return only JSON.")
        idea = json.loads(raw)
        context.workspace_dir.mkdir(parents=True, exist_ok=True)
        (context.workspace_dir / "idea.json").write_text(json.dumps(idea, indent=2), encoding="utf-8")
        context.emit("llm", "Generated idea JSON", "idea", {"idea": idea})
    return adapter
```

- [ ] **Step 4: Run idea test**

```bash
python -m pytest tests/test_web_orchestrator.py::test_idea_adapter_writes_idea_json -q
```

Expected: PASS.

- [ ] **Step 5: Add novelty adapter**

Use the same pattern:

- Read `idea.json`.
- Ask LLM for a conservative novelty assessment.
- Write `novelty_note.md`.
- Emit `llm` event.

- [ ] **Step 6: Integrate real LLM call factory**

In `web/backend/runner_adapter.py`, create a function that maps provider/model/key to a callable using existing `ai_scientist.llm.create_client()` and `get_response_from_llm()`.

Keep it small:

```python
def make_llm_call(provider: str, model_name: str, api_key: str | None):
    ...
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
```

- [ ] **Step 7: Run targeted tests**

```bash
python -m pytest tests/test_prompting.py tests/test_web_orchestrator.py -q
```

Expected: PASS.

- [ ] **Step 8: Commit**

```bash
git add ai_scientist/web_orchestrator.py web/backend/runner_adapter.py tests/test_web_orchestrator.py
git commit -m "feat: add LLM-backed idea and novelty stages"
```

---

## Task 5: Connect Real Experiment Stage to Aider Safely

**Purpose:** Let the real run use Aider for experiment modifications while keeping the local template runner as fallback.

**Files:**
- Modify: `ai_scientist/web_orchestrator.py`
- Modify: `ai_scientist/perform_experiments.py`
- Test: `tests/test_web_orchestrator.py`

- [ ] **Step 1: Write failing test for experiment adapter fallback**

Add:

```python
def test_experiment_adapter_uses_local_runner_when_aider_disabled(tmp_path):
    from ai_scientist.web_orchestrator import make_experiment_adapter

    context = ObservableRunContext(
        run_id="run_test",
        topic="ising",
        workspace_dir=tmp_path,
        selected_skills=[],
        emit=lambda event_type, message, stage=None, payload=None: None,
    )
    (tmp_path / "idea.json").write_text('{"Title":"Ising","Experiment":"Run baseline"}')

    adapter = make_experiment_adapter(use_aider=False)
    adapter(context, [])

    assert (tmp_path / "run_0" / "final_info.json").exists()
    assert (tmp_path / "run_0" / "verification.json").exists()
```

- [ ] **Step 2: Run test to verify it fails**

```bash
python -m pytest tests/test_web_orchestrator.py::test_experiment_adapter_uses_local_runner_when_aider_disabled -q
```

Expected: FAIL because adapter does not exist.

- [ ] **Step 3: Implement fallback adapter**

Move the deterministic template-copy/experiment logic currently in `ai_scientist/web_runner.py` into `make_experiment_adapter(use_aider=False)`.

- [ ] **Step 4: Add Aider path behind flag**

Implement `use_aider=True` path:

- Copy template to workspace.
- Create or update `notes.txt`.
- Build Aider `Coder` over `experiment.py`, `plot.py`, `notes.txt`.
- Call `perform_experiments(idea, workspace_dir, coder, baseline_results)`.
- Emit each major step as `experiment` event.

Do not wire UI to `use_aider=True` until tests and smoke run exist.

- [ ] **Step 5: Make Aider path testable**

Inject a `coder_factory` into `make_experiment_adapter()` so unit tests can use a fake coder.

- [ ] **Step 6: Run tests**

```bash
python -m pytest tests/test_web_orchestrator.py tests/test_pipeline_regressions.py -q
```

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add ai_scientist/web_orchestrator.py ai_scientist/web_runner.py tests/test_web_orchestrator.py
git commit -m "feat: add safe observable experiment adapter"
```

---

## Task 6: Real Writeup Stage

**Purpose:** Replace placeholder `paper_draft.tex` with a real LLM/Aider writeup stage that still emits artifacts safely.

**Files:**
- Modify: `ai_scientist/web_orchestrator.py`
- Modify: `ai_scientist/perform_writeup.py`
- Test: `tests/test_web_orchestrator.py`

- [ ] **Step 1: Write failing writeup adapter test**

```python
def test_writeup_adapter_writes_tex_from_llm(tmp_path):
    from ai_scientist.web_orchestrator import make_writeup_adapter

    context = ObservableRunContext(
        run_id="run_test",
        topic="ising",
        workspace_dir=tmp_path,
        selected_skills=[],
        emit=lambda event_type, message, stage=None, payload=None: None,
    )
    (tmp_path / "run_0").mkdir()
    (tmp_path / "run_0" / "final_info.json").write_text('{"tfim_exact_diagonalization":{"means":{"summary":{"num_observations":1}}}}')
    (tmp_path / "verification_summary.json").write_text('{"passed": true, "num_checks": 4}')

    adapter = make_writeup_adapter(llm_call=lambda prompt, system: "\\\\section{Results} Verified.")
    adapter(context, [])

    assert (tmp_path / "paper_draft.tex").exists()
    assert "Verified" in (tmp_path / "paper_draft.tex").read_text()
```

- [ ] **Step 2: Run test to verify it fails**

```bash
python -m pytest tests/test_web_orchestrator.py::test_writeup_adapter_writes_tex_from_llm -q
```

Expected: FAIL.

- [ ] **Step 3: Implement writeup adapter**

Rules:

- Always include actual `final_info.json` and `verification_summary.json`.
- Instruct LLM not to invent values.
- If LLM returns only body text, wrap it in a minimal LaTeX document.
- If `pdflatex` exists, try compile; if compile fails, keep `.tex` and emit a warning event.

- [ ] **Step 4: Add compile artifact check**

Test that `.tex` is always emitted and `.pdf` is optional.

- [ ] **Step 5: Run tests**

```bash
python -m pytest tests/test_web_orchestrator.py tests/test_pipeline_regressions.py -q
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add ai_scientist/web_orchestrator.py tests/test_web_orchestrator.py
git commit -m "feat: add LLM-backed physics writeup stage"
```

---

## Task 7: Real Review Stage

**Purpose:** Review generated paper as a physics paper, not as an ML conference paper.

**Files:**
- Modify: `ai_scientist/web_orchestrator.py`
- Test: `tests/test_web_orchestrator.py`

- [ ] **Step 1: Write failing review adapter test**

```python
def test_review_adapter_writes_review_txt(tmp_path):
    from ai_scientist.web_orchestrator import make_review_adapter

    context = ObservableRunContext(
        run_id="run_test",
        topic="ising",
        workspace_dir=tmp_path,
        selected_skills=["theoretical-physics-reviewer"],
        emit=lambda event_type, message, stage=None, payload=None: None,
    )
    (tmp_path / "paper_draft.tex").write_text("\\section{Results} Verified.")

    adapter = make_review_adapter(llm_call=lambda prompt, system: "Physics soundness: acceptable MVP.")
    adapter(context, [])

    assert "Physics soundness" in (tmp_path / "review.txt").read_text()
```

- [ ] **Step 2: Run test to verify it fails**

```bash
python -m pytest tests/test_web_orchestrator.py::test_review_adapter_writes_review_txt -q
```

Expected: FAIL.

- [ ] **Step 3: Implement review adapter**

The review prompt must check:

- dimensional consistency
- Hermiticity
- conservation/symmetry claims
- known limits
- convergence evidence
- whether figures support claims
- whether novelty is overstated

- [ ] **Step 4: Run tests**

```bash
python -m pytest tests/test_web_orchestrator.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add ai_scientist/web_orchestrator.py tests/test_web_orchestrator.py
git commit -m "feat: add physics-aware review stage"
```

---

## Task 8: Wire Real LLM Mode End-to-End

**Purpose:** Make `execution_mode="real-llm"` use the real LLM adapters and `execution_mode="local-smoke"` keep using deterministic local runner.

**Files:**
- Modify: `web/backend/runner_adapter.py`
- Modify: `web/backend/session_keys.py`
- Modify: `web/backend/app.py`
- Test: `tests/web_backend/test_real_runner_api.py`

- [ ] **Step 1: Write failing API test with fake orchestrator**

Add a test that monkeypatches `runner_adapter.run_real_llm_pipeline` and verifies it is called when `execution_mode="real-llm"`.

- [ ] **Step 2: Run test to verify it fails**

```bash
python -m pytest tests/web_backend/test_real_runner_api.py -q
```

Expected: FAIL because adapter does not branch on execution mode.

- [ ] **Step 3: Implement branch**

In `web/backend/runner_adapter.py`:

```python
if run.execution_mode == "local-smoke":
    await run_observable_ai_scientist_pipeline(context)
else:
    adapters = make_default_real_adapters(...)
    await run_real_llm_pipeline(context, adapters)
```

- [ ] **Step 4: Pass API keys into LLM factory**

Use `session_keys.get_key(run.model_provider)` from backend. Do not persist raw keys in `run.json`.

- [ ] **Step 5: Run backend tests**

```bash
python -m pytest tests/web_backend -q
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add web/backend/runner_adapter.py web/backend/session_keys.py web/backend/app.py tests/web_backend/test_real_runner_api.py
git commit -m "feat: wire real LLM execution mode"
```

---

## Task 9: Frontend UX for Real Runs

**Purpose:** Make the UI honest and useful for both local smoke and real LLM runs.

**Files:**
- Modify: `web/frontend/src/App.tsx`
- Modify: `web/frontend/src/api.ts`
- Modify: `web/frontend/src/styles.css`

- [ ] **Step 1: Add mode selector**

Add options:

```text
Local smoke test
Real LLM run
```

Default: `Local smoke test`.

- [ ] **Step 2: Add inline state display**

Show:

- current status
- current stage
- artifact count
- latest event

- [ ] **Step 3: Show event payload previews**

For `llm`, `verifier`, `artifact`, and `stage_failed` events, show a compact JSON preview with max-height and scroll.

- [ ] **Step 4: Make artifacts useful**

For each artifact:

- show file label
- show kind
- link via `/api/files?path=...`
- highlight `paper_draft.tex`, `.pdf`, `review.txt`, `verification.json`

- [ ] **Step 5: Build**

```bash
cd web/frontend && npm run build
```

Expected: PASS.

- [ ] **Step 6: Manual browser smoke**

Run:

```bash
python -m uvicorn web.backend.app:app --host 127.0.0.1 --port 8000
cd web/frontend && npm run dev -- --host 127.0.0.1
```

Open:

```text
http://127.0.0.1:5173/
```

Expected:

- local smoke mode completes
- timeline advances
- artifacts list contains `paper_draft.tex`
- clicking artifact opens file

- [ ] **Step 7: Commit**

```bash
git add web/frontend/src/App.tsx web/frontend/src/api.ts web/frontend/src/styles.css
git commit -m "feat: improve real-run web console UX"
```

---

## Task 10: Full Verification and Push

**Purpose:** Finish cleanly and make the repo safe to hand to the team.

**Files:**
- Modify: `README.md`
- Modify: `docs/superpowers/plans/2026-05-01-ai-physicist-real-llm-runner.md`

- [ ] **Step 1: Add README Web usage section**

Include:

```bash
python -m uvicorn web.backend.app:app --host 127.0.0.1 --port 8000
cd web/frontend
npm install
npm run dev -- --host 127.0.0.1
```

Explain:

- `local-smoke` is deterministic and cheap.
- `real-llm` uses API keys and can incur cost.
- API keys are held in backend process memory only.

- [ ] **Step 2: Run all tests**

```bash
python -m pytest tests -q
```

Expected: all tests pass.

- [ ] **Step 3: Run frontend build**

```bash
cd web/frontend && npm run build
```

Expected: build passes.

- [ ] **Step 4: Run end-to-end local smoke**

```bash
python - <<'PY'
import json, time, urllib.request
base='http://127.0.0.1:8000'
def post(path, payload):
    req=urllib.request.Request(base+path, data=json.dumps(payload).encode(), headers={'Content-Type':'application/json'}, method='POST')
    return json.loads(urllib.request.urlopen(req).read())
def get(path):
    return json.loads(urllib.request.urlopen(base+path).read())
post('/api/settings/session-keys', {'keys': {'openai': 'sk-smoke'}})
run=post('/api/runs', {'topic':'Ising finite-size scaling','model_provider':'openai','model_name':'gpt-4o','execution_mode':'local-smoke'})
for _ in range(60):
    current=get('/api/runs/'+run['id'])
    if current['status'] in {'completed','failed','canceled'}:
        break
    time.sleep(0.2)
artifacts=get('/api/runs/'+run['id']+'/artifacts')
assert current['status'] == 'completed'
assert any(a['label'] == 'paper_draft.tex' for a in artifacts)
print('ok')
PY
```

Expected: prints `ok`.

- [ ] **Step 5: Check ignored files**

```bash
git status --short --ignored | rg 'node_modules|dist|runs|\\.superpowers'
```

Expected: these are ignored, not staged.

- [ ] **Step 6: Final commit**

```bash
git add README.md docs/superpowers/plans/2026-05-01-ai-physicist-real-llm-runner.md
git commit -m "docs: add real LLM runner implementation plan"
```

- [ ] **Step 7: Push**

```bash
git push ai-physicist main
```

Expected: push succeeds.

---

## Suggested Ownership for a 6-Person Team

Use five AI implementers plus one human integrator.

### AI-1: Backend Contracts and Execution Mode

Owns:

- Task 1
- Task 8 backend tests

Files:

- `web/backend/models.py`
- `web/backend/run_manager.py`
- `web/backend/runner_adapter.py`
- `tests/web_backend/*`

### AI-2: Prompting and Skills

Owns:

- Task 2
- skill prompt integration inside real adapters

Files:

- `ai_scientist/prompting.py`
- `ai_scientist/skills.py`
- `skills/*/SKILL.md`
- `tests/test_prompting.py`
- `tests/test_skills.py`

### AI-3: Real Orchestrator

Owns:

- Task 3
- stage ordering
- pause/cancel/feedback behavior

Files:

- `ai_scientist/web_orchestrator.py`
- `ai_scientist/web_runner.py`
- `tests/test_web_orchestrator.py`
- `tests/test_web_runner.py`

### AI-4: LLM/Aider Scientific Pipeline

Owns:

- Task 4
- Task 5
- Task 6
- Task 7

Files:

- `ai_scientist/web_orchestrator.py`
- `ai_scientist/perform_experiments.py`
- `ai_scientist/perform_writeup.py`
- `tests/test_web_orchestrator.py`
- `tests/test_pipeline_regressions.py`

### AI-5: Frontend Console

Owns:

- Task 9

Files:

- `web/frontend/src/App.tsx`
- `web/frontend/src/api.ts`
- `web/frontend/src/types.ts`
- `web/frontend/src/styles.css`

### Human Lead: Integration and Release

Owns:

- Task 10
- conflict resolution
- final browser smoke
- cost/safety defaults
- merge and push

Integration order:

1. AI-1
2. AI-2
3. AI-3
4. AI-4
5. AI-5
6. Human Lead verification

---

## Acceptance Criteria

The work is complete when:

- `execution_mode="local-smoke"` still completes without a real API key call and emits `paper_draft.tex`.
- `execution_mode="real-llm"` calls real LLM stages for idea, novelty, writeup, and review.
- Human feedback is consumed once at stage boundaries and appears in prompts.
- Pause/resume works at stage boundaries.
- Artifacts include `.tex`, figures, verifier JSON, review text, and optional `.pdf`.
- The frontend shows status, stage, events, artifacts, and file links correctly.
- `python -m pytest tests -q` passes.
- `cd web/frontend && npm run build` passes.

