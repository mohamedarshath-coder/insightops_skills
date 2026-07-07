-- Asserts that no order in fct_orders has a negative net_amount.
-- A negative value would indicate a data pipeline bug in discount calculation.
select order_id, net_amount
from {{ ref('fct_orders') }}
where net_amount < 0
