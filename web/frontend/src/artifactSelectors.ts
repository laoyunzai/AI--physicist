import type { ArtifactRecord } from "./types";

const inlinePreviewKinds = new Set(["tex", "txt", "json", "md", "py"]);

const primaryPreviewRank = new Map<string, number>([
  ["paper_draft.pdf", 0],
  ["paper_draft.tex", 1],
  ["review.txt", 2],
  ["verification.json", 3],
  ["verification_summary.json", 4],
  ["final_info.json", 5],
  ["research_plan.md", 6],
  ["novelty_note.md", 7],
  ["experiment.py", 8],
  ["idea.json", 9],
  ["task_profile.json", 10],
  ["run.json", 99],
]);

export function isInlinePreviewArtifact(artifact: ArtifactRecord): boolean {
  return inlinePreviewKinds.has(artifact.kind.toLowerCase());
}

export function sortArtifactsForDisplay(artifacts: ArtifactRecord[]): ArtifactRecord[] {
  return [...artifacts].sort((a, b) => {
    const rankA = primaryPreviewRank.get(a.label) ?? 50;
    const rankB = primaryPreviewRank.get(b.label) ?? 50;
    if (rankA !== rankB) return rankA - rankB;
    return `${a.label}:${a.path}`.localeCompare(`${b.label}:${b.path}`);
  });
}

export function pickPrimaryPreviewArtifact(artifacts: ArtifactRecord[]): ArtifactRecord | null {
  return sortArtifactsForDisplay(artifacts).find(isInlinePreviewArtifact) ?? null;
}
