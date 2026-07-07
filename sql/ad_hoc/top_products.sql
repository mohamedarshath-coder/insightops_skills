-- Top 20 products by revenue in the last 90 days

WITH recent_orders AS (
    SELECT
        order_id,
        order_date
    FROM ANALYTICS.MARTS.FCT_ORDERS
    WHERE order_date >= DATEADD('day', -90, CURRENT_DATE())
      AND status NOT IN ('cancelled', 'refunded')
),

product_sales AS (
    SELECT
        oi.product_id,
        p.product_name,
        p.category,
        p.subcategory,
        SUM(oi.quantity)      AS total_units,
        SUM(oi.line_total)    AS total_revenue,
        COUNT(DISTINCT oi.order_id) AS order_count
    FROM RAW.ECOMMERCE.ORDER_ITEMS oi
    JOIN recent_orders ro ON oi.order_id = ro.order_id
    JOIN ANALYTICS.MARTS.DIM_PRODUCTS p ON oi.product_id = p.product_id
    GROUP BY 1, 2, 3, 4
)

SELECT
    RANK() OVER (ORDER BY total_revenue DESC) AS revenue_rank,
    product_id,
    product_name,
    category,
    subcategory,
    total_units,
    total_revenue,
    order_count,
    ROUND(total_revenue / order_count, 2)     AS revenue_per_order
FROM product_sales
ORDER BY revenue_rank
LIMIT 20;
