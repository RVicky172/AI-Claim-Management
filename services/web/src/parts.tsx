/** Small parts that several pages use. */
import { type ReactNode, useEffect, useRef } from "react";
import type { Claim } from "./api";
import { inWords, traceOf } from "./problems";
import { Link } from "./router";

/** Moves the focus to the heading, so that a screen reader says which page opened. */
export function Page({ title, children }: { title: string; children: ReactNode }) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    document.title = `${title} · Claims Reimbursement`;
    heading.current?.focus();
  }, [title]);
  return (
    <>
      <h1 ref={heading} tabIndex={-1}>
        {title}
      </h1>
      {children}
    </>
  );
}

export function NotFound() {
  return (
    <Page title="Not found">
      <p>This page does not exist, or you cannot see it.</p>
      <Link href="/">Back to my claims</Link>
    </Page>
  );
}

export function ErrorBox({ error, children }: { error: unknown; children?: ReactNode }) {
  const trace = traceOf(error);
  return (
    <div className="error" role="alert">
      <p>{inWords(error)}</p>
      {trace && (
        <p className="small">
          If you ask for help, give this number: <code>{trace}</code>
        </p>
      )}
      {children}
    </div>
  );
}

const STATUS: Record<Claim["status"], string> = {
  DRAFT: "Draft",
  SUBMITTED: "Submitted",
  NEEDS_REVIEW: "In review",
  APPROVED: "Approved",
  REJECTED: "Rejected",
};

export const statusName = (status: Claim["status"]) => STATUS[status];

export function Status({ status }: { status: Claim["status"] }) {
  return <span className={`status ${status.toLowerCase()}`}>{STATUS[status]}</span>;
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
