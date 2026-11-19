"""Generate the Snowsight worksheet or sync via a named connector profile."""

from business_sales_pipeline.snowflake_sync import main, snapshot_statements

__all__ = ["main", "snapshot_statements"]

if __name__ == "__main__":
    main()
