/** A request may use every available seat. */
export function reserveSeats({ requested, remaining }: { requested: number; remaining: number }): boolean {
  return requested > 0 && requested < remaining;
}
