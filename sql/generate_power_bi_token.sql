-- Run all statements together as ACCOUNTADMIN after setup_power_bi_reader.sql.
-- Enter the same account identifier used in the reader setup.
SET sales_account = 'YOUR_ORG-YOUR_ACCOUNT';
SET sales_token_user = (
    SELECT IFF((CURRENT_ORGANIZATION_NAME() || '-' || CURRENT_ACCOUNT_NAME()) = UPPER($sales_account),
               'POWER_BI_SALES', NULL)
);

ALTER USER IDENTIFIER($sales_token_user)
    ADD PROGRAMMATIC ACCESS TOKEN IF NOT EXISTS POWER_BI_DESKTOP
    ROLE_RESTRICTION = 'POWER_BI_SALES_READER'
    DAYS_TO_EXPIRY = 15;
