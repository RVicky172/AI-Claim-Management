/** What the AI reported. Everything in it is untrusted: React shows it as text, never as markup or a link. */
import type { ReviewClaim } from "../../api";
import { money } from "../../parts";
import { compare, readFacts } from "./compare";

const yesNo = (value: boolean | undefined) =>
  value === undefined ? "Unknown" : value ? "Yes" : "No";

export function AiResult({ claim }: { claim: ReviewClaim }) {
  const facts = readFacts(claim.assessment);
  return (
    <section aria-labelledby="ai-result">
      <h2 id="ai-result">AI result</h2>
      {!claim.assessment || !facts ? (
        <p>No AI result. The AI agent did not answer for this claim.</p>
      ) : (
        <>
          <table>
            <caption>What the AI read</caption>
            <thead>
              <tr>
                <th scope="col">Field</th>
                <th scope="col">Claimant</th>
                <th scope="col">AI</th>
                <th scope="col">Match</th>
              </tr>
            </thead>
            <tbody>
              {compare(claim, claim.assessment).map((row) => (
                <tr key={row.field} className={row.differs ? "differs" : undefined}>
                  <th scope="row">{row.label}</th>
                  <td>{row.claimed}</td>
                  <td>{row.found}</td>
                  <td>{row.differs ? <strong>Differs</strong> : "Same"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <ul>
            <li>Valid invoice: {yesNo(facts.has_valid_invoice)}</li>
            <li>Suspicious content: {yesNo(facts.suspicious_content)}</li>
            <li>
              Confidence:{" "}
              {facts.confidence === undefined
                ? "Unknown"
                : `${Math.round(facts.confidence * 100)}%`}
            </li>
            <li>
              Model: {facts.model ?? "Unknown"} {facts.prompt_version ?? ""}
            </li>
          </ul>
          {facts.line_items.length > 0 && (
            <>
              <h3>Lines on the invoice</h3>
              <ul>
                {facts.line_items.map((item, i) => (
                  // biome-ignore lint/suspicious/noArrayIndexKey: lines have no ID and never move
                  <li key={i}>
                    {item.description}: {money(item.amount_cents)}
                  </li>
                ))}
              </ul>
            </>
          )}
          {facts.notes && (
            <>
              <h3>Notes from the AI</h3>
              <p className="untrusted">{facts.notes}</p>
            </>
          )}
        </>
      )}
    </section>
  );
}
