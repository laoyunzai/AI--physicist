# AI-Physicist Web Console Design

Date: 2026-04-28
Status: Approved design

## Goal

Build a local, single-user Web interface for AI-Physicist. The user enters a theoretical physics research topic, selects a model and skills, watches the research pipeline run in real time, steers the run with human feedback, and receives a generated paper plus intermediate artifacts.

The MVP is a real research control surface over the existing AI-Scientist/AI-Physicist pipeline. It is not a marketing page, not a multi-user platform, and not a cloud service.

## Scope

In scope for the first Web MVP:

- One local user on one machine.
- One active run at a time, with run history persisted on disk.
- Topic input for computational/theoretical physics.
- Template selection, defaulting to `theory_physics`.
- Runner selection between `linear` and `staged-tree`.
- Model/provider selection for supported LLM backends.
- API key entry in the UI, stored only in backend process memory for the current session.
- Real-time run events over WebSocket or server-sent events.
- Interactive human feedback during a run, injected at safe prompt boundaries.
- Pause, resume, and cancel controls.
- Local skill discovery from a versioned `skills/` directory.
- Skill enable/disable, ordering, and read-only preview in the UI.
- Artifact browsing for PDF, LaTeX, figures, `final_info.json`, `verification.json`, notes, reviews, and logs.

Out of scope for the first Web MVP:

- Login, accounts, permissions, or multi-user isolation.
- Cloud deployment.
- Persistent encrypted API key storage.
- Skill marketplace or UI-based skill editing.
- True mid-token LLM interruption and prompt mutation inside an already-running model response.
- Guaranteed resume from arbitrary Python process state.

## Required Phase 0 Fixes

Before Web integration, the current pipeline must be made runnable again:

1. Restore the `coder_prompt` constant in `ai_scientist/perform_experiments.py`.
2. Make `templates/theory_physics/experiment.py` runnable from its actual execution working directory without requiring the user to manually set `PYTHONPATH`.
3. Fix figure validation in `ai_scientist/perform_writeup.py` so `collect_available_figures(folder)` is used as a list of strings.
4. Fix citation insertion in `ai_scientist/perform_writeup.py` so `append_bibtex(template_path, bibtex)` receives arguments in that order.
5. Update staged search so failed verification cannot be treated as a successful physics node, and final promotion prefers the latest completed verified stage.

These fixes are part of the Web work because the UI will exercise the same execution path.

## Architecture

Use a Python backend and a React frontend:

```text
web/backend/
  FastAPI app
  RunManager
  session model/API key registry
  skill registry
  event stream endpoints
  artifact endpoints

web/frontend/
  React/Vite app
  one-screen research console
  run timeline
  event log stream
  skill selector
  artifact browser

ai_scientist/web_runner.py
  observable wrapper around idea, experiment, verification, write-up, and review stages
  feedback injection points
  pause/cancel checkpoints

skills/
  local versioned skill folders with SKILL.md

runs/
  local run directories and artifacts
```

The backend owns all task execution and filesystem access. The frontend is a client for local task creation, steering, status display, and artifact viewing.

## UI Design

The primary surface is a single research console. Desktop layout uses three functional regions; narrower viewports collapse the right artifact area below the run stream.

### Research Configuration

The left panel contains:

- Physics topic textarea.
- Template selector, default `theory_physics`.
- Runner selector: `linear` or `staged-tree`.
- Model provider selector.
- Model name selector or text input.
- API key password input for the current provider.
- Environment key indicator showing whether a provider key is already available from the process environment.
- Skill selector with toggles, ordering, and preview.
- Start, pause, resume, cancel controls.

Button states are tied to run state:

- `idle`: start enabled.
- `starting`: controls disabled except cancel.
- `running`: pause and cancel enabled.
- `pausing`: cancel enabled.
- `paused`: resume and cancel enabled.
- `canceling`: controls disabled.
- `completed`: start enabled for a new run.
- `failed`: start enabled for a new run, artifacts/logs remain available.
- `canceled`: start enabled for a new run, partial artifacts/logs remain available.

### Run Visualization

The center panel contains:

- Stage timeline: `Idea -> Novelty -> Experiment -> Verification -> Plot -> Writeup -> Review`.
- Current stage summary with model, runner, active skills, elapsed time, and checkpoint status.
- Event stream grouped by type: system, LLM, experiment, verifier, writeup, review, artifact, human feedback.
- Event filters by type and stage.
- Human feedback input that can be submitted while the run is active.

The event stream is append-only for the active run. It should be possible to copy a single event or download the full event log.

### Artifact Browser

The right panel contains:

- Generated PDF preview or open link.
- LaTeX source link.
- Figure list with thumbnails when possible.
- JSON artifacts: `final_info.json`, `verification.json`, tree node summaries, review.
- Notes and logs.
- Open local result directory action.

