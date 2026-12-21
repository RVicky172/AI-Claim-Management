import { Inbox, UserCheck } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import type { Api, ReviewClaimPage, StaffStatus } from "../../api";
import { Badge } from "../../components/ui/badge";
import { Button } from "../../components/ui/button";
import { Card, CardContent } from "../../components/ui/card";
import { Label } from "../../components/ui/label";
import { NativeSelect } from "../../components/ui/native-select";
import { ErrorBox, Loading, moment, Page, statusName } from "../../parts";
import { ClaimCards } from "../claims/ClaimList";

const CHOICES: StaffStatus[] = ["NEEDS_REVIEW", "SUBMITTED", "APPROVED", "REJECTED"];

/** Submitted claims of the staff member's groups, oldest first. Never their own (the API leaves them out). */
export function ReviewList({ api }: { api: Api }) {
  const [status, setStatus] = useState<StaffStatus | "">("NEEDS_REVIEW");
  const [claims, setClaims] = useState<ReviewClaimPage["items"]>();
  const [cursor, setCursor] = useState<string | null>(null);
  const [error, setError] = useState<unknown>();
  const [busy, setBusy] = useState(false);

  const load = useCallback(
    async (after?: string) => {
      setBusy(true);
      setError(undefined);
      try {
        const page = await api.listReviewClaims(status || undefined, after);
        setClaims((before) => (after && before ? [...before, ...page.items] : page.items));
        setCursor(page.next_cursor);
      } catch (problem) {
        setError(problem);
      }
      setBusy(false);
    },
    [api, status],
  );
  useEffect(() => {
    setClaims(undefined);
    load();
  }, [load]);

  return (
    <Page
      title="Review claims"
      description="Submitted claims of your groups, oldest first."
      actions={
        <div className="flex items-center gap-2">
          <Label htmlFor="status-filter">Show</Label>
          <NativeSelect
            id="status-filter"
            className="w-44"
            value={status}
            onChange={(event) => setStatus(event.target.value as StaffStatus | "")}
          >
            {CHOICES.map((choice) => (
              <option key={choice} value={choice}>
                {statusName(choice)}
              </option>
            ))}
            <option value="">All</option>
          </NativeSelect>
        </div>
      }
    >
      {claims?.length === 0 && (
        <Card>
          <CardContent className="flex flex-col items-center gap-2 py-10 text-center">
            <Inbox aria-hidden="true" className="size-10 text-muted-foreground" />
            <p>No claims here.</p>
          </CardContent>
        </Card>
      )}
      {claims && claims.length > 0 && (
        <ClaimCards
          claims={claims}
          href={(id) => `/reviews/${id}`}
          extra={(claim) => claim.submitted_at && <> · Submitted {moment(claim.submitted_at)}</>}
          marks={(claim) =>
            claim.reviewed && (
              <Badge variant="outline">
                <UserCheck aria-hidden="true" />
                Reviewed by a person
              </Badge>
            )
          }
        />
      )}
      {error !== undefined && (
        <ErrorBox error={error}>
          <Button onClick={() => load(claims && cursor ? cursor : undefined)}>Try again</Button>
        </ErrorBox>
      )}
      {cursor && error === undefined && (
        <div className="mt-4 flex justify-center">
          <Button variant="outline" disabled={busy} onClick={() => load(cursor)}>
            Show more
          </Button>
        </div>
      )}
      {busy && <Loading />}
    </Page>
  );
}
