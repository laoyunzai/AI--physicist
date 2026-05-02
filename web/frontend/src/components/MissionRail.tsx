import { Pause, Play, RefreshCw, RotateCcw, Square, Trash2, Upload } from "lucide-react";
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
  taskType: "auto" | "symbolic" | "numerical" | "mixed" | "literature";
  setTaskType: (value: "auto" | "symbolic" | "numerical" | "mixed" | "literature") => void;
  runnerMode: "linear" | "staged-tree";
  setRunnerMode: (value: "linear" | "staged-tree") => void;
  skills: SkillSummary[];
  selectedSkills: string[];
  setSelectedSkills: (value: string[] | ((prev: string[]) => string[])) => void;
  runs: RunRecord[];
  currentRun: RunRecord | null;
  selectRun: (run: RunRecord) => void;
  startRun: () => void;
  pauseRun: () => void;
  resumeRun: () => void;
  cancelRun: () => void;
  refreshRunHistory: () => void;
  deleteRun: (runId: string) => void;
  uploadSkill: (file: File) => void;
  appError: string | null;
}

export function MissionRail({
  topic,
  setTopic,
  apiMode,
  setApiMode,
  providerLabel,
  setProviderLabel,
  modelName,
  setModelName,
  baseUrl,
  setBaseUrl,
  apiKey,
  setApiKey,
  executionMode,
  setExecutionMode,
  taskType,
  setTaskType,
  runnerMode,
  setRunnerMode,
  skills,
  selectedSkills,
  setSelectedSkills,
  runs,
  currentRun,
  selectRun,
  startRun,
  pauseRun,
  resumeRun,
  cancelRun,
  refreshRunHistory,
  deleteRun,
  uploadSkill,
  appError,
}: MissionRailProps) {
  const canStart = topic.trim().length > 0 && (executionMode === "local-smoke" || modelName.length > 0);
  const terminalStatuses = new Set(["completed", "failed", "canceled"]);

  return (
    <section className="panel missionRail">
      <h1>Deep Space Workbench</h1>
      <label>
        研究主题
        <textarea
          value={topic}
          onChange={(e) => setTopic(e.target.value)}
          placeholder="例如：1D 量子 Ising 链的有限尺寸标度"
        />
      </label>

      <div className="grid2">
        <label>
          Runner
          <select value={runnerMode} onChange={(e) => setRunnerMode(e.target.value as "linear" | "staged-tree")}>
            <option value="linear">linear</option>
            <option value="staged-tree">staged-tree</option>
          </select>
        </label>
        <label>
          Execution
          <select value={executionMode} onChange={(e) => setExecutionMode(e.target.value as "local-smoke" | "real-llm")}>
            <option value="local-smoke">Local smoke test</option>
            <option value="real-llm">Real LLM run</option>
          </select>
        </label>
        <label>
          Task type
          <select value={taskType} onChange={(e) => setTaskType(e.target.value as "auto" | "symbolic" | "numerical" | "mixed" | "literature")}>
            <option value="auto">auto</option>
            <option value="symbolic">symbolic</option>
            <option value="numerical">numerical</option>
            <option value="mixed">mixed</option>
            <option value="literature">literature</option>
          </select>
        </label>
      </div>

      {appError && <div className="errorBanner compact"><strong>启动失败</strong><span>{appError}</span></div>}

      <label>
        API mode
        <select value={apiMode} onChange={(e) => setApiMode(e.target.value as "openai-compatible" | "anthropic" | "gemini")}>
          <option value="openai-compatible">OpenAI-compatible</option>
          <option value="anthropic">Anthropic</option>
          <option value="gemini">Gemini</option>
        </select>
      </label>

      <label>
        Provider label
        <input value={providerLabel} onChange={(e) => setProviderLabel(e.target.value)} placeholder="Custom" />
      </label>

      <label>
        Model
        <input value={modelName} onChange={(e) => setModelName(e.target.value)} placeholder="e.g. deepseek-v4-pro" />
      </label>

      <label>
        Base URL
        <input value={baseUrl} onChange={(e) => setBaseUrl(e.target.value)} placeholder="https://api.example.com" />
      </label>

      <label>
        API key
        <input type="password" value={apiKey} onChange={(e) => setApiKey(e.target.value)} placeholder="仅保存在本地后端内存" />
      </label>

      <h2>Skills</h2>
      <label className="uploadButton">
        <Upload size={15} />
        上传 Skill
        <input
          type="file"
          accept=".md,text/markdown,text/plain"
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file) uploadSkill(file);
            event.target.value = "";
          }}
        />
      </label>
      <div className="skillList">
        {skills.map((skill) => (
          <label key={skill.name} className="skillRow">
            <input
              type="checkbox"
              checked={selectedSkills.includes(skill.name)}
              onChange={(e) =>
                setSelectedSkills((prev: string[]) =>
                  e.target.checked ? [...prev, skill.name] : prev.filter((name: string) => name !== skill.name)
                )
              }
            />
            <span>
              <strong>{skill.name}</strong>
              <small>{skill.description}</small>
            </span>
          </label>
        ))}
      </div>

      <div className="actions">
        <button onClick={startRun} disabled={!canStart || currentRun?.status === "running"}>
          <Play size={16} />
          开始
        </button>
        <button onClick={pauseRun} disabled={!currentRun || currentRun.status !== "running"}>
          <Pause size={16} />
          暂停
        </button>
        <button onClick={resumeRun} disabled={!currentRun || currentRun.status !== "paused"}>
          <RotateCcw size={16} />
          继续
        </button>
        <button onClick={cancelRun} disabled={!currentRun || ["completed", "failed", "canceled"].includes(currentRun.status)}>
          <Square size={16} />
          取消
        </button>
      </div>

      <div className="sectionHeader">
        <h2>Recent runs</h2>
        <button onClick={refreshRunHistory} title="刷新历史 runs">
          <RefreshCw size={14} />
        </button>
      </div>
      <div className="runHistory">
        {runs.map((run) => (
          <div key={run.id} className={`runHistoryItem ${currentRun?.id === run.id ? "active" : ""}`}>
            <button className="runSelectButton" onClick={() => selectRun(run)}>
              <strong>{run.topic}</strong>
              <small>
                {run.status} · {run.model_provider} · {new Date(run.created_at).toLocaleString()}
              </small>
            </button>
            <button
              className="iconButton danger"
              onClick={() => deleteRun(run.id)}
              disabled={!terminalStatuses.has(run.status)}
              title={terminalStatuses.has(run.status) ? "删除 run" : "运行中的 run 不能删除"}
            >
              <Trash2 size={14} />
            </button>
          </div>
        ))}
      </div>
    </section>
  );
}
