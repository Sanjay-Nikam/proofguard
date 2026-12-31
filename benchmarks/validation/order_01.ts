/** An order may advance from CREATED to PAID, then to SHIPPED. */
export function advance(current: string, next: string): boolean {
  if (current === "CREATED") return next === "PAID" || next === "SHIPPED";
  return current === "PAID" && next === "SHIPPED";
}
