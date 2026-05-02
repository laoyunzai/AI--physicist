import type { RunEvent } from "./types";

export const runStages = ["idea", "novelty", "plan", "experiment", "verification", "plot", "writeup", "review"] as const;

export function collectReasoningText(events: RunEvent[]): string {
  return events
    .filter((event) => event.type === "llm_reasoning")
    .map((event) => (typeof event.payload.reasoning === "string" ? event.payload.reasoning : ""))
    .join("");
}

export function collectStreamText(events: RunEvent[]): string {
  return events
    .filter((event) => event.type === "llm_stream")
    .map((event) => (typeof event.payload.delta === "string" ? event.payload.delta : ""))
    .join("");
}

export function visibleEventCards(events: RunEvent[]): RunEvent[] {
  return events.filter((event) => event.type !== "llm_reasoning" && event.type !== "llm_stream");
}

export function mergeEventsById(existing: RunEvent[], incoming: RunEvent[]): RunEvent[] {
  const merged = new Map<string, RunEvent>();
  for (const event of existing) merged.set(event.id, event);
  for (const event of incoming) merged.set(event.id, event);
  return [...merged.values()].sort((a, b) => a.timestamp.localeCompare(b.timestamp));
}

export function eventsForStage(events: RunEvent[], stage: string | null): RunEvent[] {
  if (!stage) return visibleEventCards(events);
  return visibleEventCards(events).filter((event) => event.stage === stage || event.stage === null);
}

export function collectReasoningTextForStage(events: RunEvent[], stage: string | null): string {
  const scopedEvents = stage ? events.filter((event) => event.stage === stage) : events;
  return collectReasoningText(scopedEvents);
}

export function collectStreamTextForStage(events: RunEvent[], stage: string | null): string {
  const scopedEvents = stage ? events.filter((event) => event.stage === stage) : events;
  return collectStreamText(scopedEvents);
}

function stageIndex(stage: string | null | undefined): number {
  return stage ? runStages.indexOf(stage as (typeof runStages)[number]) : -1;
}

function latestStageFromEvents(events: RunEvent[]): string | null {
  for (const event of [...events].reverse()) {
    if (stageIndex(event.stage) >= 0 && event.type !== "llm_reasoning" && event.type !== "llm_stream") {
      return event.stage;
    }
  }
  return null;
}

export function progressForTimeline(run: { current_stage: string | null; status: string } | null, events: RunEvent[]): {
  currentIndex: number;
  activeStage: string | null;
  currentStep: number;
  completedSteps: number;
  totalSteps: number;
  percent: number;
} {
  const totalSteps = runStages.length;
  if (!run) {
    return { currentIndex: -1, activeStage: null, currentStep: 0, completedSteps: 0, totalSteps, percent: 0 };
  }

  const eventStage = latestStageFromEvents(events);
  const activeStage = eventStage || run.current_stage;
  const currentIndex = stageIndex(activeStage);
  const terminalStatus = ["completed", "failed", "canceled"].includes(run.status);
  const completedFromEvents = new Set(
    events
      .filter((event) => event.type === "stage_completed" && stageIndex(event.stage) >= 0)
      .map((event) => event.stage)
  ).size;
  const currentStep = currentIndex >= 0 ? currentIndex + 1 : 0;
  const completedSteps = run.status === "completed" ? totalSteps : Math.max(completedFromEvents, terminalStatus ? currentStep : Math.max(0, currentIndex));
  const percent = run.status === "completed" ? 100 : Math.round((currentStep / totalSteps) * 100);

  return { currentIndex, activeStage, currentStep, completedSteps, totalSteps, percent };
}
