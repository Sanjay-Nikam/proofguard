/** Return the remaining seats after a valid reservation. */
export function remainingSeats(input: { day: number; expires: number; used: number; max: number; add: number }): number {
  const { day, expires, used, max, add } = input;
  if (day > expires || used < 0 || add <= 0 || used + add > max) throw new Error("Invalid reservation");
  return max - used - add;
}
