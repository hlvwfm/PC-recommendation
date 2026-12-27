# PC Insight — product decision draft

**Decision to test** • Give a first-time Vietnamese desktop buyer one answer they can take to a shop. “I have ₫20 million for AAA games. What should I buy, what does spending more change, and what do I need to ask before I pay?”

The deliverable is an eight-part tower shortlist with a dated price trail. The cap covers components only. Shipping, assembly, Windows and peripherals require separate quotes. The buyer pays retailers directly. The project provides no evidence of a monetization model. Validate the purchase decision before considering referral fees, and keep paid placement out of ranking.

## Quyết định cho chủ dự án

Thử nghiệm với người mua PC lần đầu ở Việt Nam, có ngân sách cố định và chưa biết chọn linh kiện. Giả định cần kiểm chứng là họ muốn mang một danh sách cụ thể đến cửa hàng để hỏi giá và xác nhận lắp ráp. Nếu phần lớn người tham gia đã có linh kiện, hãy ưu tiên luồng nâng cấp và giữ lại đồ cũ. Nếu họ chỉ quan tâm giá của một mã hàng, hãy ưu tiên tìm kiếm và so sánh cửa hàng.

| Điều kiện | Quyết định |
| --- | --- |
| Vượt ngân sách, thiếu giá, thiếu bộ phận hoặc có xung đột | Loại khỏi kết quả |
| Thiếu thông số, giá cũ hoặc tồn kho chưa rõ | Chỉ dùng để hỏi cửa hàng. Ghi rõ phần cần xác minh |
| Đủ điều kiện | So sánh chi phí, thay đổi linh kiện và nhu cầu sử dụng |

**Thử nghiệm kinh doanh.** Đo số danh sách được cửa hàng xác nhận đủ linh kiện trong ngân sách trên tổng số danh sách người mua gửi đi. Với sự đồng ý của người mua, đối chiếu báo giá thực với giá dự kiến. Nếu chênh lệch thường xuyên làm vượt ngân sách, ưu tiên cập nhật dữ liệu trước khi mở rộng giao diện. Chưa có bằng chứng về nhu cầu trả phí hoặc doanh thu giới thiệu.

**Evidence boundary.** Observed 27 December 2026 on the local demo at 5b112b9. The price and fit examples below are observations. The audience, revenue options and success criteria are hypotheses. No live retailer confirmation or customer interviews were available.

## What the current product does

At 5b112b9 the home hero leads to manual assembly or the catalog. Budget suggestions have another entry point, then send selected items to the builder. A buyer who knows a price and a game must decide which tool to start with. See [home](../frontend/src/home.tsx#L155) and [builder](../frontend/src/builder.tsx#L31).

The current implementation has three different jobs.

- **Find comparable prices.** The pipeline reads archived or live shop records, normalizes names and specs, matches offers to components, and aggregates prices in MySQL. A wrong product match affects every downstream price. Preserve the exact variant, source, stock state and observation time.
- **Assemble a tower.** FastAPI passes the request to the [CP-SAT solver](../recommendation/service.py#L267). It selects CPU, board, RAM, GPU, storage, power supply, case and cooler under budget. It scores estimated performance and evidence quality, with constraints on known conflicts. [Compatibility rules](../recommendation/compatibility.py#L212) check the selected parts again. Missing measurements can leave the result unresolved.
- **Help someone decide when to buy.** Price history, forecasting, alerts and chat serve a later decision. The [forecast](../ml/forecast.py#L40) needs at least 65 consecutive days. The demo includes synthetic history. A forecast cannot establish stock, physical fit or performance.

## What the demo taught us

Windows, Chrome, demo MySQL, 10,758 catalog entries. A ₫20m Gaming AAA request returned these illustrative quotes. Re-run against the current catalog before relying on a price.

| Option | Total | Extra over cheapest | Left | Compatibility |
| --- | ---: | ---: | ---: | --- |
| Save | ₫11,978,000 | — | ₫8,022,000 | Unresolved |
| Balanced | ₫15,858,000 | ₫3,880,000 | ₫4,142,000 | Unresolved |
| Performance | ₫19,018,000 | ₫7,040,000 | ₫982,000 | Unresolved |

1. **Risk of buying parts that do not fit.** Balanced pairs an i5-13400F with an H610 board. Ask whether the installed BIOS supports that CPU. Confirm GPU length against available case clearance. Five selected listings lacked confirmed stock. Carry these questions through to the copied list.
2. **More money can buy less of something.** The middle build changes RX 6600 to RTX 4070 SUPER and drops RAM from 32 GB to 16 GB. Show both changes and component price deltas. Ask which compromise the buyer accepts. Validate actual game performance separately.
3. **A tier name can overpromise.** The solver tries 60%, 80% and 100% caps and requires distinct builds. A failed cap falls back to minimizing cost while keeping the original explanation. Show actual totals. Before rollout, return the applied objective, fallback reason and counterfactual price from the API. Merge equivalent choices and label fallback builds accurately.

## Smallest rebuild

Open [/studio.html](http://127.0.0.1:5173/studio.html) on the local Vite server with the demo API running. The photo illustrates the product category. Confirm parts from the list.

| Stage | Buyer action | Product rule |
| --- | --- | --- |
| Start | Set budget in millions of VND and select workload | Show the applied request with results. Start with a visible example. |
| Compare | Select a returned option and expand changes | Compare to the lowest returned total, including quantity. Avoid unsupported FPS claims. |
| Verify | Open warnings and individual parts | Show seller, date, stock uncertainty and unit price. Exclude conflicts, incomplete builds and totals over the cap. |
| Leave | Copy a parts list for a shop | Include the estimate, exact products, links, stock caveats and questions. No account required. |

**Next experiment.** Ask five new buyers to use the original and prototype in alternating order. Give each the same budget and task. Record time to a usable list, whether they can explain one gain and one loss, and whether they identify both unresolved fit checks unaided. Target four of five within two minutes and zero buyers mistaking an unresolved build for a verified one. These are proposed thresholds.

## How to halve the implementation

Measure tracked, nonblank application lines under frontend/src at the baseline (2,369). Target at most 1,184 for the replacement buyer UI, including any shared source it needs, plus its HTML. Recount after standard formatting. This is a narrower product and a proposed budget. The branch adds a prototype alongside the existing app. No repository-wide reduction has been measured.

1. **Prove the decision.** One React page, one query, one active option. Derive totals and changes from the response. Keep the solver, catalog and offer data in the existing backend. Keep manual browsing one link away. Prototype scope ends at copying a quote.
2. **Make quotes reliable.** Revalidate price and stock on handoff. Distinguish a changed quote from missing stock. Use a canonical component ID with alias history. Merge watchlists transactionally and preserve build quantities, ownership and offer selections. Test merge collisions and same-day price corrections. Invalidate affected forecasts.
3. **Consolidate after testing.** Replace separate suggestion and assembly flows with one editable shortlist. Reuse the same pricing and checks for a swap, an owned part and a full build. Allow saving via a stable link only after quote versioning works. Retire duplicate screens once parity tests pass.
4. **Keep operations separate.** Leave ingestion, model training, moderation and admin tools behind their own entry points. Defer chat, alerts and forecasts on this journey. Revisit each only if buyer tests expose a decision it would improve.

Release checks include a budget with no feasible tower, one or two returned options, slow and failed API calls, a missing price, stock changes, a fallback tier, long retailer names and keyboard/mobile use. The existing [integration test](../tests/test_local_api.py#L55) accepts unresolved builds. Add a separate assertion that the UI preserves every unresolved check through export.
