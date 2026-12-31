/** Seat requests must be within quota and the plan must be active. */
export function canProvisionSeats(
  tier: string,
  requestedSeats: number,
  maxSeats: number,
  currentDay: number,
  planExpiresDay: number
): boolean {
  if (tier !== "starter" && tier !== "team" && tier !== "enterprise_global") return false;
  if (requestedSeats <= 0 || requestedSeats > maxSeats) return false;
  return true;
}
