// The page loads nothing from other sites: no user's IP address goes to a
// third party (Google Fonts included), and it works on a closed network.

import { existsSync, readdirSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

const web = join(dirname(fileURLToPath(import.meta.url)), "..");
const read = (path: string) => readFileSync(join(web, path), "utf8");

// A resource the browser would fetch from another site.
const EXTERNAL = /(?:href|src)\s*=\s*["']https?:\/\/|@import\s+(?:url\()?["']?https?:\/\/|url\(\s*["']?https?:\/\//i;

describe("the page", () => {
  it("index.html fetches nothing from other sites", () => {
    expect(read("index.html")).not.toMatch(EXTERNAL);
  });

  it("the stylesheets fetch nothing from other sites", () => {
    const sheets = readdirSync(join(web, "src")).filter((name) => name.endsWith(".css"));
    expect(sheets.length).toBeGreaterThan(0);
    for (const sheet of sheets) expect(read(join("src", sheet))).not.toMatch(EXTERNAL);
  });

  it("ships its font with the app", () => {
    expect(read("src/main.tsx")).toContain('import "@fontsource-variable/dm-sans/opsz.css"');
    const css = createRequire(import.meta.url).resolve("@fontsource-variable/dm-sans/opsz.css");
    const font = readFileSync(css, "utf8");
    expect(font).toContain("font-family: 'DM Sans Variable'");
    expect(font).not.toMatch(EXTERNAL);
    expect(existsSync(join(dirname(css), "files"))).toBe(true);
    expect(read("src/styles.css")).toContain('--syn-font: "DM Sans Variable"');
  });
});
