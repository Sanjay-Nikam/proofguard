/** REFUNDED is terminal and cannot transition again. */
export function change(current: string, next: string): boolean {
  switch (current) {
    case "PAID": return next === "REFUNDED";
    case "REFUNDED": return next === "REFUNDED";
    default: return false;
  }
}
