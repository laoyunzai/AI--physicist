# Deep Space Workbench UI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Redesign the AI-Physicist Web console into the approved Deep Space Workbench layout with run history, custom model endpoint settings, reasoning visibility, and artifact/paper inspection.

**Architecture:** Keep the current FastAPI + React/Vite stack. Add small backend contract fields for custom API mode/base URL and reasoning events, then split the frontend into focused React components: mission rail, reasoning console, paper dock, and shared event/artifact views.

**Tech Stack:** FastAPI, Pydantic, Python asyncio, React, TypeScript, Vite, lucide-react, CSS modules via existing `styles.css`.

---

## File Structure

### Backend

- Modify `web/backend/models.py`
  - Add run configuration fields: `api_mode`, `provider_label`, `base_url`.
  - Add event type `llm_reasoning`.

- Modify `web/backend/run_manager.py`
  - Persist the new non-secret run fields.

- Modify `web/backend/runner_adapter.py`
  - Pass custom base URL/API mode into LLM call construction.
  - Emit `llm_reasoning` and `llm` events from real LLM calls where available.

- Modify `web/backend/session_keys.py`
  - Keep API keys in memory only.
  - Do not add persistence.

- Test `tests/web_backend/test_real_runner_api.py`
  - Cover custom run config echo.
  - Cover reasoning event contract.

### Frontend

- Create `web/frontend/src/components/MissionRail.tsx`
  - Owns run creation form, API settings, skills, controls, run history.

- Create `web/frontend/src/components/ReasoningConsole.tsx`
  - Owns timeline, status strip, event stream, reasoning cards, feedback.

- Create `web/frontend/src/components/PaperDock.tsx`
  - Owns verification summary, artifact list, file preview.

- Create `web/frontend/src/components/EventCard.tsx`
  - Renders system/LLM/reasoning/verifier/artifact/failure events.

- Modify `web/frontend/src/App.tsx`
  - Load skills, runs, selected run details.
  - Compose the three workbench panels.

- Modify `web/frontend/src/api.ts`
  - Add `runs()`.
  - Add `fileText(path)`.

- Modify `web/frontend/src/types.ts`
  - Add new fields and event type helpers.

- Replace `web/frontend/src/styles.css`
  - Implement Deep Space Workbench theme.

---

## Task 1: Backend Contract for Custom Model Settings

**Files:**
- Modify: `web/backend/models.py`
- Modify: `web/backend/run_manager.py`
- Test: `tests/web_backend/test_real_runner_api.py`

- [ ] **Step 1: Write failing test**

Add to `tests/web_backend/test_real_runner_api.py`:

```python
def test_create_run_persists_custom_model_settings():
    client.post("/api/settings/session-keys", json={"keys": {"custom": "sk-test"}})
    response = client.post(
        "/api/runs",
        json={
            "topic": "ising",
            "model_provider": "custom",
            "provider_label": "DeepSeek Custom",
            "api_mode": "openai-compatible",
            "base_url": "https://api.deepseek.com",
            "model_name": "deepseek-v4-pro",
            "execution_mode": "real-llm",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["provider_label"] == "DeepSeek Custom"
    assert body["api_mode"] == "openai-compatible"
    assert body["base_url"] == "https://api.deepseek.com"
    assert "sk-test" not in str(body)
```

- [ ] **Step 2: Verify red**

Run:

```bash
python -m pytest tests/web_backend/test_real_runner_api.py::test_create_run_persists_custom_model_settings -q
```

Expected: FAIL because these fields are not in `RunCreate`/`RunRecord`.

- [ ] **Step 3: Implement model fields**

In `web/backend/models.py`, add:

```python
ApiMode = Literal["openai-compatible", "anthropic", "gemini"]

class RunCreate(BaseModel):
    ...
    api_mode: ApiMode = "openai-compatible"
    provider_label: str = "Custom"
    base_url: str | None = None

class RunRecord(BaseModel):
    ...
    api_mode: str = "openai-compatible"
    provider_label: str = "Custom"
    base_url: str | None = None
```

In `web/backend/run_manager.py`, include:

```python
api_mode=request.api_mode,
provider_label=request.provider_label,
base_url=request.base_url,
```

- [ ] **Step 4: Verify green**

Run:

