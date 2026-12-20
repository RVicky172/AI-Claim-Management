import type { Step } from "./send-claim";

export function Progress({ step }: { step: Step }) {
  if (step.name !== "sending") {
    return <p role="status">{step.name === "saving" ? "Saving the claim…" : "Submitting…"}</p>;
  }
  return (
    <div>
      <p role="status">Sending {step.filename}…</p>
      <progress aria-label={`Sending ${step.filename}`} max={100} value={step.percent} />
    </div>
  );
}
