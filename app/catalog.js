import { catalog, select, uses, valid } from './engine.js'

const labels = {
  cpu: 'CPU',
  gpu: 'GPU',
  mainboard: 'Mainboard',
  ram: 'RAM',
  ssd: 'SSD',
  psu: 'PSU',
  case: 'Vỏ máy',
  cooler: 'Tản nhiệt',
}

function slug(text) {
  return String(text || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/gi, 'd')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
}

export function variantId(part) {
  const urlSlug = part.url ? part.url.split('?')[0].split('/').filter(Boolean).pop() || '' : ''
  const size = part.vram || part.capacity || 0
  const base = slug(urlSlug || part.name)
    .split('-')
    .slice(0, 8)
    .join('-')
  const sizeTag = size && !base.includes(String(size) + 'g') ? '-' + size + 'g' : ''
  return part.category + ':' + (base || 'part') + sizeTag
}

function diffParts(left, right) {
  return right.parts
    .flatMap((part) => {
      const alt = left.parts.find((p) => p.category === part.category)
      if (
        part.url === alt.url &&
        part.name === alt.name &&
        part.quantity === alt.quantity &&
        part.price === alt.price
      )
        return []
      const delta = part.price * part.quantity - alt.price * alt.quantity
      return [{ category: part.category, label: labels[part.category] || part.category, delta }]
    })
    .sort((a, b) => Math.abs(b.delta) - Math.abs(a.delta))
}

function buildWorkloads(rows) {
  return uses
    .map((use) => {
      const matched = rows.filter((b) => b.use === use)
      if (!matched.length) return null
      const totals = matched.map((b) => b.total)
      const minTotal = Math.min(...totals)
      const maxTotal = Math.max(...totals)
      const ramOptions = [
        ...new Set(
          matched.map((b) => {
            const ram = b.parts.find((p) => p.category === 'ram')
            return ram.capacity * ram.quantity
          }),
        ),
      ].sort((a, b) => a - b)
      const starterBudget = Math.min(
        Math.ceil((minTotal * 1.35) / 1e6) * 1e6,
        Math.ceil(maxTotal / 1e6) * 1e6,
      )
      const starterMillions = Math.round(starterBudget / 1e6)
      return {
        use,
        count: matched.length,
        minTotal,
        maxTotal,
        ramOptions,
        starterBudget,
        starterPrompt: 'Mình cần PC ' + use + ', ngân sách ' + starterMillions + ' triệu.',
      }
    })
    .filter(Boolean)
}

function buildComparisons(rows) {
  const specs = [
    {
      id: 'gaming-aaa-20',
      title: 'Gaming AAA · 20 triệu',
      use: 'Gaming AAA',
      budget: 20_000_000,
      ram: 0,
      prompt: 'Mình chơi game AAA, ngân sách tối đa 20 triệu, ưu tiên tiết kiệm.',
    },
    {
      id: 'esports-16',
      title: 'Gaming eSports · 16 triệu',
      use: 'Gaming eSports',
      budget: 16_000_000,
      ram: 0,
      prompt: 'Mình muốn PC chơi Valorant, ngân sách tối đa 16 triệu.',
    },
    {
      id: 'editing-30',
      title: 'Dựng phim · 30 triệu (RAM 32 GB)',
      use: 'Dựng phim',
      budget: 30_000_000,
      ram: 32,
      prompt: 'Mình cần PC dựng phim, RAM tối thiểu 32 GB, ngân sách 30 triệu.',
    },
  ]
  return specs
    .map((spec) => {
      const options = select({ use: spec.use, budget: spec.budget, ram: spec.ram, priority: 'value' }, rows)
      if (options.length < 2) return null
      const [left, right] = [...options].sort((a, b) => a.total - b.total)
      const diffs = diffParts(left, right)
      return {
        id: spec.id,
        title: spec.title,
        use: spec.use,
        budget: spec.budget,
        leftTotal: left.total,
        rightTotal: right.total,
        delta: right.total - left.total,
        changedCount: diffs.length,
        highlights: diffs.slice(0, 3),
        prompt: spec.prompt,
      }
    })
    .filter(Boolean)
}

function collectHardware(rows, category) {
  const map = new Map()
  for (const build of rows) {
    const part = build.parts.find((p) => p.category === category)
    if (!part) continue
    if (!map.has(part.url)) {
      map.set(part.url, {
        variantId: variantId(part),
        category,
        name: part.name,
        price: part.price,
        shop: part.shop,
        date: part.date,
        stock: part.stock,
        url: part.url,
        vram: part.vram || null,
        workloads: new Set(),
        buildCount: 0,
        minBuildTotal: build.total,
      })
    }
    const entry = map.get(part.url)
    entry.workloads.add(build.use)
    entry.buildCount += 1
    if (build.total < entry.minBuildTotal) entry.minBuildTotal = build.total
    if (part.date > entry.date) {
      entry.date = part.date
      entry.price = part.price
      entry.stock = part.stock
    }
  }
  return [...map.values()]
    .map((item) => ({ ...item, workloads: [...item.workloads].sort() }))
    .sort((a, b) => b.buildCount - a.buildCount || a.price - b.price)
}

export function summarizeDiscovery(rows = catalog) {
  const ok = rows.filter(valid)
  const dates = ok.flatMap((b) => b.parts.map((p) => p.date)).sort()
  return {
    snapshotDates: { from: dates[0] || null, to: dates.at(-1) || null },
    workloads: buildWorkloads(ok),
    comparisons: buildComparisons(ok),
    hardware: {
      gpu: collectHardware(ok, 'gpu'),
      cpu: collectHardware(ok, 'cpu'),
    },
  }
}
