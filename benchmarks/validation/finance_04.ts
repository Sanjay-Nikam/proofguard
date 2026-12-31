/** Transfer only positive amounts covered by the sender balance. */
export function moveCredit(input: { from: number; to: number; value: number }) {
  const { from, to, value } = input;
  if (value <= 0 || value > from) throw new Error("Invalid amount");
  return { from: from - value, to: to + value };
}
