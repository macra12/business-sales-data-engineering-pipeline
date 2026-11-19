PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS DimDate (
    date_key INTEGER PRIMARY KEY,
    full_date TEXT NOT NULL UNIQUE,
    day INTEGER NOT NULL,
    month INTEGER NOT NULL,
    month_name TEXT NOT NULL,
    quarter INTEGER NOT NULL,
    year INTEGER NOT NULL,
    day_of_week TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS DimProduct (
    product_key INTEGER PRIMARY KEY,
    product_id TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    category TEXT NOT NULL,
    list_price REAL NOT NULL CHECK (list_price > 0)
);

CREATE TABLE IF NOT EXISTS DimCustomer (
    customer_key INTEGER PRIMARY KEY,
    customer_id TEXT NOT NULL UNIQUE,
    customer_name TEXT NOT NULL,
    email TEXT,
    segment TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS DimBranch (
    branch_key INTEGER PRIMARY KEY,
    branch_id TEXT NOT NULL UNIQUE,
    branch_name TEXT NOT NULL,
    city TEXT NOT NULL,
    region TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS FactSales (
    sale_key INTEGER PRIMARY KEY,
    sale_id TEXT NOT NULL UNIQUE,
    date_key INTEGER NOT NULL,
    product_key INTEGER NOT NULL,
    customer_key INTEGER NOT NULL,
    branch_key INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price REAL NOT NULL CHECK (unit_price > 0),
    discount_rate REAL NOT NULL CHECK (discount_rate BETWEEN 0 AND 1),
    gross_revenue REAL NOT NULL,
    discount_amount REAL NOT NULL,
    net_revenue REAL NOT NULL,
    payment_method TEXT NOT NULL,
    unit_price_khr REAL NOT NULL,
    gross_revenue_khr REAL NOT NULL,
    discount_amount_khr REAL NOT NULL,
    net_revenue_khr REAL NOT NULL,
    FOREIGN KEY (date_key) REFERENCES DimDate(date_key),
    FOREIGN KEY (product_key) REFERENCES DimProduct(product_key),
    FOREIGN KEY (customer_key) REFERENCES DimCustomer(customer_key),
    FOREIGN KEY (branch_key) REFERENCES DimBranch(branch_key)
);

CREATE TABLE IF NOT EXISTS PipelineRun (
    run_id TEXT PRIMARY KEY,
    loaded_at_utc TEXT NOT NULL,
    status TEXT NOT NULL,
    input_sales_rows INTEGER NOT NULL,
    accepted_sales_rows INTEGER NOT NULL,
    rejected_sales_rows INTEGER NOT NULL,
    rejected_sales_ratio REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS DataQualityResult (
    quality_result_key INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    dataset TEXT NOT NULL,
    check_name TEXT NOT NULL,
    affected_rows INTEGER NOT NULL,
    action TEXT NOT NULL,
    severity TEXT NOT NULL,
    status TEXT NOT NULL,
    FOREIGN KEY (run_id) REFERENCES PipelineRun(run_id)
);

CREATE INDEX IF NOT EXISTS idx_fact_sales_date ON FactSales(date_key);
CREATE INDEX IF NOT EXISTS idx_fact_sales_product ON FactSales(product_key);
CREATE INDEX IF NOT EXISTS idx_fact_sales_branch ON FactSales(branch_key);
