# Business sales data pipeline

This project turns sales, product, customer, and branch CSV files into a retail sales report. Python validates the records and loads a SQLite star schema. Power BI can read the local report export or the same sales tables in Snowflake. Apache Airflow runs the pipeline for repeatable loads.

## Run the sample

From the repository root on Windows, use Python 3.11 or later.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m business_sales_pipeline
(Resolve-Path .\outputs\dashboard\power_bi.json).Path
```

The last command prints the full file path to use in Power BI. On Linux or macOS, use `.venv/bin/python` for the install and run commands. To see the results in a browser, open `outputs/dashboard/sales_dashboard.html`.

## Open the Power BI report

1. Open [Retail Sales Performance.pbip](powerbi/Retail%20Sales%20Performance.pbip) in Power BI Desktop. Keep the adjacent `.Report` and `.SemanticModel` folders together.
2. Open **Home → Transform data ▼ → Edit parameters**. Paste the full path printed above into **LocalSalesFile** and select **OK**. If you are in Power Query Editor, use **Home → Manage Parameters**, then **Close & Apply**.
3. Select **Home → Refresh**. The report includes the six KPI cards, revenue by month and branch, customer segments, and product detail. After changing a source CSV, rerun the pipeline and refresh the report.

For a **Snowflake connection**, clear **LocalSalesFile**, set **SnowflakeServer** and **SalesWarehouse**, and refresh after loading the warehouse. The two settings alone do not create the sales tables. Follow the [Snowflake load and Power BI connection guide](docs/power_bi_guide.md).

### Expected results

The sample covers January through March 2026. Of 31 source sales rows, 24 were accepted, six were quarantined, and one duplicate was removed. Source prices are in Thai baht. The pipeline converts each sale at its month's rate to report in Cambodian riel.

| Orders | Units sold | Known customers | Net revenue | Average order value |
| ---: | ---: | ---: | ---: | ---: |
| 24 | 108 | 6 | ៛3,374,541.07 | ៛140,605.88 |

Power BI displays whole riel on the cards. Compare the underlying figures with `outputs/dashboard/kpi_summary.json`.

## What a run produces

| Location | Contents |
| --- | --- |
| `data/source/` | Four sample CSV files with anonymized customer labels |
| `data/lake/raw/` | Source files partitioned by dataset, ingestion date and run, plus a manifest |
| `data/lake/processed/` | Cleaned records, rejected sales with reasons, and quality results for each run |
| `outputs/warehouse/sales_warehouse.db` | Sales fact table, four dimensions, and pipeline audit tables |
| `outputs/dashboard/` | Power BI input, offline HTML report, summary and four KPI extracts |
| `powerbi/` | Report layout, measures, relationships and connection parameters |

The ETL step cleans data before loading it. Missing sale prices can use the catalog price. Malformed prices and invalid references go to quarantine. A run fails its quality gate if more than 20% of source sales are rejected. See the [data dictionary](docs/data_dictionary.md), [architecture](docs/architecture.md) and [governance notes](docs/governance.md).

## Run with Airflow

```sh
docker compose up -d --build
```

Open [Airflow](http://localhost:8082), sign in with the local standalone credentials, and trigger `business_sales_pipeline`. After ingest, validation and load, the DAG publishes the reports and exports a Snowflake worksheet. The upload task runs when a writer profile is configured. [Verified Airflow run](docs/airflow_run_evidence.md)

## Checks and submission

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pytest
```

The tests run the pipeline in a temporary warehouse and check sales totals, dimension relationships, quarantine, KHR conversion, and reloading older data. Credentials, warehouse files, customer exports and Power BI caches stay outside Git.

[Presentation](output/presentation/index.html) · [Demo script](docs/demo_script.md) · [Submission checklist](docs/submission_checklist.md)
