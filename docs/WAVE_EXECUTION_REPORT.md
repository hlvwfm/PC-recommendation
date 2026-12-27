# Báo cáo triển khai Waves 0–4 · Ráp

Ngày thực hiện: 27/12/2026 · Nhánh mục tiêu: `rebuild/pc-guide` (đã push lên `hlvwfm/PC-recommendation`, chưa sửa `D:\Temp\PC-recommendation-next` cho tới khi bạn chạy `git pull`).

## 1. Tổng hợp trạng thái Waves 0–4 (khớp Pha A–E)

| Wave | Pha kế hoạch | Trạng thái | Thành phần chính |
| --- | --- | --- | --- |
| Wave 0 | B (nền tảng) | Hoàn tất trước đó (`3046202`) | Billboard, 3 góc chọn PC, khảo sát Steam RAM 11/2026, điểm tin có hạn dùng |
| Wave 1 | B & C | Hoàn tất & test đạt | `public/editorial.js` (`checked`, `newsType`, `who`, `fallbackGuide`, `validateStories`), `app/catalog.js` (`variantId`, `summarizeDiscovery`), `public/explorer.js` (5 nhu cầu, 3 so sánh đối soát, kho 16 GPU / 19 CPU so sánh cặp), khôi phục vị trí cuộn trên nút "Tìm lại từ đầu", `GET /api/discovery` |
| Wave 2 | D | Hoàn tất & có dữ liệu Ngày 1 | `app/market.js` (cổng 7-vs-7 ngày còn hàng, tối thiểu 5 ngày/cửa sổ, tươi ≤ 48h, nhãn cửa hàng đơn/đa nguồn), `app/collect.js` (chỉ cho phép `gearvn.com`, kiểm tra `robots.txt` `use=reference, ai-train=no`, JSON-LD, giữ lịch sử khi lỗi), `public/watchlist.js` (ghim linh kiện cục bộ), `data/watchlist-vn.json`, `data/prices-vn.json`, `GET /api/market` |
| Wave 3 | E | Hoàn tất (cổng Mỹ đang đóng trung thực) | `app/intl.js` (`parseGpuIdentity`, khớp nghiêm ngặt chip+VRAM+tiền tệ, cổng 8/10 SKU, `npm run probe:us` yêu cầu `BESTBUY_API_KEY`), `data/intl-gpu-pilot.json`, `data/intl-us-ref.json`, khối `#intl` ẩn khi `enabled === false` |
| Wave 4 | C (bán tự động) & Tài liệu | Hoàn tất & test đạt | `app/feeds.js` (`npm run feeds` xuất JSON nháp VnExpress RSS ra stdout, không ghi đè `public/editorial.js`), cập nhật `README.md`, báo cáo này |

## 2. Kết quả thử nghiệm dữ liệu thực Ngày 1 · GearVN (`data/prices-vn.json`)

Chạy `npm run collect:vn` ngày `2026-12-27` trên 10 linh kiện rời trích từ `01_data_collection/gearvn/data/output/gearvn/gv_linhkien_full.csv`:

- Kết quả thu thập: **10/10 phản hồi JSON-LD hợp lệ**, `0` lỗi tải, `0` trạng thái không rõ.
- Tồn kho: **2 còn hàng** (`cpu:amd-athlon-3000g-am4` — 1.390.000 ₫; `mainboard:asus-prime-b760m-a-wifi-d4` — 3.490.000 ₫), **8 hết hàng**.
- Quan sát thực tế: nhiều URL từ snapshot tháng 04/2026 đã chuyển `OutOfStock` (ví dụ RAM G.Skill Trident Z5 32GB DDR5 tăng từ 10.490.000 ₫ lên 12.990.000 ₫ và hết hàng).
- Cổng biến động giá VN: `eligibleMovements = []` (1/14 ngày, đúng thiết kế — không bịa nhãn giảm giá).
- Tuân thủ chính sách: `robots.txt` trả `Content-Signal: search=yes,ai-train=no,use=reference`; toàn bộ bản ghi gắn `policy: "reference"` và **không** đi qua `app/model.js`.

