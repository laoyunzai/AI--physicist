export type RunStatus = "idle" | "starting" | "running" | "pausing" | "paused" | "canceling" | "canceled" | "completed" | "failed";

export type RunStage = "idea" | "novelty" | "plan" | "experiment" | "verification" | "plot" | "writeup" | "review";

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
  execution_mode: "local-smoke" | "real-llm";
  created_at: string;
  updated_at: string;
  api_mode: "openai-compatible" | "anthropic" | "gemini";
  provider_label: string;
  base_url: string | null;
  task_type: "auto" | "symbolic" | "numerical" | "mixed" | "literature";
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
  id?: string;
  run_id?: string;
  kind: string;
  path: string;
  label: string;
  created_at?: string;
}

export function isReasoningEvent(event: RunEvent): boolean {
  return event.type === "llm_reasoning";
}

export function isStreamEvent(event: RunEvent): boolean {
  return event.type === "llm_stream";
}

export function isFailureEvent(event: RunEvent): boolean {
  return event.type === "stage_failed";
}
