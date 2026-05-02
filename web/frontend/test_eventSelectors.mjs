import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import ts from "typescript";

const sourcePath = join(process.cwd(), "src", "eventSelectors.ts");
const source = readFileSync(sourcePath, "utf8");
const compiled = ts.transpileModule(source, {
  compilerOptions: {
    module: ts.ModuleKind.ES2020,
    target: ts.ScriptTarget.ES2020,
  },
}).outputText;

const moduleUrl = `data:text/javascript;base64,${Buffer.from(compiled).toString("base64")}`;
const { collectReasoningText, collectStreamText, mergeEventsById, progressForTimeline, visibleEventCards } = await import(moduleUrl);

const events = [
  { id: "1", type: "llm_started", payload: {}, stage: "idea" },
  { id: "2", type: "llm_reasoning", payload: { reasoning: "Analyze " }, stage: "idea" },
  { id: "3", type: "llm_reasoning", payload: { reasoning: "finite-size " }, stage: "idea" },
  { id: "4", type: "llm_stream", payload: { delta: "content" }, stage: "idea" },
  { id: "5", type: "llm_reasoning", payload: { reasoning: "effects." }, stage: "idea" },
];

assert.equal(collectReasoningText(events), "Analyze finite-size effects.");
assert.equal(collectStreamText(events), "content");
assert.deepEqual(visibleEventCards(events).map((event) => event.id), ["1"]);
assert.deepEqual(mergeEventsById([
  { id: "b", timestamp: "2026-05-01T00:00:02Z", type: "system", payload: {}, stage: null },
  { id: "a", timestamp: "2026-05-01T00:00:01Z", type: "system", payload: {}, stage: null },
], [
  { id: "b", timestamp: "2026-05-01T00:00:02Z", type: "llm", payload: { updated: true }, stage: "idea" },
  { id: "c", timestamp: "2026-05-01T00:00:03Z", type: "system", payload: {}, stage: null },
]).map((event) => [event.id, event.type]), [["a", "system"], ["b", "llm"], ["c", "system"]]);

assert.deepEqual(progressForTimeline(null, []), { currentIndex: -1, activeStage: null, currentStep: 0, completedSteps: 0, totalSteps: 8, percent: 0 });
assert.deepEqual(progressForTimeline({ current_stage: "idea", status: "running" }, [
  { id: "s1", type: "stage_started", stage: "idea", payload: {} },
  { id: "s2", type: "stage_completed", stage: "idea", payload: {} },
  { id: "s3", type: "stage_started", stage: "novelty", payload: {} },
  { id: "s4", type: "stage_completed", stage: "novelty", payload: {} },
  { id: "s5", type: "stage_started", stage: "plan", payload: {} },
  { id: "s6", type: "stage_completed", stage: "plan", payload: {} },
  { id: "s7", type: "stage_started", stage: "experiment", payload: {} },
]), {
  currentIndex: 3,
  activeStage: "experiment",
  currentStep: 4,
  completedSteps: 3,
  totalSteps: 8,
  percent: 50,
});
assert.deepEqual(progressForTimeline({ current_stage: "review", status: "completed" }, []), {
  currentIndex: 7,
  activeStage: "review",
  currentStep: 8,
  completedSteps: 8,
  totalSteps: 8,
  percent: 100,
});
