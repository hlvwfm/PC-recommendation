const money = (value) => value.toLocaleString('vi-VN') + ' ₫'

function el(tag, text = '', className = '') {
  const node = document.createElement(tag)
  node.textContent = text
  node.className = className
  return node
}

function actionBtn(label, prompt, onFill, extraClass = 'try try-sm') {
  const button = el('button', label, extraClass)
  button.type = 'button'
  button.onclick = () => onFill(prompt)
  return button
}

export function renderComparisons(comparisons, snapshotDates, onFill) {
  const strip = el('div', '', 'reconciled-strip')
  const period = snapshotDates?.to ? snapshotDates.to.slice(5, 7) + '/' + snapshotDates.to.slice(0, 4) : ''
  for (const item of comparisons) {
    const card = el('div', '', 'comp-card')
    card.append(el('small', 'Số liệu mẫu · ' + period))
    card.append(el('strong', item.title))
    const nums = el('div', '', 'comp-nums')
    nums.append(
      el('span', money(item.leftTotal) + ' → ' + money(item.rightTotal)),
      el('span', '+' + money(item.delta), 'comp-delta'),
    )
    card.append(nums)
    const list = el('ul')
    for (const h of item.highlights) {
      const sign = h.delta > 0 ? '+' : ''
      list.append(el('li', h.label + ': ' + sign + money(h.delta)))
    }
    card.append(list)
    card.append(actionBtn('Thử mức giá này', item.prompt, onFill))
    strip.append(card)
  }
  return strip
}

export function renderWorkloads(workloads, onFill) {
  const section = el('section')
  section.id = 'workloads'
  section.append(el('h2', 'Khám phá theo nhu cầu'))
  section.append(
    el(
      'p',
      'Khoảng giá tham khảo từ bộ cấu hình mẫu. Chọn một nhóm để điền sẵn câu hỏi có thể chỉnh sửa.',
      'subhead',
    ),
  )
  const grid = el('div', '', 'workloads-grid')
  for (const item of workloads) {
    const button = el('button', '', 'workload-card')
    button.type = 'button'
    button.append(
      el('strong', item.use),
      el('b', money(item.minTotal) + ' – ' + money(item.maxTotal)),
      el('small', 'RAM: ' + item.ramOptions.join(' / ') + ' GB'),
      el('small', item.count + ' cấu hình mẫu'),
    )
    button.onclick = () => onFill(item.starterPrompt)
    grid.append(button)
  }
  section.append(grid)
  return section
}

function renderCompareBar(selected, category, onClear) {
  if (!selected.length) return null
  const bar = el('div', '', 'hw-compare')
  const head = el('div', '', 'top')
  head.append(el('strong', 'So sánh ' + category.toUpperCase() + ' (' + selected.length + '/2)'))
  const clear = el('button', 'Bỏ chọn', 'btn-soft')
  clear.type = 'button'
  clear.onclick = onClear
  head.append(clear)
  bar.append(head)
  if (selected.length === 2) {
    const diff = selected[1].price - selected[0].price
    const sign = diff > 0 ? '+' : ''
    bar.append(
      el(
        'p',
        'Chênh lệch giá bán lẻ: ' +
          sign +
          money(diff) +
          ' (' +
          selected[1].name +
          ' so với ' +
          selected[0].name +
          ')',
      ),
    )
  }
  const grid = el('div', '', 'hw-compare-grid')
  for (const item of selected) {
    const col = el('div')
    const meta = [
      item.shop,
      item.date,
      item.vram ? item.vram + ' GB VRAM' : '',
      item.stock === 'in' ? 'Có hàng lúc ghi nhận' : 'Chưa rõ tồn kho',
    ]
      .filter(Boolean)
      .join(' · ')
    col.append(el('strong', item.name), el('p', money(item.price)), el('small', meta))
    grid.append(col)
  }
  bar.append(grid)
  return bar
}

function buildHwPrompt(item) {
  const millions = Math.ceil(item.minBuildTotal / 1e6)
  const use = item.workloads[0] || 'Gaming AAA'
  return (
    'Mình muốn tìm PC ' +
    use +
    ' tầm ' +
    millions +
    ' triệu (hệ thống sẽ tự chọn cấu hình tương thích trong kho).'
  )
}

