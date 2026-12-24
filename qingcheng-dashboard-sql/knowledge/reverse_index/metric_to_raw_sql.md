# 指标到 raw SQL 反向索引

> 由 `scripts/build_reverse_indexes.py` 自动生成。用于从指标文档快速回到证据 SQL。

| 指标文档 | 来源 raw SQL | 相关表 |
|---|---|---|
| [青橙顾问破蛋率（2026-12-20补充确认）](../metrics/qingcheng_advisor_breakthrough_rate.md) | - | - |
| [青橙渠道订单明细指标与派生字段](../metrics/qingcheng_channel_order_detail_metrics.md) | [qingcheng_channel_order_detail_raw_20260627.sql](../../resources/raw_sql/qingcheng_channel_order_detail_raw_20260627.sql) | `bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df`<br>`service_dw.dws_crm_order_lead_attribute_income_refund_stats_detail_hf` |
| [青橙转化指标](../metrics/qingcheng_conversion_metrics.md) | [data_center_qingcheng_2460.sql](../../resources/raw_sql/data_center_qingcheng_2460.sql) | `finance_dw.app_finance_performance_extend_details_hf`<br>`finance_dw.dim_finance_order_change_df`<br>`service_dw.dwd_crm_assign_private_detail_hf`<br>`service_dw.dws_crm_order_lead_attribute_income_refund_stats_detail_hf` |
| [qingcheng_conversion_wide_table_market_channel_20260611_metric_1](../metrics/qingcheng_conversion_wide_table_market_channel_20260611_metric_1.md) | - | - |
| [qingcheng_conversion_wide_table_market_channel_20260611_metric_10](../metrics/qingcheng_conversion_wide_table_market_channel_20260611_metric_10.md) | - | - |
| [qingcheng_conversion_wide_table_market_channel_20260611_metric_11](../metrics/qingcheng_conversion_wide_table_market_channel_20260611_metric_11.md) | - | - |
| [qingcheng_conversion_wide_table_market_channel_20260611_metric_12](../metrics/qingcheng_conversion_wide_table_market_channel_20260611_metric_12.md) | - | - |
| [qingcheng_conversion_wide_table_market_channel_20260611_metric_13](../metrics/qingcheng_conversion_wide_table_market_channel_20260611_metric_13.md) | - | - |
| [qingcheng_conversion_wide_table_market_channel_20260611_metric_14](../metrics/qingcheng_conversion_wide_table_market_channel_20260611_metric_14.md) | - | - |
| [qingcheng_conversion_wide_table_market_channel_20260611_metric_15](../metrics/qingcheng_conversion_wide_table_market_channel_20260611_metric_15.md) | - | - |
| [qingcheng_conversion_wide_table_market_channel_20260611_metric_16](../metrics/qingcheng_conversion_wide_table_market_channel_20260611_metric_16.md) | - | - |
| [qingcheng_conversion_wide_table_market_channel_20260611_metric_17](../metrics/qingcheng_conversion_wide_table_market_channel_20260611_metric_17.md) | - | - |
| [qingcheng_conversion_wide_table_market_channel_20260611_metric_18](../metrics/qingcheng_conversion_wide_table_market_channel_20260611_metric_18.md) | - | - |
| [qingcheng_conversion_wide_table_market_channel_20260611_metric_19](../metrics/qingcheng_conversion_wide_table_market_channel_20260611_metric_19.md) | - | - |
| [qingcheng_conversion_wide_table_market_channel_20260611_metric_2](../metrics/qingcheng_conversion_wide_table_market_channel_20260611_metric_2.md) | - | - |
| [qingcheng_conversion_wide_table_market_channel_20260611_metric_20](../metrics/qingcheng_conversion_wide_table_market_channel_20260611_metric_20.md) | - | - |
| [qingcheng_conversion_wide_table_market_channel_20260611_metric_21](../metrics/qingcheng_conversion_wide_table_market_channel_20260611_metric_21.md) | - | - |
| [qingcheng_conversion_wide_table_market_channel_20260611_metric_22](../metrics/qingcheng_conversion_wide_table_market_channel_20260611_metric_22.md) | - | - |
| [qingcheng_conversion_wide_table_market_channel_20260611_metric_3](../metrics/qingcheng_conversion_wide_table_market_channel_20260611_metric_3.md) | - | - |
| [qingcheng_conversion_wide_table_market_channel_20260611_metric_4](../metrics/qingcheng_conversion_wide_table_market_channel_20260611_metric_4.md) | - | - |
| [qingcheng_conversion_wide_table_market_channel_20260611_metric_5](../metrics/qingcheng_conversion_wide_table_market_channel_20260611_metric_5.md) | - | - |
| [qingcheng_conversion_wide_table_market_channel_20260611_metric_6](../metrics/qingcheng_conversion_wide_table_market_channel_20260611_metric_6.md) | - | - |
| [qingcheng_conversion_wide_table_market_channel_20260611_metric_7](../metrics/qingcheng_conversion_wide_table_market_channel_20260611_metric_7.md) | - | - |
| [qingcheng_conversion_wide_table_market_channel_20260611_metric_8](../metrics/qingcheng_conversion_wide_table_market_channel_20260611_metric_8.md) | - | - |
| [qingcheng_conversion_wide_table_market_channel_20260611_metric_9](../metrics/qingcheng_conversion_wide_table_market_channel_20260611_metric_9.md) | - | - |
| [青橙转化宽表-市场渠道指标](../metrics/qingcheng_conversion_wide_table_market_channel_metrics.md) | [data_center_qingcheng_2834.sql](../../resources/raw_sql/data_center_qingcheng_2834.sql) | - |
| [青橙到课指标](../metrics/qingcheng_daoke_metrics.md) | [qingcheng_daoke_raw_20260522.sql](../../resources/raw_sql/qingcheng_daoke_raw_20260522.sql) | - |
| [Qingcheng dashboard metric formulas and SQL linkage](../metrics/qingcheng_dashboard_metric_formula_linkage.md) | [data_center_qingcheng_2064.sql](../../resources/raw_sql/data_center_qingcheng_2064.sql)<br>[data_center_qingcheng_2460.sql](../../resources/raw_sql/data_center_qingcheng_2460.sql)<br>[data_center_qingcheng_2677.sql](../../resources/raw_sql/data_center_qingcheng_2677.sql)<br>[data_center_qingcheng_2680.sql](../../resources/raw_sql/data_center_qingcheng_2680.sql)<br>[data_center_qingcheng_2740.sql](../../resources/raw_sql/data_center_qingcheng_2740.sql)<br>... +4 | - |
| [青橙渠道分周期转化指标](../metrics/qingcheng_dousi_conversion_metrics.md) | [data_center_qingcheng_2740.sql](../../resources/raw_sql/data_center_qingcheng_2740.sql) | - |
| [青橙个人转化指标](../metrics/qingcheng_personal_conversion_metrics.md) | [data_center_qingcheng_2769.sql](../../resources/raw_sql/data_center_qingcheng_2769.sql) | `temp_table.lvshuai01_qing_team_jg` |
| [青橙过程数据指标](../metrics/qingcheng_process_data_metrics.md) | [data_center_qingcheng_2064.sql](../../resources/raw_sql/data_center_qingcheng_2064.sql) | `service_dw.app_h_crm_lead_employee_workload_detail_hf`<br>`service_dw.dm_crm_lead_stats_detail_hf`<br>`temp_table.lvshuai01_qing_daoke` |
| [青橙退费分析指标](../metrics/qingcheng_refund_analysis_metrics.md) | [data_center_qingcheng_2460.sql](../../resources/raw_sql/data_center_qingcheng_2460.sql)<br>[qingcheng_refund_rate_analysis_20260710_20260728.sql](../../resources/raw_sql/qingcheng_refund_rate_analysis_20260710_20260728.sql)<br>[qingcheng_refund_reason_analysis_20260710_20260728.sql](../../resources/raw_sql/qingcheng_refund_reason_analysis_20260710_20260728.sql)<br>[qingcheng_refund_structure_share_analysis_20260710_20260728.sql](../../resources/raw_sql/qingcheng_refund_structure_share_analysis_20260710_20260728.sql) | - |
| [青橙退费原因分析指标](../metrics/qingcheng_refund_reason_metrics.md) | [qingcheng_refund_reason_analysis_20260718.sql](../../resources/raw_sql/qingcheng_refund_reason_analysis_20260718.sql) | `temp_table.lvshuai01_qing_team_jg` |
| [青橙年季月营收指标](../metrics/qingcheng_revenue_year_quarter_month_metrics.md) | [qingcheng_revenue_year_quarter_month_raw_20260522.sql](../../resources/raw_sql/qingcheng_revenue_year_quarter_month_raw_20260522.sql) | - |
| [青橙团队完成度【月】指标](../metrics/qingcheng_team_completion_month_metrics.md) | [data_center_qingcheng_2677.sql](../../resources/raw_sql/data_center_qingcheng_2677.sql) | `temp_table.lvshuai01_qing_qi_moth`<br>`temp_table.lvshuai01_qing_team_goal`<br>`temp_table.lvshuai01_qing_team_jg` |
| [青橙团队完成度【期】指标](../metrics/qingcheng_team_completion_period_metrics.md) | [data_center_qingcheng_2680.sql](../../resources/raw_sql/data_center_qingcheng_2680.sql) | `temp_table.lvshuai01_qing_qi_moth`<br>`temp_table.lvshuai01_qing_team_g_qi`<br>`temp_table.lvshuai01_qing_team_goal` |
| [青橙 TMK 转移与订单追踪字段](../metrics/qingcheng_tmk_transfer_order_trace_metrics.md) | [data_center_qingcheng_3180.sql](../../resources/raw_sql/data_center_qingcheng_3180.sql)<br>[qingcheng_tmk_transfer_order_trace_20260718.sql](../../resources/raw_sql/qingcheng_tmk_transfer_order_trace_20260718.sql) | `temp_table.lvshuai01_jiagou_db` |
