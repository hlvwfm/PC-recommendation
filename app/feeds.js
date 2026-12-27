import { pathToFileURL } from 'node:url'

const RSS_URL = 'https://vnexpress.net/rss/khoa-hoc-cong-nghe.rss'
const TERMS = [
  'rtx',
  'geforce',
  'radeon',
  'rx ',
  'ryzen',
  'core ultra',
  'intel core',
  'gpu',
  'cpu',
  'ram',
  'ddr5',
  'ssd',
  'nvme',
  'nvidia',
  'amd',
  'card đồ họa',
  'bo mạch chủ',
  'chip',
]

function decodeXml(str) {
  return String(str || '')
    .replace(/^<!\[CDATA\[|\]\]>$/g, '')
    .replace(/<[^>]+>/g, ' ')
    .replace(/&amp;/g, '&')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/\s+/g, ' ')
    .trim()
}

function tag(block, name) {
  const m = block.match(new RegExp('<' + name + '[^>]*>([\\s\\S]*?)</' + name + '>', 'i'))
  return m ? decodeXml(m[1]) : ''
}

export function parseRss(xml) {
  const out = []
  const items = String(xml || '').match(/<item\b[\s\S]*?<\/item>/gi) || []
  for (const block of items) {
    const title = tag(block, 'title')
    const url = tag(block, 'link')
    const pub = tag(block, 'pubDate')
    const parsed = pub ? new Date(pub) : null
    const date = parsed && !Number.isNaN(parsed.getTime()) ? parsed.toISOString().slice(0, 10) : ''
    const summary = tag(block, 'description').slice(0, 220)
    if (title && url.startsWith('https://')) out.push({ title, url, date, summary })
  }
  return out
}

export function filterHardwareItems(items) {
  return items.filter((item) => {
    const hay = (item.title + ' ' + item.summary).toLowerCase()
    return TERMS.some((term) => hay.includes(term))
  })
}

export function toDraftCard(item, checkedDate = new Date().toISOString().slice(0, 10)) {
  const slug = item.title
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 32)
  return {
    id: 'draft-' + (slug || 'news'),
    kind: 'news',
    newsType: 'analysis',
    date: item.date || checkedDate,
    checked: checkedDate,
    source: 'VnExpress (cần đối chiếu nguồn gốc)',
    url: item.url,
    title: item.title,
    who: 'Cần biên tập viên điền',
    text: item.summary || 'Cần tóm tắt tác động đến quyết định mua.',
    needsHumanReview: true,
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const res = await fetch(RSS_URL, {
    headers: { 'User-Agent': 'Mozilla/5.0 (compatible; RapFeedDraft/0.1)' },
  })
  if (!res.ok) throw Error('RSS fetch failed: ' + res.status)
  const drafts = filterHardwareItems(parseRss(await res.text())).map((x) => toDraftCard(x))
  process.stdout.write(JSON.stringify(drafts, null, 2) + '\n')
}