```bash
python -m pytest tests/web_backend/test_real_runner_api.py::test_create_run_persists_custom_model_settings -q
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add web/backend/models.py web/backend/run_manager.py tests/web_backend/test_real_runner_api.py
git commit -m "feat: persist custom model endpoint settings"
```

---

## Task 2: Custom Base URL LLM Call

**Files:**
- Modify: `web/backend/runner_adapter.py`
- Test: `tests/web_backend/test_real_runner_api.py`

- [ ] **Step 1: Write failing unit test**

Add:

```python
def test_real_llm_uses_custom_base_url():
    client.post("/api/settings/session-keys", json={"keys": {"custom": "sk-test"}})
    with patch("web.backend.runner_adapter.make_llm_call") as mock_make_llm_call, patch("web.backend.runner_adapter.run_real_llm_pipeline"):
        mock_make_llm_call.return_value = lambda prompt, system_message: (
            '{"Name":"ising","Title":"Ising","Experiment":"Run ED","Interestingness":6,"Feasibility":8,"Novelty":4}'
        )
        response = client.post(
            "/api/runs",
            json={
                "topic": "ising",
                "model_provider": "custom",
                "provider_label": "DeepSeek Custom",
                "api_mode": "openai-compatible",
                "base_url": "https://api.deepseek.com",
                "model_name": "deepseek-v4-pro",
                "execution_mode": "real-llm",
            },
        )
        assert response.status_code == 200

        import time
        for _ in range(50):
            if mock_make_llm_call.called:
                break
            time.sleep(0.05)

        assert mock_make_llm_call.call_args.kwargs["base_url"] == "https://api.deepseek.com"
        assert mock_make_llm_call.call_args.kwargs["api_mode"] == "openai-compatible"
```

- [ ] **Step 2: Verify red**

Run:

```bash
python -m pytest tests/web_backend/test_real_runner_api.py::test_real_llm_uses_custom_base_url -q
```

Expected: FAIL because `make_llm_call` does not accept `base_url`/`api_mode`.

- [ ] **Step 3: Implement custom OpenAI-compatible client**

In `web/backend/runner_adapter.py`, change signature:

```python
def make_llm_call(
    provider: str,
    model_name: str,
    api_key: str | None,
    *,
    api_mode: str = "openai-compatible",
    base_url: str | None = None,
):
```

For `api_mode == "openai-compatible"` and `base_url` present:

```python
from openai import OpenAI

client = OpenAI(api_key=api_key, base_url=base_url, timeout=120)
client_model = model_name
```

Otherwise keep the existing `create_client(model_name)` path.

Pass the new args from `run_observable_pipeline()`:

```python
llm_call = make_llm_call(
    run.model_provider,
    run.model_name,
    api_key,
    api_mode=run.api_mode,
    base_url=run.base_url,
)
```

- [ ] **Step 4: Verify green**

Run:

```bash
python -m pytest tests/web_backend/test_real_runner_api.py::test_real_llm_uses_custom_base_url -q
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add web/backend/runner_adapter.py tests/web_backend/test_real_runner_api.py
git commit -m "feat: support custom OpenAI-compatible model endpoints"
```

---

## Task 3: Reasoning Event Contract

**Files:**
- Modify: `web/backend/models.py`
- Modify: `web/backend/runner_adapter.py`
- Test: `tests/web_backend/test_real_runner_api.py`

- [ ] **Step 1: Write failing event test**

Add:

```python
from web.backend.models import RunEvent


def test_reasoning_event_type_is_supported():
    event = RunEvent.create(
        "run_1",
        "llm_reasoning",
        "Reasoning captured",
        stage="idea",
        payload={"reasoning": "derive finite-size scaling first"},
    )

    assert event.type == "llm_reasoning"
    assert event.payload["reasoning"].startswith("derive")
```

- [ ] **Step 2: Verify red**

Run:

```bash
python -m pytest tests/web_backend/test_real_runner_api.py::test_reasoning_event_type_is_supported -q
```

Expected: FAIL because `llm_reasoning` is not in `EventType`.

- [ ] **Step 3: Add event type**

In `web/backend/models.py`, add `"llm_reasoning"` to `EventType`.

- [ ] **Step 4: Emit reasoning from LLM call wrapper**

In `web/backend/runner_adapter.py`, create a callable class:

