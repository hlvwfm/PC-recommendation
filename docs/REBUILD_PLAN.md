# PC Insight — final-course rebuild plan

**Decision.** Build a Vietnamese shopping assistant for a first desktop tower. A student names a workload and a spending limit. The system returns one defensible parts list, one meaningful alternative if available, and the exact questions to ask a shop. The course contribution is a measured improvement in the quality of this decision.

Assumptions to confirm against the assignment before deleting anything: a single-user demo is acceptable, a complete tower excludes monitor, OS, delivery and assembly, and the student can choose the evaluation method. The report is already underway. Preserve the existing version and results as a reproducible baseline. The prototype on this branch illustrates comparison and verification. The search flow below is proposed.

## 1. What the original project is trying to do

The [demo guide](DEMO_GUIDE.md) moves through a price refresh, catalog search, forecasting, assembly, chat and upgrades. That sequence demonstrates technical coverage. It leaves the examiner to infer which result determines a purchase.

| Existing work | What it answers | How it affects a buyer |
| --- | --- | --- |
| [Collection](DATA_SOURCE_REGISTER.md), cleaning and matching | Which shop listings describe the same item? | Necessary for accurate comparisons. Five archived sources, one documented small live refresh. |
| [Regression and clustering](MACHINE_LEARNING_METHODS.md) | What price is typical for these specs? Which CPUs or GPUs resemble each other? | Useful analysis. The tower solver does not use the K-Means labels as its ranking objective. |
| [Time series](MODEL_CARD.md) | Could the price move next month? | Separate timing question. Simulated history supports a demo only. |
| [Assembly](../recommendation/service.py#L267) | What combination fits the budget and known constraints? | The operational decision engine. It tries 60%, 80% and 100% caps, scores candidates and sometimes falls back to a minimum-cost solve. The original tier description can survive that fallback. |
| [Assistant](../ai_assistant/service.py#L61) | Can someone ask for these operations in words? | Already exposes schema-based tools. The demo reported configured=false. Search and assembly still work independently. |

**Observed failure case.** At 20 million VND for Gaming AAA the demo returned 11,978,000, 15,858,000 and 19,018,000 VND. All three had unresolved checks. The middle option spent 3,880,000 more than the cheapest, upgraded RX 6600 to RTX 4070 SUPER and cut memory from 32 to 16 GB. It still needed a BIOS and GPU-clearance check. A price tier alone cannot tell a buyer whether that trade makes sense.

**Data quality is visible in the interface.** A local count found zero populated image URLs among 10,758 active products. The [live extractor](../pipeline/extract.py#L167) reads product and offer fields. [Normalization](../pipeline/normalization.py#L485) accepts an image URL if supplied. The count establishes missing coverage in this snapshot. It does not identify which archived sources ever had pictures. Inspect a small sample at each stage before planning a recrawl.

## 2. Rebuild from the decision backwards

**Research question.** With identical listings and budgets, does a workload-aware selector produce more acceptable towers than a cheapest-compatible baseline? Measure whether natural-language input reduces effort separately. This keeps an impressive chat demo from hiding a weak recommendation.

### A single worked journey

> Mình có 20 triệu để ráp PC chơi Valorant ở 1080p, cần ít nhất 16 GB RAM.

1. Show the interpretation in plain Vietnamese and let the buyer correct any field inline. Ask one focused question if the budget or workload is missing. Treat “dưới 20 triệu” as an exclusive cap. A request for a standalone GPU belongs in a separate lookup path. Defer that path until the tower journey passes.
2. Validate one small object. Keep the data representation available in a collapsed explanation panel for the examiner.

~~~json
{"intent":"tower","max_vnd":20000000,"inclusive":true,"workload":"esports","resolution":"1080p","min_ram_gb":16}
~~~

3. Filter by hard constraints. Price from actual offers with dates and known stock. Include quantities. Reject mismatched sockets, RAM generations, insufficient power, clearance conflicts and totals over the cap. Separate missing evidence from conflicts. Unknown stock or fit qualifies a list as provisional only. If there is no verified result, lead with that fact and show the reason. Never silently raise the budget.
4. Rank verified candidates first. Use the least expensive candidate that clears a documented workload threshold. Define thresholds against a small, reviewed CPU/GPU reference table with source and version. Until there is measured performance evidence, call the tier a proxy and avoid FPS claims. Compare a cheaper or stronger option only when a meaningful part or price changes. If all options miss a requirement, name the limiting condition.
5. Return a quote that contains seller, observed date, exact model, quantity and line amount. Show one sentence explaining the trade and a list of unresolved questions. Copy the same evidence into the shop handoff. Never let a language model supply a missing price or certify fit.

**Example on the observed AAA data** • “Bản 15.858.000 ₫ đổi RX 6600 lên RTX 4070 SUPER nhưng giảm RAM từ 32 GB xuống 16 GB. Hãy hỏi cửa hàng về phiên bản BIOS và chiều dài card trước khi đặt mua.” This explains the observed difference. The Valorant example above is a distinct test input.

### Screen design

| Moment | Visible | Behind an action |
| --- | --- | --- |
| First visit | One question box, two realistic examples, dataset date | Supported needs and limitations |
| Ambiguous request | One missing detail, original sentence intact | Edit understood values |
| Answer | Recommendation, confidence in fit, cost, remaining budget, reason | Eight exact parts, seller links and dates |
| Comparison | Price difference, gains and losses only | Full alternative, calculations and JSON |
| No match | Blocking constraint and one concrete edit | Provisional list with unresolved evidence |

Use the actual variant image when available. Otherwise show a category icon. Start with the products that appear in the demo. Capture image source, variant ID and permitted use at ingestion. Test wrong variants, broken URLs and placeholders. Report correct-image coverage on displayed parts. On a phone put the warning before the copy action. Test the complete journey with a keyboard.

## 3. Smallest implementation worth defending

**One Python process, one SQLite file, one server-rendered page.** Use FastAPI with Jinja templates and a small amount of browser JavaScript. Familiar Python libraries can serve the page, validate input and run evaluation. Use a CLI to import and refresh a snapshot. Start the demo offline from a pinned dataset. Record dataset version and capture date. Reuse tested rules or solver code only where they beat simpler replacements.

| Boundary | Proposed implementation | Reason |
| --- | --- | --- |
| Source → catalog | One adapter for authorized pages plus CSV import. Normalize model, variant, units, price, stock, timestamp, source and image. Quarantine conflicts. | A repeatable demo survives retailer changes. Preserve source exclusions from the existing register. |
| Catalog → shortlist | SQLite tables for products, offers and observations. Keep critical typed specs and source provenance. SQL for exact constraints. | Model numbers, prices and quantities require exactness. No extra search service. |
| Request → JSON | Start with examples and a deterministic parser for the supported vocabulary. Validate with Pydantic. Use a small local model as a challenger on unseen Vietnamese phrasing. | The same solver accepts both paths. Reject malformed or ungrounded fields and ask for clarification. |
| Shortlist → tower | Precompute compatible platform and case pairs, prune dominated candidates, enumerate the small curated set under budget. Benchmark against the existing CP-SAT solver before replacing it. | Use the simpler method if it preserves feasible solutions and meets latency. Retain CP-SAT if enumeration grows too large. |
| Tower → advice | Compute deltas and warnings in Python. Render a short Vietnamese explanation from those facts. | A model may later paraphrase the explanation. Keep the evidence inspectable. |

**Dominance rule.** Only drop a costlier part when the cheaper part meets or beats every scored requirement and supports at least the same remaining pairings. Validate pruning against exhaustive enumeration on a tiny fixture.

**Where AI earns its place.** K-Means groups products by measured features. Embeddings help retrieve text with similar meaning. A language model extracts intent or explains results. These are independent experiments. Add embeddings only after a query error log shows meaningful retrieval misses on text, then compare recall@5 against lexical search. Try a small model before fine-tuning and record actual hardware, latency and errors. No model size guarantees Vietnamese instruction accuracy. If the course mandates ML, choose one assessed experiment, such as intent extraction against a deterministic baseline. Keep other experiments in the appendix.

**Scope cuts.** Remove accounts, cloud chat history, admin web screens, notifications, watchlists, upgrades, prediction dashboards, scheduled workers and a separate frontend build from the proposed submission. Keep the original research available at its pinned commit. If the rubric explicitly requires a database server, forecasting or live crawling, restore that specific boundary and remeasure. Preserve reproducible inputs and tests.

## 4. Quantified code budget

Baseline at 5b112b9. Count nonblank lines including comments in tracked .py, .js, .jsx, .ts, .tsx, .css, .html, .bat, .ps1 and .sql files and notebook code cells. Exclude notebook output, documentation, configuration, lockfiles, datasets and trained artifacts. Recount with the same extensions and include any newly introduced template or source language. Format normally before counting.

| Inventory | Current lines | Proposed ceiling |
| --- | ---: | ---: |
| Original collection, processing, training and model trees 01–04 | 24,179 | Preserve in baseline history |
| Remaining application, scripts, notebooks and tests | 7,792 | 3,800 |
| Entire counted tree | 31,971 | 15,985 for a 50% cut |

The stricter application target requires a 51.2% reduction even after setting aside the four original trees. Reclassifying or hiding files cannot count as removing code. A history-only archive is acceptable only when the submitted version can reproduce the assessed experiment and run independently.

| Replacement allocation | Nonblank lines |
| --- | ---: |
| Source ingestion, cleaning, images and storage | 750 |
| Request interpretation and validation | 350 |
| Compatibility, ranking and explanations | 800 |
| Web routes, templates, styling and interactions | 900 |
| Evaluation, tests and reproducible setup | 1,000 |
| **Total** | **3,800** |

These are design constraints. The existing prototype is additive. This plan reports zero implemented reduction.

## 5. Delivery and stop conditions

1. **Protect the course submission.** Cross-reference each existing thesis claim to code, data and a reproducible result. Mark it retained, historical or proposed. Freeze a small representative snapshot and the working demo. Verify which chapters are mandatory.
2. **Deliver one complete case.** Hard-code one validated request fixture, then generate a quote from actual data. Test impossible budgets, missing stock, contradictory specs, unknown clearance, duplicate variants and exact budget equality. Stop UI expansion until totals reconcile and known conflicts are always blocked.
3. **Test the decision.** Prepare 30 held-out scenarios across office, esports and AAA with varied budgets and infeasible cases. Define minimum requirements before testing. Have an independent reviewer grade anonymized pairs against those requirements. Report acceptable towers per feasible request, correct refusals, provisional rate, cost and latency. Include ties and failures. If cheap selection performs as well, keep it.
4. **Test the interface and language.** Compare 30 unseen Vietnamese paraphrases against labeled JSON and clarification needs. Count exact matches, silently lost constraints and p95 latency. Adopt a model only if it improves interpretation without introducing budget errors and can run on the presentation laptop. Test five classmates on both UIs in alternating order. Target four of five identifying the trade and unresolved fit issue within two minutes.
5. **Cut over only after evidence.** Recount code, rehearse from a clean offline start, and compare answers to the frozen cases. If time is short, submit the working solver, simplified journey, measured comparison and honest limitations. Leave optional experiments for future work.

**Defense outline** • Begin with a buyer question. Trace one offer from source to normalized variant. Show how a tempting incompatible part is rejected. Explain the price difference for the remaining options. Demonstrate a no-match case. Close with the baseline comparison and one failure the system still cannot resolve. Preserve existing regression and cluster results as separate experiments with their original metrics. Label all new benchmarks as proposed until measured.
