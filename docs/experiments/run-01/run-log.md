# Retail Order Pulse: Experiment Run Log (run-01)

This log records a verification run of the Retail Order Pulse proof of concept on Databricks. Every mutating experiment ran in its own isolated schema, and the baseline tables were left unchanged.

- **Commit:** `eb7835c88c8622dce68924ce53a2599f9371b658`
- **Workspace edition:** Databricks Free Edition (Serverless)
- **Compute:** Serverless Starter Warehouse (`PRO`, Serverless), Serverless Lakeflow pipelines (quota of 1 active pipeline), and Lakebase Autoscaling Postgres 18
- **Test identity:** Single workspace owner (redacted)
- **Isolation:** Mutating experiments used `workspace.order_pulse_exp1` through `workspace.order_pulse_exp7`; the baseline schemas `order_pulse_bronze`, `order_pulse_silver` and `order_pulse_gold` were untouched.
- **Timestamps:** Calendar timestamps are left out. Timings are given as elapsed durations or offsets in seconds.

**Result:** 8 passed, 1 blocked. Experiment 7 is blocked for the two-viewer dashboard check because Free Edition has only one active user identity; its row-filter and column-mask SQL checks passed.

## Summary

| Experiment | Status | Actual result or discrepancy | Evidence |
|---|---|---|---|
| Baseline | **Pass** | Bronze 29 order events / 25 courier rows; Silver 2 quarantined / 27 valid / 25 current; Gold 25 rows / 25 distinct orders; South 7 orders, 1,074.50, 28.57% refunded; all regions 5/25 = 20.00% (unweighted mean of regional rates 19.64%; refunded `net_revenue` 1,070.42); Query A mask `***@example.invalid`; Query B and Query C return the same grid. | `00-baseline.json` |
| 1 · Lakebase sync | **Pass** | Serving table `order_pulse_exp1.fulfilled_orders_serving` has 25 unique non-null order IDs and no `customer_email`; the Gold mask stays intact. On the live Postgres 18 synced table (`fulfilled_orders_synced`), `ORD-00002` was `PLACED`. Delta v1 changed it to `SHIPPED`, and a Postgres read 10.5s later still returned `PLACED`. The on-demand sync was requested 10.5s after the commit and finished 33.5s after the request. Postgres returned `SHIPPED` 35.2s after the request (45.7s after the Delta commit), within 5 polls at 5s. | `01-lakebase-sync.json`, `01-lakebase-sync.png` · pipeline `46748a1a-3527-41b9-a472-e777b82b4ff8` · update `8ee58a24-03d0-4b48-9607-0bdfeecbfe81` |
| 2 · Job repair | **Pass** | Initial run (`expected_count=30`): `extract_batch` succeeded (29 rows, `batch_id=35f1578a-0a06-47d4-8a66-e8508d4d400d`), `validate_batch` failed, `publish_summary` was skipped. Repair (`expected_count=29`) re-ran only `validate_batch` and `publish_summary`; `extract_batch` kept attempt 0 and its original `batch_id`; `published_summary` wrote 1 row with the same `batch_id`. | `02-lakeflow-jobs-repair.json`, `02-job-repair-graph.png` · job `497596732083820` · run `278974950195016` · repair `393562466725126` |
| 3 · Auto Loader checkpoint | **Pass** | Isolated courier Auto Loader pipeline: run 1 (`courier_updates_01.jsonl`) = 1 row; run 2 (no new files, no full refresh) = 1 row; run 3 (`courier_updates_02.jsonl`, same payload under a new file name) = 2 rows. | `03-autoloader-checkpoints.json` · pipeline `6d18d759-10a2-43ef-9de8-df8f06fd26db` |
| 4 · Schema change | **Pass** | `addNewColumns`: the update with the new file was canceled and automatically retried as a `SCHEMA_CHANGE` update (`0e447065-bcc1-423a-98a0-74e015f6155e`) on the same checkpoint; `scan_id: string` was added (`null` on `ORD-00001`, `SCAN-002` on `ORD-00002`). `rescue` finished in one update, kept the 8-column schema, and stored `scan_id` in `_rescued_data`. | `04-autoloader-schema-evolution.json`, `04-schema-evolution-add.png` · pipelines `71adb367-8a1d-4577-93ac-29ca31f56209` and `feced266-ecd7-480e-997d-e51abe990ca9` |
| 5 · Late update | **Pass** | Run A (`line_1` → `line_26` → `line_27`) and Run B (`line_27` → `line_26` → `line_1`) each ingested 3 Bronze rows and both ended in `orders_current` with `ORD-00001`, `DELIVERED`, `1700007260`. In Run B, the older `DELIVERED` record (`1700000060`) arrived last and did not overwrite the newer state. | `05-auto-cdc-late-updates.json` · pipelines `c1128f85-5092-46f9-8a8a-ce0371074307` and `2033c913-a037-4061-bb07-04186b6e3e58` |
| 6 · Courier matches | **Pass** | South comparison: baseline 7 rows / 7 orders / 1,074.50; extra match 8 rows / 7 orders / 1,262.55 (+188.05); corrected 7 rows / 7 orders / 1,074.50. Missing-match check: 0 rows on the baseline; `ORD-00001` with `courier_rows = 0` when its courier row is excluded. | `06-courier-matches.json` |
| 7 · Dashboard access | **Blocked** | The Free Edition workspace has 1 active user and 0 service principals, so two-viewer published dashboard sharing could not be tested. SQL checks on `workspace.order_pulse_exp7.fulfilled_orders_rls` passed: North filter = 6 orders, 1,046.99 (`ORD-00001` absent); South filter = 7 orders, 1,074.50 (`ORD-00004` absent); Query A email mask verified. | `07-uc-dashboard-permissions.json` |
| 8 · Genie and metric view | **Pass** | Four questions, each in a separate conversation in the `Retail Order Pulse` space. Q1 used `MEASURE(...)` on `order_pulse_metrics` and matched all 4 regions. Q2 returned 5/25 = 20.00%. Q3 and Q4 explained that product category, return events and a business date are missing, without generating SQL. A checked SQL benchmark for Q2 was added to the space. | `08-genie-metric-views.json`, `08-genie-metric-views.png` · space `01f1fadc6c43174ca6ad9e7ce140078a` |

