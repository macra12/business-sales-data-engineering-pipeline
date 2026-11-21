# Connect the sales report to Snowflake

The supplied Power BI project already contains its charts, measures, and relationships. It opens in Import mode. To run it using local files, follow the [README](../README.md#open-the-power-bi-report). For Snowflake, first load the sales tables, then connect the report.

## 1. Load the sales warehouse

Run the local pipeline from the repository root. In the same PowerShell session, set the account identifier from your Snowflake account details.

```powershell
$env:SALES_SNOWFLAKE_ACCOUNT = "YOUR_ORG-YOUR_ACCOUNT"
.\.venv\Scripts\python.exe scripts/sync_snowflake.py --worksheet
```

Replace the example identifier with your actual organization and account. In Snowsight, upload `outputs/snowflake/sync_sales.sql` to your workspace. Select the target account, a running or auto-resuming compute warehouse, and a role with permission to create the project database. Use **Run all**. The worksheet loads seven tables into `BUSINESS_SALES_PROJECT.ANALYTICS`. Its final result for the sample is:

| ORDERS | UNITS | NET_REVENUE_THB | NET_REVENUE_KHR |
| ---: | ---: | ---: | ---: |
| 24 | 108 | 26,305.30 | 3,374,541.07 |

Keep the generated worksheet private. It contains the warehouse records.

## 2. Choose a reader login

Use an existing login with usage on the compute warehouse, database and schema, and read access to the five reporting tables. If your course account needs a dedicated Power BI login, an account administrator can run [reader setup](../sql/setup_power_bi_reader.sql), then [token generation](../sql/generate_power_bi_token.sql). Enter the same account identifier in both worksheets. Run reader setup from the network used by Power BI Desktop because the worksheet applies a network policy to the service login.

Copy a newly issued token directly into the Snowflake password field for `POWER_BI_SALES`. Keep tokens out of source files, screenshots and chat. A token expires after the configured 15 days. A Power BI Service refresh may use a different network and requires its own authorized connection.

## 3. Refresh the existing report

Open `powerbi/Retail Sales Performance.pbip` in Power BI Desktop. Choose **Home → Transform data ▼ → Edit parameters**.

| Parameter | Value for Snowflake |
| --- | --- |
| **LocalSalesFile** | Clear this field. A nonempty path selects the local warehouse export. |
| **SnowflakeServer** | Account hostname ending in `.snowflakecomputing.com`, without `https://` or a Snowsight path |
| **SalesWarehouse** | Compute warehouse name used for the load, such as `COMPUTE_WH` |

Apply the parameters, select **Home → Refresh**, and sign in when prompted. Confirm the report shows 24 orders for the unfiltered sample. A fresh clone contains the report definition and builds its data cache on first refresh. [Microsoft Snowflake connector reference](https://learn.microsoft.com/en-us/power-query/connectors/snowflake)

| Symptom | What to check |
| --- | --- |
| Empty visuals after opening a clone | Refresh and inspect the first error. For local mode, check that **LocalSalesFile** is the full path to the generated `power_bi.json`. Clear report filters before comparing totals. |
| Database missing or unauthorized | Confirm the account and role used by Power BI can read `BUSINESS_SALES_PROJECT.ANALYTICS.FACTSALES`. Run the worksheet's final query in that account. |
| Credentials rejected | Check the configured hostname and the saved credential under **Data source settings**. For a token login, check expiration and the authorized network. |

## Repeat uploads

For the command line, install the Snowflake extra and use a named writer profile with the same account, role and warehouse.

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[snowflake]"
.\.venv\Scripts\python.exe scripts/sync_snowflake.py --connection sales_project
```

For Airflow, place the writer profile in the private `.snowflake/connections.toml`, set `SALES_SNOWFLAKE_ACCOUNT` and `SALES_SNOWFLAKE_CONNECTION` in the Compose environment, and redeploy the configuration. Without a profile, the DAG exports the worksheet and skips the remote upload.

The model uses stored KHR amounts where available. Older THB-only imports use the January–March 2026 reporting rates. For later months, add verified rates to [monthly_fx.csv](../config/monthly_fx.csv), rerun the ETL, and publish the converted amounts before refreshing Power BI.
