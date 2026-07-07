-- Monthly revenue broken down by customer segment
-- Run against ANALYTICS.MARTS schema

SELECT
    DATE_TRUNC('month', order_date)          AS month,
    c.customer_segment,
    COUNT(DISTINCT o.customer_id)            AS active_customers,
    COUNT(o.order_id)                        AS total_orders,
    SUM(o.net_amount)                        AS total_revenue,
    AVG(o.net_amount)                        AS avg_order_value,
    SUM(o.net_amount) / COUNT(DISTINCT o.customer_id) AS revenue_per_customer
FROM ANALYTICS.MARTS.FCT_ORDERS o
JOIN ANALYTICS.MARTS.DIM_CUSTOMERS c USING (customer_id)
WHERE o.status NOT IN ('cancelled', 'refunded')
  AND o.order_date >= DATEADD('month', -12, CURRENT_DATE())
GROUP BY 1, 2
ORDER BY 1 DESC, 3 DESC;
