/** The site runs under `style-src 'self'` and `script-src 'self'` (nginx.conf.template): no inline styles or scripts. */
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test } from "vitest";

const read = (path: string) => readFileSync(join(__dirname, "..", path), "utf-8");
const sources = (folder: string): string[] =>
  readdirSync(join(__dirname, "..", folder), { withFileTypes: true }).flatMap((entry) =>
    entry.isDirectory()
      ? sources(join(folder, entry.name))
      : /\.tsx?$/.test(entry.name) && !entry.name.includes(".test.")
        ? [join(folder, entry.name)]
        : [],
  );

test("the policy still allows only the site's own styles and scripts", () => {
  const policy = read("nginx.conf.template");
  expect(policy).toContain("style-src 'self';");
  expect(policy).toContain("script-src 'self';");
  expect(policy).toContain("font-src 'self';");
});

test("index.html has no inline style or script", () => {
  const html = read("index.html");
  expect(html).not.toMatch(/<style|style=|<script(?![^>]*\bsrc=)/);
});

test("no source writes markup or a style attribute as text", () => {
  const files = sources("src");
  expect(files.length).toBeGreaterThan(20);
  for (const file of files) {
    const text = read(file);
    expect(text, file).not.toMatch(
      /dangerouslySetInnerHTML|innerHTML|insertRule|createElement\("style"\)/,
    );
  }
});
