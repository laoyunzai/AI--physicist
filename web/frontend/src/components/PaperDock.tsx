import type { ArtifactRecord, RunRecord } from "../types";

interface PaperDockProps {
  run: RunRecord | null;
  artifacts: ArtifactRecord[];
  previewLabel: string | null;
  previewText: string;
  openPreview: (artifact: ArtifactRecord) => void;
}

export function PaperDock({ run, artifacts, previewLabel, previewText, openPreview }: PaperDockProps) {
  return (
    <section className="panel paperDock">
      <h2>Paper Dock</h2>
      <div className="verificationSummary">
        {run ? `Run: ${run.id}` : "还没有运行任务"}
        <br />
        {run ? `Status: ${run.status}` : "等待开始"}
        {run && (
          <>
            <br />
            Stage: {run.current_stage || "—"} · Artifacts: {artifacts.length}
          </>
        )}
      </div>

      <h3>Artifacts</h3>
      <div className="artifactList">
        {artifacts.map((artifact) => {
          const isKey =
            ["paper_draft.tex", "review.txt", "verification.json"].includes(artifact.label) ||
            artifact.label.endsWith(".pdf");
          return (
            <button
              key={artifact.path}
              className={`artifactItem ${isKey ? "key" : ""}`}
              onClick={() => openPreview(artifact)}
              title={artifact.path}
            >
              <strong>{artifact.label}</strong>
              <small>{artifact.kind}</small>
            </button>
          );
        })}
      </div>

      {previewLabel ? (
        <div className="previewPane">
          <h3>{previewLabel}</h3>
          <pre>{previewText}</pre>
        </div>
      ) : (
        <div className="previewEmpty">Select an artifact to preview text output.</div>
      )}
    </section>
  );
}
