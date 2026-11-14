// Pure helper, without imports, so `node --test` can load it (see front/tests).

/**
 * Return the unit of measure to select for the user, when there is no choice to make:
 * the resource has one price only and nothing is selected yet. Otherwise return null.
 */
export function getUomToAutoSelect(
  prices: { from_uom: string }[] | null | undefined,
  selectedUom: string | null | undefined,
): string | null {
  if (selectedUom || prices?.length !== 1) {
    return null;
  }
  return prices[0].from_uom || null;
}
