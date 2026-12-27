import { current, fallbackGuide, stories } from './editorial.js'
import { renderComparisons, renderHardware, renderWorkloads } from './explorer.js'
import { isPinned, loadPins, reconcilePins, togglePin } from './watchlist.js'

const root = document.querySelector('#discover')
const nav = document.querySelector('#explore')
const dialog = document.querySelector('dialog')
const field = document.querySelector('form textarea')
const entries = current(stories)
const newsLabels = { announcement: 'Công bố hãng', analysis: 'Phân tích', review: 'Đánh giá' }
const money = (value) => value.toLocaleString('vi-VN') + ' ₫'
let latestMap = {}
let watchHost = null
let guidesBlock = null

function node(tag, text = '', className = '') {
  const el = document.createElement(tag)
  el.textContent = text
  el.className = className
  return el
}
function section(id, label) {
  const link = node('a', label)
  link.href = '#' + id
  nav.append(link)
  const block = node('section')
  block.id = id
  block.append(node('h2', label))
  return block
}
function source(item) {
  const link = node('a', item.source)
  link.href = item.url
  link.target = '_blank'
  link.rel = 'noreferrer'
  link.append(node('i', '', 'icon-arrow-up-right'))
  return link
}
function fill(prompt) {
  if (dialog.open) dialog.close()
  if (field.value.trim() && field.value.trim() !== prompt) {
    const cancel = node('button', 'Giữ câu hiện tại')
    cancel.onclick = () => dialog.close()
    const replace = node('button', 'Thay câu hỏi', 'try')
    replace.onclick = () => {
      field.value = ''
      fill(prompt)
    }
    dialog.replaceChildren(
      node('p', 'Thay câu hỏi bạn đang viết bằng gợi ý này?'),
      node('blockquote', prompt),
      cancel,
      replace,
    )
    dialog.showModal()
    return
  }
  field.value = prompt
  field.focus({ preventScroll: true })
  field.scrollIntoView({ block: 'center' })
}
function action(label, prompt, extraClass = 'try') {
  const button = node('button', label, extraClass)
  button.append(node('i', '', 'icon-arrow-up-right'))
  button.onclick = () => fill(prompt)
  return button
}
function read(item) {
  const close = node('button', '', 'close')
  close.setAttribute('aria-label', 'Đóng')
  close.append(node('i', '', 'icon-x'))
  close.onclick = () => dialog.close()
  dialog.replaceChildren(
    close,
    node('small', item.tag),
    node('h2', item.title),
    node('p', item.text),
    source(item),
    action('Thử với ngân sách của tôi', item.prompt),
  )
  dialog.showModal()
}
function guides(items) {
  const block = section('guides', 'Góc chọn PC')
  const cards = node('div', '', 'cards')
  for (const item of items) {
    const button = node('button', '', 'story')
    const image = node('img')
    image.src = '/' + item.image + '.webp'
    image.alt = ''
    image.loading = 'lazy'
    button.append(
      image,
      node('small', item.tag),
      node('strong', item.title),
      node('i', '', 'icon-arrow-up-right'),
    )
    button.onclick = () => read(item)
    cards.append(button)
  }
  block.append(cards)
  return block
}
function survey(item) {
  const block = section('trend', 'Xu hướng')
  const panel = node('div', '', 'panel')
  if (!item) {
    panel.append(
      node('small', 'HƯỚNG DẪN CƠ BẢN'),
      node('h3', fallbackGuide.title),
      node('p', fallbackGuide.text),
    )
    for (const row of fallbackGuide.items) {
      const box = node('div', '', 'fallback-row')
      box.append(
        node('strong', row.label),
        node('p', row.detail),
        action(row.actionLabel, row.prompt, 'try try-sm'),
      )
      panel.append(box)
    }
    panel.append(source(fallbackGuide))
    block.append(panel)
    return block
  }
  panel.append(
    node('small', 'STEAM · ' + item.date.slice(5, 7) + '/' + item.date.slice(0, 4)),
    node('h3', item.title),
  )
  for (const row of item.rows) {
    const line = node('div', '', 'bar')
    const meter = node('progress')
    meter.max = 100
    meter.value = row.share
    meter.setAttribute('aria-label', row.size + ' GB RAM')
    line.append(
      node('b', row.size + ' GB'),
      meter,
      node('b', row.share.toLocaleString('vi-VN') + '%'),
      node('span', (row.change > 0 ? '+' : '') + row.change.toLocaleString('vi-VN')),
    )
    panel.append(line)
  }
  panel.append(node('p', item.text), source(item))
  const actions = node('div', '', 'choices')
  for (const { size } of item.rows)
    actions.append(
      action(
        'Thử ' + size + ' GB',
        'Mình muốn PC chơi game AAA, ngân sách 20 triệu, RAM tối thiểu ' + size + ' GB.',
      ),
    )
  panel.append(actions)
  block.append(panel)
  return block
}
function news(items) {
  const block = section('news', 'Điểm tin')
  for (const item of items) {
    const article = node('article')
    const meta = node('small', '', 'news-meta')
    meta.append(
      node('span', newsLabels[item.newsType] || item.newsType, 'badge badge-' + item.newsType),
      node('span', 'Đăng ' + item.date.split('-').reverse().join('/')),
      node('span', 'Kiểm tra ' + item.checked.split('-').reverse().join('/')),
      source(item),
    )
    article.append(
      meta,
      node('h3', item.title),
      node('p', 'Ảnh hưởng: ' + item.who, 'who'),
      node('p', item.text),
    )
    if (item.prompt)
      article.append(action(item.actionLabel || 'Thử với nhu cầu của tôi', item.prompt, 'try try-sm'))
    block.append(article)
  }
  return block
}
function drawWatchlist() {
  if (watchHost) watchHost.remove()
  const pins = reconcilePins(loadPins(), latestMap)
  if (!pins.length) return
  watchHost = node('section')
  watchHost.id = 'watchlist'
  watchHost.append(node('h2', 'Linh kiện đã ghim trên máy này'))
  const grid = node('div', '', 'watch-grid')
  for (const pin of pins) {
    const card = node('div', '', 'watch-card')
    const statusText =
      pin.status === 'down'
        ? 'Giảm ' + money(Math.abs(pin.diff))
        : pin.status === 'up'
          ? 'Tăng ' + money(pin.diff)
          : pin.status === 'unchanged'
            ? 'Chưa đổi giá'
            : 'Chưa có báo giá mới'
    const cls = pin.status === 'down' ? 'delta-down' : pin.status === 'up' ? 'delta-up' : ''
    card.append(
      node('small', pin.shop + ' · Ghim ' + pin.pinnedDate),
      node('strong', pin.name),
      node('span', 'Lúc ghim: ' + money(pin.pinnedPrice)),
      node('span', statusText + (pin.currentDate ? ' (' + pin.currentDate + ')' : ''), cls),
    )
    const link = node('a', 'Mở trang cửa hàng')
    link.href = pin.url
    link.target = '_blank'
    link.rel = 'noreferrer'
    const rm = node('button', 'Bỏ ghim', 'btn-soft')
    rm.type = 'button'
    rm.onclick = () => {
      togglePin(pin)
      drawWatchlist()
    }
    const row = node('div', '', 'hw-actions')
    row.append(link, rm)
    card.append(row)
    grid.append(card)
  }
  watchHost.append(grid)
  root.append(watchHost)
}
function renderVnMarket(vn) {
  if (!vn || (!vn.eligibleMovements?.length && !vn.trackedCount)) return
  const block = node('section')
  block.id = 'market'
  block.append(node('h2', 'Biến động giá tại Việt Nam'))
  if (!vn.eligibleMovements.length) {
    const note = node(
      'p',
      'Đang thu thập giá thực (' +
        vn.observedDays +
        '/' +
        vn.targetDays +
        ' ngày · ' +
        vn.trackedCount +
        ' mã · nguồn tham chiếu ' +
        vn.shops.join(', ') +
        ') — biến động chỉ hiện khi đủ 2 tuần dữ liệu còn hàng.',
      'market-note',
    )
    block.append(note)
  } else {
    const grid = node('div', '', 'market-grid')
    for (const m of vn.eligibleMovements) {
      const card = node('div', '', 'market-card')
      const sign = m.delta > 0 ? '+' : ''
      const cls = m.delta < 0 ? 'delta-down' : m.delta > 0 ? 'delta-up' : ''
      card.append(
        node('small', m.scopeLabel + ' · ' + m.daysPrevious + '/7 vs ' + m.daysCurrent + '/7 ngày'),
        node('strong', m.name),
        node('span', money(m.medianPrevious) + ' → ' + money(m.medianCurrent)),
        node('span', sign + money(m.delta) + ' (' + sign + m.deltaPct + '%)', cls),
      )
      grid.append(card)
    }
    block.append(grid)
  }
  guidesBlock.after(block)
}
function renderIntlMarket(us) {
  if (!us || !us.enabled || !us.items?.length) return
  const block = node('section')
  block.id = 'intl'
  const box = node('div', '', 'intl-box')
  box.append(node('h2', 'Tham khảo GPU tại Mỹ · USD'), node('p', us.disclaimer, 'subhead'))
  const grid = node('div', '', 'market-grid')
  for (const m of us.items) {
    const card = node('div', '', 'market-card')
    const link = node('a', 'Xem tại Mỹ (USD)')
    link.href = m.usOffer.url
    link.target = '_blank'
    link.rel = 'noreferrer'
    card.append(
      node('small', m.chip + ' · ' + m.vramGb + ' GB · ' + m.usOffer.date),
      node('strong', m.usOffer.name),
      node('b', '$' + m.usOffer.price.toLocaleString('en-US') + ' USD'),
      link,
    )
    grid.append(card)
  }
  box.append(grid)
  block.append(box)
  root.append(block)
}

