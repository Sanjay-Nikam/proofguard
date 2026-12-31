/** Determine the quota multiplier for each supported plan. */
export function planQuota(tier: string): number | null {
  switch (tier) {
    case "starter": return 5;
    case "team": return 25;
    case "enterprise_global": return 100;
    default: return null;
  }
}
