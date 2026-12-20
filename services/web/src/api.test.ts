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
