# Deep Space Workbench UI Design

## Goal

Redesign the AI-Physicist Web console into a dark "Deep Space Workbench" interface optimized for repeated theoretical-physics runs, real LLM reasoning visibility, custom model endpoints, and paper artifact inspection.

## Selected Direction

The approved visual direction is **C. Project Workbench** from the visual companion session:

- Left rail: run history and run creation controls.
- Main workbench: current run status, stage timeline, reasoning/event stream, feedback input.
- Right/secondary surface: paper preview, artifacts, verification summary.

The visual style is "deep space laboratory": near-black surfaces, restrained cyan/blue borders, small green success accents, dense but readable panels, and no decorative blobs or marketing-style hero areas.

## Scope

This redesign covers the React/Vite frontend and the small backend API additions needed to support it.

In scope:

- Fully dark technology UI.
- Custom provider settings: API mode, provider label, model, API key, base URL.
- No default model; the user must explicitly enter a model.
- Recent run recovery after refresh.
- Run history list.
- Reasoning display for models that emit reasoning text.
- Event payload folding.
- Artifact list and paper preview links.
- Verification summary panel.
- Clear states for running, completed, failed, canceled.

Out of scope:

- Full Aider experiment path.
- Multi-user auth.
- Server-side persistence database.
- PDF rendering inside the app.
- Streaming token-by-token LLM output; this design only requires stage-level reasoning/response events.

## Layout

### Left Rail: Mission Index

The left rail contains:

- Brand/header: `AI-Physicist`.
- New run form:
  - Research topic.
  - Execution mode.
  - API mode.
  - Provider label.
  - Model.
  - Base URL.
  - API key.
  - Runner mode.
  - Selected skills.
- Primary run controls:
  - Start.
  - Pause.
  - Resume.
  - Cancel.
- Recent run list:
  - Run ID short label.
  - Status.
  - Current stage.
  - Topic excerpt.

### Center: Reasoning Console

The center panel is the main attention area:

- Stage timeline across the top.
- Status strip showing:
  - current status
  - current stage
  - model
  - artifact count
- Event stream:
  - system events
  - LLM response events
  - reasoning events
  - verifier events
  - artifact events
  - failed stage events
- Reasoning entries are visually distinct and collapsible.
- Feedback input is fixed to the bottom of the center panel.

### Right: Paper Dock

The right panel contains:

- Verification summary.
- Key artifacts:
  - `paper_draft.tex`
  - optional PDF
  - `review.txt`
  - `verification.json`
  - figures
- Paper preview:
  - TeX text preview for `paper_draft.tex`.
  - Plain text preview for `review.txt`.
  - JSON preview for verifier outputs.

## Data Flow

On load:

1. Fetch `/api/skills`.
2. Fetch `/api/runs`.
3. Select the most recent run if one exists.
4. Fetch its events and artifacts.
5. Connect WebSocket if the run is active.

On start:

1. POST session keys to `/api/settings/session-keys`.
2. POST `/api/runs` with topic, execution mode, provider, model, base URL, API mode, runner mode, selected skills.
3. Set the returned run as current.
4. Connect WebSocket.

On event:

1. Append event to stream.
2. Refresh current run.
3. Refresh artifacts after stage completion or artifact event.
4. Display reasoning events in collapsible cards.

## Backend Support

Add or extend:

- `RunCreate.api_mode`
- `RunCreate.provider_label`
- `RunCreate.base_url`
- `RunRecord.api_mode`
- `RunRecord.provider_label`
- `RunRecord.base_url`
- `/api/runs` already lists in-memory runs.
- `/api/files` already serves project-local files.

Do not persist API keys.

## Reasoning Events

LLM calls should emit:

- `llm_reasoning`
- `llm`

`llm_reasoning` payload:

```json
{
  "model": "deepseek-v4-pro",
  "reasoning": "model reasoning text",
  "stage": "idea"
}
```

`llm` payload:

```json
{
  "model": "deepseek-v4-pro",
  "content_preview": "final response excerpt",
  "stage": "idea"
}
```

## Acceptance Criteria

- The app opens as a dark Deep Space Workbench.
- No model is prefilled by default.
- A user can enter custom API mode, model, base URL, and key.
- Refreshing the browser restores recent runs and selected run details.
- A completed run shows artifacts and paper preview.
- Reasoning events appear as collapsible event cards.
- `npm run build` passes.
- `python -m pytest tests -q` passes.

