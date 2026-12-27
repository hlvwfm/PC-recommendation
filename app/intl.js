import { readFile, writeFile } from 'node:fs/promises'
import { pathToFileURL } from 'node:url'

const DISCLAIMER =
  'Giá tham khảo tại Mỹ (USD) · Chưa gồm thuế, vận chuyển & bảo hành tại VN · Không dùng để tính cấu hình VN'

export function parseGpuIdentity(name, vramHint = null) {
  const text = String(name || '')
  const brand = /radeon|\brx\s*\d/i.test(text)
    ? 'AMD'
    : /geforce|\brtx\b|\bgtx\b|\bgt\s*\d/i.test(text)
      ? 'NVIDIA'
      : null
  const chipMatch = text.match(
    /\b(RTX\s*\d{4}(?:\s*(?:TI\s*SUPER|SUPER|TI))?|GTX\s*\d{4}(?:\s*(?:SUPER|TI))?|GT\s*\d{3,4}|RX\s*\d{3,4}(?:\s*(?:XTX|XT|GRE))?)\b/i,
  )
  const chip = chipMatch
    ? chipMatch[1]
        .replace(/\s+/g, ' ')
        .toUpperCase()
        .replace(/^(RTX|GTX|GT|RX)\s*(\d)/, '$1 $2')
    : null
  const vramMatch = text.match(/\b(\d{1,2})\s*G(?:B|D\d)?\b/i)
  const vramGb = Number(vramHint) > 0 ? Number(vramHint) : vramMatch ? Number(vramMatch[1]) : null
  const paren = [...text.matchAll(/\(([^)]{5,36})\)/g)].map((m) => m[1].trim())
  const skuMatch = text.match(/\b((?:GV|PH|RX|DUAL|TUF|STRIX)-[A-Z0-9-]+|\d{2}[A-Z]{2,}[A-Z0-9]{4,})\b/i)
  const mpn =
    paren.find((p) => /[A-Z0-9-]{6,}/i.test(p) && !/^up to/i.test(p)) || (skuMatch ? skuMatch[1] : null)
  return { brand, chip, vramGb, mpn: mpn ? mpn.toUpperCase() : null }
}

function normMpn(value) {
  return String(value || '')
    .toUpperCase()
    .replace(/[^A-Z0-9]/g, '')
}

export function matchInternationalSku(vnItem, usOffer) {
  if (!usOffer || usOffer.market !== 'US' || usOffer.currency !== 'USD')
    return { matched: false, reason: 'invalid_market_or_currency' }
  if (!(usOffer.price > 0) || !/^\d{4}-\d{2}-\d{2}$/.test(String(usOffer.date || '')))
    return { matched: false, reason: 'invalid_price_or_date' }
  if (!String(usOffer.url || '').startsWith('https://') || !usOffer.disclaimer)
    return { matched: false, reason: 'missing_url_or_disclaimer' }
  const left = vnItem.identity || parseGpuIdentity(vnItem.name, vnItem.vram)
  const right = parseGpuIdentity(usOffer.name, usOffer.vramGb)
  if (!left.chip || !right.chip || left.chip !== right.chip)
    return { matched: false, reason: 'chip_mismatch' }
  if (!left.vramGb || !right.vramGb || left.vramGb !== right.vramGb)
    return { matched: false, reason: 'vram_mismatch' }
  const mpnMatch = Boolean(left.mpn && usOffer.mpn && normMpn(left.mpn) === normMpn(usOffer.mpn))
  return {
    matched: true,
    method: mpnMatch ? 'mpn' : 'model_vram',
    vnVariantId: vnItem.variantId,
    chip: left.chip,
    vramGb: left.vramGb,
    usOffer,
  }
}

export function evaluateIntlGate(targetSkus = [], matchedPairs = []) {
  const totalCount = targetSkus.length
  const requiredCount = Math.ceil(totalCount * 0.8)
  const uniqueMatches = []
  const seen = new Set()
  for (const m of matchedPairs) {
    if (m && m.matched && !seen.has(m.vnVariantId) && m.usOffer?.currency === 'USD') {
      seen.add(m.vnVariantId)
      uniqueMatches.push(m)
    }
  }
  const enabled = totalCount >= 10 && uniqueMatches.length >= requiredCount
  return {
    enabled,
    matchedCount: uniqueMatches.length,
    requiredCount,
    totalCount,
    currency: 'USD',
    market: 'US',
    disclaimer: DISCLAIMER,
    items: enabled ? uniqueMatches : [],
    reason: enabled ? 'ok' : totalCount < 10 ? 'insufficient_pilot_skus' : 'below_match_gate',
  }
}

async function runProbe() {
  const pilot = JSON.parse(await readFile(new URL('../data/intl-gpu-pilot.json', import.meta.url), 'utf8'))
  const checkedAt = new Date().toISOString().slice(0, 10)
  const key = process.env.BESTBUY_API_KEY
  if (!key) {
    const out = { checkedAt, status: 'unconfigured', source: 'Best Buy Products API', matches: [] }
    await writeFile(new URL('../data/intl-us-ref.json', import.meta.url), JSON.stringify(out, null, 2) + '\n')
    console.log('Chưa cấu hình BESTBUY_API_KEY — giữ mục tham khảo Mỹ ở trạng thái ẩn (offline)')
    return
  }
  const matches = []
  for (const sku of pilot) {
    const q = encodeURIComponent(sku.identity.chip + ' ' + sku.identity.vramGb + 'GB')
    const api = `https://api.bestbuy.com/v1/products((search=${q})&categoryPath.id=abcat0507002)?apiKey=${encodeURIComponent(key)}&format=json&pageSize=3&show=name,salePrice,url,manufacturerPartNumber`
    try {
      const res = await fetch(api)
      if (!res.ok) continue
      const data = await res.json()
      for (const p of data.products || []) {
        const offer = {
          market: 'US',
          currency: 'USD',
          name: p.name,
          mpn: p.manufacturerPartNumber || null,
          price: Number(p.salePrice),
          date: checkedAt,
          url: p.url,
          disclaimer: DISCLAIMER,
        }
        const m = matchInternationalSku(sku, offer)
        if (m.matched) {
          matches.push(m)
          break
        }
      }
    } catch {
      continue
    }
    await new Promise((r) => setTimeout(r, 800))
  }
  const gate = evaluateIntlGate(pilot, matches)
  const out = {
    checkedAt,
    status: gate.enabled ? 'enabled' : 'gated',
    source: 'Best Buy Products API',
    matches,
  }
  await writeFile(new URL('../data/intl-us-ref.json', import.meta.url), JSON.stringify(out, null, 2) + '\n')
  console.log('US probe matched:', gate.matchedCount, '/', gate.totalCount, 'enabled:', gate.enabled)
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) await runProbe()
