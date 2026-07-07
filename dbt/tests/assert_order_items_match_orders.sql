-- Asserts that every order_id in int_order_items_enriched exists in stg_orders.
-- An orphaned order_item means a referential integrity issue in the raw source.
select oi.order_id
from {{ ref('int_order_items_enriched') }} oi
left join {{ ref('stg_orders') }} o using (order_id)
where o.order_id is null
