# Ráp · Vietnamese PC buying guide

Run the prototype with Node 24+ and npm. Install dependencies with `npm ci`, then run `npm start`. Open [Ráp](http://127.0.0.1:5180/). The three example buttons work offline. The application listens on loopback only. Forward port 5180 privately if using a remote IDE.

Free text uses the OpenCode CLI installed on the server. Configure the provider and BYOK in OpenCode under the same OS account. Check `opencode models`. The default here is `vnpt/vnptai/v-swift`. Set `RIG_MODEL` to another configured provider/model before starting, including a local provider when available. The CLI receives the buyer's sentence and a fixed extraction prompt in a temporary directory with tool permissions denied. OpenCode handles credentials and its own session storage. The browser has no key field. Limit access to trusted users since requests use the configured account.

See [the revised plan](docs/REBUILD_PLAN.md). Other course documents describe the original project at 5b112b9. The historical data and model files are retained for study. The runnable original pipeline, notebooks and earlier UI are preserved in Git history.

## Reproduce the snapshot

Use an isolated checkout of 5b112b9 running the original demo with its initialized MySQL database. From this checkout, execute the following in PowerShell after confirming the original backend container name. The export reads the original demo and excludes reference-only products.

~~~powershell
$rows = Get-Content export.py -Raw | docker --context kiri exec -i pc-recommendation-backend-1 python -
if ($LASTEXITCODE -ne 0) { throw 'Export failed' }
Set-Content builds.json $rows -Encoding utf8
npm run check
~~~

Restart the server after replacing the snapshot. The export uses the historical Python solver. The prototype needs only the resulting JSON at runtime. The displayed dates are original offer dates. Recheck prices, inventory and fit with the shop.

## Verification

`npm run check` runs ESLint, Node tests, and a Git-aware source budget. It runs before npm start and in CI. Browser and actual provider checks are separate. Example requests use fixed structured inputs to keep CI independent of credentials.
