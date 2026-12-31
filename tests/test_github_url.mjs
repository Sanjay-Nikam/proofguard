import assert from "node:assert/strict";
import test from "node:test";
import { GITHUB_SAMPLES, githubUrlError } from "../apps/web/src/githubUrl.js";

test("accepts GitHub blob and raw TypeScript URLs", () => {
  assert.equal(githubUrlError("https://github.com/a/b/blob/main/src/file.ts?plain=1#L1"), "");
  assert.equal(githubUrlError("https://raw.githubusercontent.com/a/b/main/src/file.ts"), "");
  for (const sample of GITHUB_SAMPLES) assert.equal(githubUrlError(sample.url), "");
});

test("rejects other hosts, schemes and URL shapes", () => {
  for (const url of ["", "https://example.com/a/b/blob/main/file.ts", "http://github.com/a/b/blob/main/file.ts",
    "https://github.com.example.com/a/b/blob/main/file.ts", "https://github.com/a/b/tree/main/file.ts",
    "https://github.com/a/b/blob/main/file.js", "https://raw.githubusercontent.com/a/b/file.ts"]) {
    assert.ok(githubUrlError(url), url);
  }
});

test("reports the TypeScript extension requirement", () => {
  assert.match(githubUrlError("https://github.com/a/b/blob/main/file.txt"), /\.ts/);
});
