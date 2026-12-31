/** Only the listed forward and cancellation/refund transitions are valid. */
export function mayAdvance(current: string, next: string): boolean {
  switch (current) {
    case "CREATED": return next === "PAID" || next === "CANCELLED";
    case "PAID": return next === "SHIPPED" || next === "CANCELLED" || next === "REFUNDED";
    case "SHIPPED": return next === "DELIVERED";
    default: return false;
  }
}
