# 15–20 minute presentation and demo script

## 0:00–1:30 — Business problem

Introduce the retail scenario, management questions, and Project 1 objective. State that the solution integrates four related source datasets and produces a governed analytical warehouse.

## 1:30–3:30 — Source data and quality problems

Show the four files in `data/source/`. Highlight duplicate identifiers, mixed date formats, currency symbols, inconsistent labels, missing customer and price values, and invalid dimension references.

## 3:30–6:00 — Architecture and ETL decision

Use the architecture slide. Explain that this is ETL because validation and conformance happen before warehouse loading. Point out raw, processed, quarantine, warehouse, and reporting layers.

## 6:00–8:30 — Code structure

Show the repository tree. Open `extract.py`, `transform.py`, and `warehouse.py`. Explain that the CLI, tests, and Airflow DAG reuse the same package functions.

## 8:30–11:00 — Run the pipeline

Execute:

```powershell
.\scripts\run_pipeline.ps1 --run-id recorded_demo
```

Show the raw run partitions, processed files, `quality_report.json`, and `quarantine_sales.csv`. Explain one quarantined record and one safe imputation.

## 11:00–13:30 — Warehouse and queries

Open the schema or run the KPI queries. Explain the `FactSales` grain and four dimensions. Mention foreign keys, positive-value checks, and audit tables.

## 13:30–15:30 — Airflow

Open the Airflow graph for `business_sales_pipeline`. Show the successful ordered tasks and one task log. Explain retry behavior and the quality gate that prevents downstream loading.

## 15:30–17:30 — Analytics

Open `outputs/dashboard/sales_dashboard.html` or the Streamlit dashboard. Walk through total revenue, order count, monthly trend, branch revenue, and product performance.

## 17:30–19:00 — Governance and verification

Summarize source ownership, least-privilege access, customer-email handling, retention, lineage manifests, and quarantine evidence. Run `pytest` and show the passing end-to-end tests.

## 19:00–20:00 — Close

Return to the checklist. Confirm the GitHub repository, slide deck, recorded demo, and group details. Mention production evolution to object storage, Parquet, and a managed warehouse.
