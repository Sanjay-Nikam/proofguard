export function transferFunds(
  senderBalance: number,
  receiverBalance: number,
  amount: number
): { ok: boolean; senderBalance: number; receiverBalance: number } {
  if (amount > senderBalance) {
    return { ok: false, senderBalance, receiverBalance };
  }
  return {
    ok: true,
    senderBalance: senderBalance - amount,
    receiverBalance: receiverBalance + amount,
  };
}
