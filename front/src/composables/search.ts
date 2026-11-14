// Pure helpers, without imports, so `node --test` can load them (see front/tests).

/** Lower-case the text and remove accents, so "Événement" matches "evenement". */
export function normalizeSearchText(text: unknown): string {
  return String(text ?? "")
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .trim();
}

/**
 * Keep the items whose fields contain every word of the query.
 * An empty query keeps all the items.
 */
export function filterBySearch<T extends Record<string, any>>(
  items: T[] | null | undefined,
  query: string,
  fields: (keyof T)[],
): T[] {
  const list = items ?? [];
  const words = normalizeSearchText(query).split(/\s+/).filter(Boolean);
  if (!words.length) {
    return list;
  }
  return list.filter((item) => {
    const haystack = normalizeSearchText(fields.map((field) => item[field] ?? "").join(" "));
    return words.every((word) => haystack.includes(word));
  });
}
