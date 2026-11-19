# Submission checklist

## Identity

- Group number: **[Group Number]**
- Members: **[Member Names]**

Replace both placeholders here and on the presentation title slide.

## Required deliverables

- [x] Project source code, sample inputs, and setup instructions included
- [x] Four related source datasets with documented fields
- [x] Raw data lake organized by dataset, ingestion date, and run
- [x] Repeatable ETL pipeline with cleaning, validation, and quarantine
- [x] Star schema with `FactSales`, `DimDate`, `DimProduct`, `DimCustomer`, and `DimBranch`
- [x] Apache Airflow DAG with ordered task dependencies
- [x] Successful Airflow run recorded in `docs/airflow_run_evidence.md`
- [x] Governance, access, quality, privacy, and field documentation
- [x] Offline HTML dashboard, Streamlit dashboard, and Power BI-ready extracts
- [x] Self-contained slide presentation and editable outline in `output/presentation/`
- [x] 15–20 minute recording script
- [ ] Record the final presentation and successful demo
- [ ] Replace group and member placeholders
- [x] GitHub source repository prepared for submission
- [ ] Add screenshots of a successful Airflow run and final dashboard if the instructor requires static evidence

## Final validation commands

```powershell
pip install -e ".[dev]"
ruff check .
pytest
.\scripts\run_pipeline.ps1 --run-id final_submission
```

Verify that the HTML dashboard opens, the Airflow DAG imports without errors, the recording stays within 15–20 minutes, and no personal customer information appears in the presentation or video.