Để mở khóa biến động giá thật: chạy `npm run collect:vn` mỗi ngày (ví dụ Task Scheduler / cron) trong tối thiểu 14 ngày liên tục và ưu tiên thay dần các URL hết hàng sang SKU đang bán thực tế.

## 3. Kiểm kê khả thi GPU quốc tế (10 mã · `data/intl-gpu-pilot.json`)

- **4/10 mã** có sẵn MPN trong tên gốc:
  - `GT 1030 2GB` → `PH-GT1030-O2GD4`
  - `RX 9070 XT 16GB` → `GV-R9070XTGAMING OC-16GD`
  - `RTX 5080 16GB` → `58NZN6MDBBOC`
  - `GT 710 2GB` → `GT710-SL-2GD5-BRK-EVO`
- **6/10 mã** còn lại chưa có MPN trong tên, phải dựa vào khớp `chip + vramGb` nghiêm ngặt (đã chặn lệch 8 GB vs 16 GB, `RTX 4070` vs `RTX 4070 SUPER`, `RX 9070` vs `RX 9070 XT`).
- Trạng thái hiện tại: `data/intl-us-ref.json` giữ `status: "unconfigured"` (0/10 mã), nên `#intl` **ẩn hoàn toàn**.
- Để thử nghiệm thực tế: đặt biến môi trường `BESTBUY_API_KEY` rồi chạy `npm run probe:us`. Chỉ mở `#intl` khi đạt ≥ 8/10 mã khớp USD hợp lệ.

## 4. Kịch bản kiểm thử người dùng (Pha A · 5 bạn học)

Chuẩn bị: 5 người tham gia, luân phiên thứ tự dùng bản chỉ ô nhập vs bản khám phá Waves 1–4 trên cùng snapshot `builds.json`.

- **Nhiệm vụ 1 (chưa có cấu hình cụ thể):** "Bạn có 20 triệu chơi game nặng, chưa rành linh kiện. Tìm một cấu hình phù hợp và nói lại 1 điểm đánh đổi."
- **Nhiệm vụ 2 (có ngân sách sẵn):** "Bạn muốn chơi Valorant, RAM tối thiểu 16 GB với 15 triệu. Tìm danh sách linh kiện và chỉ ra điều cần hỏi cửa hàng trước khi mua."
- **Thước đo:** thời gian đến danh sách đầu tiên, khả năng giải thích đúng 1 đánh đổi, có nhầm giá lưu trữ 04/2026 hay giá Mỹ thành giá hiện tại không, và nguồn thẻ dẫn tới thao tác.
- **Ngưỡng đạt:** ≥ 4/5 chọn và giải thích trong 2 phút; 0 người nhầm giá tham khảo thành giá xác nhận; người đã biết nhu cầu không chậm hơn 10 giây ở trung vị.

## 5. Kết quả kiểm chứng kỹ thuật

- `npm run check`: **24/24 test pass**, **ESLint 0 lỗi / 0 cảnh báo**.
- Ngân sách dòng mã: **3.432 / 3.800 dòng không trống** (mọi file nguồn ≤ 400 dòng, test ≤ 500 dòng).
- HTTP smoke test (`PORT=5185`): `200 OK` trên `/`, `/discover.js`, `/explorer.js`, `/watchlist.js`, `/market.css`, `/api/discovery`, `/api/market`; `POST /search` trả `2` phương án cho Gaming AAA 20tr RAM 16 và báo thiếu ngân sách kèm mức tối thiểu `7.178.000 ₫` cho Gaming eSports 5tr RAM 16.
- `npm run feeds`: tải live RSS VnExpress Khoa học công nghệ và lọc ra bản nháp phần cứng hợp lệ (chỉ in stdout, không tự xuất bản).

## 6. Đồng bộ sau khi bạn xác nhận push

Sau khi push các file Waves 1–4 lên nhánh `rebuild/pc-guide`, trên máy Windows host (`D:\Temp\PC-recommendation-next`) chỉ cần chạy:

```powershell
git pull origin rebuild/pc-guide
npm start
```
