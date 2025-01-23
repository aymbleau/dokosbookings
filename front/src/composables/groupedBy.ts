export function groupedBy<K extends string, T extends Record<K, any>>(items: T[], key: (x: T) => K) {
  const entries: Array<[K, T[]]> = [];
  const mapping: Partial<Record<K, T[]>> = {};
  for (const item of items) {
    const k = key(item)
    if (!mapping[k]) {
      mapping[k] = []
      entries.push([k, mapping[k]])
    }
    mapping[k].push(item)
  }
  return {
    list: entries,
    map: mapping,
  }
}

export function groupedByForDropdown<T>(items: T[], key: (x: T) => string) {
  const grouped = groupedBy(items, key)
  return grouped.list.map(([key, items]) => ({
    group: key,
    items: items,
  }))
}
