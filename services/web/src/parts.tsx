/** Small parts that several pages use. */
import {
  AlertCircle,
  CheckCircle2,
  CircleDashed,
  Clock,
  type LucideIcon,
  Search,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { type ReactNode, useEffect, useRef } from "react";
import type { Claim } from "./api";
import { Alert, AlertDescription } from "./components/ui/alert";
import { Badge, type badgeVariants } from "./components/ui/badge";
import { Button } from "./components/ui/button";
import { Card, CardContent } from "./components/ui/card";
import { inWords, traceOf } from "./problems";
import { Link } from "./router";

/** The product's mark and name, on the dark chrome. */
export function Brand({ link = true }: { link?: boolean }) {
  const inside = (
    <>
      <span className="grid size-9 place-items-center rounded-xl bg-lime text-soot shadow-[0_0_0_4px_rgb(218_250_156/0.12)]">
        <ShieldCheck aria-hidden="true" className="size-5" strokeWidth={2.25} />
      </span>
      Claims Reimbursement
    </>
  );
  const classes =
    "flex items-center gap-3 text-[15px] font-semibold tracking-tight text-white no-underline hover:no-underline";
  return link ? (
    <Link href="/" className={classes}>
      {inside}
    </Link>
  ) : (
    <span className={classes}>{inside}</span>
  );
}

/** Moves the focus to the heading, so that a screen reader says which page opened. */
export function Page({
  title,
  description,
  actions,
  children,
}: {
  title: string;
  description?: ReactNode;
  /** Buttons beside the heading. */
  actions?: ReactNode;
  children: ReactNode;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    document.title = `${title} · Claims Reimbursement`;
    heading.current?.focus();
  }, [title]);
  return (
    <>
      <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
        <div className="space-y-2">
          <h1
            ref={heading}
            tabIndex={-1}
            className="m-0 text-3xl font-semibold tracking-[-0.035em] sm:text-4xl"
          >
            {title}
          </h1>
          {description && <div className="m-0 text-muted-foreground">{description}</div>}
        </div>
        {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
      </div>
      {children}
    </>
  );
}

export function NotFound() {
  return (
    <Page title="Not found">
      <Card>
        <CardContent className="flex flex-col items-start gap-4">
          <p>This page does not exist, or you cannot see it.</p>
          <Button asChild variant="outline">
            <Link href="/">Go to the start page</Link>
          </Button>
        </CardContent>
      </Card>
    </Page>
  );
}

export function ErrorBox({ error, children }: { error: unknown; children?: ReactNode }) {
  const trace = traceOf(error);
  return (
    <Alert variant="destructive" role="alert" className="my-4">
      <AlertCircle aria-hidden="true" />
      <AlertDescription>
        <p className="font-medium">{inWords(error)}</p>
        {trace && (
          <p className="text-sm">
            If you ask for help, give this number: <code>{trace}</code>
          </p>
        )}
        {children && <div className="flex flex-wrap items-center gap-2">{children}</div>}
      </AlertDescription>
    </Alert>
  );
}

/** A loading line; the text is what screen readers hear, the icon is decoration. */
export function Loading() {
  return (
    <p role="status" className="my-4 flex items-center gap-2 text-muted-foreground">
      <CircleDashed aria-hidden="true" className="size-4 animate-spin" />
      Loading…
    </p>
  );
}

const STATUS: Record<
  Claim["status"],
  {
    name: string;
    icon: LucideIcon;
    variant: NonNullable<Parameters<typeof badgeVariants>[0]>["variant"];
  }
> = {
  DRAFT: { name: "Draft", icon: CircleDashed, variant: "secondary" },
  SUBMITTED: { name: "Submitted", icon: Clock, variant: "info" },
  NEEDS_REVIEW: { name: "In review", icon: Search, variant: "warning" },
  APPROVED: { name: "Approved", icon: CheckCircle2, variant: "success" },
  REJECTED: { name: "Rejected", icon: XCircle, variant: "danger" },
};

export const statusName = (status: Claim["status"]) => STATUS[status].name;

/** Colour and icon, and always the name in words. */
export function Status({ status }: { status: Claim["status"] }) {
  const { name, icon: Icon, variant } = STATUS[status];
  return (
    <Badge variant={variant} className="status">
      <Icon aria-hidden="true" />
      {name}
    </Badge>
  );
}

export const money = (cents: number) =>
  (cents / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });

/** "2026-12-31" is a day, not a moment, so no time zone may move it. */
export const day = (date: string) =>
  new Date(`${date}T00:00:00Z`).toLocaleDateString("en-US", {
    dateStyle: "medium",
    timeZone: "UTC",
  });

export const moment = (time: string) =>
  new Date(time).toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short" });

export const fileSize = (bytes: number) =>
  bytes < 1024 * 1024
    ? `${Math.max(1, Math.round(bytes / 1024))} KB`
    : `${(bytes / 1024 / 1024).toFixed(1)} MB`;
