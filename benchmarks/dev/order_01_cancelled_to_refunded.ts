/** Development example with an intentionally incorrect transition. */
export function transitionOrder(currentStatus: string, nextStatus: string): boolean {
  if (currentStatus === "CANCELLED" && nextStatus === "REFUNDED") return true;
  if (currentStatus === "CREATED") {
    return nextStatus === "PAID" || nextStatus === "CANCELLED";
  }
  if (currentStatus === "PAID") {
    return nextStatus === "SHIPPED" || nextStatus === "CANCELLED" || nextStatus === "REFUNDED";
  }
  return currentStatus === "SHIPPED" && nextStatus === "DELIVERED";
}
