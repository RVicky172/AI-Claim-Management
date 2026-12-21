/** What the AI reported. Everything in it is untrusted: React shows it as text, never as markup or a link. */
import { Bot, Check, TriangleAlert } from "lucide-react";
import type { ReactNode } from "react";
import type { ReviewClaim } from "../../api";
import { Badge } from "../../components/ui/badge";
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "../../components/ui/table";
import { money } from "../../parts";
import { Section } from "../claims/ClaimPage";
import { compare, readFacts } from "./compare";

const yesNo = (value: boolean | undefined) =>
  value === undefined ? "Unknown" : value ? "Yes" : "No";

export function AiResult({ claim }: { claim: ReviewClaim }) {
  const facts = readFacts(claim.assessment);
  return (
    <Section title="AI result" id="ai-result" icon={<Bot aria-hidden="true" />}>
      <div className="space-y-4">
        {!claim.assessment || !facts ? (
          <p className="m-0 text-muted-foreground">
            No AI result. AI pre-adjudication did not answer for this claim.
          </p>
        ) : (
          <>
            <Table>
              <TableCaption>What the AI read</TableCaption>
              <TableHeader>
                <TableRow>
                  <TableHead scope="col">Field</TableHead>
                  <TableHead scope="col">Claimant</TableHead>
                  <TableHead scope="col">AI</TableHead>
                  <TableHead scope="col">Match</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {compare(claim, claim.assessment).map((row) => (
                  <TableRow
                    key={row.field}
                    className={row.differs ? "differs bg-red-50/60" : undefined}
                  >
                    <TableHead
                      scope="row"
                      className="text-sm font-medium tracking-normal text-foreground normal-case"
                    >
                      {row.label}
                    </TableHead>
                    <TableCell>{row.claimed}</TableCell>
                    <TableCell>{row.found}</TableCell>
                    <TableCell>
                      {/* Said in words, so colour is never the only sign. */}
                      {row.differs ? (
                        <Badge variant="danger">
                          <TriangleAlert aria-hidden="true" />
                          <strong>Differs</strong>
                        </Badge>
                      ) : (
                        <Badge variant="success">
                          <Check aria-hidden="true" />
                          Same
                        </Badge>
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
            <ul className="m-0 grid list-none gap-2 p-0 text-sm sm:grid-cols-2">
              <Fact>Valid invoice: {yesNo(facts.has_valid_invoice)}</Fact>
              <Fact>Suspicious content: {yesNo(facts.suspicious_content)}</Fact>
              <Fact>
                Confidence:{" "}
                {facts.confidence === undefined
                  ? "Unknown"
                  : `${Math.round(facts.confidence * 100)}%`}
              </Fact>
              <Fact>
                Model: {facts.model ?? "Unknown"} {facts.prompt_version ?? ""}
              </Fact>
            </ul>
            {facts.line_items.length > 0 && (
              <>
                <h3 className="m-0 text-base font-semibold">Lines on the invoice</h3>
                <ul className="m-0 list-none divide-y rounded-lg border p-0 text-sm">
                  {facts.line_items.map((item, i) => (
                    // biome-ignore lint/suspicious/noArrayIndexKey: lines have no ID and never move
                    <li key={i} className="flex justify-between gap-4 px-3 py-2">
                      <span className="break-words">{item.description}:</span>
                      <span className="shrink-0 tabular-nums"> {money(item.amount_cents)}</span>
                    </li>
                  ))}
                </ul>
              </>
            )}
            {facts.notes && (
              <>
                <h3 className="m-0 text-base font-semibold">Notes from the AI</h3>
                <p className="untrusted">{facts.notes}</p>
              </>
            )}
          </>
        )}
      </div>
    </Section>
  );
}

function Fact({ children }: { children: ReactNode }) {
  return <li className="rounded-md bg-muted px-3 py-2">{children}</li>;
}
