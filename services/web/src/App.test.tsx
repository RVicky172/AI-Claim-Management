import { renderToString } from "react-dom/server";
import { expect, test } from "vitest";
import { App } from "./App";

test("shows the title", () => {
  expect(renderToString(<App />)).toContain("<h1>Claims Reimbursement</h1>");
});
