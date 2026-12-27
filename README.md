# Ráp · Vietnamese PC buying guide

Run the prototype with Node 24+ and npm. Install dependencies with `npm ci`, then run `npm start`. Open [Ráp](http://127.0.0.1:5180/). The example buttons, homepage discovery, workload cards, GPU/CPU explorer and on-device watchlist work offline with zero LLM calls on page load. The application listens on loopback only. Forward port 5180 privately if using a remote IDE.

Set `PORT` to override the default port `5180`.

## API endpoints (offline, no LLM calls)

- `GET /api/discovery` — workload ranges, reconciled "Có đáng chi thêm?" comparisons and deduplicated GPU/CPU explorer derived from `builds.json`.
- `GET /api/market` — Vietnamese price-movement gate (`data/prices-vn.json`) and international US GPU gate (`data/intl-gpu-pilot.json` + `data/intl-us-ref.json`). Movements stay hidden until at least 5 in-stock days exist in both 7-day windows within 48 hours; US reference prices stay hidden until 8/10 SKUs match in USD with a configured API key.
- `POST /search` — structured JSON lookup or free-text interpretation via the OpenCode CLI (`RIG_MODEL`, default `vnpt/vnptai/v-swift`).

## Opt-in scripts (not run by `npm run check`)

- `npm run collect:vn` — rate-limited GearVN JSON-LD reference collector (respects `robots.txt` `Content-Signal: use=reference, ai-train=no`; other retailers remain disabled per `docs/DATA_SOURCE_REGISTER.md`). Never feeds GearVN observations into `app/model.js`.
- `npm run probe:us` — optional Best Buy Products API probe requiring `BESTBUY_API_KEY`. Writes an honest `unconfigured` status if unset.
- `npm run feeds` — fetches VnExpress Science & Tech RSS, filters PC hardware topics, and prints draft JSON cards to stdout for human review (never overwrites `public/editorial.js`).

See [the revised plan](docs/REBUILD_PLAN.md), [the homepage discovery plan](docs/HOMEPAGE_DISCOVERY_PLAN.md) and [the wave execution report](docs/WAVE_EXECUTION_REPORT.md). Historical course data and model files remain retained for study.

## Verification

`npm run check` runs ESLint, Node tests, and a Git-aware source budget (`<= 400` lines per non-test file, `<= 500` per test file, `<= 3,800` total nonblank lines). It runs offline before `npm start` and in CI.
