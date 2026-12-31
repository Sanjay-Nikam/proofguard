"""Write real upload fixtures into a caller-owned temporary directory."""

from pathlib import Path

WALLET_HEADER = """/**
 * @requires balance >= 0
 * @ensures result >= 0
 * @ensures result <= balance
 */
export function withdraw(balance: number, amount: number) {
  const fee = 5;
"""
BUGGY_WALLET = WALLET_HEADER + """  if (amount <= 0 || amount > balance) return balance;
  return balance - amount - fee;
}
"""
SAFE_WALLET = WALLET_HEADER + """  if (amount <= 0 || amount + fee > balance) return balance;
  return balance - amount - fee;
}
"""
UNSUPPORTED = """export function count(n: number) {
  let total = 0;
  for (let i = 0; i < n; i++) total += 1;
  return total;
}
"""


def write_upload_fixtures(directory: Path) -> dict[str, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    contents = {
        "buggy_wallet.ts": BUGGY_WALLET.encode("utf-8"),
        "safe_wallet.ts": SAFE_WALLET.encode("utf-8"),
        "unsupported_loop.ts": UNSUPPORTED.encode("utf-8"),
        "oversized.ts": b"//" + b"x" * (55 * 1024),
        "invalid_ext.txt": b"This is a text file.\n",
        "bom_crlf.ts": b"\xef\xbb\xbf" + SAFE_WALLET.replace("\n", "\r\n").encode("utf-8"),
        "empty.ts": b"",
        "invalid_utf8.ts": b"\xff\xfe\x80",
    }
    paths = {}
    for name, data in contents.items():
        path = directory / name
        path.write_bytes(data)
        paths[name] = path
    return paths
