"""Publish the local sales warehouse via Snowsight or a named Snowflake connection."""

import argparse
import math
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import NamedTemporaryFile

from business_sales_pipeline.config import load_settings
from business_sales_pipeline.currency import KHR_AMOUNTS

TABLES = (
    "DimDate",
    "DimProduct",
    "DimCustomer",
    "DimBranch",
    "FactSales",
    "PipelineRun",
    "DataQualityResult",
)
DESTINATION = "BUSINESS_SALES_PROJECT.ANALYTICS"
MARKER = "Managed by business-sales-pipeline SQLite sync v1"
MONEY = {"list_price", "unit_price", "gross_revenue", "discount_amount", "net_revenue"}


def sql_value(value):
    if value is None:
        return "NULL"
    if isinstance(value, int) or (isinstance(value, float) and math.isfinite(value)):
        return str(value)
    if isinstance(value, str):
        # Snowflake interprets backslashes in strings. Escape $ to protect the block delimiter.
        escaped = value.replace("\\", "\\\\").replace("'", "''").replace("$", "\\x24")
        return "'" + escaped + "'"
    raise ValueError(f"Unsupported SQLite value of type {type(value).__name__}")


def snowflake_type(column, sqlite_type):
    if column in MONEY or column in KHR_AMOUNTS:
        return "NUMBER(20,2)"
    if column == "full_date":
        return "DATE"
    if column == "loaded_at_utc":
        return "TIMESTAMP_TZ"
    return {"TEXT": "VARCHAR", "INTEGER": "INTEGER", "REAL": "FLOAT"}[sqlite_type]


