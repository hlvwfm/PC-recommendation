# Tệp kết quả kiểm thử

Kịch bản `tests/e2e/browser_check.py` lưu các ảnh `website-*.png` trong thư mục này. Kết quả chạy và các hạng mục chưa chạy được ghi trong [Báo cáo kiểm thử](../../docs/TEST_REPORT.md).

| Tệp | Lệnh tạo ra | Nội dung |
|---|---|---|
| `builds.json` | `python -m evaluation.builds` | 60 cấu hình chính, nhóm 6–12 triệu và tỷ lệ xác nhận theo ngân sách |
| `builds_time.json` | `python -m evaluation.builds 1` | 60 cấu hình chính và thời gian phản hồi |
| `ablation.json` | `python -m evaluation.ablation` | Tắt từng cơ chế của bộ gợi ý |
| `solver.json` | `python -m evaluation.solver` | So sánh CP-SAT với chọn tham lam và chọn ngẫu nhiên |
| `shops.json` | `python -m evaluation.shops` | Ảnh hưởng của giá mua lẻ và giới hạn số cửa hàng |
| `forecast.json` | `python -m evaluation.forecast` | Sai số dự báo giá sau 7, 14 và 30 ngày |
| `repeated_splits.json` | `python -m ml.repeated_splits` | Mô hình ước lượng giá trên 20 lần chia dữ liệu |

Các biểu đồ notebook và mô hình nằm dưới `reports/figures/`. Phiên bản và metric theo tập được ghi trong `ml/artifacts/` và MySQL.
