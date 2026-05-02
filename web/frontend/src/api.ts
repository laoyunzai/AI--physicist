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
  uploadSkill: async (file: File) => {
    const form = new FormData();
    form.append("file", file);
    const response = await fetch("/api/skills/upload", { method: "POST", body: form });
    if (!response.ok) throw new Error(await response.text());
    return response.json() as Promise<SkillSummary>;
  },
  runs: () => json<RunRecord[]>("/api/runs"),
  runHistory: () => json<RunRecord[]>("/api/runs/history"),
  createRun: (payload: Record<string, unknown>) => json<RunRecord>("/api/runs", { method: "POST", body: JSON.stringify(payload) }),
  deleteRun: (runId: string) => json<{ deleted: string }>(`/api/runs/${runId}`, { method: "DELETE" }),
  getRun: (runId: string) => json<RunRecord>(`/api/runs/${runId}`),
  events: (runId: string) => json<RunEvent[]>(`/api/runs/${runId}/events`),
  feedback: (runId: string, text: string, target_stage: string | null) => json(`/api/runs/${runId}/feedback`, { method: "POST", body: JSON.stringify({ text, target_stage }) }),
  pause: (runId: string) => json<RunRecord>(`/api/runs/${runId}/pause`, { method: "POST" }),
  resume: (runId: string) => json<RunRecord>(`/api/runs/${runId}/resume`, { method: "POST" }),
  cancel: (runId: string) => json<RunRecord>(`/api/runs/${runId}/cancel`, { method: "POST" }),
  artifacts: (runId: string) => json<ArtifactRecord[]>(`/api/runs/${runId}/artifacts`),
  fileText: async (path: string) => {
    const response = await fetch(`/api/files?path=${encodeURIComponent(path)}`);
    if (!response.ok) throw new Error(await response.text());
    return response.text();
  }
};

export function connectRunStream(runId: string, onEvent: (event: RunEvent) => void): WebSocket {
  const protocol = window.location.protocol === "https:" ? "wss" : "ws";
  const socket = new WebSocket(`${protocol}://${window.location.host}/api/runs/${runId}/stream`);
  socket.onmessage = (message) => onEvent(JSON.parse(message.data));
  return socket;
}