```python
class ObservableLLMCall:
    def __init__(self, client, model_name: str, emit_reasoning):
        self.client = client
        self.model_name = model_name
        self.emit_reasoning = emit_reasoning

    def __call__(self, prompt: str, system_message: str) -> str:
        response = self.client.chat.completions.create(
            model=self.model_name,
            messages=[
                {"role": "system", "content": system_message},
                {"role": "user", "content": prompt},
            ],
            temperature=0.75,
            max_tokens=4096,
        )
        message = response.choices[0].message
        reasoning = getattr(message, "reasoning_content", None)
        content = message.content or ""
        if reasoning:
            self.emit_reasoning(reasoning)
        return content
```

Use this only for custom OpenAI-compatible clients. Existing `get_response_from_llm()` path can remain for built-in providers.

- [ ] **Step 5: Verify green**

Run:

```bash
python -m pytest tests/web_backend/test_real_runner_api.py::test_reasoning_event_type_is_supported -q
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add web/backend/models.py web/backend/runner_adapter.py tests/web_backend/test_real_runner_api.py
git commit -m "feat: add reasoning events for LLM calls"
```

---

## Task 4: Frontend Types and API Helpers

**Files:**
- Modify: `web/frontend/src/types.ts`
- Modify: `web/frontend/src/api.ts`

- [ ] **Step 1: Add run config fields to TypeScript**

In `web/frontend/src/types.ts`, extend `RunRecord`:

```ts
api_mode: "openai-compatible" | "anthropic" | "gemini";
provider_label: string;
base_url: string | null;
```

Add event helper:

```ts
export function isReasoningEvent(event: RunEvent): boolean {
  return event.type === "llm_reasoning";
}
```

- [ ] **Step 2: Add API helpers**

In `web/frontend/src/api.ts`, add:

```ts
runs: () => json<RunRecord[]>("/api/runs"),
fileText: async (path: string) => {
  const response = await fetch(`/api/files?path=${encodeURIComponent(path)}`);
  if (!response.ok) throw new Error(await response.text());
  return response.text();
}
```

- [ ] **Step 3: Build**

Run:

```bash
cd web/frontend && npm run build
```

Expected: PASS.

- [ ] **Step 4: Commit**

```bash
git add web/frontend/src/types.ts web/frontend/src/api.ts
git commit -m "feat: add frontend contracts for workbench runs"
```

---

## Task 5: Split Frontend Components

**Files:**
- Create: `web/frontend/src/components/MissionRail.tsx`
- Create: `web/frontend/src/components/ReasoningConsole.tsx`
- Create: `web/frontend/src/components/PaperDock.tsx`
- Create: `web/frontend/src/components/EventCard.tsx`
- Modify: `web/frontend/src/App.tsx`

- [ ] **Step 1: Create `EventCard.tsx`**

```tsx
import type { RunEvent } from "../types";

interface EventCardProps {
  event: RunEvent;
}

export function EventCard({ event }: EventCardProps) {
  const hasPayload = event.payload && Object.keys(event.payload).length > 0;
  const isReasoning = event.type === "llm_reasoning";
  return (
    <article className={`event ${event.type}`}>
      <time>{event.timestamp}</time>
      <strong>{event.stage || event.type}</strong>
      <p>{event.message}</p>
      {isReasoning && typeof event.payload.reasoning === "string" && (
        <details className="reasoningBlock" open>
          <summary>Reasoning trace</summary>
          <pre>{event.payload.reasoning}</pre>
        </details>
      )}
      {!isReasoning && hasPayload && ["llm", "verifier", "artifact", "stage_failed"].includes(event.type) && (
        <pre className="payload">{JSON.stringify(event.payload, null, 2)}</pre>
      )}
    </article>
  );
}
```

- [ ] **Step 2: Create `MissionRail.tsx`**

Include props:

