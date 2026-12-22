import { ChevronRight, FilePlus2, Glasses, Inbox, Smile, Stethoscope } from "lucide-react";
import { type ReactNode, useCallback, useEffect, useState } from "react";
import type { Api, Claim } from "../../api";
import { Button } from "../../components/ui/button";
import { Card, CardContent } from "../../components/ui/card";
import { day, ErrorBox, Loading, money, Page, Status } from "../../parts";
import { Link } from "../../router";
import type { Role } from "../../session";
import { TYPES } from "./check-claim";

export function ClaimList({ api, role }: { api: Api; role: Role | undefined }) {
  const [claims, setClaims] = useState<Claim[]>();
  const [cursor, setCursor] = useState<string | null>(null);
  const [error, setError] = useState<unknown>();
  const [busy, setBusy] = useState(false);

  const load = useCallback(
    async (after?: string) => {
      setBusy(true);
      setError(undefined);
      try {
        const page = await api.listClaims(after);
        setClaims((before) => (after && before ? [...before, ...page.items] : page.items));
        setCursor(page.next_cursor);
      } catch (problem) {
        setError(problem);
      }
      setBusy(false);
    },
    [api],
  );
  useEffect(() => {
    load();
  }, [load]);

  return (
    <Page
      title="My claims"
      description="Your claims, newest first."
      actions={
        role === "claimant" && (
          <Button asChild>
            <Link href="/claims/new">
              <FilePlus2 aria-hidden="true" />
              New claim
            </Link>
          </Button>
        )
      }
    >
      {claims?.length === 0 && role && (
        <Card>
          <CardContent className="flex flex-col items-center gap-2 py-10 text-center">
            <Inbox aria-hidden="true" className="size-10 text-muted-foreground" />
            <p>
              {role === "claimant"
                ? "You have no claims yet. Create your first one."
                : "You have no claims. Only claimants can create them."}
            </p>
          </CardContent>
        </Card>
      )}
      {claims && claims.length > 0 && <ClaimCards claims={claims} href={(id) => `/claims/${id}`} />}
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

const TYPE_ICON = { MEDICAL: Stethoscope, DENTAL: Smile, OPTICAL: Glasses } as const;

/** One card per claim; the whole card opens it, through the link on the provider's name. */
export function ClaimCards<T extends Claim>({
  claims,
  href,
  extra,
  marks,
}: {
  claims: T[];
  href: (claimId: string) => string;
  /** More words under the type and date, for example when it was submitted. */
  extra?: (claim: T) => ReactNode;
  /** More marks beside the status. */
  marks?: (claim: T) => ReactNode;
}) {
  return (
    <ul className="m-0 grid list-none gap-3 p-0">
      {claims.map((claim) => {
        const Icon = TYPE_ICON[claim.claim_type];
        return (
          <li
            key={claim.claim_id}
            className="group relative flex items-center gap-4 rounded-xl border bg-card p-4 shadow-card transition-[box-shadow,transform,border-color] duration-200 focus-within:border-lime-strong hover:-translate-y-0.5 hover:border-foreground/15 hover:shadow-lift sm:p-5"
          >
            <span className="hidden size-11 shrink-0 place-items-center rounded-xl bg-secondary text-secondary-foreground sm:grid [&_svg]:size-5">
              <Icon aria-hidden="true" />
            </span>
            <span className="grid min-w-0 flex-1 gap-1">
              <Link
                href={href(claim.claim_id)}
                className="truncate font-semibold text-foreground no-underline after:absolute after:inset-0 after:rounded-xl hover:no-underline"
              >
                {claim.provider_name}
              </Link>
              <span className="text-sm text-muted-foreground">
                {TYPES[claim.claim_type]} · {day(claim.service_date)}
                {extra?.(claim)}
              </span>
            </span>
            <span className="grid shrink-0 justify-items-end gap-2">
              <span className="text-base font-semibold tracking-tight tabular-nums">
                {money(claim.amount_cents)}
              </span>
              <span className="flex flex-wrap items-center justify-end gap-2">
                {marks?.(claim)}
                <Status status={claim.status} />
              </span>
            </span>
            <ChevronRight
              aria-hidden="true"
              className="hidden size-5 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5 sm:block"
            />
          </li>
        );
      })}
    </ul>
  );
}
