# Retail Order Pulse: Databricks Architecture POC

[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-support-yellow.svg)](https://buymeacoffee.com/santoshshin)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

A small, end-to-end Databricks proof of concept that takes a simple online store dataset from raw files to governed Gold tables, regional KPIs, and a Genie Agent, all on Databricks Free Edition.

## What This Shows

Imagine a small online store. It takes customer orders, receives delivery updates from couriers, and wants one simple answer: **what is the net revenue and refund rate for each region?**

This repository follows a handful of sample orders from start to finish:

1. **29 order rows** land in Bronze, exactly as they arrived.
2. **2 bad rows** (one with a negative total, one with a missing customer) are set aside in quarantine.
3. **27 good rows** pass the checks, and status updates for the same order are merged, leaving **25 current orders**.
4. The **25 orders** are matched with **25 courier updates** to build the Gold table.
5. A metric view defines the KPIs by region once, and a Genie Agent answers the revenue question in plain English.

Every step was run live on Databricks Free Edition, and the real screenshots are in [Live Results](#live-results).

## Architecture Overview

![Architecture diagram of the Retail Order Pulse flow: synthetic JSON files land in a Unity Catalog volume, a Lakeflow pipeline builds Bronze, Silver with quarantine, and Gold, Unity Catalog applies the column mask and metric view for SQL and Genie, and a non-masked serving table feeds Lakebase Postgres](docs/architecture.png)

The data moves through the classic medallion layers, all governed by Unity Catalog:

- **Landing volume:** two small JSON files, one with order events and one with courier updates.
- **Bronze:** Auto Loader reads the landing files into `orders_raw` (29 rows) and `courier_updates_raw` (25 rows). Nothing is cleaned here.
- **Silver:** bad rows are copied to `orders_quarantine` (2 rows). Expectations drop the same bad rows from `orders_validated` (27 rows). AUTO CDC (SCD Type 1) keeps the latest status per order in `orders_current` (25 rows), even when an older update arrives late.
- **Gold:** the materialized view `fulfilled_orders` (25 rows) joins each current order with its courier update. A Unity Catalog column mask on `customer_email` is declared on the materialized view, so readers outside the `pii_readers` group see masked emails. The metric view `order_pulse_metrics` defines net revenue, order count, refund rate, and average delivery hours once, for SQL, dashboards, and Genie.
- **Optional track:** Lakebase Postgres for fast order lookups, described under [Optional Lakebase Track](#optional-lakebase-track).

## Sample Data

The generator is deterministic, so the same seed always produces the same rows.

| File | Rows | What is inside |
|---|---|---|
| `orders_raw_batch.jsonl` | 29 | 25 orders, 2 extra status updates for one order (one newer, one late and older), and 2 bad rows |
| `courier_updates.jsonl` | 25 | One courier delivery update per order |
| `orders_raw.jsonl` | 27 | Only the good order rows, for reference |
| `orders_quarantine.jsonl` | 2 | Only the bad rows, with the reason each one failed |

The two bad rows are easy to spot: `ORD-BAD-001` has a negative total, and `ORD-BAD-002` has an empty customer identifier.

## Repository Layout

```text
databricks-order-pulse-poc/
├── src/order_pulse/          SOLID Python package that generates the sample data
│   ├── models.py             Immutable domain models
│   ├── protocols.py          Narrow contracts (Clock, generators, rules, validator, sinks)
│   ├── generators.py         Deterministic order and courier generators
│   ├── rules.py              Quality rules and the validator
│   ├── sinks.py              Local, Unity Catalog Volume, and in-memory sinks
│   ├── orchestrator.py       Pipeline that wires the injected parts together
│   └── cli.py                Command-line entry point
├── tests/                    Unit tests for generators, rules, sinks, and the pipeline
├── sql/
│   ├── 01_unity_catalog_setup.sql        Schemas, landing volume, email mask function
│   └── 02_metric_view_and_analytics.sql  Metric view, mask check, regional KPI queries
├── pipelines/
│   └── order_pulse_lakeflow.sql          Lakeflow Spark Declarative Pipeline (Bronze to Gold)
├── optional_lakebase_track/  Lakebase serving table, delivery notes SQL, lookup stub, MCP tool spec, return policy
├── docs/
│   ├── architecture.png      Architecture diagram of the full flow
│   ├── results/              Real screenshots from the live Databricks Free Edition run
│   └── experiments/run-01/   Verified experiment run log, JSON evidence, and redacted screenshots
├── databricks.yml            Declarative Automation Bundle definition
├── LICENSE
└── README.md
```

## Prerequisites

- Python 3.10 or newer.
- A Databricks Free Edition workspace (or any workspace with Unity Catalog and serverless compute).
- Optional: the Databricks CLI, for uploading files and deploying the Declarative Automation Bundle (formerly called an Asset Bundle).

## Quickstart (Local)

```bash
git clone https://github.com/santoshshinde2012/databricks-order-pulse-poc.git
cd databricks-order-pulse-poc

python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"

pytest -v
order-pulse --count 25 --seed 42 --sink local --output ./output/landing
```

The generator prints:

```text
Generated valid_orders=27 quarantined_orders=2 courier_updates=25
```

and writes four files under `./output/landing/`: `orders_raw_batch.jsonl` (29 rows, including the 2 bad rows), `courier_updates.jsonl` (25 rows), `orders_raw.jsonl` (27 rows), and `orders_quarantine.jsonl` (2 rows).

Without installing, the same commands work as `PYTHONPATH=src python3 -m pytest -v` and `PYTHONPATH=src python3 -m order_pulse.cli --count 25 --seed 42 --output ./output/landing`.

## Databricks Free Edition Walkthrough

### 1. Set Up Unity Catalog

Open the SQL Editor with the Serverless Starter Warehouse and run `sql/01_unity_catalog_setup.sql`. It creates:

- the schemas `workspace.order_pulse_bronze`, `workspace.order_pulse_silver`, and `workspace.order_pulse_gold`
- the landing volume `/Volumes/workspace/order_pulse_bronze/landing/`
- the masking function `workspace.order_pulse_silver.mask_customer_email`

### 2. Upload the Sample Files

Upload only these two files into the landing volume:

- `orders_raw_batch.jsonl`
- `courier_updates.jsonl`

With the Databricks CLI:

```bash
databricks fs cp ./output/landing/orders_raw_batch.jsonl dbfs:/Volumes/workspace/order_pulse_bronze/landing/orders_raw_batch.jsonl
databricks fs cp ./output/landing/courier_updates.jsonl dbfs:/Volumes/workspace/order_pulse_bronze/landing/courier_updates.jsonl
```

### 3. Run the Lakeflow Pipeline

In the workspace, create a Lakeflow Spark Declarative Pipeline, add `pipelines/order_pulse_lakeflow.sql` as its source, choose serverless compute, and select **Run pipeline**.

Or use the Declarative Automation Bundle:

```bash
databricks bundle deploy -t free_edition
databricks bundle run order_pulse_medallion -t free_edition
```

Add only `pipelines/order_pulse_lakeflow.sql` as a pipeline source, so no other file is read by the pipeline.

The pipeline creates the 6 tables listed in [Live Results](#live-results).

### 4. Create the Metric View and Check the KPIs

Import `sql/02_metric_view_and_analytics.sql` into the SQL Editor and run each statement in order. It creates the metric view `workspace.order_pulse_gold.order_pulse_metrics`, checks the email mask (Query A) and shows the mask definition (Query A2), returns the regional KPIs from the Gold table (Query B), and reads the same measures from the metric view (Query C).

### 5. Ask Genie

1. Open **Genie Agents** and create a new agent named `Retail Order Pulse`.
2. Attach `workspace.order_pulse_gold.fulfilled_orders` and `workspace.order_pulse_gold.order_pulse_metrics`.
3. Ask: `What is net revenue and refund rate by region?`

### Optional Lakebase Track

Lakebase Postgres runs on Free Edition. The `order-pulse-lakebase` project (Postgres 18, with scale-to-zero compute) was created and verified live there. In the Lakebase SQL Editor, the writable `customer_delivery_notes` table was created, one delivery note was inserted, and the query returned `ORD-00001 | Leave package at front gate`, as shown in [Live Results](#live-results).

Synced Tables are also available on Free Edition, with two sync modes: **On-demand** and **Continuous**. A synced table copies a Unity Catalog table into Postgres as a read-only table for fast lookups. There is one platform rule to plan for: a table with Unity Catalog row filters or column masks cannot be synced. Creating a synced table from `workspace.order_pulse_gold.fulfilled_orders` was rejected because that table carries the `customer_email` column mask. Keep the column mask on the governed Gold table, and sync a separate serving table without row filters or column masks that leaves out `customer_email`, instead. A table is used rather than a view, so no mask from the source can carry over.

`optional_lakebase_track/lakebase_sync.sql` creates the serving table `workspace.order_pulse_gold.fulfilled_orders_serving` (all Gold columns except `customer_email`), lists the steps to create the synced table from it in the Lakebase UI, and holds the delivery notes table with its insert and query. The serving table SQL is provided for readers to run; the live run verified the rejection of the masked table and the delivery notes table. The folder also holds a small read-only order lookup stub, an MCP tool spec, and a sample return policy.

## Live Results

The whole flow was verified end to end on Databricks Free Edition with the `workspace` catalog and the 2X-Small Serverless Starter Warehouse, using the SQL and pipeline files in this repository unchanged. All images below are real screenshots from that run.

### Lakeflow Pipeline

The pipeline `retail_order_pulse_pipeline` finished with all 6 tables green, 0 errors, and 0 warnings.

| Layer | Table | Result |
|---|---|---|
| Bronze | `orders_raw` | 29 rows loaded by Auto Loader from the landing volume |
| Bronze | `courier_updates_raw` | 25 rows loaded by Auto Loader |
| Silver | `orders_quarantine` | 2 rows (`ORD-BAD-001`, `ORD-BAD-002`) |
| Silver | `orders_validated` | 27 rows written (93.1%), 2 rows dropped (6.9%) by expectations (`positive_totals`: 1, `valid_customer_id`: 1) |
| Silver | `orders_current` | 25 rows upserted by AUTO CDC (SCD Type 1) |
| Gold | `fulfilled_orders` | 25 rows, materialized view joined with courier updates |

![Lakeflow pipeline graph showing the six tables from the landing volume to the Gold materialized view](docs/results/03-lakeflow-pipeline-graph.png)

*The Lakeflow pipeline graph after a successful run, with row counts on each table.*

### Gold Regional KPIs

| Region | Orders | Net revenue | Refund rate | Avg delivery hours |
|---|---|---|---|---|
| south | 7 | $1,074.50 | 28.57% | 60.1 |
| north | 6 | $1,046.99 | 33.33% | 37.2 |
| west | 6 | $857.03 | 16.67% | 52.9 |
| east | 6 | $757.17 | 0.00% | 70.7 |

In plain words: south leads on net revenue, north has the highest refund rate, and east has no refunds but the slowest deliveries.

![SQL Editor showing Query B, which reads the regional KPIs directly from the Gold fulfilled_orders table](docs/results/01-sql-gold-kpis.png)

*Query B in the SQL Editor, reading the regional KPIs directly from the Gold `fulfilled_orders` table. Query C on the metric view returns the same numbers.*

### Governance, Metric View, and Genie Agent

- **Column mask:** the Unity Catalog column mask declared on the Gold materialized view works. Query A returns `***@example.invalid` for `customer_email` on every row, and Query A2 (`DESCRIBE TABLE EXTENDED`) lists `customer_email` under `# Column Masks` with `workspace.order_pulse_silver.mask_customer_email`.
- **Metric view:** `workspace.order_pulse_gold.order_pulse_metrics` was created, and Query C returns the same regional numbers as Query B.
- **Genie Agent:** the `Retail Order Pulse` agent answered "What is net revenue and refund rate by region?" with charts for net revenue and refund rate by region that match the SQL results.

![Query A in the SQL Editor showing customer_email masked as ***@example.invalid on every row](docs/results/05-column-mask.png)

*Query A: the column mask shows `***@example.invalid` instead of the customer email on every row.*

![Genie Agent answer with charts of net revenue and refund rate by region](docs/results/02-genie-agent.png)

*The Genie Agent answering the regional revenue question in plain English.*

### Lakebase Postgres

![Lakebase SQL Editor showing the customer_delivery_notes table created, one note inserted, and the row ORD-00001 with the note Leave package at front gate](docs/results/04-lakebase-compute.png)

*The Lakebase SQL Editor on the `order-pulse-lakebase` project. The delivery notes table was created, one note was inserted, and the query returns `ORD-00001 | Leave package at front gate`.*

- **Lakebase project:** `order-pulse-lakebase` is active on Free Edition with Postgres 18 and scale-to-zero compute.
- **Operational writes:** `customer_delivery_notes` was created, one row was inserted, and the `SELECT` returned that row.
- **Synced Tables:** Free Edition offers the On-demand and Continuous sync modes. Syncing `fulfilled_orders` directly was rejected because a table cannot have both row or column security and a synced table, so a synced table should read from the non-masked serving table `fulfilled_orders_serving` while the column mask stays on the Gold table.

## Verified Experiments (`docs/experiments/run-01/`)

A set of eight experiments was run on Databricks Free Edition at commit `eb7835c`, starting from the unchanged baseline. Each experiment that changed data ran in its own isolated schema, and the baseline tables were left untouched. **8 passed and 1 was blocked**: the two-viewer dashboard check in Experiment 7 needs two separate user identities, and Free Edition provides only one. Its row-filter and column-mask SQL checks passed.

| # | Experiment | Status | What was verified |
|---|---|---|---|
| 1 | Lakebase sync and freshness | Pass | The Postgres synced table still showed `PLACED` for `ORD-00002` 10.5s after Delta changed it to `SHIPPED`; after the on-demand sync, Postgres showed `SHIPPED` 45.7s after the Delta commit. |
| 2 | Lakeflow Jobs repair | Pass | The repair re-ran only the failed `validate_batch` task and the skipped `publish_summary` task; `extract_batch` kept its first attempt and original batch ID. |
| 3 | Auto Loader checkpoints | Pass | A re-run with no new files kept 1 row; the same payload under a new file name was loaded again, giving 2 identical rows. |
| 4 | Auto Loader schema evolution | Pass | `addNewColumns` retried automatically after a schema change and added `scan_id`; `rescue` kept the schema and stored `scan_id` in `_rescued_data`. |
| 5 | AUTO CDC late updates | Pass | Loading the same three events in opposite orders ended with the same current state, `DELIVERED` at sequence `1700007260`. |
| 6 | Gold grain and courier matches | Pass | A second courier row for one South order raised South from 7 to 8 rows and from 1,074.50 to 1,262.55; one row per order restored 7 rows and 1,074.50. |
| 7 | Unity Catalog and dashboard permissions | Blocked | Two-viewer dashboard sharing could not be tested with one identity. Row filters returned North 6 orders / 1,046.99 and South 7 orders / 1,074.50, each without the other region's known order. |
| 8 | Genie and metric views | Pass | Genie matched the regional KPIs and the overall refund rate of 20.00%, and said which columns were missing for questions the data cannot answer. |

The full run log, with a takeaway for each experiment, the JSON evidence, and redacted screenshots, is in [`docs/experiments/run-01/run-log.md`](docs/experiments/run-01/run-log.md).

## Databricks Objects

| Object | Name |
|---|---|
| Catalog | `workspace` |
| Schemas | `workspace.order_pulse_bronze`, `workspace.order_pulse_silver`, `workspace.order_pulse_gold` |
| Landing volume | `/Volumes/workspace/order_pulse_bronze/landing/` |
| Masking function | `workspace.order_pulse_silver.mask_customer_email` |
| Pipeline | `retail_order_pulse_pipeline` |
| Metric view | `workspace.order_pulse_gold.order_pulse_metrics` |

## Design Notes

The Python package in `src/order_pulse/` follows SOLID principles:

- **Single Responsibility:** each module has one job: models, contracts, generation, validation, writing, orchestration, and command-line wiring.
- **Open/Closed:** new quality rules and new sinks can be added without changing `QualityValidator` or `OrderPulsePipeline`.
- **Liskov Substitution:** `LocalJsonlSink`, `DatabricksVolumeSink`, and `InMemorySink` can replace each other wherever a `RecordSink` is expected.
- **Interface Segregation:** small `Protocol` contracts (`Clock`, `OrderEventGenerator`, `CourierUpdateGenerator`, `QualityRule`, `RecordValidator`, `RecordSink`) instead of large base classes.
- **Dependency Inversion:** `OrderPulsePipeline` receives its generators, validator, and sinks through its constructor and depends only on their contracts. `cli.py` is the only place that picks the concrete classes.

### Add a New Quality Rule

Write a class with a `name` property and a `check` method that returns a `QualityViolation` or `None`, then pass it in the rules list:

```python
from order_pulse.rules import QualityValidator, default_order_rules

rules = (*default_order_rules(), MyNewRule())
validator = QualityValidator(rules)
```

### Add a New Sink

Write a class with a `write(stream_name, records)` method and register it:

```python
from order_pulse.sinks import default_sink_registry

registry = default_sink_registry()
registry.register("my_sink", MySink)
```

### Testing

```bash
pytest -v
```

The tests cover deterministic generation, out-of-order status updates, schema drift in courier files, quarantine routing, custom rules, sink substitution, the landing batch file, and validator substitution using in-memory doubles.

## Free Edition Notes

- Use the existing `workspace` catalog with the schemas `order_pulse_bronze`, `order_pulse_silver`, and `order_pulse_gold`. All SQL and pipeline files default to this layout.
- Import `sql/02_metric_view_and_analytics.sql` into the SQL Editor instead of pasting it, so the YAML indentation of the metric view definition is preserved.
- Upload only `orders_raw_batch.jsonl` for orders. The Bronze loader reads `orders_raw*.jsonl`, so also uploading `orders_raw.jsonl` would load the good rows twice.
- Use serverless compute only. Free Edition provides serverless pipelines and SQL warehouses.
- Free Edition allows one SQL warehouse, limited to 2X-Small, and one active Lakeflow pipeline per pipeline type.
- Free Edition allows one Lakebase project per account, with scale-to-zero compute.
- On another workspace, replace the catalog name `workspace` in the SQL and pipeline files with your own catalog, and pass `--var catalog=<your-catalog>` when deploying the bundle.

## Troubleshooting

| Problem | What to check |
|---|---|
| `pytest: command not found` or `order-pulse: command not found` | Activate the virtual environment and run `python -m pip install -e ".[dev]"`. |
| `orders_raw` has more than 29 rows | Only `orders_raw_batch.jsonl` should be in the landing volume for orders. Remove `orders_raw.jsonl` and refresh the pipeline. |
| `orders_raw` has 27 rows and quarantine is empty | `orders_raw.jsonl` was uploaded instead of `orders_raw_batch.jsonl`. |
| Pipeline fails because the masking function is missing | Run `sql/01_unity_catalog_setup.sql` before the pipeline. |
| Metric view creation fails with a YAML error | Import the SQL file instead of pasting it, so indentation stays intact. |
| Bundle deploy points to an unexpected workspace | Check your Databricks CLI profile and host, or pass `--profile <name>`. |

## Cost

The core track (Unity Catalog, Lakeflow pipeline, serverless SQL warehouse, metric view, and Genie Agent) ran on Databricks Free Edition at no cost, within its fair-usage limits. The optional Lakebase track also ran on Free Edition: the Lakebase project was created, and the delivery notes table was created, written, and queried there.

## License

This project is licensed under the [MIT License](LICENSE).
