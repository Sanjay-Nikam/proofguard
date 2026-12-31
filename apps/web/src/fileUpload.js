export const MAX_FILE_BYTES = 50 * 1024;

/** @param {File} file */
export async function readTypeScriptFile(file) {
  if (!file.name.toLowerCase().endsWith(".ts")) throw new Error("Choose a .ts TypeScript file.");
  if (file.size > MAX_FILE_BYTES) throw new Error("The file exceeds 50 KiB.");
  const bytes = await file.arrayBuffer();
  let source;
  try {
    source = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    throw new Error("The file must contain valid UTF-8 text.");
  }
  if (!source.trim()) throw new Error("The TypeScript file is empty.");
  return source;
}

/** @param {string} code @param {string} invariant @param {string} fileName */
export function createUploadForm(code, invariant, fileName) {
  const form = new FormData();
  form.append("file", new Blob([code], { type: "text/plain;charset=utf-8" }), fileName);
  form.append("invariant", invariant);
  form.append("language", "typescript");
  return form;
}
