import type { Failure, FailureDetails, FailureService, FailureState } from "../../api";

export const SERVICES: FailureService[] = ["claims-worker", "adjudicator", "data-uploader"];
export const STATES: Record<FailureState, string> = {
  OPEN: "Open",
  REPLAYED: "Replayed",
  SOLVED: "Solved",
  DISCARDED: "Discarded",
};

/** What happens at the moment, more exact than the state. */
export function now(failure: Failure): string {
  if (failure.requested === "REPLAY") return "Replay requested";
  if (failure.requested === "DISCARD") return "Discard requested";
  return STATES[failure.state];
}

export const EVENTS: Record<FailureDetails["history"][number]["event"], string> = {
  FAILED: "Failed for good",
  REPLAY_REQUESTED: "Replay requested",
  DISCARD_REQUESTED: "Discard requested",
  REPLAYED: "Replayed by the service",
  TRIED_AGAIN: "Tried again without success",
  SOLVED: "Solved",
  DISCARDED: "Discarded by the service",
};
