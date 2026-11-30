/**
 * What counts as a requestable symbol (ADR 212). Client-safe: no imports, so
 * the search menu can decide whether to offer "Request" without pulling the
 * server module into the browser bundle.
 *
 * The same pattern is the `CHECK` on `ticker_requests.symbol`, so a symbol
 * this accepts is one the database accepts. Yahoo spells class shares with
 * a hyphen (`BRK-B`) and indexes with a caret (`^RUT`).
 */
export const SYMBOL_PATTERN = /^[A-Z^][A-Z0-9.-]{0,9}$/;

/** Upper-cased and trimmed, or `null` when it cannot be a symbol. */
export function normalizeSymbol(raw: string): string | null {
  const symbol = raw.trim().toUpperCase();
  return SYMBOL_PATTERN.test(symbol) ? symbol : null;
}
