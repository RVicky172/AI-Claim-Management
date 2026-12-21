import { Loader2 } from "lucide-react";
import type { Step } from "./send-claim";

export function Progress({ step }: { step: Step }) {
  if (step.name !== "sending") {
    return (
      <p role="status" className="flex items-center gap-2 font-medium">
        <Loader2 aria-hidden="true" className="size-4 animate-spin text-primary" />
        {step.name === "saving" ? "Saving the claim…" : "Submitting…"}
      </p>
    );
  }
  return (
    <div className="space-y-2">
      <p role="status" className="m-0 font-medium break-all">
        Sending {step.filename}…
      </p>
      <progress
        aria-label={`Sending ${step.filename}`}
        max={100}
        value={step.percent}
        className="h-2 w-full overflow-hidden rounded-full accent-primary [&::-moz-progress-bar]:bg-primary [&::-webkit-progress-bar]:bg-muted [&::-webkit-progress-value]:bg-primary"
      />
    </div>
  );
}
