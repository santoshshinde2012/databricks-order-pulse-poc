# Retail Order Pulse — Databricks Architecture POC

[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-support-yellow.svg)](https://buymeacoffee.com/santoshshin)

A small, reproducible proof of concept that shows how Databricks data engineering, governance, analytics, and AI serving layers work together on one simple online store dataset.

## Use Case in Simple Words

Imagine a small online store. It takes customer orders, receives delivery updates from couriers, and wants to answer one simple question: **how much net revenue and what refund rate does each region have?**

This repository follows a handful of sample orders from start to finish:

1. **29 order rows** land in the Bronze layer, exactly as they arrived.
2. **2 bad rows** (a negative total and a missing customer) are set aside in quarantine.
3. **27 good rows** pass the checks, and duplicate status updates are merged so **25 current orders** remain.
4. The **25 orders** are matched with **25 courier updates** to build the Gold table.
5. A metric view and a Genie Agent answer the regional revenue question from that Gold table.

## The Sample Data

The generator creates a tiny, deterministic dataset (same seed, same rows every time):

| File | Rows | What is inside |
|---|---|---|
| `orders_raw_batch.jsonl` | 29 | 25 orders, 2 extra status updates for one order (one newer, one late and older), and 2 bad rows |
| `courier_updates.jsonl` | 25 | One courier delivery update per order |
| `orders_raw.jsonl` | 27 | Only the good order rows, for reference |
| `orders_quarantine.jsonl` | 2 | Only the bad rows, with the reason each one failed |

The two bad rows are easy to spot: `ORD-BAD-001` has a negative total, and `ORD-BAD-002` has an empty customer identifier.

## Live Databricks Run Results

The full flow was run on **Databricks Free Edition** with the `workspace` catalog and the 2X-Small Serverless Starter Warehouse.

### Lakeflow pipeline record counts

The Lakeflow Spark Declarative Pipeline `retail_order_pulse_pipeline` finished with all 6 tables green, 0 errors, and 0 warnings.

| Layer | Table | Result |
|---|---|---|
| Bronze | `orders_raw` | 29 rows loaded by Auto Loader from the landing volume |
| Bronze | `courier_updates_raw` | 25 rows loaded by Auto Loader |
| Silver | `orders_quarantine` | 2 rows (`ORD-BAD-001`, `ORD-BAD-002`) |
| Silver | `orders_validated` | 27 rows written (93.1%), 2 rows dropped (6.9%) by expectations (`positive_totals`: 1, `valid_customer_id`: 1) |
| Silver | `orders_current` | 25 rows upserted by AUTO CDC (SCD Type 1) |
| Gold | `fulfilled_orders` | 25 rows, materialized view joined with courier updates |

![Lakeflow pipeline graph with all six tables completed](docs/results/03-lakeflow-pipeline-graph.png)

![Data quality and medallion flow with the live record counts](docs/results/chart-pipeline-quality-funnel.png)

### Gold regional KPIs

| Region | Orders | Net revenue | Refund rate | Avg delivery hours |
|---|---|---|---|---|
| south | 7 | $1,074.50 | 28.57% | 60.1 |
| north | 6 | $1,046.99 | 33.33% | 37.2 |
| west | 6 | $857.03 | 16.67% | 52.9 |
| east | 6 | $757.17 | 0.00% | 70.7 |

In plain words: south leads on net revenue, north has the highest refund rate, and east has no refunds but the slowest deliveries.

![SQL Editor result for the Gold regional KPI query](docs/results/01-sql-gold-kpis.png)

![Regional KPI charts built from the live Gold results](docs/results/chart-regional-kpis.png)

### Governance, metric view, and Genie Agent

- **Column mask:** the Unity Catalog function `workspace.order_pulse_silver.mask_customer_email` was verified. `customer_email` returns `***@example.invalid` on every row of the Gold table.
- **Metric view:** `workspace.order_pulse_gold.order_pulse_metrics` was created and verified, defining net revenue, order count, refund rate, and average delivery hours once.
- **Genie Agent:** the `Retail Order Pulse` agent, attached to `fulfilled_orders` and `order_pulse_metrics`, answered "What is net revenue and refund rate by region?" with a bar chart and a regional breakdown that match the SQL results to the cent.

![Genie Agent answer with regional net revenue and refund rate](docs/results/02-genie-agent.png)

### Lakebase Postgres

The Lakebase Postgres projects page is available on Free Edition, and the **Create project** button is enabled, so the optional Lakebase track can be explored there.

![Lakebase Postgres projects page on Databricks Free Edition](docs/results/04-lakebase-compute.png)

### Free Edition notes

- Use the existing `workspace` catalog with the schemas `order_pulse_bronze`, `order_pulse_silver`, and `order_pulse_gold`. All SQL and pipeline files default to this layout.
- Import `sql/02_metric_view_and_analytics.sql` into the SQL Editor instead of pasting it, so the YAML indentation of the metric view definition is preserved.
- Upload only `orders_raw_batch.jsonl` for orders. The Bronze loader reads `orders_raw*.jsonl`, so also uploading `orders_raw.jsonl` would load the good rows twice.
- Use serverless compute only; Free Edition provides serverless pipelines and SQL warehouses.

## Databricks Objects

| Object | Name |
|---|---|
| Catalog | `workspace` |
| Schemas | `workspace.order_pulse_bronze`, `workspace.order_pulse_silver`, `workspace.order_pulse_gold` |
| Landing volume | `/Volumes/workspace/order_pulse_bronze/landing/` |
| Masking function | `workspace.order_pulse_silver.mask_customer_email` |
| Metric view | `workspace.order_pulse_gold.order_pulse_metrics` |

On a paid workspace you can replace the catalog name `workspace` with your own catalog and keep the same schema names. For bundle deployments, pass `--var catalog=<your-catalog>` to set the pipeline catalog.

## SOLID Python Architecture

The synthetic generator and local validation runner in `src/order_pulse/` follow SOLID principles strictly:

- **Single Responsibility:** Immutable domain models (`models.py`), deterministic generators (`generators.py`), quality rules (`rules.py`), sinks (`sinks.py`), orchestration (`orchestrator.py`), and CLI wiring (`cli.py`) each own one clear job.
- **Open/Closed:** New `QualityRule` strategies and `RecordSink` implementations register cleanly without modifying `QualityValidator` or `OrderPulsePipeline`.
- **Liskov Substitution:** `LocalJsonlSink`, `DatabricksVolumeSink`, and `InMemorySink` are drop-in substitutes implementing `RecordSink`.
- **Interface Segregation:** Narrow `Protocol` definitions (`Clock`, `OrderEventGenerator`, `CourierUpdateGenerator`, `QualityRule`, `RecordSink`) replace bloated base classes.
- **Dependency Inversion:** `OrderPulsePipeline` depends strictly on injected abstractions via its constructor.

## Free vs Paid Budget Estimates

*All figures below are estimates for a solo developer running light synthetic demos. Actual billing depends on cloud provider, region, and active runtime hours.*

| Track | Architectures Covered | Environment | Estimated Cost / Credits (Estimate) |
|---|---|---|---|
| **Core Track (Free)** | Serverless compute, Unity Catalog, Auto Loader, Lakeflow pipeline (Bronze/Silver/Gold + AUTO CDC + expectations), 2X-Small Serverless SQL Warehouse, Metric View, AI/BI Dashboard, basic Genie Agent | **Databricks Free Edition** | **$0** (estimate; free fair-usage quota) |
| **Operational + Agent Track (Optional)** | Core Track + Lakebase Postgres synced table, Databricks App, Databricks AI Search, Unity Gateway, MLflow tracing, Agent Bricks sandbox, short Real-Time Mode burst | **Databricks Free Edition** (Lakebase projects reachable), **14-Day Free Trial**, or **Pay-As-You-Go Workspace** | **$0 on Free Edition or during trial** (estimates; fair-usage limits apply) or **~$25–$60/month** (estimate) for light personal pay-as-you-go runs |

## Quickstart

### 1. Run Unit Tests and Generate the Sample Files Locally

```bash
pytest -v
PYTHONPATH=src python3 -m order_pulse.cli --count 25 --seed 42 --sink local --output ./output/landing
```

This writes four newline-delimited JSON files under `./output/landing/`: `orders_raw_batch.jsonl`, `courier_updates.jsonl`, `orders_raw.jsonl`, and `orders_quarantine.jsonl`.

### 2. Set Up Unity Catalog

Run `sql/01_unity_catalog_setup.sql` on the Serverless SQL Warehouse. It creates the three schemas, the landing volume, and the email masking function.

### 3. Upload the Sample Files

Upload only these two files into `/Volumes/workspace/order_pulse_bronze/landing/`:

- `orders_raw_batch.jsonl`
- `courier_updates.jsonl`

With the Databricks CLI:

```bash
databricks fs cp ./output/landing/orders_raw_batch.jsonl dbfs:/Volumes/workspace/order_pulse_bronze/landing/orders_raw_batch.jsonl
databricks fs cp ./output/landing/courier_updates.jsonl dbfs:/Volumes/workspace/order_pulse_bronze/landing/courier_updates.jsonl
```

### 4. Run the Lakeflow Pipeline

In the workspace, create a Lakeflow Spark Declarative Pipeline from `pipelines/order_pulse_lakeflow.sql` and select **Run pipeline**. Or use the Asset Bundle:

```bash
databricks bundle deploy -t free_edition
databricks bundle run order_pulse_medallion -t free_edition
```

Expect the record counts in the results table above.

### 5. Create the Metric View and Check the KPIs

Import `sql/02_metric_view_and_analytics.sql` and run each statement: it creates the metric view, checks the email mask, and returns the regional KPIs.

### 6. Ask Genie

Create a Genie Agent, attach `workspace.order_pulse_gold.fulfilled_orders` and `workspace.order_pulse_gold.order_pulse_metrics`, and ask: "What is net revenue and refund rate by region?"
