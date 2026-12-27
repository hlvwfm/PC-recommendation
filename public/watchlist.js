export const STORAGE_KEY = 'rig.pins.v1'
const MAX_PINS = 12

function getStore(storage) {
  if (storage) return storage
  try {
    return globalThis.localStorage || null
  } catch {
    return null
  }
}

export function loadPins(storage) {
  const store = getStore(storage)
  if (!store) return []
  try {
    const raw = JSON.parse(store.getItem(STORAGE_KEY) || '[]')
    return Array.isArray(raw) ? raw.filter((p) => p && p.variantId && p.url) : []
  } catch {
    return []
  }
}

export function savePins(pins, storage) {
  const store = getStore(storage)
  if (!store) return
  try {
    store.setItem(STORAGE_KEY, JSON.stringify(pins.slice(0, MAX_PINS)))
  } catch {
    return
  }
}

export function isPinned(variantId, storage) {
  return loadPins(storage).some((p) => p.variantId === variantId)
}

export function togglePin(item, storage) {
  const pins = loadPins(storage)
  const exists = pins.some((p) => p.variantId === item.variantId)
  const next = exists
    ? pins.filter((p) => p.variantId !== item.variantId)
    : [
        {
          variantId: item.variantId,
          name: item.name,
          category: item.category,
          shop: item.shop,
          currency: 'VND',
          pinnedPrice: item.pinnedPrice ?? item.price,
          pinnedDate: item.pinnedDate ?? item.date,
          url: item.url,
        },
        ...pins,
      ].slice(0, MAX_PINS)
  savePins(next, storage)
  return !exists
}

export function reconcilePins(pins, latestMap = {}) {
  return pins.map((pin) => {
    const cur = latestMap[pin.variantId]
    if (!cur || !(cur.price > 0) || cur.stock === 'error') {
      return {
        ...pin,
        currentPrice: null,
        currentDate: null,
        currentStock: 'unknown',
        diff: null,
        status: 'unknown',
      }
    }
    const diff = cur.price - pin.pinnedPrice
    const status = diff < 0 ? 'down' : diff > 0 ? 'up' : 'unchanged'
    return { ...pin, currentPrice: cur.price, currentDate: cur.date, currentStock: cur.stock, diff, status }
  })
}
