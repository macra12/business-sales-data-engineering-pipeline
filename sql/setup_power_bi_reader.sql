-- Enter your account identifier and run this worksheet after the warehouse sync.
SET sales_account = 'YOUR_ORG-YOUR_ACCOUNT';
-- Select ACCOUNTADMIN and the same warehouse used for the load.
-- Open Snowsight on the same network and VPN as Power BI Desktop.
EXECUTE IMMEDIATE $$
DECLARE
    warehouse_name VARCHAR DEFAULT CURRENT_WAREHOUSE();
    desktop_ipv4 VARCHAR DEFAULT CURRENT_IP_ADDRESS();
    policy_sql VARCHAR;
    wrong_account EXCEPTION (-20003, 'Check the configured destination account');
    missing_context EXCEPTION (-20004, 'Select ACCOUNTADMIN and a compute warehouse');
    missing_ipv4 EXCEPTION (-20005, 'An IPv4 desktop address is required for this policy');
    other_user EXCEPTION (-20006, 'POWER_BI_SALES already exists for another purpose');
    matching_users INTEGER;
    show_query VARCHAR;
BEGIN
    IF ((CURRENT_ORGANIZATION_NAME() || '-' || CURRENT_ACCOUNT_NAME()) <> UPPER($sales_account)) THEN
        RAISE wrong_account;
    END IF;
    IF (CURRENT_ROLE() <> 'ACCOUNTADMIN' OR warehouse_name IS NULL) THEN
        RAISE missing_context;
    END IF;
    IF (desktop_ipv4 IS NULL OR NOT REGEXP_LIKE(desktop_ipv4, '[0-9]{1,3}([.][0-9]{1,3}){3}')) THEN
        RAISE missing_ipv4;
    END IF;

    SHOW USERS LIKE 'POWER_BI_SALES';
    show_query := SQLID;
    SELECT COUNT(*) INTO :matching_users FROM TABLE(RESULT_SCAN(:show_query))
    WHERE "name" = 'POWER_BI_SALES'
      AND (COALESCE("type", '') <> 'SERVICE'
           OR COALESCE("comment", '') <> 'Business sales Power BI Desktop service');
    IF (matching_users > 0) THEN
        RAISE other_user;
    END IF;

    warehouse_name := '"' || REPLACE(warehouse_name, '"', '""') || '"';
    CREATE ROLE IF NOT EXISTS POWER_BI_SALES_READER;
    GRANT USAGE ON WAREHOUSE IDENTIFIER(:warehouse_name) TO ROLE POWER_BI_SALES_READER;
    GRANT USAGE ON DATABASE BUSINESS_SALES_PROJECT TO ROLE POWER_BI_SALES_READER;
    GRANT USAGE ON SCHEMA BUSINESS_SALES_PROJECT.ANALYTICS TO ROLE POWER_BI_SALES_READER;
    GRANT SELECT ON TABLE BUSINESS_SALES_PROJECT.ANALYTICS.FACTSALES TO ROLE POWER_BI_SALES_READER;
    GRANT SELECT ON TABLE BUSINESS_SALES_PROJECT.ANALYTICS.DIMDATE TO ROLE POWER_BI_SALES_READER;
    GRANT SELECT ON TABLE BUSINESS_SALES_PROJECT.ANALYTICS.DIMBRANCH TO ROLE POWER_BI_SALES_READER;
    GRANT SELECT ON TABLE BUSINESS_SALES_PROJECT.ANALYTICS.DIMPRODUCT TO ROLE POWER_BI_SALES_READER;
    GRANT SELECT ON TABLE BUSINESS_SALES_PROJECT.ANALYTICS.DIMCUSTOMER TO ROLE POWER_BI_SALES_READER;

    policy_sql := 'CREATE NETWORK POLICY IF NOT EXISTS BUSINESS_SALES_PBI_DESKTOP '
        || 'ALLOWED_IP_LIST = (''' || desktop_ipv4 || ''')';
    EXECUTE IMMEDIATE :policy_sql;
    CREATE USER IF NOT EXISTS POWER_BI_SALES
        TYPE = SERVICE
        DEFAULT_ROLE = POWER_BI_SALES_READER
        COMMENT = 'Business sales Power BI Desktop service'
        NETWORK_POLICY = 'BUSINESS_SALES_PBI_DESKTOP';
    GRANT ROLE POWER_BI_SALES_READER TO USER POWER_BI_SALES;
    RETURN 'Power BI login ready: POWER_BI_SALES';
END;
$$;
