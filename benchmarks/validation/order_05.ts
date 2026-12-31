/** Return the next state for an allowed transition, or null. */
export function nextOrderState({ current, requested }: { current: string; requested: string }): string | null {
  switch (current) {
    case "CREATED": return requested === "PAID" || requested === "CANCELLED" ? requested : null;
    case "PAID": return requested === "SHIPPED" || requested === "CANCELLED" || requested === "REFUNDED" ? requested : null;
    case "SHIPPED": return requested === "DELIVERED" ? requested : null;
    default: return null;
  }
}
