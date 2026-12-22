import { ArrowLeft, ExternalLink, FileText, History as HistoryIcon } from "lucide-react";
import { type ReactNode, useCallback, useEffect, useState } from "react";
import { type Api, ApiError, type Claim } from "../../api";
import { Alert, AlertDescription } from "../../components/ui/alert";
import { Button } from "../../components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "../../components/ui/card";
import { cn } from "../../lib/utils";
import {
  day,
  ErrorBox,
  fileSize,
  Loading,
  moment,
  money,
  NotFound,
  Page,
  Status,
} from "../../parts";
import { Link } from "../../router";
import type { Role } from "../../session";
import { TYPES } from "./check-claim";
import { FinishClaim } from "./FinishClaim";
import { useOutcome } from "./use-outcome";

/** Who changed the claim, never which person. */
const BY = { CLAIMANT: "you", SYSTEM: "the system", STAFF: "staff" } as const;

export function ClaimPage({
  api,
  claimId,
  role,
}: {
  api: Api;
  claimId: string;
  role: Role | undefined;
}) {
  const [claim, setClaim] = useState<Claim>();
  const [error, setError] = useState<unknown>();

  const load = useCallback(() => {
    setError(undefined);
    api.getClaim(claimId).then(setClaim, setError);
  }, [api, claimId]);
  useEffect(load, [load]);
  const { waitedTooLong, announcement } = useOutcome(api, claim, setClaim);

  if (error instanceof ApiError && error.status === 404) return <NotFound />;
  return (
    <Page title="Claim" description={claim && <Status status={claim.status} />}>
      {/* There from the start, so that screen readers watch it. */}
      <p role="status" className="announcement m-0 font-medium">
        {announcement}
      </p>
      {error !== undefined && (
        <ErrorBox error={error}>
          <Button onClick={load}>Try again</Button>
        </ErrorBox>
      )}
      {!claim && error === undefined && <Loading />}
      {claim && (
        <div className="space-y-6">
          {claim.status === "DRAFT" && role === "claimant" && (
            <FinishClaim api={api} claim={claim} done={setClaim} />
          )}
          {waitedTooLong && (
            <Alert variant="info">
              <AlertDescription>This takes longer than usual. Look again later.</AlertDescription>
            </Alert>
          )}
          {claim.decision && <Outcome claim={claim} decision={claim.decision} />}
          <Section title="Details">
            <dl className="details">
              <dt>Provider</dt>
              <dd>{claim.provider_name}</dd>
              <dt>Type</dt>
              <dd>{TYPES[claim.claim_type]}</dd>
              <dt>Date of service</dt>
              <dd>{day(claim.service_date)}</dd>
              <dt>Amount</dt>
              <dd className="font-semibold tabular-nums">{money(claim.amount_cents)}</dd>
              {claim.description && (
                <>
                  <dt>Description</dt>
                  <dd>{claim.description}</dd>
                </>
              )}
              <dt>Claim number</dt>
              <dd>
                <code>{claim.claim_id}</code>
              </dd>
            </dl>
          </Section>
          <Documents api={api} claim={claim} />
          <History>
            {claim.history.map((entry) => (
              <li key={entry.at + entry.status}>
                <Status status={entry.status} />{" "}
                <span className="text-sm text-muted-foreground">{moment(entry.at)}</span>
                {entry.by && (
                  <span className="text-sm text-muted-foreground"> by {BY[entry.by]}</span>
                )}
              </li>
            ))}
          </History>
        </div>
      )}
      <BackLink href="/">Back to my claims</BackLink>
    </Page>
  );
}

/** A titled card: the title is an h2, so the page outline stays as it was. With an ID it is a named region. */
export function Section({
  title,
  id,
  icon,
  className,
  children,
}: {
  title: string;
  id?: string;
  icon?: ReactNode;
  className?: string;
  children: ReactNode;
}) {
  return (
    <Card className={className}>
      <section aria-labelledby={id}>
        <CardHeader className="border-b px-5 pt-4 pb-4">
          <CardTitle id={id} className="flex items-center gap-3">
            {icon && (
              <span className="grid size-8 place-items-center rounded-lg bg-muted text-foreground [&_svg]:size-4">
                {icon}
              </span>
            )}
            {title}
          </CardTitle>
        </CardHeader>
        <CardContent>{children}</CardContent>
      </section>
    </Card>
  );
}

