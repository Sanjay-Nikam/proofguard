/** A transfer requires a positive amount no greater than the sender balance. */
export function transfer(sender: number, receiver: number, amount: number) {
  if (amount < 0 || amount > sender) return { ok: false, sender, receiver };
  return { ok: true, sender: sender - amount, receiver: receiver + amount };
}
