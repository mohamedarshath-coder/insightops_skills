CREATE OR REPLACE PROCEDURE ANALYTICS.MARTS.REFRESH_CUSTOMER_SEGMENTS()
RETURNS VARCHAR
LANGUAGE SQL
EXECUTE AS CALLER
AS
$$
BEGIN
    -- Merge updated segments from dim_customers into a fast-lookup table
    MERGE INTO ANALYTICS.MARTS.CUSTOMER_SEGMENTS AS target
    USING (
        SELECT
            customer_id,
            customer_segment,
            lifetime_value,
            total_orders,
            last_order_date,
            dbt_updated_at
        FROM ANALYTICS.MARTS.DIM_CUSTOMERS
    ) AS source
    ON target.customer_id = source.customer_id
    WHEN MATCHED THEN UPDATE SET
        target.customer_segment = source.customer_segment,
        target.lifetime_value   = source.lifetime_value,
        target.total_orders     = source.total_orders,
        target.last_order_date  = source.last_order_date,
        target.updated_at       = CURRENT_TIMESTAMP()
    WHEN NOT MATCHED THEN INSERT (
        customer_id, customer_segment, lifetime_value,
        total_orders, last_order_date, updated_at
    ) VALUES (
        source.customer_id, source.customer_segment, source.lifetime_value,
        source.total_orders, source.last_order_date, CURRENT_TIMESTAMP()
    );

    RETURN 'Customer segments refreshed: ' || SQLROWCOUNT || ' rows affected';
END;
$$;