/** The history as a time line. The list keeps its name and class: screen readers and tests find it by them. */
export function History({ children }: { children: ReactNode }) {
  return (
    <Section title="History" id="history" icon={<HistoryIcon aria-hidden="true" />}>
      <ol
        className="history m-0 ml-1.5 list-none space-y-4 border-l-2 border-border p-0 pl-5 [&>li]:relative [&>li]:before:absolute [&>li]:before:top-1.5 [&>li]:before:-left-[calc(1.25rem+6px)] [&>li]:before:size-2.5 [&>li]:before:rounded-full [&>li]:before:bg-soot [&>li]:before:ring-4 [&>li]:before:ring-card [&>li:last-child]:before:bg-lime-strong"
        aria-labelledby="history"
      >
        {children}
      </ol>
    </Section>
  );
}

export function BackLink({ href, children }: { href: string; children: string }) {
  return (
    <p className="mt-8">
      <Button asChild variant="ghost">
        <Link href={href}>
          <ArrowLeft aria-hidden="true" />
          {children}
        </Link>
      </Button>
    </p>
  );
}

/** Never the reason codes, who decided, or anything the AI wrote. */
function Outcome({ claim, decision }: { claim: Claim; decision: NonNullable<Claim["decision"]> }) {
  const approved = claim.status === "APPROVED";
  const rejected = claim.status === "REJECTED";
  return (
    <section
      aria-labelledby="outcome"
      className={cn(
        "relative overflow-hidden rounded-xl p-6 shadow-card sm:p-7",
        approved ? "dark-chrome bg-soot text-white" : "border bg-card",
        rejected && "border-red-200",
      )}
    >
      {approved && (
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-24 -right-24 size-64 rounded-full bg-lime/15 blur-3xl"
        />
      )}
      <div className="relative flex flex-wrap items-start justify-between gap-6">
        <div className="max-w-md space-y-2">
          <h2
            id="outcome"
            className={cn(
              "m-0 font-mono text-xs font-medium tracking-widest uppercase",
              approved ? "text-lime" : rejected ? "text-destructive" : "text-muted-foreground",
            )}
          >
            Outcome
          </h2>
          <p className="m-0 text-lg leading-snug font-medium">{decision.summary}</p>
        </div>
        <dl className="m-0 grid gap-1 sm:text-right">
          {approved && (
            <>
              <dt className="text-xs text-soot-muted">Approved amount</dt>
              <dd className="m-0 text-4xl font-semibold tracking-[-0.03em] text-lime tabular-nums">
                {money(decision.approved_amount_cents)}
              </dd>
            </>
          )}
          <dt className={cn("text-xs", approved ? "text-soot-muted" : "text-muted-foreground")}>
            Decided
          </dt>
          <dd className="m-0 text-sm">{moment(decision.decided_at)}</dd>
        </dl>
      </div>
    </section>
  );
}

/** Also on the staff page: the API lets staff open the documents of claims they may see. */
export function Documents({
  api,
  claim,
}: {
  api: Api;
  claim: Pick<Claim, "claim_id" | "status" | "documents">;
}) {
  const [error, setError] = useState<unknown>();

  /** The address works for 5 minutes only, so it is fetched at the click. */
  async function open(documentId: string) {
    setError(undefined);
    const tab = window.open("", "_blank"); // at once, or the browser blocks it
    try {
      const url = await api.documentUrl(claim.claim_id, documentId);
      if (tab) {
        tab.opener = null;
        tab.location.href = url;
      }
    } catch (problem) {
      tab?.close();
      setError(problem);
    }
  }

  return (
    <Section title="Documents" icon={<FileText aria-hidden="true" />}>
      <FileList>
        {claim.documents.map((file) => (
          <li key={file.document_id}>
            <FileName name={file.filename} size={file.size_bytes} />
            {claim.status !== "DRAFT" && (
              <Button
                variant="outline"
                size="sm"
                aria-label={`Open ${file.filename} in a new tab`}
                onClick={() => open(file.document_id)}
              >
                <ExternalLink aria-hidden="true" />
                Open
              </Button>
            )}
          </li>
        ))}
      </FileList>
      {error !== undefined && <ErrorBox error={error} />}
    </Section>
  );
}

export function FileList({ children }: { children: ReactNode }) {
  return (
    <ul className="documents m-0 list-none divide-y rounded-lg border p-0 empty:hidden [&>li]:flex [&>li]:items-center [&>li]:justify-between [&>li]:gap-4 [&>li]:px-3 [&>li]:py-2">
      {children}
    </ul>
  );
}

export function FileName({ name, size }: { name: string; size: number }) {
  return (
    <span className="flex min-w-0 items-center gap-2">
      <FileText aria-hidden="true" className="size-4 shrink-0 text-muted-foreground" />
      <span className="min-w-0 sm:flex sm:items-baseline sm:gap-2">
        <span className="block [overflow-wrap:anywhere]">{name}</span>
        <span className="block shrink-0 text-xs text-muted-foreground sm:text-sm">
          {fileSize(size)}
        </span>
      </span>
    </span>
  );
}
