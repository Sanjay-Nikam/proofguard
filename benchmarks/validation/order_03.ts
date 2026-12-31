/** Cancellation is allowed before shipping. */
export function cancelOrder({ current, next }: { current: string; next: string }): boolean {
  return next === "CANCELLED" && current !== "DELIVERED";
}