The combined machine-readable summary is in [`results.json`](results.json).

## Details and Takeaways

### Baseline

Local `pytest -q` passed 14 of 14 tests, and the local generator produced the same sample (seed 42). In the workspace, Bronze, Silver and Gold matched every expected count, and the Gold view held one row per order.

**Takeaway:** The baseline is a known, one-row-per-order starting point, so any later change in totals can be traced to the experiment rather than to the input.

### 1 · Lakebase Sync and Freshness

The serving copy excluded `customer_email`, which lets it be synced even though the Gold table carries a column mask. After `ORD-00002` moved to `SHIPPED` in Delta, Postgres kept showing `PLACED` until the on-demand sync ran. A successful copy only reflects the source as of its last sync.

![Lakebase synced table pipeline for workspace.order_pulse_exp1.fulfilled_orders_synced after a completed on-demand sync](01-lakebase-sync.png)

*The synced table pipeline for `workspace.order_pulse_exp1.fulfilled_orders_synced` after a completed run.*

**Takeaway:** A completed sync does not mean the serving copy is current, so readers of the Postgres copy need to know when it was last synced before treating a status as live.

### 2 · Lakeflow Jobs and Repair

The job has three tasks in a chain. With a wrong expected count, validation failed and publishing was skipped. After the expected count was corrected, the repair re-ran only the failed task and the skipped task downstream of it.

![Repaired job run graph with extract_batch, validate_batch and publish_summary all succeeded](02-job-repair-graph.png)

*The repaired run, with all three tasks succeeded; `extract_batch` was not re-run.*

**Takeaway:** A repair replays only the failed and skipped tasks, so upstream tasks must be safe to keep as they were, and their outputs must still be available to the repaired tasks.

