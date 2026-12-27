export const stories = [
  {
    id: 'gaming',
    kind: 'guide',
    date: '2026-12-27',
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
    date: '2026-12-23',
    source: 'Tom’s Hardware',
    url: 'https://www.tomshardware.com/pc-components/ddr5/trendforce-forecasts-mild-nand-flash-oversupply-and-improving-dram-supply-in-2027-stricter-us-government-rules-against-remote-ai-gpu-access-from-china-squeeze-cloud-service-provider-revenues-tightening-spending-plans',
    title: 'Nguồn cung bộ nhớ năm 2027 có thể bớt căng',
    text: 'TrendForce dự báo nguồn cung DRAM cải thiện và NAND có thể dư nhẹ. Nếu định nâng SSD, hãy so giá đúng mã tại cửa hàng. Dự báo toàn cầu chưa cho biết giá bán lẻ tại Việt Nam.',
  },
  {
    id: 'amd',
    kind: 'news',
    date: '2026-12-15',
    source: 'AMD Newsroom',
    url: 'https://newsroom.amd.com/news/amd-hyperloom-expands-to-select-radeon-gpus-and-ryzen-ai-max/',
    title: 'AMD mở rộng Hyperloom cho một số GPU Radeon',
    text: 'AMD bổ sung hỗ trợ tối ưu suy luận AI cho một số card Radeon PRO và Ryzen AI Max+ 395. Nếu định chạy mô hình tại nhà, hãy đối chiếu đúng mã phần cứng và phần mềm trước khi mua.',
  },
]
export const checked = '2026-12-27'
export function current(items, day = new Date().toISOString().slice(0, 10)) {
  const days = { guide: 90, news: 14, survey: 60 }
  return items.filter((item) => {
    const age = (Date.parse(day) - Date.parse(item.date)) / 86400000
    return age >= 0 && age < days[item.kind]
  })
}