function renderHwCard(item, { isPicked, onTogglePick, onFill, onPin, isPinned }) {
  const box = el('div', '', 'hw-card')
  box.dataset.selected = String(isPicked)
  box.append(el('small', item.shop + ' · ' + item.date))
  box.append(el('strong', item.name))
  box.append(el('div', money(item.price), 'hw-price'))
  const tags = [
    item.vram ? item.vram + ' GB VRAM' : null,
    item.buildCount + ' cấu hình',
    item.stock === 'in' ? 'Còn hàng lúc ghi' : 'Chưa rõ tồn kho',
  ]
    .filter(Boolean)
    .join(' · ')
  box.append(el('small', tags), el('small', item.workloads.join(', ')))
  const actions = el('div', '', 'hw-actions')
  const cmpBtn = el('button', isPicked ? 'Đã chọn so sánh' : 'So sánh', 'btn-soft')
  cmpBtn.type = 'button'
  cmpBtn.setAttribute('aria-pressed', String(isPicked))
  cmpBtn.onclick = onTogglePick
  actions.append(cmpBtn)
  if (onPin) {
    const pinned = isPinned ? isPinned(item.variantId) : false
    const pinBtn = el('button', pinned ? 'Đã ghim' : 'Ghim theo dõi', 'btn-soft')
    pinBtn.type = 'button'
    pinBtn.setAttribute('aria-pressed', String(pinned))
    pinBtn.onclick = () => onPin(item)
    actions.append(pinBtn)
  }
  actions.append(actionBtn('Hỏi PC tầm giá này', buildHwPrompt(item), onFill, 'btn-soft'))
  box.append(actions)
  return box
}

function renderHwControls(controls, { hardware, allWorkloads, state, onChange }) {
  controls.replaceChildren()
  const catGroup = el('div', '', 'chip-group')
  for (const c of ['gpu', 'cpu']) {
    const btn = el('button', c.toUpperCase() + ' (' + hardware[c].length + ')', 'chip')
    btn.type = 'button'
    btn.setAttribute('aria-pressed', String(state.category === c))
    btn.onclick = () => onChange({ category: c, picked: [] })
    catGroup.append(btn)
  }
  const useGroup = el('div', '', 'chip-group')
  for (const w of allWorkloads) {
    const btn = el('button', w, 'chip')
    btn.type = 'button'
    btn.setAttribute('aria-pressed', String(state.workload === w))
    btn.onclick = () => onChange({ workload: w })
    useGroup.append(btn)
  }
  controls.append(catGroup, useGroup)
}

export function renderHardware(hardware, { onFill, onPin, isPinned } = {}) {
  const section = el('section')
  section.id = 'hardware'
  section.append(
    el('h2', 'So sánh GPU & CPU trong kho'),
    el(
      'p',
      'Chọn tối đa 2 linh kiện cùng nhóm để đối chiếu giá, VRAM, cửa hàng và ngày ghi nhận.',
      'subhead',
    ),
  )
  const state = { category: 'gpu', workload: 'Tất cả', picked: [] }
  const controls = el('div', '', 'explorer-controls')
  const compareHost = el('div')
  const grid = el('div', '', 'hw-grid')
  section.append(controls, compareHost, grid)
  const allWorkloads = [
    'Tất cả',
    ...new Set([...hardware.gpu, ...hardware.cpu].flatMap((item) => item.workloads)),
  ]
  const update = (patch) => {
    Object.assign(state, patch)
    draw()
  }
  function draw() {
    renderHwControls(controls, { hardware, allWorkloads, state, onChange: update })
    compareHost.replaceChildren()
    const bar = renderCompareBar(state.picked, state.category, () => update({ picked: [] }))
    if (bar) compareHost.append(bar)
    grid.replaceChildren()
    const list = hardware[state.category].filter(
      (item) => state.workload === 'Tất cả' || item.workloads.includes(state.workload),
    )
    for (const item of list) {
      const isPicked = state.picked.some((p) => p.variantId === item.variantId)
      grid.append(
        renderHwCard(item, {
          isPicked,
          onTogglePick: () =>
            update({
              picked: isPicked
                ? state.picked.filter((p) => p.variantId !== item.variantId)
                : [...state.picked.slice(-1), item],
            }),
          onFill,
          onPin: onPin
            ? (target) => {
                onPin(target)
                draw()
              }
            : null,
          isPinned,
        }),
      )
    }
  }
  draw()
  return section
}
