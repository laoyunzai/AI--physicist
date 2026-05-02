import { Send } from "lucide-react";
import { useMemo, useState } from "react";
import type { RunEvent, RunRecord } from "../types";
import { isFailureEvent } from "../types";
import {
  collectReasoningTextForStage,
  collectStreamTextForStage,
  eventsForStage,
  progressForTimeline,
  runStages,
} from "../eventSelectors";
import { EventCard } from "./EventCard";

interface ReasoningConsoleProps {
  run: RunRecord | null;
  events: RunEvent[];
  feedback: string;
  setFeedback: (value: string) => void;
  submitFeedback: () => void;
}

export function ReasoningConsole({ run, events, feedback, setFeedback, submitFeedback }: ReasoningConsoleProps) {
  const progress = progressForTimeline(run, events);
  const [selectedStage, setSelectedStage] = useState<string | null>(null);
  const focusedStage = selectedStage || progress.activeStage;
  const streamText = collectStreamTextForStage(events, focusedStage);
  const reasoningText = collectReasoningTextForStage(events, focusedStage);
  const timelineEvents = useMemo(() => eventsForStage(events, selectedStage), [events, selectedStage]);
  const latestFailure = [...events].reverse().find(isFailureEvent);

  return (
    <section className="panel reasoningConsole">
      <div className="progressBlock">
        <div className="progressMeta">
          <strong>{run ? `Step ${progress.currentStep}/${progress.totalSteps}` : "Step 0/8"}</strong>
          <span>{progress.activeStage || "waiting"} · {progress.percent}%</span>
        </div>
        <div className="progressTrack" aria-label="Run progress">
          <div className="progressFill" style={{ width: `${progress.percent}%` }} />
        </div>
      </div>

      <div className="timeline">
        {runStages.map((stage, index) => (
          <button
            type="button"
            key={stage}
            className={[
              "stage",
              index < progress.completedSteps ? "done" : "",
              index === progress.currentIndex ? "active" : "",
              selectedStage === stage ? "selected" : "",
            ].filter(Boolean).join(" ")}
            onClick={() => setSelectedStage((current) => current === stage ? null : stage)}
          >
            {stage}
          </button>
        ))}
      </div>

      <div className="statusStrip">
        {run ? `Run: ${run.id} · Status: ${run.status} · Stage: ${run.current_stage || "—"}` : "还没有运行任务"}
      </div>

      {latestFailure && (
        <div className="errorBanner">
          <strong>运行出错</strong>
          <span>{latestFailure.message}</span>
        </div>
      )}

      <div className="streamPanel">
        <div className="streamPanelHeader">
          <strong>{focusedStage ? `Live LLM output · ${focusedStage}` : "Live LLM output"}</strong>
          <span>{streamText.length > 0 ? `${streamText.length} chars` : "waiting"}</span>
        </div>
        <pre>{streamText || "等待模型输出"}</pre>
      </div>

      {reasoningText && (
        <div className="reasoningPanel">
          <div className="streamPanelHeader">
            <strong>{focusedStage ? `Reasoning trace · ${focusedStage}` : "Reasoning trace"}</strong>
            <span>{reasoningText.length} chars</span>
          </div>
          <pre>{reasoningText}</pre>
        </div>
      )}

      <div className="eventList">
        {timelineEvents.map((event) => (
          <EventCard key={event.id} event={event} />
        ))}
      </div>

      <div className="feedback">
        <input
          value={feedback}
          onChange={(e) => setFeedback(e.target.value)}
          placeholder="运行中输入反馈，会在安全注入点进入下一轮 prompt"
        />
        <button onClick={submitFeedback} disabled={!run || !feedback.trim()}>
          <Send size={16} />
          发送
        </button>
      </div>
    </section>
  );
}
