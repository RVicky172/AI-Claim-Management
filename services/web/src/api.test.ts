import { expect, test, vi } from "vitest";
import { type ApiError, createApi } from "./api";
import { fakeSession, pdf, upload } from "./testing/fakes";

const answer = (status: number, body: unknown) => new Response(JSON.stringify(body), { status });

function setUp(...answers: Response[]) {
  const fetch = vi.fn<(url: string, init: RequestInit) => Promise<Response>>();
  for (const one of answers) fetch.mockResolvedValueOnce(one);
  vi.stubGlobal("fetch", fetch);
  const session = fakeSession("sample-user-001@example.com");
  return { fetch, session, api: createApi("https://api.example.com", session) };
}

test("after a 401 it asks for a new token once and repeats the request", async () => {
  const { fetch, session, api } = setUp(answer(401, {}), answer(200, { items: [] }));
  await api.listClaims("a/b");
  expect(fetch.mock.calls.map(([url]) => url)).toEqual(
    Array(2).fill("https://api.example.com/v1/claims?cursor=a%2Fb"),
  );
  const tokens = fetch.mock.calls.map(([, init]) => new Headers(init.headers).get("Authorization"));
  expect(tokens).toEqual(["Bearer old-token", "Bearer new-token"]);
  expect(session.signOut).not.toHaveBeenCalled();
});

test("after a second 401 it signs out", async () => {
  const { session, api } = setUp(answer(401, {}), answer(401, { code: "UNAUTHENTICATED" }));
  await expect(api.getClaim("claim-1")).rejects.toThrow("UNAUTHENTICATED");
  expect(session.signOut).toHaveBeenCalledOnce();
});

test("a refusal keeps code, fields and trace ID; other answers do not break it", async () => {
  const errors = [{ field: "documents.0", message: "wrong" }];
  const { api } = setUp(
    answer(422, { code: "VALIDATION_FAILED", errors, trace_id: "abc" }),
    new Response("<html>", { status: 502 }),
  );
  const wanted = { status: 422, code: "VALIDATION_FAILED", fields: errors, traceId: "abc" };
  await expect(api.getClaim("claim-1")).rejects.toMatchObject(wanted);
  await expect(api.getClaim("claim-1")).rejects.toMatchObject({ status: 502, code: "UNKNOWN" });
  await expect(api.getClaim("claim-1")).rejects.toMatchObject({ code: "NETWORK" }); // no answer left
});

test.each([
  [200, undefined],
  [412, undefined], // already there
  [403, "UPLOAD_FAILED"],
])("storage answers %i to a file", async (status, code) => {
  const percents: number[] = [];
  const opened: unknown[] = [];
  vi.stubGlobal(
    "XMLHttpRequest",
    class {
      status = status;
      upload: { onprogress?: (event: object) => void } = {};
      onload = () => {};
      open = (...args: unknown[]) => opened.push(...args);
      setRequestHeader = (...args: unknown[]) => opened.push(...args);
      send = () => {
        this.upload.onprogress?.({ loaded: 1, total: 3 });
        this.onload();
      };
    },
  );
  const result = await setUp()
    .api.sendFile(upload(), pdf(), (percent) => percents.push(percent))
    .catch((error: ApiError) => error.code);
  expect(result).toBe(code);
  expect(percents).toEqual([33]);
  expect(opened).toEqual(["PUT", upload().url, "Content-Type", "application/pdf"]);
});

test("staff calls go to the review addresses", async () => {
  const page = { items: [], next_cursor: null };
  const { fetch, api } = setUp(
    answer(200, page),
    answer(200, page),
    answer(200, { claim_id: "c/1" }),
    answer(200, { claim_id: "c/1" }),
  );
  await api.listReviewClaims();
  await api.listReviewClaims("NEEDS_REVIEW", "a/b");
  await api.getReviewClaim("c/1");
  const decision = { outcome: "REJECTED", note: "No invoice." } as const;
  await api.decideClaim("c/1", decision);
  expect(fetch.mock.calls.map(([url, init]) => [init.method, url])).toEqual([
    ["GET", "https://api.example.com/v1/reviews/claims"],
    ["GET", "https://api.example.com/v1/reviews/claims?status=NEEDS_REVIEW&cursor=a%2Fb"],
    ["GET", "https://api.example.com/v1/reviews/claims/c%2F1"],
    ["POST", "https://api.example.com/v1/reviews/claims/c%2F1/decision"],
  ]);
  const sent = fetch.mock.calls[3]?.[1];
  expect(JSON.parse(String(sent?.body))).toEqual(decision);
  expect(new Headers(sent?.headers).get("Content-Type")).toBe("application/json");
});

test("a staff call also renews the token once after a 401", async () => {
  const { fetch, api } = setUp(answer(401, {}), answer(200, { claim_id: "c1" }));
  await api.getReviewClaim("c1");
  expect(fetch).toHaveBeenCalledTimes(2);
});

test("the admin calls send what the contract asks for", async () => {
  const { fetch, api } = setUp(answer(200, {}), answer(200, {}), answer(202, {}));
  await api.listFailures({ state: "OPEN", service: undefined, cursor: "a/b" });
  await api.changeAccess("a/b", {
    role: "admin",
    claim_types: [],
    expected: { role: "claimant", claim_types: [] },
  });
  await api.requestFailureAction("failure-1", "REPLAY", "Fixed");
  const base = "https://api.example.com/v1/admin";
  expect(fetch.mock.calls.map(([url, init]) => [init.method, url, init.body])).toEqual([
    ["GET", `${base}/failures?state=OPEN&cursor=a%2Fb`, undefined],
    [
      "POST",
      `${base}/users/a%2Fb/access`,
      '{"role":"admin","claim_types":[],"expected":{"role":"claimant","claim_types":[]}}',
    ],
    ["POST", `${base}/failures/failure-1/actions`, '{"action":"REPLAY","note":"Fixed"}'],
  ]);
});