### 3 · Auto Loader and Checkpoints

The checkpoint remembered `courier_updates_01.jsonl`, so an empty re-run added nothing. A copy of the same payload saved as `courier_updates_02.jsonl` was treated as a new file and added a second, identical row.

**Takeaway:** Auto Loader tracks files by name, not by content, so re-sending the same data under a new file name creates duplicates unless a later step deduplicates it.

### 4 · Auto Loader and Schema Evolution

With `addNewColumns`, a new `scan_id` field stopped the update and triggered an automatic retry that added the column. With `rescue`, the table schema stayed the same and the new field landed in `_rescued_data`.

![Auto Loader addNewColumns pipeline after the schema change, with 2 output records](04-schema-evolution-add.png)

*The `addNewColumns` pipeline after the schema change, with both courier rows loaded.*

**Takeaway:** Choose `addNewColumns` when new fields should become real columns, and `rescue` when the table schema must stay stable and new fields can be reviewed later.

### 5 · AUTO CDC and Late Updates

The same three events for `ORD-00001` were loaded in two different orders. Both runs kept all 3 rows in Bronze, and both ended with `DELIVERED` at sequence `1700007260` in `orders_current`.

**Takeaway:** With a sequence column, AUTO CDC keeps the change with the highest sequence, so the order in which files arrive does not decide the final state.

### 6 · Gold Grain and Courier Matches

Adding a second courier row for one South order made the South Gold result show 8 rows for 7 orders and raised the order value from 1,074.50 to 1,262.55. Reducing courier rows to one per order restored 7 rows and 1,074.50. Removing a courier row instead made the order disappear from an inner join, which the missing-match check caught.

**Takeaway:** A join can multiply or drop orders without any error, so Gold should be checked for one row per order and should handle orders with no courier match.

### 7 · Unity Catalog and Dashboard Permissions

The two-viewer published dashboard test needs two separate identities, which this Free Edition workspace does not have, so it is recorded as blocked. The row filters themselves worked in SQL: each filter returned only its own region, and a known order from the other region was absent. The email mask returned `***@example.invalid`.

**Takeaway:** A masked email does not prove row-level isolation; check that rows from another region are missing, and repeat the check as each viewer once two identities are available.

### 8 · Genie and Metric Views

Genie answered the supported questions with the checked numbers, including the overall refund rate of 20.00% rather than the 19.64% average of regional rates. For the two questions that the data cannot answer, it said which columns were missing instead of making up a result.

![Genie answer to the regional net revenue and refund rate question, with the generated SQL using MEASURE on the metric view](08-genie-metric-views.png)

*Genie answering the regional question with `MEASURE(...)` on `order_pulse_metrics`.*

**Takeaway:** Check generated SQL against an independent answer, including the denominator, and keep a checked benchmark so later changes to the space can be compared.

## Evidence Files

| File | Contents |
|---|---|
| `00-baseline.json` | Baseline counts, summary, Query A mask, Query B and Query C results |
| `01-lakebase-sync.json` | Serving table checks and Lakebase sync timing as offsets in seconds |
| `02-lakeflow-jobs-repair.json` | Task states, repair history, batch IDs |
| `03-autoloader-checkpoints.json` | Three Auto Loader runs, update IDs, row counts |
| `04-autoloader-schema-evolution.json` | `addNewColumns` and `rescue` updates, schemas and rows |
| `05-auto-cdc-late-updates.json` | Run A and Run B file order, updates and final rows |
| `06-courier-matches.json` | South comparison and missing-match checks |
| `07-uc-dashboard-permissions.json` | Identity limitation, row-filter and mask checks |
| `08-genie-metric-views.json` | Reference queries, four Genie conversations with generated SQL, benchmark |
| `results.json` | Combined status and summary for every experiment |
| `01-lakebase-sync.png`, `02-job-repair-graph.png`, `04-schema-evolution-add.png`, `08-genie-metric-views.png` | Redacted screenshots from the live run |