The UI never hides failed-run artifacts. Failed and canceled runs are useful debugging objects.

## Backend Data Model

Use simple typed Python models first. Persistence can be JSON-lines plus manifest files in each run directory.

```text
Run
- id
- topic
- template
- runner_mode
- model_provider
- model_name
- status
- created_at
- updated_at
- selected_skills
- artifact_dir
- current_stage
- cancel_requested
- pause_requested

RunEvent
- id
- run_id
- timestamp
- type
- stage
- message
- payload

HumanFeedback
- id
- run_id
- timestamp
- target_stage
- text
- consumed_at

Artifact
- id
- run_id
- kind
- path
- label
- created_at
```

Status values:

```text
idle
starting
running
pausing
paused
canceling
canceled
completed
failed
```

Run directories:

```text
runs/<run_id>/
  run.json
  events.jsonl
  feedback.jsonl
  artifacts.json
  workspace/
  outputs/
```

`workspace/` contains the copied template and generated code. `outputs/` contains stable links or copies for artifacts displayed in the UI.

## API

The first backend exposes:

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

`POST /api/settings/session-keys` accepts provider names and key values. Keys are stored in backend memory only and are not written to run manifests, logs, events, or browser local storage.

`POST /api/runs` accepts:

```json
{
  "topic": "1D quantum Ising chain finite-size scaling",
  "template": "theory_physics",
  "runner_mode": "linear",
  "model_provider": "openai",
  "model_name": "gpt-4o-2024-05-13",
  "selected_skills": ["quantum-manybody-verifier", "revtex-physics-writer"]
}
```

## Run Manager

`RunManager` is the backend orchestration layer:

- Creates run directories.
- Holds the active in-memory task.
- Streams `RunEvent` objects to subscribed clients.
- Tracks pause and cancel requests.
- Stores feedback until consumed.
- Emits artifact events when files appear.
- Ensures API keys are available to the subprocess or direct LLM client without writing them to disk.

The first version supports one active run. If a run is already active, `POST /api/runs` returns a clear conflict response with the current run ID.

## Observable Runner

`ai_scientist/web_runner.py` wraps the research pipeline into explicit stages:

1. `idea`
2. `novelty`
3. `experiment`
4. `verification`
5. `plot`
6. `writeup`
7. `review`

Each stage emits:

- `stage_started`
- detailed progress events
- artifacts as they are produced
- `stage_completed` or `stage_failed`

The runner should initially reuse existing functions where possible. When existing functions are too monolithic, add wrapper checkpoints before and after calls rather than rewriting the full scientific logic in the first pass.

## Human Feedback Injection

The user selected interactive steering as part of the MVP. Feedback is not a raw process interrupt; it is queued and injected at safe prompt boundaries.

Safe injection points:

- Before idea reflection.
- Before novelty search query generation.
- Before experiment planning.
- After each experiment run and before the next Aider/code-modification prompt.
- Before plot-repair prompts.
- Before each write-up section prompt.
- Before review or improvement prompts.

The injected text has this form:

```text
Human steering feedback received during this run:
- <feedback item>

Incorporate this feedback if it is scientifically valid, compatible with verified results, and within the current run budget.
```

Feedback consumption rules:

- Every feedback item is recorded immediately as a `human_feedback_received` event.
- A feedback item is marked consumed only when added to a prompt.
- Consumed feedback is recorded with the target stage and timestamp.
- If a run is canceled before feedback is consumed, the item remains in the feedback log as unconsumed.

## Pause, Resume, And Cancel

`cancel`:

- Sets `cancel_requested`.
- Terminates the active child process if one exists.
- Stops the run at the nearest safe boundary if no child process exists.
- Marks the run `canceled`.
- Keeps all existing artifacts and events.

`pause`:

- Sets `pause_requested`.
- Does not kill a currently running experiment subprocess.
- Stops at the next checkpoint.
- Marks the run `paused`.

`resume`:

- Clears `pause_requested`.
- Continues from the next stage or prompt boundary.

The first version does not resume from arbitrary killed Python process state. Cancel is final for that run.

## Skill Mechanism

Use local versioned skill folders:

```text
skills/
  quantum-manybody-verifier/
    SKILL.md
    templates/
    scripts/
  revtex-physics-writer/
    SKILL.md
  physics-novelty-search/
    SKILL.md
  theoretical-physics-reviewer/
    SKILL.md
```

