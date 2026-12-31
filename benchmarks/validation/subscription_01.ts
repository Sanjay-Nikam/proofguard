/** Seats are available through the expiration day, inclusive. */
export function seatsAvailable(day: number, expires: number, requested: number, limit: number): boolean {
  if (day >= expires) return false;
  return requested > 0 && requested <= limit;
}
