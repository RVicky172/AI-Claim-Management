import { useEffect, useState } from "react";
import type { Api, Claim } from "../../api";
import { statusName } from "../../parts";

export const ASK_EVERY_MS = 5000;
export const ASK_AT_MOST = 24; // 2 minutes

/**
 * While the claim waits for its outcome, asks for it again every 5 seconds, for 2 minutes at most.
 * One request at a time; a failed one is ignored, the next tries again. Leaving the page stops it.
 */
export function useOutcome(api: Api, claim: Claim | undefined, update: (claim: Claim) => void) {
  const [waitedTooLong, setWaitedTooLong] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  const claimId = claim?.claim_id;
  const waiting = claim?.status === "SUBMITTED";

  useEffect(() => {
    if (!claimId || !waiting) return;
    setWaitedTooLong(false);
    let stopped = false;
    let asked = 0;
    let timer: ReturnType<typeof setTimeout>;
    const ask = async () => {
      asked += 1;
      try {
        const fresh = await api.getClaim(claimId);
        if (stopped) return;
        if (fresh.status !== "SUBMITTED") {
          setAnnouncement(`Your claim has an outcome: ${statusName(fresh.status)}`);
          update(fresh);
          return;
        }
      } catch {
        if (stopped) return;
      }
      if (asked >= ASK_AT_MOST) setWaitedTooLong(true);
      else timer = setTimeout(ask, ASK_EVERY_MS);
    };
    timer = setTimeout(ask, ASK_EVERY_MS);
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [api, claimId, waiting, update]);

  return { waitedTooLong, announcement };
}
