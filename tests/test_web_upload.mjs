import assert from "node:assert/strict";
import { File } from "node:buffer";
import test from "node:test";
import { createUploadForm, MAX_FILE_BYTES, readTypeScriptFile } from "../apps/web/src/fileUpload.js";

test("reads the same file again and handles BOM and CRLF", async () => {
  const file = new File(["\ufeffexport function f() {\r\n  return 1;\r\n}\r\n"], "wallet.ts");
  const expected = "export function f() {\r\n  return 1;\r\n}\r\n";
  assert.equal(await readTypeScriptFile(file), expected);
  assert.equal(await readTypeScriptFile(file), expected);
});

test("rejects invalid files before verification", async () => {
  await assert.rejects(readTypeScriptFile(new File(["x"], "wallet.txt")), /\.ts/);
  await assert.rejects(readTypeScriptFile(new File([new Uint8Array(MAX_FILE_BYTES + 1)], "large.ts")), /50 KiB/);
  await assert.rejects(readTypeScriptFile(new File([], "empty.ts")), /empty/);
  await assert.rejects(readTypeScriptFile(new File([new Uint8Array([255])], "invalid.ts")), /UTF-8/);
});

test("multipart submission uses the current edited source and expected fields", async () => {
  const form = createUploadForm("export function edited() { return 2; }", "result >= 0", "wallet.ts");
  assert.equal(form.get("file").name, "wallet.ts");
  assert.equal(await form.get("file").text(), "export function edited() { return 2; }");
  assert.equal(form.get("invariant"), "result >= 0");
  assert.equal(form.get("language"), "typescript");
});
