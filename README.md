# Retail Order Pulse — Databricks Architecture POC

[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-support-yellow.svg)](https://buymeacoffee.com/santoshshin)

A clean, reproducible proof of concept demonstrating how modern Databricks data engineering, governance, analytics, and AI serving layers work together on one synthetic online store dataset.

## Use Case in Simple Words

Imagine a small online store that takes customer orders, receives courier delivery JSON files, answers daily revenue questions for leadership, and helps customers check delayed deliveries.

Instead of building disconnected toy scripts, this repository moves one synthetic dataset through the full stack:

1. **Unity Catalog Governance:** One catalog with Bronze, Silver, and Gold schemas, a governed landing volume, group-based read grants, and a column mask protecting customer emails.
2. **Lakeflow Ingestion and Medallion:** Auto Loader ingests raw checkout events and courier JSON files into Bronze streaming tables. Declarative expectations quarantine negative totals and missing customer identifiers, AUTO CDC resolves out-of-order status updates into Silver, and a Gold materialized view publishes the serving contract.
3. **Serverless SQL, Metric Views, and Genie:** Shared business measures (net revenue, refund rate, average delivery hours) live once in Unity Catalog and serve SQL queries, AI/BI dashboards, and curated Genie Agents consistently.
4. **Optional Paid Track (Lakebase + Agent Bricks):** Syncs Gold order status into Lakebase Postgres for millisecond app reads, indexes store return policies in Databricks AI Search, exposes a narrow read-only MCP lookup tool, routes models via Unity Gateway, and logs MLflow traces.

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
| **Operational + Agent Track (Optional Paid)** | Core Track + Lakebase Postgres synced table, Databricks App, Databricks AI Search, Unity Gateway, MLflow tracing, Agent Bricks sandbox, short Real-Time Mode burst | **14-Day Free Trial** or **Pay-As-You-Go Workspace** | **$0 during trial** (~$5–$15 cloud infra estimate) or **~$25–$60/month** (estimate) for light personal runs |

## Quickstart

### 1. Run Unit Tests and Generate Synthetic Landing Files Locally

```bash
pytest -v
PYTHONPATH=src python3 -m order_pulse.cli --count 25 --seed 42 --sink local --output ./output/landing
```

This writes three newline-delimited JSON files under `./output/landing/`:
- `orders_raw.jsonl` (valid checkout events plus intentional out-of-order CDC updates)
- `orders_quarantine.jsonl` (intentional malformed rows with violation reasons)
- `courier_updates.jsonl` (courier milestones including schema-drift fields for Auto Loader)

### 2. Deploy the Core Track on Databricks Free Edition

1. Authenticate the Databricks CLI (`databricks auth login --host <your-workspace-url>`).
2. Run `sql/01_unity_catalog_setup.sql` on your Serverless SQL Warehouse.
3. Upload the generated `.jsonl` files into `/Volumes/order_pulse/bronze/landing/`.
4. Deploy and run the Lakeflow pipeline with `databricks bundle deploy -t free_edition` and `databricks bundle run order_pulse_medallion -t free_edition`.
5. Run `sql/02_metric_view_and_analytics.sql` to validate the Gold serving contract and create the Unity Catalog Metric View for AI/BI dashboards and Genie Agents.
