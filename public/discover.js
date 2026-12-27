import { current, stories } from './editorial.js'
const root = document.querySelector('#discover')
const nav = document.querySelector('#explore')
const dialog = document.querySelector('dialog')
const field = document.querySelector('form textarea')
const entries = current(stories)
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
    const message = node('p', 'Thay câu hỏi bạn đang viết bằng gợi ý này?')
    const cancel = node('button', 'Giữ câu hiện tại')
    cancel.onclick = () => dialog.close()
    const replace = node('button', 'Thay câu hỏi', 'try')
    replace.onclick = () => {
      field.value = ''
      fill(prompt)
    }
    dialog.replaceChildren(message, node('blockquote', prompt), cancel, replace)
    dialog.showModal()
    return
  }
  field.value = prompt
  field.focus({ preventScroll: true })
  field.scrollIntoView({ block: 'center' })
}
function action(label, prompt) {
  const button = node('button', label, 'try')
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
    const date = node('small', item.date.split('-').reverse().join('/'))
    date.append(source(item))
    article.append(date, node('h3', item.title), node('p', item.text))
    block.append(article)
  }
  return block
}
const features = entries.filter((s) => s.kind === 'guide')
const trend = entries.find((s) => s.kind === 'survey')
const updates = entries.filter((s) => s.kind === 'news')
if (features.length) root.append(guides(features))
if (trend) root.append(survey(trend))
if (updates.length) root.append(news(updates))
if (entries.length) {
  const jump = node('a', 'Khám phá')
  jump.href = '#discover'
  jump.append(node('i', '', 'icon-arrow-down'))
  jump.className = 'jump'
  nav.append(jump)
  root.hidden = false
  nav.hidden = false
}