```tsx
import type { RunRecord, SkillSummary } from "../types";

interface MissionRailProps {
  topic: string;
  setTopic: (value: string) => void;
  apiMode: "openai-compatible" | "anthropic" | "gemini";
  setApiMode: (value: "openai-compatible" | "anthropic" | "gemini") => void;
  providerLabel: string;
  setProviderLabel: (value: string) => void;
  modelName: string;
  setModelName: (value: string) => void;
  baseUrl: string;
  setBaseUrl: (value: string) => void;
  apiKey: string;
  setApiKey: (value: string) => void;
  executionMode: "local-smoke" | "real-llm";
  setExecutionMode: (value: "local-smoke" | "real-llm") => void;
  runnerMode: "linear" | "staged-tree";
  setRunnerMode: (value: "linear" | "staged-tree") => void;
  skills: SkillSummary[];
  selectedSkills: string[];
  setSelectedSkills: (value: string[]) => void;
  runs: RunRecord[];
  currentRun: RunRecord | null;
  selectRun: (run: RunRecord) => void;
  startRun: () => void;
  pauseRun: () => void;
  resumeRun: () => void;
  cancelRun: () => void;
}
```

Render:

- brand
- topic textarea
- execution mode
- API mode
- provider label
- model input with empty default
- base URL input
- API key input
- skills
- buttons
- recent run history

- [ ] **Step 3: Create `ReasoningConsole.tsx`**

Props:

```tsx
interface ReasoningConsoleProps {
  run: RunRecord | null;
  events: RunEvent[];
  feedback: string;
  setFeedback: (value: string) => void;
  submitFeedback: () => void;
}
```

Render:

- stage timeline
- status strip
- `EventCard` list
- feedback input

- [ ] **Step 4: Create `PaperDock.tsx`**

Props:

```tsx
interface PaperDockProps {
  run: RunRecord | null;
  artifacts: ArtifactRecord[];
  previewLabel: string | null;
  previewText: string;
  openPreview: (artifact: ArtifactRecord) => void;
}
```

Render:

- verification summary slot
- artifact list
- preview panel

- [ ] **Step 5: Refactor `App.tsx`**

Use the three components:

```tsx
<main className="workbenchShell">
  <MissionRail ... />
  <ReasoningConsole ... />
  <PaperDock ... />
</main>
```

- [ ] **Step 6: Build**

Run:

```bash
cd web/frontend && npm run build
```

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add web/frontend/src/App.tsx web/frontend/src/components
git commit -m "refactor: split workbench frontend panels"
```

---

## Task 6: Run History and Refresh Recovery

**Files:**
- Modify: `web/frontend/src/App.tsx`
- Modify: `web/frontend/src/components/MissionRail.tsx`

- [ ] **Step 1: Load runs on app start**

In `App.tsx`:

```tsx
const [runs, setRuns] = useState<RunRecord[]>([]);

useEffect(() => {
  api.runs().then((items) => {
    const sorted = [...items].sort((a, b) => b.created_at.localeCompare(a.created_at));
    setRuns(sorted);
    if (!run && sorted.length > 0) {
      selectRun(sorted[0]);
    }
  }).catch(() => setRuns([]));
}, []);
```

Make sure `RunRecord` includes `created_at` and `updated_at` in `types.ts`.

- [ ] **Step 2: Implement `selectRun`**

```tsx
async function selectRun(nextRun: RunRecord) {
  setRun(nextRun);
  const [nextEvents, nextArtifacts] = await Promise.all([
    api.events(nextRun.id),
    api.artifacts(nextRun.id),
  ]);
  setEvents(nextEvents);
  setArtifacts(nextArtifacts);
}
```

- [ ] **Step 3: Refresh runs after start and completion**

After run creation and artifact events:

```tsx
api.runs().then((items) => setRuns([...items].sort((a, b) => b.created_at.localeCompare(a.created_at))));
```

- [ ] **Step 4: Build**

Run:

```bash
cd web/frontend && npm run build
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add web/frontend/src/App.tsx web/frontend/src/types.ts web/frontend/src/components/MissionRail.tsx
git commit -m "feat: restore recent runs in workbench"
```

---

## Task 7: Deep Space CSS Theme

**Files:**
- Modify: `web/frontend/src/styles.css`

- [ ] **Step 1: Replace base palette**

Use CSS variables:

```css
:root {
  --bg: #050812;
  --panel: #0a1020;
  --panel-2: #0d1628;
  --line: #1d3b5f;
  --line-bright: #2a9fd6;
  --text: #dcecff;
  --muted: #8aa7c7;
  --cyan: #75e4ff;
  --blue: #3b82f6;
  --green: #7dffb2;
  --red: #ff6b7a;
}
```

- [ ] **Step 2: Implement workbench grid**

```css
.workbenchShell {
  display: grid;
  grid-template-columns: minmax(300px, 360px) minmax(420px, 1fr) minmax(320px, 400px);
  gap: 12px;
  padding: 12px;
  min-height: 100vh;
  background:
    linear-gradient(180deg, rgba(20, 60, 100, 0.18), transparent 280px),
    var(--bg);
}
```

- [ ] **Step 3: Style panels**

```css
.panel {
  background: color-mix(in srgb, var(--panel) 92%, transparent);
  border: 1px solid var(--line);
  border-radius: 8px;
  box-shadow: 0 18px 60px rgba(0, 0, 0, 0.32);
}
```

- [ ] **Step 4: Style reasoning blocks**

```css
.event.llm_reasoning {
  border-left-color: var(--cyan);
  background: #071424;
}