const features = entries.filter((s) => s.kind === 'guide')
const trend = entries.find((s) => s.kind === 'survey')
const updates = entries.filter((s) => s.kind === 'news')
guidesBlock = features.length ? guides(features) : section('guides', 'Góc chọn PC')
if (features.length) root.append(guidesBlock)
root.append(survey(trend))
if (updates.length) root.append(news(updates))

const jump = node('a', 'Khám phá')
jump.href = '#discover'
jump.append(node('i', '', 'icon-arrow-down'))
jump.className = 'jump'
nav.append(jump)
root.hidden = false
nav.hidden = false

const onPin = (item) => {
  togglePin(item)
  drawWatchlist()
}
Promise.all([
  fetch('/api/discovery')
    .then((r) => (r.ok ? r.json() : null))
    .catch(() => null),
  fetch('/api/market')
    .then((r) => (r.ok ? r.json() : null))
    .catch(() => null),
]).then(([data, market]) => {
  if (market?.vn?.latestByVariant) Object.assign(latestMap, market.vn.latestByVariant)
  if (data?.hardware) {
    for (const item of [...(data.hardware.gpu || []), ...(data.hardware.cpu || [])]) {
      if (!latestMap[item.variantId]) latestMap[item.variantId] = item
    }
  }
  if (data?.comparisons?.length) {
    if (!root.contains(guidesBlock)) root.prepend(guidesBlock)
    guidesBlock.append(renderComparisons(data.comparisons, data.snapshotDates, fill))
  }
  if (market?.vn) renderVnMarket(market.vn)
  if (market?.us?.enabled) renderIntlMarket(market.us)
  if (data?.workloads?.length) {
    const link = node('a', 'Theo nhu cầu')
    link.href = '#workloads'
    nav.insertBefore(link, jump)
    guidesBlock.after(renderWorkloads(data.workloads, fill))
  }
  if (data?.hardware?.gpu?.length || data?.hardware?.cpu?.length) {
    const link = node('a', 'Kho GPU/CPU')
    link.href = '#hardware'
    nav.insertBefore(link, jump)
    root.append(renderHardware(data.hardware, { onFill: fill, onPin, isPinned }))
  }
  drawWatchlist()
})
