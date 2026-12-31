/** Return null when a discount is outside the inclusive percentage bounds. */
export function priceAfterDiscount({ price, percent }: { price: number; percent: number }): number | null {
  if (price < 0 || percent < 0 || percent > 100) return null;
  return price - price * percent / 100;
}