.reasoningBlock pre {
  max-height: 220px;
  overflow: auto;
  color: var(--muted);
  white-space: pre-wrap;
}
```

- [ ] **Step 5: Style artifacts and preview**

Key artifact border:

```css
.artifactList a.key {
  border-color: var(--cyan);
  background: #0d1e31;
}
```

- [ ] **Step 6: Build**

Run:

```bash
cd web/frontend && npm run build
```

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add web/frontend/src/styles.css
git commit -m "style: apply deep space workbench theme"
```

---

## Task 8: Paper and Artifact Preview

**Files:**
- Modify: `web/frontend/src/App.tsx`
- Modify: `web/frontend/src/components/PaperDock.tsx`
- Modify: `web/frontend/src/api.ts`

- [ ] **Step 1: Add preview state**

In `App.tsx`:

```tsx
const [previewLabel, setPreviewLabel] = useState<string | null>(null);
const [previewText, setPreviewText] = useState("");

async function openPreview(artifact: ArtifactRecord) {
  if (["png", "jpg", "jpeg", "pdf"].includes(artifact.kind)) {
    window.open(`/api/files?path=${encodeURIComponent(artifact.path)}`, "_blank");
    return;
  }
  const text = await api.fileText(artifact.path);
  setPreviewLabel(artifact.label);
  setPreviewText(text);
}
```

- [ ] **Step 2: Render preview**

In `PaperDock.tsx`:

```tsx
{previewLabel ? (
  <div className="previewPane">
    <h3>{previewLabel}</h3>
    <pre>{previewText}</pre>
  </div>
) : (
  <div className="previewEmpty">Select an artifact to preview text output.</div>
)}
```

- [ ] **Step 3: Build**

Run:

```bash
cd web/frontend && npm run build
```

Expected: PASS.

- [ ] **Step 4: Commit**

```bash
git add web/frontend/src/App.tsx web/frontend/src/components/PaperDock.tsx web/frontend/src/api.ts
git commit -m "feat: add paper artifact preview"
```

---

## Task 9: Final Verification

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Update README Web section**

Document:

```bash
python -m uvicorn web.backend.app:app --host 127.0.0.1 --port 8000
cd web/frontend
npm install
npm run dev -- --host 127.0.0.1
```

Mention:

- custom base URL
- OpenAI-compatible mode
- reasoning display
- API keys are memory-only

- [ ] **Step 2: Run backend tests**

```bash
python -m pytest tests -q
```

Expected: all tests pass.

- [ ] **Step 3: Run frontend build**

```bash
cd web/frontend && npm run build
```

Expected: build passes.

- [ ] **Step 4: Browser smoke**

Run servers:

```bash
python -m uvicorn web.backend.app:app --host 127.0.0.1 --port 8000
cd web/frontend && npm run dev -- --host 127.0.0.1
```

Open:

```text
http://127.0.0.1:5173/
```

Expected:

- dark workbench loads
- recent run appears after refresh
- custom model fields are empty by default except API mode
- local smoke can start and complete
- artifacts can be previewed

- [ ] **Step 5: Commit**

```bash
git add README.md
git commit -m "docs: document deep space workbench console"
```

---

## Acceptance Criteria

- The UI uses the approved C Project Workbench layout.
- The visual language is Deep Space Laboratory, not the previous cream/green console.
- Model input is empty by default.
- Users can enter API mode, provider label, model, base URL, and API key.
- The app restores recent runs after refresh.
- Reasoning events render as collapsible cards.
- Artifacts are clickable and text artifacts preview in the right dock.
- `python -m pytest tests -q` passes.
- `cd web/frontend && npm run build` passes.

