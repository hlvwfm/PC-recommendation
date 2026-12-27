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
