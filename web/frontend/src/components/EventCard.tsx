import type { RunEvent } from "../types";

interface EventCardProps {
  event: RunEvent;
}

export function EventCard({ event }: EventCardProps) {
  const hasPayload = event.payload && Object.keys(event.payload).length > 0;
  const isReasoning = event.type === "llm_reasoning";
  const isStream = event.type === "llm_stream";
  const isFailure = event.type === "stage_failed";
  return (
    <article className={`event ${event.type}`}>
      <time>{event.timestamp}</time>
      <strong>{event.stage || event.type}</strong>
      <p>{event.message}</p>
      {isStream && typeof event.payload.delta === "string" && (
        <pre className="streamDelta">{event.payload.delta}</pre>
      )}
      {isFailure && typeof event.payload.error === "string" && (
        <pre className="errorPayload">{event.payload.error}</pre>
      )}
      {isReasoning && typeof event.payload.reasoning === "string" && (
        <details className="reasoningBlock" open>
          <summary>Reasoning trace</summary>
          <pre>{event.payload.reasoning}</pre>
        </details>
      )}
      {!isReasoning && !isStream && !isFailure && hasPayload && ["llm", "verifier", "artifact"].includes(event.type) && (
        <pre className="payload">{JSON.stringify(event.payload, null, 2)}</pre>
      )}
    </article>
  );
}
