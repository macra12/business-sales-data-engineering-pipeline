# Business Sales Data Engineering Pipeline

An end-to-end ETL project for a multi-branch retailer. The pipeline preserves source files in a raw data lake, validates and standardizes retail data, loads a star schema into SQLite, and publishes business-ready analytics.

The sample run accepts 24 transactions from 31 source rows, quarantines six, and removes one duplicate. Applying each sale month's exchange rate to the recorded THB 26,305.30 produces KHR 3,374,541.07 in net revenue.

## Business objective

Management needs one dependable view of revenue, product performance, customer activity, and branch performance. Source data arrives as separate CSV files with duplicate keys, mixed dates, inconsistent labels, missing values, and invalid transactions.

This implementation uses **ETL**: it extracts source files into immutable raw storage, cleans and conforms the data before loading, and then loads validated rows into the analytical warehouse. Transforming before load prevents known-invalid transactions from entering `FactSales`.

## Architecture

```mermaid
flowchart LR
    A[CSV source drop] --> B[Raw data lake]
    B --> C[Validation and cleaning]
    C --> D[Processed data]
    C --> Q[Quarantine and quality report]
    D --> E[SQLite star schema]
    E --> F[HTML and Streamlit analytics]
    E --> G[Power BI connection]
    H[Apache Airflow] -. orchestrates .-> B
    H -. orchestrates .-> C
    H -. orchestrates .-> E
    H -. orchestrates .-> F
```

Pipeline order: `ingest` → `validate_and_clean` → `load` → `publish_report`.

## Repository structure

```text
.
├── airflow/
│   ├── dags/business_sales_pipeline.py   # Airflow TaskFlow DAG
│   └── Dockerfile                        # Reproducible Airflow image
├── config/settings.toml                  # Paths and quality thresholds
├── dashboard/app.py                      # Interactive Streamlit report
├── data/
│   ├── source/                           # Four supplied CSV datasets
│   └── lake/
│       ├── raw/                          # Immutable dataset/date/run partitions
│       └── processed/                    # Clean rows and quarantined records
├── docs/                                 # Architecture, governance, demo, submission guide
├── outputs/                              # Warehouse, dashboard, and KPI extracts
├── scripts/                              # Cross-platform run helpers
├── sql/                                  # Star schema and KPI queries
├── src/business_sales_pipeline/          # Production pipeline package
└── tests/                                # End-to-end and quality tests
```

See [docs/architecture.md](docs/architecture.md) for component responsibilities and data flow. A verified Airflow run is documented in [docs/airflow_run_evidence.md](docs/airflow_run_evidence.md).

## Source datasets

The committed customer records use demo labels and reserved example addresses. Use private storage for operational inputs, credentials, logs, warehouse exports, and Power BI caches.

| Dataset | Grain | Primary key | Purpose |
|---|---|---|---|
| `sales.csv` | One sales transaction | `sale_id` | Dates, quantity, price, discount, payment, and dimension references |
| `products.csv` | One product | `product_id` | Product name, category, and list price |
| `customers.csv` | One customer | `customer_id` | Customer name, contact field, and segment |
| `branches.csv` | One retail branch | `branch_id` | Standard branch name, city, and region |

The detailed field definitions live in [docs/data_dictionary.md](docs/data_dictionary.md).

## Quick start

Requirements: Python 3.11 or later.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python -m business_sales_pipeline
pytest
```

Windows shortcut:

```powershell
.\scripts\run_pipeline.ps1
```

The run creates:

- `data/lake/raw/<dataset>/ingestion_date=<date>/run_id=<run>/` with source-preserving snapshots
- `data/lake/processed/run_id=<run>/` with clean data, quarantine rows, and a quality report
- `outputs/warehouse/sales_warehouse.db` with the star schema
- `outputs/dashboard/sales_dashboard.html` with an offline business report
- KPI CSV extracts beside the HTML report for Power BI or spreadsheet use

## Data quality policy

The pipeline applies explicit, auditable rules:

- Keeps the first record for duplicate business keys and reports every duplicate count.
- Standardizes dates to `YYYY-MM-DD`, category and segment labels, branch text, payment methods, currency values, and discount percentages.
- Replaces a missing sales price with the product list price when the product is valid.
- Maps a missing customer reference to `CUST_UNKNOWN` so walk-in sales remain measurable.
- Quarantines invalid dates, non-positive quantities or prices, invalid discounts, and unknown product, customer, or branch references.
- Fails the transformation when quarantined sales exceed the configured 20% threshold.

Every run writes `quality_report.json`; invalid transactions remain in `quarantine_sales.csv` with a reason.

## Data warehouse

`FactSales` uses one accepted sales transaction as its grain. It joins to:

- `DimDate`
- `DimProduct`
- `DimCustomer`
- `DimBranch`

`PipelineRun` and `DataQualityResult` store operational audit evidence. Foreign keys and check constraints protect fact integrity. See [sql/schema.sql](sql/schema.sql).

## Airflow demo

Start the reproducible Airflow environment:

```powershell
docker compose up --build
```

Open `http://localhost:8082`, sign in with the credentials printed by the Airflow standalone container, and trigger `business_sales_pipeline`. After the warehouse loads, the DAG publishes the dashboard and creates a Snowflake worksheet. A configured writer profile enables the final upload task. See [Snowflake setup](docs/power_bi_guide.md).

Stop the environment after the demo:

```powershell
docker compose down
```

## Analytics

Open `outputs/dashboard/sales_dashboard.html` in a browser for the no-server report.

Both the offline report and the Streamlit dashboard support month, branch, and category
filters. Use the chart checkboxes or **Show all charts** to choose visuals. Drag a chart
by its grip or use its arrow buttons to change its position. The browser remembers chart
selection and order when local storage is available. Revenue figures are in Cambodian riel.

For an interactive local report:

```powershell
streamlit run dashboard/app.py
```

Power BI can connect to the generated KPI CSVs or to SQLite through an ODBC connector. Use the star-schema relationships described in [docs/power_bi_guide.md](docs/power_bi_guide.md).

## Verification

```powershell
ruff check .
pytest
```

The tests run the full pipeline in an isolated temporary directory, assert the accepted and rejected row counts, verify that all fact rows join to dimensions, and confirm valid business values.

## Submission package

- Source repository: [GitHub project](https://github.com/macra12/business-sales-data-engineering-pipeline).
- Slide presentation: open `output/presentation/index.html` in a browser and press `F` for full screen.
- 15–20 minute recording: follow [docs/demo_script.md](docs/demo_script.md).
- Group information: complete the placeholders in [docs/submission_checklist.md](docs/submission_checklist.md).
