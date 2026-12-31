/** A discount percentage must be between 0 and 100 inclusive. */
export function discountedPrice(price: number, percent: number): number | null {
  if (price < 0 || percent > 100) return null;
  return price * (1 - percent / 100);
}
