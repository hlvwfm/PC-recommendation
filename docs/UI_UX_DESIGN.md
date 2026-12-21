# Thiết kế giao diện

PC Insight AI dùng nền than, chữ trắng ngà, xanh lục nhạt cho điều khiển chính và Be Vietnam Pro để hiển thị tiếng Việt. Logo ghép hình chữ P với các khối biểu diễn dữ liệu. Hệ thống dùng cùng biểu tượng cho thanh điều hướng, chân trang và favicon. [Tệp logo](../frontend/public/pc-insight-mark.svg)

Trang tổng quan đặt ảnh bo mạch cạnh lời giới thiệu và ô tìm kiếm. Dải thống kê hiển thị phạm vi dữ liệu, số nơi bán và ngày quan sát gần nhất. Biểu đồ có bộ lọc nhóm và thời gian. Danh mục có ảnh minh họa riêng cho GPU. PC Builder có thanh tiến độ theo nhóm cần thiết và phần tổng kết cố định trên desktop.

Tìm kiếm nhanh mở bằng Ctrl+K trên Windows hoặc Command+K trên macOS. Người dùng có thể dùng phím mũi tên, Enter và Escape. Hiệu ứng gồm ảnh và nội dung xuất hiện khi mở trang, chuyển trang, biểu đồ và các phản hồi khi tương tác. Motion và CSS tôn trọng `prefers-reduced-motion`.

## Ảnh minh họa

Hai ảnh được tạo bằng ImageGen tích hợp, tối ưu sang WebP. Ảnh có vai trò minh họa linh kiện. Danh mục thật dùng URL ảnh sản phẩm từ dữ liệu và biểu tượng nhóm khi thiếu ảnh.

- [Ảnh bo mạch trang chủ](../frontend/public/silicon-closeup.webp)

> Use case: product-mockup. Create a wide 3:2 editorial technology photograph for the RIGHT HAND artwork of an upscale Vietnamese PC hardware market website. Extreme close-up of an unbranded premium graphite/black desktop motherboard seen from above at a slightly oblique camera angle, with a single machined square silver CPU heat spreader in a real black LGA retention socket and a heavy charcoal machined heatsink. The die package/socket sits centered at x=58%, y=47%, with jacketed black power connections, crisp etched printed circuit traces and authentic surrounding surface mount capacitors. Art direction inspired by carefully lit print photography of precision electronics: flat ink-black with subtly olive graphite tones, pale green metallic reflected light along the left-most rim, pale warm silver highlights, high shadow detail and visible analog grain. Along the left 20 percent extra dark graphite negative space so it can blend into an adjacent text area. No neon RGB, no floating particles, no bloom, no gradients of purple, no stylized holographic circuitry, no visible text, logos, numbers, graphics or watermarks. Background entirely the motherboard with edges lost to charcoal shadow. Strong physical surfaces, full bleed, striking but restrained composition.

- [Ảnh nhóm card đồ họa](../frontend/public/graphics-card.webp)

> Use case: product-mockup. Landscape 3:2 premium editorial product photograph of a single modern graphite desktop graphics card with a black metal backplate and two precise muted nickel fan rings on a dark graphite studio table, viewed from a slight tilted overhead perspective so the form reads instantly. Matte black architecture, realistic brushed aluminum texture, single pale olive-green studio edge reflection, cool shadows and a sweep of gray light. Card spans the right two thirds with ample near-black shadow on the left third, photographic close crop and correct real-world proportions. Sophisticated industrial hardware magazine art direction. No people, no text, no logos, no markings, no watermarks, no rainbow RGB, no decorative laser lights.

## Kiểm tra hình thức

[Desktop](../reports/evaluation/website-desktop.png) · [Điện thoại](../reports/evaluation/website-mobile.png) · [PC Builder](../reports/evaluation/website-builder.png)
