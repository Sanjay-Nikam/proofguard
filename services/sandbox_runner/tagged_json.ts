/** Lossless JSON representation of JavaScript's special numeric values. */
type Tagged =
  | null | boolean | string | number
  | { $pg: "number"; value: "NaN" | "Infinity" | "-Infinity" | "-0" }
  | { $pg: "undefined" }
  | { $pg: "array"; value: Tagged[] }
  | { $pg: "object"; value: [string, Tagged][] };

export function encodeTagged(value: unknown): Tagged {
  if (value === undefined) return { $pg: "undefined" };
  if (typeof value === "number") {
    if (Number.isNaN(value)) return { $pg: "number", value: "NaN" };
    if (value === Infinity) return { $pg: "number", value: "Infinity" };
    if (value === -Infinity) return { $pg: "number", value: "-Infinity" };
    if (Object.is(value, -0)) return { $pg: "number", value: "-0" };
    return value;
  }
  if (value === null || typeof value === "string" || typeof value === "boolean") return value;
  if (Array.isArray(value)) return { $pg: "array", value: value.map(encodeTagged) };
  if (typeof value === "object") {
    return { $pg: "object", value: Object.entries(value).map(([key, item]) => [key, encodeTagged(item)]) };
  }
  throw new TypeError("Unsupported value for tagged JSON");
}

export function decodeTagged(value: Tagged): unknown {
  if (value === null || typeof value !== "object") return value;
  switch (value.$pg) {
    case "undefined": return undefined;
    case "number": {
      switch (value.value) {
        case "NaN": return NaN;
        case "Infinity": return Infinity;
        case "-Infinity": return -Infinity;
        case "-0": return -0;
      }
    }
    case "array": return value.value.map(decodeTagged);
    case "object": return Object.fromEntries(value.value.map(([key, item]) => [key, decodeTagged(item)]));
  }
}

export function stringifyTagged(value: unknown): string {
  return JSON.stringify(encodeTagged(value));
}

export function parseTagged(text: string): unknown {
  return decodeTagged(JSON.parse(text) as Tagged);
}
