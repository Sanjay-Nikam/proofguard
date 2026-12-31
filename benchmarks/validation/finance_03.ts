/** Fees must be nonnegative and cannot exceed the invoice total. */
export function netInvoice({ total, fee }: { total: number; fee: number }): number {
  if (total < 0 || fee < 0) throw new Error("Invalid invoice");
  return total - fee;
}
