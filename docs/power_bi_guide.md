# Power BI guide

## Opening the Power BI project

Open `powerbi/Retail Sales Performance.pbip`. In **Home > Transform data > Edit parameters**, enter your Snowflake hostname for **SnowflakeServer** and your compute warehouse for **SalesWarehouse**. Select **Refresh** and sign in locally. The repository contains the report definition. The import cache is built on your machine.

## Recommended import

Use the CSV files in `outputs/dashboard/` for the simplest demonstration:

- `monthly_sales.csv`
- `branch_performance.csv`
- `product_performance.csv`
- `category_performance.csv`

Alternatively, install a SQLite ODBC driver and connect Power BI Desktop to `outputs/warehouse/sales_warehouse.db`.

## Publish the warehouse to Snowflake

Set `SALES_SNOWFLAKE_ACCOUNT` to your organization-account identifier in the
shell running the export (or in a private Compose `.env` file). Enter that same
identifier in both optional administrator worksheets. Run the worksheets in order.

| Worksheet | Role | Result |
|---|---|---|
| `outputs/snowflake/sync_sales.sql` | SYSADMIN | Loads and checks the seven sales warehouse tables. |
| `sql/setup_power_bi_reader.sql` | ACCOUNTADMIN | Creates the service login, grants read access to the five reporting tables and applies an IPv4 network policy to the service login only. |
| `sql/generate_power_bi_token.sql` | ACCOUNTADMIN | Returns the service login's 15-day token secret on first creation. Copy it directly to the Power BI password field. |

Select an existing warehouse in the new account for all three worksheets. In
Power BI Desktop, start a new Snowflake connection with server
`<organization>-<account>.snowflakecomputing.com`, that warehouse, and username
`POWER_BI_SALES`. Use the Snowflake authentication option and the token issued
by this account. The network policy uses the IPv4 address Snowflake sees for
the setup worksheet. A different Desktop egress IP or a Power BI Service
refresh needs its own authorized network access.

From the project root, activate the Python environment and run:

```powershell
$env:SALES_SNOWFLAKE_ACCOUNT = "YOUR_ORG-YOUR_ACCOUNT"
python scripts/sync_snowflake.py --worksheet
```

Open the generated `outputs/snowflake/sync_sales.sql` in a Snowsight SQL worksheet.
Select a compute warehouse and a role that can create the project database (such as
`SYSADMIN` for the first run). Choose **Run all**. The script creates
`BUSINESS_SALES_PROJECT.ANALYTICS`, copies the four dimensions, sales facts and two
audit tables, and verifies row counts and net revenue before committing. The last
query shows orders, units and revenue. The generated worksheet contains warehouse
data, including customer contact fields, and is excluded from Git.

To repeat the sync directly with a named Snowflake Python connection profile that
specifies your account, role, warehouse and authentication method, run:

```powershell
python -m pip install -e ".[snowflake]"
python scripts/sync_snowflake.py --connection sales_project
```

In Power BI Desktop, choose **Get data → Snowflake**, enter the account server and
the same compute warehouse, then select **Import** and sign in. In Navigator, open
`BUSINESS_SALES_PROJECT → ANALYTICS` and select `FACTSALES` and the four `DIM` tables.
Refresh the report after each warehouse sync.

## Model relationships

For the warehouse connection, create one-to-many, single-direction relationships:

- `DimDate[date_key]` to `FactSales[date_key]`
- `DimProduct[product_key]` to `FactSales[product_key]`
- `DimCustomer[customer_key]` to `FactSales[customer_key]`
- `DimBranch[branch_key]` to `FactSales[branch_key]`

Mark `DimDate[full_date]` as the date column.

## Cambodian riel reporting

Open `powerbi/Retail Sales Performance.pbip` for the report in Cambodian riel
(KHR, ៛). The pipeline converts accepted sales using the sale month's rate and
writes KHR amounts to SQLite for upload to Snowflake. Power BI keeps the original
sales import columns so existing cached sales remain available when opening the
project. After a refresh, it uses Snowflake's `NET_REVENUE_KHR` and
`DISCOUNT_AMOUNT_KHR` by sale ID when available. For older imports it converts
the recorded THB amounts using the January–March 2026 rates below. A sale with
neither stored KHR nor a supported rate produces a missing-rate error.
Average order value divides net revenue by distinct orders. The report displays
whole riel. Refresh it after syncing the warehouse.

The rates in `config/monthly_fx.csv` divide HMRC's KHR per pound by its THB per
pound for the same month. Add a verified rate before processing a new month.

The Airflow DAG exports `outputs/snowflake/sync_sales.sql` on each successful load.
For automatic uploads, configure a Snowflake writer profile in the project's
private `.snowflake/connections.toml`, set `SALES_SNOWFLAKE_CONNECTION` to the
profile name in the Compose environment, and deploy the updated configuration.
Without a configured profile the upload task shows **Skipped**.

| Sale month | KHR per GBP | THB per GBP | Source |
|---|---:|---:|---|
| January 2026 | 5,343.3220 | 42.0047 | [HMRC January rates](https://www.trade-tariff.service.gov.uk/exchange_rates/view/2026-1) |
| February 2026 | 5,395.9783 | 41.7131 | [HMRC February rates](https://www.trade-tariff.service.gov.uk/exchange_rates/view/2026-2) |
| March 2026 | 5,452.0894 | 42.4965 | [HMRC March rates](https://www.trade-tariff.service.gov.uk/exchange_rates/view/2026-3) |

## Suggested report page

- KPI cards: Net Revenue, Orders, Units Sold, Average Order Value.
- Line chart: Net Revenue by `DimDate[full_date]` or month.
- Bar chart: Net Revenue by `DimBranch[branch_name]`.
- Bar chart: Net Revenue and Units Sold by product or category.
- Slicers: date, region, branch, category, customer segment.

Keep customer email out of the report canvas and published semantic model.
