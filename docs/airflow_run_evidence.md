# Airflow successful run evidence

Verification date: 2026-11-19
DAG: `business_sales_pipeline`
Run ID: `khr_sales_reconciliation_20261119`
Final state: **success**

## Task states

| Task | State | Start time UTC | End time UTC |
|---|---|---|---|
| `ingest` | success | 02:25:02 | 02:25:03 |
| `validate_and_clean` | success | 02:25:07 | 02:25:07 |
| `load` | success | 02:25:11 | 02:25:11 |
| `export_snowflake` | success | 02:25:15 | 02:25:16 |
| `publish_report` | success | 02:25:19 | 02:25:19 |
| `sync_snowflake` | skipped | 02:25:24 | 02:25:24 |

The original project run produced 24 accepted sales, 108 units, and KHR 3,374,541.07 in net revenue. The optional live upload requires a writer profile. The anonymized submission copy produced the same totals in a separate local pipeline run.

## Verification commands

```powershell
docker exec finalproject-airflow-1 airflow dags list-import-errors
docker exec finalproject-airflow-1 airflow dags trigger business_sales_pipeline --run-id khr_sales_reconciliation_20261119
docker exec finalproject-airflow-1 airflow dags list-runs -d business_sales_pipeline --output json
docker exec finalproject-airflow-1 airflow tasks states-for-dag-run business_sales_pipeline khr_sales_reconciliation_20261119
```

The DAG imported without errors. Airflow executed the complete dependency chain and produced the warehouse and analytics outputs mounted in the project workspace.
