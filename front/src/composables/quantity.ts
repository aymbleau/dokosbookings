// Pure helper, without imports, so `node --test` can load it (see front/tests).

/**
 * Read a quantity typed by the user.
 * Return a whole number >= 0, or null when the text is not a valid quantity.
 */
export function parseQuantity(text: unknown): number | null {
  const value = String(text ?? "").trim().replace(",", ".");
  if (!/^\d+(\.0*)?$/.test(value)) {
    return null;
  }
  return Number.parseInt(value, 10);
}