def snapshot_statements(source):
    """Build a worksheet from one read-only SQLite snapshot of the course dataset."""
    account = os.getenv("SALES_SNOWFLAKE_ACCOUNT", "YOUR_ORG-YOUR_ACCOUNT").strip().upper()
    if not re.fullmatch(r"[A-Z0-9_]+-[A-Z0-9_]+", account):
        raise ValueError("Set SALES_SNOWFLAKE_ACCOUNT to the organization-account identifier")
    setup = [
        "CREATE DATABASE IF NOT EXISTS BUSINESS_SALES_PROJECT",
        f"CREATE SCHEMA IF NOT EXISTS {DESTINATION}",
        f"USE SCHEMA {DESTINATION}",
    ]
    names = ", ".join(sql_value(table.upper()) for table in TABLES)
    checks = [
        "SELECT COUNT(*) INTO :owned FROM BUSINESS_SALES_PROJECT.INFORMATION_SCHEMA.TABLES "
        f"WHERE TABLE_SCHEMA = 'ANALYTICS' AND TABLE_NAME IN ({names}) "
        f"AND TABLE_TYPE = 'BASE TABLE' AND COMMENT = '{MARKER}';",
        f"IF (owned <> {len(TABLES)}) THEN RAISE name_collision; END IF;",
    ]
    changes = []
    source.execute("BEGIN")
    for table in TABLES:
        columns = source.execute(f"PRAGMA table_info({table})").fetchall()
        if not columns or any(not re.fullmatch(r"[a-z][a-z0-9_]*", c[1]) for c in columns):
            raise ValueError(f"Missing or invalid local warehouse table {table}")
        identifiers = [f'"{c[1].upper()}"' for c in columns]
        fields = ", ".join(
            f"{name} {snowflake_type(c[1], c[2])}"
            for name, c in zip(identifiers, columns, strict=True)
        )
        target = f"{DESTINATION}.{table.upper()}"
        setup.append(f"CREATE TABLE IF NOT EXISTS {target} ({fields}) COMMENT = '{MARKER}'")
        changes.append(f"DELETE FROM {target};")
        cursor = source.execute(f"SELECT {', '.join(identifiers)} FROM {table}")
        count = 0
        while rows := cursor.fetchmany(250):
            values = ",\n".join("(" + ", ".join(map(sql_value, row)) + ")" for row in rows)
            changes.append(f"INSERT INTO {target} ({', '.join(identifiers)}) VALUES\n{values};")
            count += len(rows)
        changes.extend(
            [
                f"SELECT COUNT(*) INTO :actual FROM {target};",
                f"IF (actual <> {count}) THEN RAISE bad_snapshot; END IF;",
            ]
        )
    for column in ("net_revenue", *KHR_AMOUNTS):
        cents, missing = source.execute(
            f"SELECT COALESCE(SUM(CAST(ROUND({column} * 100) AS INTEGER)),0), "
            f"COUNT(*) - COUNT({column}) FROM FactSales"
        ).fetchone()
        if missing:
            raise ValueError(f"Missing {column} on {missing} sales")
        changes.extend([
            f"SELECT COALESCE(SUM({column} * 100),0) INTO :actual FROM {DESTINATION}.FACTSALES;",
            f"IF (actual <> {cents}) THEN RAISE bad_snapshot; END IF;",
        ])
    block = "\n".join(
        [
            "EXECUTE IMMEDIATE $$",
            "DECLARE",
            "owned INTEGER;",
            "actual NUMBER;",
            "name_collision EXCEPTION (-20001, 'A destination table belongs to another project');",
            "bad_snapshot EXCEPTION (-20002, 'Warehouse reconciliation failed');",
            f"wrong_account EXCEPTION (-20003, 'Open Snowflake account {account}');",
            "BEGIN",
            "IF (CURRENT_ORGANIZATION_NAME() || '-' || CURRENT_ACCOUNT_NAME()"
            f" <> '{account}') THEN",
            "RAISE wrong_account;",
            "END IF;",
            *(statement + ";" for statement in setup),
            *checks,
            *(f"ALTER TABLE {DESTINATION}.FACTSALES ADD COLUMN IF NOT EXISTS "
              f"{name.upper()} NUMBER(20,2);" for name in KHR_AMOUNTS),
            "BEGIN",
            "BEGIN TRANSACTION;",
            *changes,
            "COMMIT;",
            "EXCEPTION",
            "WHEN OTHER THEN",
            "ROLLBACK;",
            "RAISE;",
            "END;",
            "END;",
            "$$",
        ]
    )
    verify = (
        "SELECT COUNT(*) AS ORDERS, SUM(QUANTITY) AS UNITS, "
        f"SUM(NET_REVENUE) AS NET_REVENUE_THB, SUM(NET_REVENUE_KHR) AS NET_REVENUE_KHR "
        f"FROM {DESTINATION}.FACTSALES"
    )
    return [block, verify]


def publish_snapshot(settings, connection_name=None):
    with closing(sqlite3.connect(settings.warehouse_path.as_uri() + "?mode=ro", uri=True)) as db:
        statements = snapshot_statements(db)
    if connection_name:
        import snowflake.connector

        with (
            snowflake.connector.connect(connection_name=connection_name) as connection,
            closing(connection.cursor()) as cursor,
        ):
            for statement in statements:
                cursor.execute(statement)
            orders, units, thb, khr = cursor.fetchone()
            return f"Verified {DESTINATION}: {orders} orders, {units} units, THB {thb}, KHR {khr}"
    path = settings.project_root / "outputs" / "snowflake" / "sync_sales.sql"
    path.parent.mkdir(exist_ok=True, parents=True)
    header = "-- Verify the destination account and warehouse before running all statements.\n"
    with NamedTemporaryFile(
        mode="w", dir=path.parent, encoding="utf-8", suffix=".tmp", delete=False
    ) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(header + ";\n\n".join(statements) + ";\n")
            stream.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
    return str(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--worksheet", action="store_true", help="Generate SQL for Snowsight")
    mode.add_argument("--connection", help="Run using a named Snowflake connection profile")
    args = parser.parse_args()
    print(publish_snapshot(load_settings(), args.connection))


if __name__ == "__main__":
    main()
