import { amount, changes, stores } from './buyer.js'
import { isPinned, togglePin } from './watchlist.js'
const find = (selector) => document.querySelector(selector)
const money = (value) => value.toLocaleString('vi-VN') + ' ₫'
const parts = {
  gpu: ['gpu', 'Card đồ họa'],
  cpu: ['cpu', 'Bộ xử lý'],
  mainboard: ['circuit-board', 'Bo mạch chủ'],
  ram: ['memory-stick', 'RAM'],
  ssd: ['hard-drive', 'SSD'],
  psu: ['zap', 'Nguồn'],
  case: ['pc-case', 'Vỏ máy'],
  cooler: ['fan', 'Tản nhiệt'],
}
function element(tag, content = '', className = '') {
  const node = document.createElement(tag)
  node.textContent = content
  node.className = className
  return node
}
function icon(name) {
  const node = element('i', '', 'icon-' + name)
  node.setAttribute('aria-hidden', 'true')
  return node
}
function row(part, old) {
  const [symbol, label] = parts[part.category]
  const detail = element('details', '', 'part')
  const head = element('summary')
  const title = element('div')
  title.append(element('small', label), element('strong', part.name))
  head.append(icon(symbol), title, element('b', money(part.price * part.quantity)), icon('chevron-down'))
  const link = element('a', part.shop + ' · ' + part.date)
  link.href = part.url
  link.target = '_blank'
  link.rel = 'noreferrer'
  link.append(icon('arrow-up-right'))
  const info = element('div', '', 'info')
  info.append(
    element('p', part.quantity + ' × ' + part.name),
    link,
    element('small', part.stock === 'in' ? 'Có hàng lúc ghi nhận' : 'Chưa rõ tồn kho'),
  )
  const slug = part.url.split('?')[0].split('/').filter(Boolean).pop() || part.name.toLowerCase()
  const pinItem = { ...part, variantId: part.category + ':' + slug.slice(0, 48) }
  const pinBtn = element(
    'button',
    isPinned(pinItem.variantId) ? 'Đã ghim' : 'Ghim theo dõi',
    'btn-soft pin-btn',
  )
  pinBtn.type = 'button'
  pinBtn.setAttribute('aria-pressed', String(isPinned(pinItem.variantId)))
  pinBtn.onclick = () => {
    const pinned = togglePin(pinItem)
    pinBtn.textContent = pinned ? 'Đã ghim' : 'Ghim theo dõi'
    pinBtn.setAttribute('aria-pressed', String(pinned))
  }
  info.append(pinBtn)
  if (old && old.name !== part.name) info.append(element('p', 'Phương án còn lại dùng ' + old.name))
  detail.append(head, info)
  return detail
}
function risks(build) {
  const warnings = build.checks.map((c) => c.message)
  if (build.status === 'unknown' && !warnings.length) warnings.push('Thiếu dữ liệu tương thích.')
  const unknown = build.parts.filter((p) => p.stock !== 'in').length
  if (unknown) warnings.push('Xác nhận tồn kho của ' + unknown + ' linh kiện với cửa hàng.')
  return warnings
}
function copyHandler(build, input) {
  return async () => {
    const list = [
      'Ráp · ' + input.use + ' · Giá tham khảo ' + money(build.total),
      ...stores(build).flatMap((group) => [
        '',
        group.shop + ' · ' + money(group.total),
        ...group.parts.map(
          (p) =>
            p.quantity +
            ' × ' +
            p.name +
            ' · ' +
            money(amount(p)) +
            ' · ' +
            p.date +
            (p.stock === 'in' ? '' : ' · Chưa rõ tồn kho') +
            ' ' +
            p.url,
        ),
      ]),
      '',
      ...risks(build),
    ].join('\n')
    try {
      await navigator.clipboard.writeText(list)
      find('#feedback').textContent = 'Đã sao chép cấu hình và lưu ý.'
    } catch {
      const manual = find('#manual')
      manual.hidden = false
      manual.value = list
      manual.select()
    }
  }
}
function explain(build, other) {
  if (!other) return 'Chỉ có một lựa chọn trong nhóm cấu hình mẫu phù hợp.'
  const diff = build.total - other.total
  const summary = (diff < 0 ? 'Tiết kiệm ' : 'Thêm ') + money(Math.abs(diff))
  for (const category of ['ssd', 'ram']) {
    const size = (b) => {
      const part = b.parts.find((p) => p.category === category)
      return part.capacity * part.quantity
    }
    if (size(build) && size(other) && size(build) !== size(other)) {
      return (
        summary +
        ' · ' +
        parts[category][1] +
        ' ' +
        size(build) +
        ' GB thay cho ' +
        size(other) +
        ' GB. Mở từng linh kiện để so sánh.'
      )
    }
  }
  return summary + ' · Điểm tham khảo ' + build.score + ' so với ' + other.score + ' của phương án còn lại.'
}
function comparison(build, other) {
  const rows = changes(build, other)
  const details = element('details', '', 'compare')
  const summary = element('summary', 'So sánh ' + rows.length + ' linh kiện thay đổi')
  summary.append(icon('chevron-down'))
  details.append(summary)
  const headings = element('div', '', 'pair')
  headings.append(element('b', 'Đang chọn'), element('b', 'Phương án còn lại'))
  details.append(headings)
  for (const { part, other: alt, delta } of rows) {
    const title = element('div', parts[part.category][1], 'delta')
    title.append(element('b', (delta > 0 ? '+' : '') + money(delta)))
    const pair = element('div', '', 'pair')
    for (const item of [part, alt]) {
      const name = element('p', item.quantity + ' × ' + item.name)
      name.append(element('small', money(amount(item))))
      pair.append(name)
    }
    details.append(title, pair)
  }
  return details
}
function shoppingList(build, other) {
  const container = element('div')
  const heading = element('h3', 'Linh kiện')
  const toggle = element('button', '', 'groupToggle')
  const list = element('div')
  const groups = stores(build)
  function addRow(part) {
    list.append(
      row(
        part,
        other?.parts.find((p) => p.category === part.category),
      ),
    )
  }
  function show(grouped) {
    list.replaceChildren()
    toggle.setAttribute('aria-pressed', String(grouped))
    toggle.textContent = grouped ? 'Theo linh kiện' : 'Theo cửa hàng (' + groups.length + ')'
    toggle.onclick = () => show(!grouped)
    if (grouped) {
      for (const group of groups) {
        const title = element('div', group.shop, 'delta store')
        title.append(element('b', money(group.total)))
        list.append(title)
        group.parts.forEach(addRow)
      }
    } else {
      for (const category of Object.keys(parts)) addRow(build.parts.find((p) => p.category === category))
    }
  }
  heading.append(toggle)
  container.append(heading, list)
  show(false)
  return container
}
function render(input, options, index = 0, minimum = null) {
  const result = find('#result')
  result.replaceChildren()
  find('#manual').hidden = true
  find('#copy').hidden = !options.length
  find('#summary').textContent = input.use + ' · ' + money(input.budget)
  find('pre').textContent = JSON.stringify(input, null, 2)
  if (!options.length) {
    result.append(element('h2', 'Chưa có cấu hình phù hợp'))
    if (minimum > input.budget) {
      result.append(
        element(
          'p',
          'Trong dữ liệu mẫu, cấu hình rẻ nhất cùng nhu cầu và mức RAM cao hơn ngân sách ' +
            money(minimum - input.budget) +
            '.',
          'advice',
        ),
      )
      const retry = element('button', 'Xem cấu hình ở mức ' + money(minimum), 'groupToggle')
      retry.onclick = () => ask({ ...input, budget: minimum })
      result.append(retry)
    } else {
      result.append(
        element(
          'p',
          'Chưa có mẫu cho ' +
            input.use +
            ' với mức RAM yêu cầu (' +
            input.ram +
            ' GB). Hãy thử điều chỉnh nhu cầu hoặc mức RAM.',
          'advice',
        ),
      )
    }
    return
  }
  const build = options[index]
  const other = options[1 - index]
  const tabs = element('div', '', 'tabs')
  options.forEach((option, i) => {
    const text =
      other && option.total === Math.max(...options.map((b) => b.total)) ? 'Hiệu năng' : 'Tiết kiệm'
    const button = element('button', options.length === 1 ? 'Cấu hình đề xuất' : text)
    button.setAttribute('aria-pressed', String(index === i))
    button.onclick = () => render(input, options, i)
    tabs.append(button)
  })
  if (other) result.append(tabs)
  const price = element('div', '', 'price')
  price.append(element('h2', money(build.total)), element('span', 'Dư ' + money(input.budget - build.total)))
  result.append(price)
  result.append(element('p', explain(build, other), 'advice'))
  if (other) result.append(comparison(build, other))
  const warnings = risks(build)
  if (warnings.length) {
    const checks = element('details', '', 'checks')
    const heading = element('summary', 'Cần xác minh trước khi mua · ' + warnings.length + ' lưu ý')
    heading.prepend(icon('circle-alert'))
    heading.append(icon('chevron-down'))
    checks.append(heading, ...warnings.map((w) => element('p', w)))
    result.append(checks)
  }
  result.append(shoppingList(build, other))
  find('#copy').onclick = copyHandler(build, input)
}
let savedScroll = 0
async function ask(body) {
  const status = find('#feedback')
  const sheet = find('.sheet')
  status.textContent = body.query ? 'Đang đọc yêu cầu qua OpenCode…' : 'Đang chọn cấu hình…'
  const buttons = document.querySelectorAll('.brief button, .sheet button')
  buttons.forEach((button) => (button.disabled = true))
  try {
    const response = await fetch('/search', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
    if (!response.ok) throw Error()
    const data = await response.json()
    status.textContent = data.question || ''
    if (!data.question) {
      if (sheet.hidden) savedScroll = window.scrollY
      render(data.input, data.options, 0, data.minimum)
      sheet.hidden = false
      sheet.focus({ preventScroll: true })
      sheet.scrollIntoView({ block: 'start' })
    } else if (!sheet.hidden) status.textContent += ' Kết quả trước vẫn đang hiển thị.'
  } catch {
    status.textContent = 'Chưa xử lý được yêu cầu. Thử lại hoặc chọn mẫu bên trên.'
  } finally {
    buttons.forEach((button) => (button.disabled = false))
  }
}
const resetLink = find('header .reset')
if (resetLink) {
  resetLink.onclick = (event) => {
    event.preventDefault()
    find('.sheet').hidden = true
    find('#feedback').textContent = ''
    window.scrollTo({ top: savedScroll, behavior: 'instant' })
  }
}
const field = find('textarea')
find('form').onsubmit = (event) => {
  event.preventDefault()
  if (field.value.trim()) ask({ query: field.value.trim() })
}
const examples = [
  ['Game AAA', 'Gaming AAA', 20],
  ['Valorant', 'Gaming eSports', 15],
  ['Dựng phim', 'Dựng phim', 30],
]
function example([label, use, millions]) {
  field.value = 'Mình muốn ráp PC ' + label + ', ngân sách ' + millions + ' triệu.'
  ask({ use, budget: millions * 1e6, ram: 0, priority: 'value' })
}
for (const item of examples) {
  const button = element('button', item[0] + ' · ' + item[2] + 'tr')
  button.onclick = () => example(item)
  find('#examples').append(button)
}
