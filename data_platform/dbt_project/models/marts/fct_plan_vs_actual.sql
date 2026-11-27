select
    f.month,
    f.total_revenue as actual_revenue,
    p.planned_revenue,
    f.total_revenue - p.planned_revenue as revenue_diff,
    f.variable_cost_cogs as actual_variable_cost,
    p.planned_variable_cost,
    f.variable_cost_cogs - p.planned_variable_cost as variable_cost_diff,
    f.net_profit as actual_net_profit,
    p.planned_net_profit,
    f.net_profit - p.planned_net_profit as net_profit_diff,
    f.cumulative_cash_flow as actual_cash_flow,
    p.planned_cumulative_cash_flow,
    f.cumulative_cash_flow - p.planned_cumulative_cash_flow as cash_flow_diff
from {{ ref('fct_monthly_financials') }} f
join {{ ref('plan_monthly_targets') }} p on p.month = f.month
order by f.month
