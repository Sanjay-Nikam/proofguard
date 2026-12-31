export const GITHUB_SAMPLES = [
  {
    label: "Finance example",
    url: "https://github.com/Sanjay-Nikam/proofguard/blob/main/benchmarks/dev/finance_01_negative_transfer.ts",
    invariant: "result.receiverBalance >= input.receiverBalance",
  },
  {
    label: "Subscription example",
    url: "https://github.com/Sanjay-Nikam/proofguard/blob/main/benchmarks/dev/subscription_01_expired_plan.ts",
    invariant: "currentDay <= planExpiresDay",
  },
];

/** @param {string} value */
export function githubUrlError(value) {
  try {
    const url = new URL(value.trim());
    if (url.protocol !== "https:" || !["github.com", "raw.githubusercontent.com"].includes(url.hostname)
        || url.username || url.password || url.port) throw new Error();
    const parts = decodeURIComponent(url.pathname).split("/").slice(1);
    if (parts.some(part => !part || part === "." || part === ".." || /[\\\x00-\x1f]/.test(part))) throw new Error();
    if (url.hostname === "github.com" ? parts.length < 5 || parts[2] !== "blob" : parts.length < 4) throw new Error();
    if (!parts[parts.length - 1].endsWith(".ts")) return "The URL must point to a .ts file.";
    return "";
  } catch {
    return "Enter an HTTPS GitHub blob or raw file URL.";
  }
}
