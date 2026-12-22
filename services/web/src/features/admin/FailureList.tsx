import { CheckCircle2 } from "lucide-react";
import { type FormEvent, useCallback, useState } from "react";
import type { Api, FailureService, FailureState } from "../../api";
import { Button } from "../../components/ui/button";
import { Card, CardContent } from "../../components/ui/card";
import { Input } from "../../components/ui/input";
import { Label } from "../../components/ui/label";
import { NativeSelect } from "../../components/ui/native-select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "../../components/ui/table";
import { moment, Page } from "../../parts";
import { Link } from "../../router";
import { now, SERVICES, STATES } from "./failure-words";
import { ListEnd } from "./ListEnd";
import { usePages } from "./use-pages";

const CLAIM_ID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

/** Events that a service gave up on, newest first. */
export function FailureList({ api }: { api: Api }) {
  const [service, setService] = useState<FailureService | "">("");
  const [state, setState] = useState<FailureState | "">("OPEN");
  const [claimId, setClaimId] = useState("");
  const [typed, setTyped] = useState("");
  const [wrong, setWrong] = useState(false);
  const read = useCallback(
    (cursor?: string) =>
      api.listFailures({
        service: service || undefined,
        state: state || undefined,
        claim_id: claimId || undefined,
        cursor,
      }),
    [api, service, state, claimId],
  );
  const pages = usePages(read);

  function search(event: FormEvent) {
    event.preventDefault();
    const id = typed.trim();
    const valid = id === "" || CLAIM_ID.test(id);
    setWrong(!valid);
    if (valid) setClaimId(id);
  }

  return (
    <Page
      title="Failed events"
      description="Messages between the services that could not be processed. Their claims may be stuck."
    >
      <div className="mb-6 flex flex-wrap items-start gap-4">
        <div className="space-y-1.5">
          <Label htmlFor="state">Show</Label>
          <NativeSelect
            id="state"
            className="w-40"
            value={state}
            onChange={(event) => setState(event.target.value as FailureState | "")}
          >
            {Object.entries(STATES).map(([value, name]) => (
              <option key={value} value={value}>
                {name}
              </option>
            ))}
            <option value="">All</option>
          </NativeSelect>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="service">Service</Label>
          <NativeSelect
            id="service"
            className="w-44"
            value={service}
            onChange={(event) => setService(event.target.value as FailureService | "")}
          >
            <option value="">All</option>
            {SERVICES.map((name) => (
              <option key={name}>{name}</option>
            ))}
          </NativeSelect>
        </div>
        <form onSubmit={search} aria-label="Find by claim" className="min-w-0 grow space-y-1.5">
          <Label htmlFor="claim">Claim number</Label>
          <div className="flex gap-2">
            <Input
              id="claim"
              value={typed}
              onChange={(event) => setTyped(event.target.value)}
              aria-describedby="claim-error"
              aria-invalid={wrong}
            />
            <Button type="submit" variant="outline">
              Find
            </Button>
          </div>
          <p className="field-error" id="claim-error" role="alert">
            {wrong && "Copy the whole claim number from the claim page."}
          </p>
        </form>
      </div>
      {pages.items?.length === 0 && (
        <Card>
          <CardContent className="flex flex-col items-center gap-2 py-10 text-center">
            <CheckCircle2 aria-hidden="true" className="size-10 text-muted-foreground" />
            <p>No failed events here.</p>
          </CardContent>
        </Card>
      )}
      {pages.items && pages.items.length > 0 && (
        <Card>
          <CardContent>
            <Table aria-label="Failed events">
              <TableHeader>
                <TableRow>
                  <TableHead>Event</TableHead>
                  <TableHead>Service</TableHead>
                  <TableHead>Error</TableHead>
                  <TableHead>Attempts</TableHead>
                  <TableHead>Failed</TableHead>
                  <TableHead>State</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {pages.items.map((failure) => (
                  <TableRow key={failure.failure_id}>
                    <TableCell>
                      <Link href={`/admin/failures/${failure.failure_id}`}>
                        {failure.source_topic}
                      </Link>
                      {failure.claim_id && (
                        <span className="block text-xs text-muted-foreground">
                          Claim <code>{failure.claim_id}</code>
                        </span>
                      )}
                    </TableCell>
                    <TableCell>{failure.service}</TableCell>
                    <TableCell>{failure.error_type}</TableCell>
                    <TableCell>{failure.attempts}</TableCell>
                    <TableCell>{moment(failure.failed_at)}</TableCell>
                    <TableCell>{now(failure)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}
      <ListEnd pages={pages} />
    </Page>
  );
}
