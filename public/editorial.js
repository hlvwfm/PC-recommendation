export const stories = [
  {
    id: 'gaming',
    kind: 'guide',
    date: '2026-12-27',
    checked: '2026-12-27',
    source: 'Báo giá mẫu · 04/2026',
    url: 'https://github.com/hlvwfm/PC-recommendation/blob/5d9c636/builds.json',
    image: 'graphics-card',
    tag: 'Gaming AAA',
    title: 'Có 20 triệu, nên chi hết hay giữ lại 5 triệu?',
    text: 'Hai cấu hình mẫu cùng dùng GPU RTX 4070 SUPER. Bản 14.998.000 ₫ có SSD 256 GB. Bản 19.018.000 ₫ tăng lên 2.048 GB và đổi cả CPU. Riêng ổ lưu trữ chiếm 2.200.000 ₫ trong khoản chênh 4.020.000 ₫. Nếu thường xuyên cài nhiều game lớn, hãy so dung lượng trước khi quyết định.',
    prompt: 'Mình chơi game AAA, ngân sách tối đa 20 triệu, ưu tiên tiết kiệm.',
  },
  {
    id: 'valorant',
    kind: 'guide',
    date: '2026-12-27',
    checked: '2026-12-27',
    source: 'Riot Games',
    url: 'https://playvalorant.com/en-us/specs/',
    image: 'silicon-closeup',
    tag: 'Valorant',
    title: 'Chơi Valorant, nên nhắm 60 hay 144 FPS?',
    text: 'Riot chia cấu hình tham khảo theo các mốc 30, 60 và 144+ FPS. Hãy kiểm tra tần số quét màn hình và đối chiếu cả CPU lẫn GPU với bảng của Riot. Ráp so sánh chi phí máy, chưa đo FPS cho từng cấu hình.',
    prompt: 'Mình muốn ráp máy chơi Valorant với ngân sách 15 triệu, ưu tiên hiệu năng.',
  },
  {
    id: 'editing',
    kind: 'guide',
    date: '2026-12-27',
    checked: '2026-12-27',
    source: 'Puget Systems',
    url: 'https://www.pugetsystems.com/solutions/video-editing-workstations/adobe-premiere-pro/hardware-recommendations/',
    image: 'catalog-hardware',
    tag: 'Dựng phim',
    title: 'Dựng video có nên dồn tiền vào card đồ họa?',
    text: 'Với Premiere Pro, khả năng giải mã còn phụ thuộc codec và độ sâu màu của video. Nếu thường mở nhiều ứng dụng khi dựng, hãy thử giữ mức RAM tối thiểu 32 GB rồi xem ngân sách còn lại dành cho GPU và SSD. Kiểm tra hỗ trợ codec riêng theo thiết bị.',
    prompt: 'Mình cần PC dựng phim với ít nhất 32 GB RAM trong 30 triệu.',
  },
  {
    id: 'memory',
    kind: 'survey',
    date: '2026-11-30',
    checked: '2026-12-27',
    source: 'Steam Hardware Survey',
    url: 'https://store.steampowered.com/hwsurvey/',
    title: '16 GB hay 32 GB RAM?',
    text: 'Tỷ lệ máy tham gia khảo sát Steam tự nguyện trên toàn cầu. Mức thay đổi tính bằng điểm phần trăm so với tháng trước.',
    rows: [
      { size: 16, share: 41.39, change: -0.03 },
      { size: 32, share: 37.38, change: 0.32 },
    ],
  },
  {
    id: 'ssd',
    kind: 'news',
    newsType: 'analysis',
    date: '2026-12-23',
    checked: '2026-12-27',
    source: 'Tom’s Hardware',
    url: 'https://www.tomshardware.com/pc-components/ddr5/trendforce-forecasts-mild-nand-flash-oversupply-and-improving-dram-supply-in-2027-stricter-us-government-rules-against-remote-ai-gpu-access-from-china-squeeze-cloud-service-provider-revenues-tightening-spending-plans',
    title: 'Nguồn cung bộ nhớ năm 2027 có thể bớt căng',
    who: 'Người sắp mua hoặc nâng cấp SSD và RAM',
    text: 'TrendForce dự báo nguồn cung DRAM cải thiện và NAND có thể dư nhẹ. Nếu định nâng SSD, hãy so giá đúng mã tại cửa hàng. Dự báo toàn cầu chưa cho biết giá bán lẻ tại Việt Nam.',
    actionLabel: 'Thử cấu hình RAM 32 GB',
    prompt: 'Mình chơi game AAA, ngân sách 20 triệu, ưu tiên RAM tối thiểu 32 GB.',
  },
  {
    id: 'amd',
    kind: 'news',
    newsType: 'announcement',
    date: '2026-12-15',
    checked: '2026-12-27',
    source: 'AMD Newsroom',
    url: 'https://newsroom.amd.com/news/amd-hyperloom-expands-to-select-radeon-gpus-and-ryzen-ai-max/',
    title: 'AMD mở rộng Hyperloom cho một số GPU Radeon',
    who: 'Người quan tâm chạy AI cục bộ trên GPU AMD',
    text: 'AMD bổ sung hỗ trợ tối ưu suy luận AI cho một số card Radeon PRO và Ryzen AI Max+ 395. Nếu định chạy mô hình tại nhà, hãy đối chiếu đúng mã phần cứng và phần mềm trước khi mua.',
    actionLabel: 'Thử PC lập trình 25 triệu',
    prompt: 'Mình cần PC lập trình, ngân sách 25 triệu, RAM tối thiểu 32 GB.',
  },
]
export const fallbackGuide = {
  id: 'spec-guide',
  source: 'Hướng dẫn đọc thông số · Ráp',
  url: 'https://www.pugetsystems.com/solutions/video-editing-workstations/adobe-premiere-pro/hardware-recommendations/',
  title: 'Cách đọc nhanh 3 thông số trước khi chọn máy',
  text: 'Khảo sát tháng hiện chưa có dữ liệu mới. Dùng ba mốc dưới đây làm điểm xuất phát rồi đối chiếu với đúng phần mềm hoặc game bạn dùng.',
  items: [
    {
      label: 'RAM 16 GB / 32 GB',
      detail: '16 GB đủ cho văn phòng và eSports cơ bản. 32 GB phù hợp hơn khi dựng video hoặc mở nhiều tab.',
      actionLabel: 'Thử RAM 32 GB',
      prompt: 'Mình chơi game AAA, ngân sách 20 triệu, RAM tối thiểu 32 GB.',
    },
    {
      label: 'VRAM 8 GB / 12+ GB',
      detail: 'Game AAA hiện đại và tác vụ dựng phim thường ưu tiên VRAM lớn hơn thay vì chỉ nhìn tên dòng.',
      actionLabel: 'Thử Gaming AAA',
      prompt: 'Mình chơi game AAA, ngân sách 25 triệu, ưu tiên hiệu năng.',
    },
    {
      label: 'SSD NVMe 500 GB / 1–2 TB',
      detail: 'Ổ 256 GB nhanh đầy khi cài Windows và vài game nặng. Cân nhắc phần chênh chi phí để nâng sớm.',
      actionLabel: 'Thử tiết kiệm',
      prompt: 'Mình chơi game AAA, ngân sách 20 triệu, ưu tiên tiết kiệm.',
    },
  ],
}
export const checked = '2026-12-27'
export function current(items, day = new Date().toISOString().slice(0, 10)) {
  const days = { guide: 90, news: 14, survey: 60 }
  return items.filter((item) => {
    const age = (Date.parse(day) - Date.parse(item.date)) / 86400000
    return age >= 0 && age < days[item.kind]
  })
}
function isIsoDate(value) {
  return (
    typeof value === 'string' &&
    /^\d{4}-\d{2}-\d{2}$/.test(value) &&
    !Number.isNaN(Date.parse(value)) &&
    new Date(value).toISOString().slice(0, 10) === value
  )
}
function assertItemValid(item, { checkedDate, movements, intentSchema }) {
  if (!item.source || !item.text || !item.title) throw Error('Missing editorial text: ' + item.id)
  if (!['guide', 'news', 'survey'].includes(item.kind)) throw Error('Invalid kind: ' + item.id)
  if (!isIsoDate(item.date) || !isIsoDate(item.checked)) throw Error('Invalid date: ' + item.id)
  if (item.date > item.checked || item.checked > checkedDate) throw Error('Date order error: ' + item.id)
  if (new URL(item.url).protocol !== 'https:') throw Error('Unsafe URL: ' + item.id)
  if (
    item.prompt !== undefined &&
    (typeof item.prompt !== 'string' || !item.prompt.trim() || item.prompt.length > 300)
  )
    throw Error('Invalid prompt: ' + item.id)
  if (item.intent !== undefined && intentSchema) intentSchema.parse(item.intent)
  if (item.kind === 'guide' && (!item.image || /(\$|USD\b)/i.test(item.title + ' ' + item.text)))
    throw Error('Invalid guide fields or mixed currency: ' + item.id)
  if (item.kind === 'news') {
    if (!['announcement', 'analysis', 'review'].includes(item.newsType) || !item.who)
      throw Error('Invalid news metadata: ' + item.id)
  }
  if (item.kind === 'survey') {
    for (const row of item.rows || []) {
      if (!(row.share > 0 && row.share <= 100 && Number.isFinite(row.change)))
        throw Error('Invalid survey row: ' + item.id)
    }
  }
  if (item.discountClaim === true) {
    const ok = movements.some(
      (m) => m.eligible === true && m.canLabelDiscount === true && m.variantId === item.variantId,
    )
    if (!ok) throw Error('Unverified discount claim: ' + item.id)
  }
}
export function validateStories(items, { checkedDate = checked, movements = [], intentSchema } = {}) {
  const ids = new Set()
  for (const item of items) {
    if (!item.id || ids.has(item.id)) throw Error('Duplicate or missing id: ' + item.id)
    ids.add(item.id)
    assertItemValid(item, { checkedDate, movements, intentSchema })
  }
  return true
}
