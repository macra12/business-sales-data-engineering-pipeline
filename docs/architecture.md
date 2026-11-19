# Architecture and design decisions

## System context

The retail company receives sales, product, customer, and branch data as separate CSV extracts. The pipeline creates a dependable analytical layer for management reporting while retaining raw evidence and rejected records.

## Component flow

```mermaid
flowchart TB
    subgraph Sources
        S1[sales.csv]
        S2[products.csv]
        S3[customers.csv]
        S4[branches.csv]
    end

    subgraph Lake[File-based data lake]
        R[Raw zone: dataset / ingestion date / run]
        P[Processed zone: clean conformed CSV]
        X[Quarantine and quality report]
    end

    subgraph Warehouse[SQLite analytical warehouse]
        F[FactSales]
        D1[DimDate]
        D2[DimProduct]
        D3[DimCustomer]
        D4[DimBranch]
        A[PipelineRun and DataQualityResult]
    end

    subgraph Consumption
        H[Offline HTML report]
        ST[Streamlit dashboard]
        BI[Power BI-ready extracts]
    end

    S1 & S2 & S3 & S4 --> R
    R --> P
    R --> X
    P --> F
    P --> D1 & D2 & D3 & D4
    X --> A
    F --> H & ST & BI
    D1 & D2 & D3 & D4 --> H & ST & BI
```

## Why ETL

The design uses ETL because the warehouse should contain only validated, conformed rows. The transformation stage standardizes source data, resolves safe missing values, and quarantines invalid transactions before any fact load. This makes the warehouse easier to query and protects downstream reports from known defects.

## Storage zones

| Zone | Purpose | Mutability | Example |
|---|---|---|---|
| Source drop | Simulates delivered source exports | Replaced by source owner | `data/source/sales.csv` |
| Raw | Preserves the exact received bytes and hashes | Append-only by run | `data/lake/raw/sales/ingestion_date=.../run_id=.../sales.csv` |
| Processed | Stores validated and standardized data | Append-only by run | `data/lake/processed/run_id=.../sales.csv` |
| Warehouse | Serves dimensional analytics | Current snapshot plus run audit | `outputs/warehouse/sales_warehouse.db` |
| Consumption | Publishes report extracts | Regenerated per successful run | `outputs/dashboard/` |

## Star schema

```mermaid
erDiagram
    DimDate ||--o{ FactSales : date_key
    DimProduct ||--o{ FactSales : product_key
    DimCustomer ||--o{ FactSales : customer_key
    DimBranch ||--o{ FactSales : branch_key

    FactSales {
        int sale_key PK
        string sale_id UK
        int date_key FK
        int product_key FK
        int customer_key FK
        int branch_key FK
        int quantity
        decimal unit_price
        decimal discount_rate
        decimal gross_revenue
        decimal discount_amount
        decimal net_revenue
        string payment_method
    }
```

The grain of `FactSales` is one accepted source transaction. Revenue is additive across date, product, customer segment, and branch.

## Reliability characteristics

- Idempotent warehouse load: a successful run replaces the dimensional snapshot without duplicating facts.
- Traceable ingestion: every raw file receives a SHA-256 hash, source path, raw path, and row count in a run manifest.
- Visible failures: invalid rows go to quarantine; quality threshold violations stop downstream loading.
- Portable execution: the same package functions run from the CLI, tests, and Airflow.
- Deterministic reporting: all analytics read from the warehouse, not directly from source files.

## Production evolution

For higher volume, replace CSV processed storage with Parquet, SQLite with PostgreSQL or a cloud warehouse, and local raw storage with object storage. The package boundaries and dimensional model can remain unchanged.
