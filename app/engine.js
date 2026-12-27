import { z } from 'zod'
import { readFileSync } from 'node:fs'

export const uses = ['Gaming AAA', 'Gaming eSports', 'Lập trình', 'Văn phòng', 'Dựng phim']
export const intent = z.strictObject({
  use: z.enum(uses),
  budget: z.number().int().positive().max(2_000_000_000),
  ram: z.number().int().min(0).max(256),
  priority: z.enum(['value', 'speed']),
})
const categories = ['cpu', 'gpu', 'mainboard', 'ram', 'ssd', 'psu', 'case', 'cooler']
export function valid(build) {
  const parts = build.parts
  return (
    ['unknown', 'compatible'].includes(build.status) &&
    !build.checks.some((c) => c.status === 'incompatible') &&
    parts.length === categories.length &&
    categories.every((c) => parts.some((p) => p.category === c)) &&
    parts.every(
      (p) =>
        Number.isInteger(p.price) &&
        p.price > 0 &&
        Number.isInteger(p.quantity) &&
        p.quantity > 0 &&
        ['in', 'unknown'].includes(p.stock) &&
        p.url.startsWith('https://'),
    ) &&
    build.total === parts.reduce((sum, p) => sum + p.price * p.quantity, 0)
  )
}
export const catalog = JSON.parse(readFileSync(new URL('../builds.json', import.meta.url), 'utf8'))
function matches(build, input) {
  if (build.use !== input.use || !valid(build)) return false
  const ram = build.parts.find((p) => p.category === 'ram')
  return ram.capacity * ram.quantity >= input.ram
}
export function quote(input, rows = catalog) {
  const options = select(input, rows)
  if (options.length) return { input, options }
  const prices = rows.filter((b) => matches(b, input)).map((b) => b.total)
  return { input, options, minimum: prices.length ? Math.min(...prices) : null }
}
export function select(input, rows = catalog) {
  const options = rows.filter((b) => b.total <= input.budget && matches(b, input))
  const best = options.sort((a, b) => b.score - a.score || a.total - b.total)[0]
  if (!best) return []
  const efficient = options.filter((b) => b.score >= best.score * 0.85).sort((a, b) => a.total - b.total)[0]
  const cheap = options.find((b) => b.total < efficient.total)
  const ordered = input.priority === 'speed' ? [best, efficient, cheap] : [efficient, best, cheap]
  return [...new Set(ordered.filter(Boolean))].slice(0, 2)
}
