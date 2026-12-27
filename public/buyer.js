export function amount(part) {
  return part.price * part.quantity
}

export function changes(selected, alternative) {
  return selected.parts
    .flatMap((part) => {
      const other = alternative.parts.find((p) => p.category === part.category)
      if (
        part.url === other.url &&
        part.name === other.name &&
        part.quantity === other.quantity &&
        part.price === other.price
      )
        return []
      return [{ part, other, delta: amount(part) - amount(other) }]
    })
    .sort((a, b) => Math.abs(b.delta) - Math.abs(a.delta))
}

export function stores(build) {
  const groups = new Map()
  for (const part of build.parts) {
    if (!groups.has(part.shop)) groups.set(part.shop, { shop: part.shop, parts: [], total: 0 })
    const group = groups.get(part.shop)
    group.parts.push(part)
    group.total += amount(part)
  }
  return [...groups.values()].sort((a, b) => b.total - a.total)
}
