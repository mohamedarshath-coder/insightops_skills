-- ============================================================
-- Snowflake Warehouse & Database Setup
-- Run as ACCOUNTADMIN
-- ============================================================

-- Warehouses
CREATE WAREHOUSE IF NOT EXISTS TRANSFORM_WH
    WAREHOUSE_SIZE = 'MEDIUM'
    AUTO_SUSPEND = 120
    AUTO_RESUME = TRUE
    COMMENT = 'Warehouse for DBT transformations';

CREATE WAREHOUSE IF NOT EXISTS ANALYTICS_WH
    WAREHOUSE_SIZE = 'SMALL'
    AUTO_SUSPEND = 60
    AUTO_RESUME = TRUE
    COMMENT = 'Warehouse for BI queries';

-- Databases
CREATE DATABASE IF NOT EXISTS RAW
    COMMENT = 'Raw data landed from source systems';

CREATE DATABASE IF NOT EXISTS ANALYTICS
    COMMENT = 'Transformed analytical data (DBT output)';

-- Schemas — RAW
CREATE SCHEMA IF NOT EXISTS RAW.ECOMMERCE
    COMMENT = 'Raw e-commerce source data';

-- Schemas — ANALYTICS
CREATE SCHEMA IF NOT EXISTS ANALYTICS.STAGING
    COMMENT = 'DBT staging layer';

CREATE SCHEMA IF NOT EXISTS ANALYTICS.MARTS
    COMMENT = 'DBT mart layer — final analytical tables';
