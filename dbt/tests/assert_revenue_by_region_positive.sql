-- Asserts that every region in fct_revenue_by_region has positive total_revenue.
-- Zero or negative revenue in a region signals bad order data passing the status filter.
select region, total_revenue
from {{ ref('fct_revenue_by_region') }}
where total_revenue <= 0