Each `SKILL.md` starts with frontmatter:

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
```

Backend components:

- `SkillRegistry`: scans `skills/**/SKILL.md`.
- `SkillSpec`: parsed representation of frontmatter and body.
- `SkillSelector`: filters selected skills by stage and order.
- `PromptComposer`: combines base prompt, stage prompt, selected skills, and human feedback.

UI behavior:

- List all skills with description and applies-to tags.
- Toggle skills on and off before starting a run.
- Reorder selected skills.
- Preview `SKILL.md` contents read-only.
- Show active skills for the current stage.
- Emit `skills_applied` events whenever skills are injected.

The first version does not edit skill files from the browser.

## Model And API Key Handling

The UI supports temporary API key entry. Keys are stored only in backend memory.

Provider handling:

- OpenAI
- Anthropic
- DeepSeek
- OpenRouter
- Gemini

The backend reads environment variables as defaults when available. A UI-provided session key overrides the environment for the current backend process. Session keys are redacted in logs and never returned by API responses.

## Error Handling

Errors are surfaced as structured events:

- missing API key
- invalid model/provider
- template missing `experiment.py`
- baseline `run_0/final_info.json` missing
- subprocess failure
- verifier failure
- LaTeX compilation failure
- citation search failure
- canceled run
- pause checkpoint reached

Each failure event includes:

- human-readable summary
- stage
- tail of stderr or structured details
- artifact links when available

The UI displays failed stages without discarding prior events.

## Testing And Verification

Backend tests:

- Skill registry parsing.
- Prompt composition order.
- Session key redaction.
- Run state transitions.
- Feedback queue consumption.
- Artifact manifest generation.
- Cancel and pause state behavior.

Pipeline tests:

- Phase 0 regression tests for the five review findings.
- Theory physics template smoke test from its real execution working directory.
- Write-up utility tests for embedded and external bibliographies.
- Staged runner selection tests requiring verified nodes.

Frontend tests:

- Render research configuration form.
- Start button disabled without topic/model/key or environment key.
- Event stream appends events in order.
- Feedback submission appears in event stream.
- Artifact browser lists PDF/figures/JSON artifacts from mocked API.
- Run controls reflect state transitions.

End-to-end smoke test:

1. Start backend.
2. Start frontend.
3. Enter a physics topic.
4. Select `theory_physics`.
5. Select model and session API key.
6. Enable default physics skills.
7. Start run.
8. Submit feedback during experiment stage.
9. Confirm feedback is consumed at a safe injection point.
10. Confirm PDF or failed-run artifacts are visible.

Browser verification:

- Desktop viewport for the full three-region console.
- Mobile viewport with stacked configuration, run stream, and artifacts.
- Verify no clipped controls or overlapping text.
- Verify event stream remains readable during long logs.

## Implementation Phases

### Phase 0: Repair Current Pipeline

Fix the five review findings before adding Web code. This phase ends when:

- `python -m pytest` passes for the relevant tests.
- `templates/theory_physics/experiment.py --out_dir=run_0` works from the template directory without manual path hacks.
- Existing write-up generation no longer crashes on figure validation or citation insertion.

### Phase 1: Backend Skeleton

Add FastAPI, run models, session key storage, run manager, event stream, and artifact endpoints. Use mocked runner events until the real runner is connected.

### Phase 2: Research Console UI

Add React/Vite app with configuration panel, timeline, event stream, feedback input, controls, skill selector, and artifact browser. Connect to mocked backend APIs first.

### Phase 3: Pipeline Integration

Add `ai_scientist/web_runner.py` and connect real AI-Physicist runs to the backend. Emit structured events and consume feedback at safe injection points.

### Phase 4: Skill Integration

Add `skills/` directory, registry, selector, prompt composer, and UI skill preview/order controls. Record injected skills in run events.

### Phase 5: End-To-End Verification

Run the local app through a full physics paper generation attempt. Verify pause, cancel, feedback injection, artifact browsing, and failed-run preservation.

## Acceptance Criteria

The MVP is complete when:

- A user can open the local Web UI and start one AI-Physicist run from a physics topic.
- The run emits stage events in real time.
- The user can submit feedback during the run and see when it is consumed.
- The user can pause at a checkpoint, resume, or cancel.
- The UI can show selected skills and which skills were injected per stage.
- API keys entered through the UI are not written to disk.
- The run produces a paper PDF or a preserved failed-run artifact set.
- The artifact browser exposes generated files.
- Phase 0 regressions remain fixed.
- Desktop and mobile layouts are usable without overlapping text or clipped controls.

## Risks

- Existing AI-Scientist functions are monolithic, so fine-grained streaming may require staged refactors.
- Aider sessions may not accept mid-stage human feedback until the next prompt boundary.
- LaTeX and GPU dependencies remain local machine concerns.
- Long-running experiments need careful subprocess management to avoid orphaned processes.
- Skill ordering can create conflicting prompt instructions; the UI should show order clearly and the prompt composer should keep system safety and verified-result constraints last.

## Future Extensions

- Persistent encrypted API key storage.
- Multi-run queue.
- Multi-user lab mode.
- Full LLM token streaming.
- UI skill editor.
- arXiv-native search backend.
- VLM figure critique.
- Desktop packaging with Tauri or Electron.
