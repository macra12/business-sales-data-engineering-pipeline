# Data governance

## Ownership and stewardship

| Dataset | Business owner | Technical steward | Classification |
|---|---|---|---|
| Sales | Retail operations | Data engineering | Internal |
| Products | Merchandising | Data engineering | Internal |
| Customers | Customer operations | Data engineering | Confidential |
| Branches | Retail operations | Data engineering | Internal |

The source owner approves field meaning and corrections. The data engineering team owns ingestion, validation, lineage, warehouse loading, and incident response.

## Access model

| Role | Raw customer data | Processed data | Warehouse | Reports |
|---|---:|---:|---:|---:|
| Data engineer | Read/write | Read/write | Admin | Read |
| Analyst | No access | Read approved fields | Read | Read |
| Manager | No access | No access | Aggregated views | Read |
| Auditor | Time-limited read | Time-limited read | Audit tables | Read |

Use least privilege. Keep email addresses out of public reports and screenshots. The interactive and HTML reports aggregate results and do not expose customer email.

## Quality controls

- Business keys must be present and unique in each dimension source.
- Sales dates must parse to an approved format.
- Quantity and price must be positive; discounts must stay between 0 and 1.
- Product, non-missing customer, and branch references must resolve to a dimension.
- The pipeline must stop when quarantined sales exceed 20% of input rows.
- Every run must retain its raw manifest, quality report, and quarantine file.

## Retention and privacy

- Raw files: retain for 12 months in restricted storage, then review for deletion under company policy.
- Processed run folders: retain for 90 days unless needed for an audit.
- Warehouse snapshots: retain current analytical data and pipeline audit history.
- Customer contact fields: encrypt at rest in production, restrict to approved roles, and mask in non-production environments.
- Reports: publish only aggregated data; do not expose customer email or direct identifiers.

## Lineage and incident handling

The ingestion manifest records file path, SHA-256 hash, row count, run ID, and ingestion date. Quality failures stop the load. The on-call data engineer reviews `quality_report.json` and `quarantine_sales.csv`, contacts the source owner when correction is needed, and reruns with a new run ID after the source is fixed.
