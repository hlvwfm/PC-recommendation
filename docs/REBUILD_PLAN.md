# Ráp — course prototype and evaluation plan

**Question for the defense.** Can someone who only knows their budget and workload choose a tower, explain one compromise and identify what needs shop confirmation? Evaluate the buyer's decision as well as the quality of the data.

## What changed

At 5b112b9 the demo covers five retailer archives, a limited live import, price modeling, clustering, forecasts, a constraint solver, manual assembly, account features and optional chat. The solver assembles towers. The cluster labels and time forecasts answer separate research questions. The original 20 million VND gaming example returned three unresolved quotes. The demo database had 10,758 active products and zero populated image URLs.

The new submission is a small Node application with one page. The course dataset, reports and model artifacts stay available. The old branch is the research baseline. The prototype uses 105 exported candidate rows from five workloads, seven budget levels and three attempted solver objectives. Some configurations repeat. The legacy Python environment is needed only to refresh this export.

## One path from question to quote

1. **Interpret.** OpenCode uses the owner's configured provider and key. Extract workload, VND cap, minimum RAM and value or speed preference. An incomplete request can return a clarification. The buyer edits the sentence and submits again. Open the JSON disclosure to inspect the interpretation. An incorrect extraction is still possible. A valid schema proves shape only.
2. **Constrain.** Validate with Zod. Accept eight unique categories and reconciled positive line amounts. Exclude known conflicts, unavailable items and choices above budget or below the requested RAM. Unknown checks and stock remain provisional. The archived solver supplies compatibility evidence. The running app does not recompute it for substitutions.
3. **Explain.** Speed selects the highest internal score within the cap. Value selects the cheapest option within 85% of that best score. The 85% threshold is a hypothesis to evaluate. Show the remaining amount, storage or memory difference, retailer links, offer dates and questions to ask. Scores are proxies, not measured FPS. An empty result means this snapshot has no match.
4. **Handoff.** Copy a priced parts list with warnings. The tower illustration is illustrative. Real item photos need matching variant and permitted image metadata upstream.

## Engineering rules

The browser renders server data using text nodes. Only the server launches OpenCode. Model credentials remain in the operator's OpenCode setup. To try a local model, configure it in OpenCode and change RIG_MODEL. For a different inference runtime replace the adapter behind interpret(query) and keep the same intent and clarification contract.

Before manual testing, run npm run check. CI and npm start enforce the same checks. ESLint rejects undefined variables, unsafe DOM sinks, eval, loose equality, shadowing and functions over 80 lines. The size gate caps source files at 400 lines and tests at 500. Keep the aggregate below 3,800 nonblank lines. Maintain normal formatting and count the export script and tests.

At 5b112b9 the baseline was 31,971 nonblank source lines including notebook code cells. Of these, 24,179 belonged to the original four data/model directories. Half of the remaining 7,792 lines is 3,896. The 3,800 ceiling is stricter. This is a scope reduction. Regenerating the data depends on the archived implementation. Report this separately from the new runtime size. Retained datasets and model binaries still take disk space.

## What earns a place next

- Freeze the current demo and label results by source version in the essay. Keep original model metrics tied to their original experiments. Check required course deliverables before choosing a final submission.
- Evaluate 30 held-out Vietnamese requests against human labels. Record lost constraints, clarification accuracy, price-cap violations, latency and provider cost. Compare OpenCode BYOK and a future local model using identical requests. Require zero known-conflict and price-cap violations against the labeled inputs. Add confirmation for ambiguous amounts.
- Compare 85% value selection with cheapest feasible and highest-score selection. Use blind buyer ratings, quote cost, verified availability and no-match rate. If thresholds add no value, simplify.
- Ask five classmates to use both interfaces in alternating order. Target four completing the task within two minutes and zero mistaking a provisional quote for a verified one.
- Improve the snapshot first where the evaluation fails. Capture usable photos at source, validate variant identity and track correct-image coverage. Only add embeddings if lexical retrieval misses are measured. Only restore live assembly if snapshot coverage blocks the buyer task. Keep authentication, chat history, admin screens and forecasts outside this experiment.

## Buyer extensions • implementation order

These are hypotheses based on the current flow and the 105-row snapshot. The buyer currently opens individual rows to infer changes, follows eight links to work out store totals, and gets generic advice when a budget fails.

1. **Is the upgrade worth it?** Show changed parts together with both names and signed price differences. Reconcile the sum to the overall change. Hide comparison when only one option fits.
2. **Where do I buy everything?** Group the selected parts by store, show subtotals, dated links and stock caveats, and copy a store-organized list with fit warnings. Verify every part appears once and store totals reconcile.
3. **What if my budget is too low?** Find the cheapest valid snapshot match for the same workload and RAM. Show the gap and offer an explicit retry at that cap. Never silently change the cap. Explain when no amount can satisfy the memory constraint in this dataset.

Keep the initial billboard request-free. Use the existing snapshot and structured search contract. Run automated checks per slice and verify desktop and mobile flows. Track new collection, variant photography and dynamic assembly as separate GitHub issues.
