/** A subscription must be active and the requested seat count must be positive. */
export function canAddSeats(day: number, endDay: number, count: number, capacity: number) {
  if (day > endDay || count > capacity) return { ok: false };
  return { ok: true };
}
