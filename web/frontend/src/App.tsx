import { useEffect, useRef, useState } from "react";
import { api, connectRunStream } from "./api";
import type { ArtifactRecord, RunEvent, RunRecord, SkillSummary } from "./types";
import { MissionRail } from "./components/MissionRail";
import { ReasoningConsole } from "./components/ReasoningConsole";
import { PaperDock } from "./components/PaperDock";
import { mergeEventsById } from "./eventSelectors";
import { pickPrimaryPreviewArtifact, sortArtifactsForDisplay } from "./artifactSelectors";

const terminalStatuses = new Set(["completed", "failed", "canceled"]);

export function App() {
  const [topic, setTopic] = useState("");
  const [apiMode, setApiMode] = useState<"openai-compatible" | "anthropic" | "gemini">("openai-compatible");
  const [providerLabel, setProviderLabel] = useState("Custom");
  const [modelName, setModelName] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [runnerMode, setRunnerMode] = useState<"linear" | "staged-tree">("linear");
  const [executionMode, setExecutionMode] = useState<"local-smoke" | "real-llm">("local-smoke");
  const [taskType, setTaskType] = useState<"auto" | "symbolic" | "numerical" | "mixed" | "literature">("auto");
  const [skills, setSkills] = useState<SkillSummary[]>([]);
  const [selectedSkills, setSelectedSkills] = useState<string[]>([]);
  const [runs, setRuns] = useState<RunRecord[]>([]);
  const [run, setRun] = useState<RunRecord | null>(null);
  const [events, setEvents] = useState<RunEvent[]>([]);
  const [artifacts, setArtifacts] = useState<ArtifactRecord[]>([]);
  const [feedback, setFeedback] = useState("");
  const [previewLabel, setPreviewLabel] = useState<string | null>(null);
  const [previewText, setPreviewText] = useState("");
  const [appError, setAppError] = useState<string | null>(null);
  const selectionToken = useRef(0);

  useEffect(() => {
    api.skills().then((items) => {
      setSkills(items);
      setSelectedSkills(items.filter((skill) => skill.default_enabled).map((skill) => skill.name));
    }).catch(() => setSkills([]));
  }, []);

  useEffect(() => {
    api.runHistory().then((items) => {
      const sorted = [...items].sort((a, b) => b.created_at.localeCompare(a.created_at));
      setRuns(sorted);
      if (!run && sorted.length > 0) {
        selectRun(sorted[0]);
      }
    }).catch(() => setRuns([]));
  }, []);

  useEffect(() => {
    if (!run) return;
    let active = true;
    const runId = run.id;
    let poller: number | undefined;

    function stopPolling() {
      if (poller !== undefined) {
        window.clearInterval(poller);
        poller = undefined;
      }
    }

    async function refreshRunSnapshot() {
      try {
        const [nextRun, nextEvents, nextArtifacts] = await Promise.all([
          api.getRun(runId),
          api.events(runId),
          api.artifacts(runId),
        ]);
        if (!active) return;
        setRun(nextRun);
        setEvents((prev) => mergeEventsById(prev, nextEvents));
        setArtifacts(sortArtifactsForDisplay(nextArtifacts));
        if (terminalStatuses.has(nextRun.status)) stopPolling();
      } catch {
        // The websocket path is primary; polling quietly retries when the backend is briefly busy.
      }
    }

    const socket = connectRunStream(runId, (event) => {
      setEvents((prev) => mergeEventsById(prev, [event]));
      api.getRun(runId).then((nextRun) => {
        if (!active) return;
        setRun(nextRun);
        if (terminalStatuses.has(nextRun.status)) stopPolling();
      }).catch(() => undefined);
      if (event.type === "artifact" || event.type === "stage_completed") {
        api.artifacts(runId).then((nextArtifacts) => {
          if (active) setArtifacts(sortArtifactsForDisplay(nextArtifacts));
        }).catch(() => undefined);
      }
      if (event.type === "artifact") {
        api.runHistory().then((items) => {
          if (active) setRuns([...items].sort((a, b) => b.created_at.localeCompare(a.created_at)));
        }).catch(() => undefined);
      }
    });
    socket.onerror = () => {
      refreshRunSnapshot();
    };
    socket.onclose = () => {
      refreshRunSnapshot();
    };

    refreshRunSnapshot();
    if (!terminalStatuses.has(run.status)) {
      poller = window.setInterval(refreshRunSnapshot, 1500);
    }

    return () => {
      active = false;
      stopPolling();
      socket.close();
    };
  }, [run?.id]);

  async function selectRun(nextRun: RunRecord) {
    const token = selectionToken.current + 1;
    selectionToken.current = token;
    setAppError(null);
    setRun(nextRun);
    setEvents([]);
    setArtifacts([]);
    setPreviewLabel("正在加载输出");
    setPreviewText("正在加载该 run 的输出文件...");
    try {
      const [nextEvents, nextArtifacts] = await Promise.all([
        api.events(nextRun.id),
        api.artifacts(nextRun.id),
      ]);
      if (selectionToken.current !== token) return;
      const sortedArtifacts = sortArtifactsForDisplay(nextArtifacts);
      setEvents(nextEvents);
      setArtifacts(sortedArtifacts);
      const primary = pickPrimaryPreviewArtifact(sortedArtifacts);
      if (!primary) {
        setPreviewLabel(null);
        setPreviewText("");
        return;
      }
      const text = await api.fileText(primary.path);
      if (selectionToken.current !== token) return;
      setPreviewLabel(primary.label);
      setPreviewText(text);
    } catch (error) {
      if (selectionToken.current !== token) return;
      setPreviewLabel(null);
      setPreviewText("");
      setAppError(error instanceof Error ? error.message : String(error));
    }
  }

  async function refreshRunHistory() {
    setAppError(null);
    try {
      const items = await api.runHistory();
      setRuns([...items].sort((a, b) => b.created_at.localeCompare(a.created_at)));
    } catch (error) {
      setAppError(error instanceof Error ? error.message : String(error));
    }
  }

  async function deleteRun(runId: string) {
    setAppError(null);
    try {
      await api.deleteRun(runId);
      setRuns((prev) => prev.filter((item) => item.id !== runId));
      if (run?.id === runId) {
        selectionToken.current += 1;
        setRun(null);
        setEvents([]);
        setArtifacts([]);
        setPreviewLabel(null);
        setPreviewText("");
      }
    } catch (error) {
      setAppError(error instanceof Error ? error.message : String(error));
    }
  }

  async function uploadSkill(file: File) {
    setAppError(null);
    try {
      const uploaded = await api.uploadSkill(file);
      const items = await api.skills();
      setSkills(items);
      setSelectedSkills((prev) => {
        const defaults = items.filter((skill) => skill.default_enabled).map((skill) => skill.name);
        return Array.from(new Set([...prev, ...defaults, uploaded.name]));
      });
    } catch (error) {
      setAppError(error instanceof Error ? error.message : String(error));
    }
  }

  function deriveProvider(): string {
    if (baseUrl.trim()) return "custom";
    if (apiMode === "openai-compatible") return "openai";
    return apiMode;
  }

  async function startRun() {
    setAppError(null);
    try {
      const provider = deriveProvider();
      if (apiKey.trim()) {
        await api.setSessionKeys({ [provider]: apiKey.trim() });
      }
      const created = await api.createRun({
        topic,
        template: "universal",
        runner_mode: runnerMode,
        model_provider: provider,
        provider_label: providerLabel,
        api_mode: apiMode,
        base_url: baseUrl || null,
        model_name: modelName || "local-smoke",
        selected_skills: selectedSkills,
        execution_mode: executionMode,
        task_type: taskType,
      });
      setRun(created);
      selectionToken.current += 1;
      setEvents([]);
      setArtifacts([]);
      setPreviewLabel(null);
      setPreviewText("");
      api.runHistory().then((items) => {
        setRuns([...items].sort((a, b) => b.created_at.localeCompare(a.created_at)));
      }).catch(() => undefined);
    } catch (error) {
      setAppError(error instanceof Error ? error.message : String(error));
    }
  }

  async function submitFeedback() {
    if (!run || !feedback.trim()) return;
    await api.feedback(run.id, feedback.trim(), null);
    setFeedback("");
  }

  async function openPreview(artifact: ArtifactRecord) {
    const token = selectionToken.current;
    if (["png", "jpg", "jpeg", "pdf"].includes(artifact.kind)) {
      window.open(`/api/files?path=${encodeURIComponent(artifact.path)}`, "_blank");
      return;
    }
    try {
      const text = await api.fileText(artifact.path);
      if (selectionToken.current !== token) return;
      setPreviewLabel(artifact.label);
      setPreviewText(text);
    } catch (error) {
      setAppError(error instanceof Error ? error.message : String(error));
    }
  }

  return (
    <main className="workbenchShell">
      <MissionRail
        topic={topic}
        setTopic={setTopic}
        apiMode={apiMode}
        setApiMode={setApiMode}
        providerLabel={providerLabel}
        setProviderLabel={setProviderLabel}
        modelName={modelName}
        setModelName={setModelName}
        baseUrl={baseUrl}
        setBaseUrl={setBaseUrl}
        apiKey={apiKey}
        setApiKey={setApiKey}
        executionMode={executionMode}
        setExecutionMode={setExecutionMode}
        taskType={taskType}
        setTaskType={setTaskType}
        runnerMode={runnerMode}
        setRunnerMode={setRunnerMode}
        skills={skills}
        selectedSkills={selectedSkills}
        setSelectedSkills={setSelectedSkills}
        runs={runs}
        currentRun={run}
        selectRun={selectRun}
        startRun={startRun}
        pauseRun={() => run && api.pause(run.id).then(setRun)}
        resumeRun={() => run && api.resume(run.id).then(setRun)}
        cancelRun={() => run && api.cancel(run.id).then(setRun)}
        refreshRunHistory={refreshRunHistory}
        deleteRun={deleteRun}
        uploadSkill={uploadSkill}
        appError={appError}
      />
      <ReasoningConsole
        run={run}
        events={events}
        feedback={feedback}
        setFeedback={setFeedback}
        submitFeedback={submitFeedback}
      />
      <PaperDock
        run={run}
        artifacts={artifacts}
        previewLabel={previewLabel}
        previewText={previewText}
        openPreview={openPreview}
      />
    </main>
  );
}
