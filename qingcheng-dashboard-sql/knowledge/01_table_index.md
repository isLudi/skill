# 表索引

本文件只记录青橙项目部 Skill 已核对或待核对的表。不要从其他部门 skill 自动复制表索引。

## 1. 物理表

本次新增的两个CRM迁移候选已登记数据地图结构和迁移边界。具体查询权限、快照覆盖与业务等价性以独立验证为准；字段登记不表示生产消费者已切换。

| 表名 | 中文名称 | 主要用途 | 分区字段 | 小时字段 | 状态 | 详情 |
|---|---|---|---|---|---|---|
| `bdg_ba.app_crm_trace_lead_full_link_data_hf` | CRM全量留痕小时宽表 | 旧表迁移候选；业务口径待本域独立验证 | `dt` | `hour` | 结构已登记，迁移边界及本域适用性需分别验证 | `knowledge/tables/bdg_ba.app_crm_trace_lead_full_link_data_hf.md` |
| `bdg_ba.dim_crm_lead_info_hf` | CRM线索信息维表 | 旧表迁移候选；业务口径待本域独立验证 | `dt` | `hour` | 结构已登记，迁移边界及本域适用性需分别验证 | `knowledge/tables/bdg_ba.dim_crm_lead_info_hf.md` |
| `bdg_ba.dwd_crm_crm_order_income_refund_info_hf` | CRM订单归因流水表 | 按原 Excel 复刻青橙月度流水的候选源 | `dt` | `hour` | 数据地图核验；业务同义性待全月对账 | `knowledge/tables/bdg_ba.dwd_crm_crm_order_income_refund_info_hf.md` |
| `bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df` | 线索成本 GMV 沟通学习全链路表 | 青橙有效线索主表 | `dt` | `hour` | 已从 SQL 入库，字段待表结构确认 | `knowledge/tables/bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df.md` |
| `bdg_ba.dws_crm_order_income_refund_period_detail_hf` | 订单业绩收退款流水期归因明细 | 正价课现金流水/MBR 事实源；青橙部门范围待本域独立验证 | `dt` | `hour` | 数据地图和市场模板物理关系已确认 | `knowledge/tables/bdg_ba.dws_crm_order_income_refund_period_detail_hf.md` |
| `bdg_ba.app_crm_prelead_cost_gmv_full_link_data_hf` | 潜客转线索指标统计表 | 青橙 TMK/规划系统潜客过程数据和潜客转正常线索链路回补 | `dt` | `hour` | 数据地图和 live SQL 已确认；转移承接顾问覆盖待补充来源 | `knowledge/tables/bdg_ba.app_crm_prelead_cost_gmv_full_link_data_hf.md` |
| `dw.dim_employee_chain` | 员工组织链维表 | 员工青橙任职起止时间 | `dt` | 无 | 已从 SQL 入库，字段待表结构确认 | `knowledge/tables/dw.dim_employee_chain.md` |
| `service_dw.dm_crm_lead_stats_detail_hf` | 线索统计明细小时表 | 首次接通时间差 | `dt` | `hour` | 已从 SQL 入库，字段待表结构确认 | `knowledge/tables/service_dw.dm_crm_lead_stats_detail_hf.md` |
| `service_dw.dwd_crm_assign_private_detail_hf` | CRM 线索分配私海记录小时表 | TMK 转移后首次承接、转手历史和当前私海候选 | `dt` | `hour` | 数据地图字段与 live 粒度/去重契约已确认；当前顾问仍以截面表为准 | `knowledge/tables/service_dw.dwd_crm_assign_private_detail_hf.md` |
| `service_dw.app_h_crm_lead_employee_workload_detail_hf` | CRM 线索员工工作量明细小时表 | 外呼次数、接通、通时 | `dt` | `hour` | 已从 SQL 入库，字段待表结构确认 | `knowledge/tables/service_dw.app_h_crm_lead_employee_workload_detail_hf.md` |
| `service_dw.dws_service_user_learn_detail_hf` | 用户学习明细小时表 | 首节到课、有效到课 | `dt` | `hour` | 已从 SQL 入库，字段待表结构确认 | `knowledge/tables/service_dw.dws_service_user_learn_detail_hf.md` |
| `service_dw.dws_crm_order_lead_attribute_income_refund_stats_detail_hf` | CRM 订单线索归因收入退款明细小时表 | 青橙转化、收入、退款、净营收、完成度原始支付归属和 transfer 补充识别 | `dt` | `hour` | 已从 SQL 入库，字段待表结构确认 | `knowledge/tables/service_dw.dws_crm_order_lead_attribute_income_refund_stats_detail_hf.md` |
| `dw.dim_cstm_active_user_c_appliction_mb_df` | 用户应用活跃天级维表 | 近 7 天 APP/PC 登录 | `dt` | 无 | 已从 SQL 入库，字段待表结构确认 | `knowledge/tables/dw.dim_cstm_active_user_c_appliction_mb_df.md` |
| `dw.dws_user_active_user_c_appliction_hf` | 用户应用活跃小时表 | 近 2 小时 APP/PC 登录 | `dt` | `hour` | 已从 SQL 入库，字段待表结构确认 | `knowledge/tables/dw.dws_user_active_user_c_appliction_hf.md` |
| `finance_dw.app_finance_order_income_refund_info_df` | 订单收款退款交易信息表 | 收退款交易明细-日全量快照；精确流水唯一键待 USQL 验证 | `dt` | 否 | 数据地图已登记 86 个非分区字段和 1 个分区字段；与 GMV Communication 候选桥为用户+归属人，须先唯一化 | `knowledge/tables/finance_dw.app_finance_order_income_refund_info_df.md` |
| `finance_dw.app_finance_performance_extend_details_hf` | 财务业绩扩展明细小时表 | 年季月营收、团队完成度、个人转化 | `dt` | `hour` | 已从 SQL 入库，字段待表结构确认 | `knowledge/tables/finance_dw.app_finance_performance_extend_details_hf.md` |
| `finance_dw.dim_finance_employee_df` | 员工维表 | 员工账号、在职状态和组织架构补充 | `dt` | 无 | 公共表结构复用，字段待表结构确认 | `knowledge/tables/finance_dw.dim_finance_employee_df.md` |
| `finance_dw.dm_finance_order_refund_detail_df` | 财务订单退款明细日表 | 全退订单行课节数、退 4 阈值 | `dt` | 无 | 已从 SQL 入库，字段待表结构确认 | `knowledge/tables/finance_dw.dm_finance_order_refund_detail_df.md` |
| `finance_dw.dwd_finance_order_refund_df` | 财务订单退款原因明细日表 | 青橙退费原因和原因源金额；按青橙订单集合限定 | `dt` | 无 | 已从历史验证 SQL 入库；退款类型 `in (1,2)` 已确认；字段类型和主键仍以数据地图为准 | `knowledge/tables/finance_dw.dwd_finance_order_refund_df.md` |
| `finance_dw.dim_finance_order_change_df` | 财务订单调课调班维表 | 完成度主交易层和退款层识别调课调班/课程转移主链路；service transfer 是兜底补充 | `dt` | 无 | 已从 SQL 入库，字段待表结构确认 | `knowledge/tables/finance_dw.dim_finance_order_change_df.md` |
| `service_dw.app_h_crm_lead_task_process_info_detail_hf` | CRM 线索任务处理信息明细小时表 | F 类首次外呼标记 | `dt` | `hour` | 新入库，字段待表结构确认 | `knowledge/tables/service_dw.app_h_crm_lead_task_process_info_detail_hf.md` |
| `gaotu_crm_offline_statistics.app_mcrm_first_call_task_hf` | 顾问首call数据分析表 | 首 call 任务状态和任务量 | `dt` | `hour` | 公共表结构复用，字段待表结构确认 | `knowledge/tables/gaotu_crm_offline_statistics.app_mcrm_first_call_task_hf.md` |
| `service_dw.app_user_attribute_label_gaia_wide_df` | 盖亚系统用户标签数据宽表 | 用户标签、画像和学习意向补充 | `dt` | 无 | 公共表结构复用，字段待表结构确认 | `knowledge/tables/service_dw.app_user_attribute_label_gaia_wide_df.md` |
| `service_dw.dim_crm_assign_rule_lead_detail_hf` | 线索分配规则记录 | 分配规则明细和分配记录排查 | `dt` | `hour` | 公共表结构复用，字段待表结构确认 | `knowledge/tables/service_dw.dim_crm_assign_rule_lead_detail_hf.md` |
| `service_dw.dim_crm_assign_rule_plan_item_info_hf` | 分配规则计划 item 信息表 | 分配计划下的顾问配置 | `dt` | `hour` | 公共表结构复用，字段待表结构确认 | `knowledge/tables/service_dw.dim_crm_assign_rule_plan_item_info_hf.md` |
| `data_lake_fuwu.dwd_crm_leads_rt` | 线索统计表 | CRM 原始线索状态、模型阶段和来源回查 | 无显式分区 | 无 | 数据地图已确认；`crm_leads_id -> lead_id` live SQL 补验待补 | `knowledge/tables/data_lake_fuwu.dwd_crm_leads_rt.md` |

## 2. 青橙临时表

| 表名 | 用途 | 刷新方式 | 适用看板 | 状态 | 详情 |
|---|---|---|---|---|---|
| `temp_table.lvshuai01_qing_daoke` | 青橙课次映射表，支持第 1 至第 6 讲 | 待人工确认 | 青橙过程数据 raw、青橙到课 raw | 已从 SQL 入库，来源待确认 | `knowledge/temp_tables/temp_table.lvshuai01_qing_daoke.md` |
| `temp_table.lvshuai01_jiagou_db` | 青橙架构映射表 | 待人工确认 | 青橙过程数据 raw、青橙到课 raw | 已从 SQL 入库，来源待确认；员工 join key 待确认 | `knowledge/temp_tables/temp_table.lvshuai01_jiagou_db.md` |
| `temp_table.lvshuai01_qing_team_jg` | 青橙团队架构表 | 待人工确认 | 青橙转化 raw、抖私转化 raw、青橙团队完成度【月/期】raw、青橙个人转化 raw | 已从 SQL 入库，来源待确认；历史转化 raw / 抖私转化 raw / 个人转化 / 团队完成度按 `employee_email_name + qici` 使用期次架构 | `knowledge/temp_tables/temp_table.lvshuai01_qing_team_jg.md` |
| `temp_table.lvshuai01_qing_zz` | 青橙组织架构补充表 | 待人工确认 | 青橙年季月营收 raw | 已从 SQL 入库，来源待确认；已核验存在 qici；覆盖和使用方式待确认 | `knowledge/temp_tables/temp_table.lvshuai01_qing_zz.md` |
| `temp_table.lvshuai01_qing_qi_moth` | 青橙期次到月份映射表 | 待人工确认 | 青橙团队完成度【月】raw、青橙团队完成度【期】raw、青橙个人转化 raw | 已从 SQL 入库，来源待确认 | `knowledge/temp_tables/temp_table.lvshuai01_qing_qi_moth.md` |
| `temp_table.lvshuai01_qing_goal` | 青橙个人完成度目标表 | 待人工确认 | 青橙个人转化 raw | 已从 SQL 入库，来源待确认；同时提供期次目标和月目标 | `knowledge/temp_tables/temp_table.lvshuai01_qing_goal.md` |
| `temp_table.lvshuai01_qing_team_goal` | 青橙团队月目标表 | 待人工确认 | 青橙团队完成度【月】raw | 已从 SQL 入库，目标单位和层级待确认 | `knowledge/temp_tables/temp_table.lvshuai01_qing_team_goal.md` |
| `temp_table.lvshuai01_qing_team_g_qi` | 青橙团队期次目标表 | 待人工确认 | 青橙团队完成度【期】raw | 已从 SQL 入库，目标单位和层级待确认 | `knowledge/temp_tables/temp_table.lvshuai01_qing_team_g_qi.md` |
| `temp_table.shenbaoxin_channel_group` | 市场渠道分组映射表 | 待人工确认 | 青橙转化宽表-市场渠道 raw | 新入库，来源/刷新/唯一性待确认 | `knowledge/temp_tables/temp_table.shenbaoxin_channel_group.md` |

## 3. 看板入口

| 看板 | 来源 SQL | 指标文档 | 状态 |
|---|---|---|---|
| 青橙过程数据 raw | `resources/raw_sql/qingcheng_process_data_raw_20260522.sql` | `knowledge/metrics/qingcheng_process_data_metrics.md` | 已入库，部分口径待确认 |
| 青橙到课 raw | `resources/raw_sql/qingcheng_daoke_raw_20260522.sql` | `knowledge/metrics/qingcheng_daoke_metrics.md` | 已入库，部分口径待确认 |
| 青橙转化 raw | `resources/raw_sql/data_center_qingcheng_2460.sql` | `knowledge/metrics/qingcheng_conversion_metrics.md` | 已入库；当前 canonical 版本按业务日历优先、`trade_timestamp` 周五逻辑兜底映射结果期次，按 `employee_email_name + qici` 回填团队架构；保留 service 内部转单剔除，并从 20260722 期起隔离补回交易时处于同一青橙顾问保护期的 B 用户课程转移正向支付 |
| 青橙渠道分周期转化（历史名青橙抖私转化） | `resources/raw_sql/data_center_qingcheng_2740.sql` | `knowledge/metrics/qingcheng_dousi_conversion_metrics.md` | 当前周一至周日、历史实际窗口；保留2740自身金额范围，不整段套用2460；无法核实期次归非30天；团队架构按员工+期次关联 |
| 青橙渠道订单明细 raw | `resources/raw_sql/qingcheng_channel_order_detail_raw_20260627.sql` | `knowledge/metrics/qingcheng_channel_order_detail_metrics.md` | 已入库；2026-06-27 模板版新增省/市/城市等级字段，`ld` 范围限定和明细粒度稳定性待确认 |
| 青橙退费原因分析模板 | `resources/raw_sql/qingcheng_refund_reason_analysis_20260718.sql` | `knowledge/metrics/qingcheng_refund_reason_metrics.md` | 已入库；原因金额分摊、退款类型和 500 元人头阈值已确认；渠道 CASE 和结果期次架构仍按各期 SQL 校验 |
| 青橙退费率分析（20260710-20260728） | `resources/raw_sql/qingcheng_refund_rate_analysis_20260710_20260728.sql` | `knowledge/metrics/qingcheng_refund_analysis_metrics.md` | 已入库；复用 2460 订单归属，输出退费率分子/分母及 1-6 科 GMV 分桶 |
| 青橙退费结构分析（20260710-20260728） | `resources/raw_sql/qingcheng_refund_structure_share_analysis_20260710_20260728.sql` | `knowledge/metrics/qingcheng_refund_analysis_metrics.md` | 已入库；同一退费订单参考集展开年级、产品、科目三类占比，比例需按金额重算 |
| 青橙退费原因分析（20260710-20260728） | `resources/raw_sql/qingcheng_refund_reason_analysis_20260710_20260728.sql` | `knowledge/metrics/qingcheng_refund_analysis_metrics.md` | 已入库；保留订单号、空渠道归一为“未知”，退款类型、原因金额分摊和 500 元人头阈值已确认 |
| 青橙 TMK 转移与订单追踪模板 | `resources/raw_sql/qingcheng_tmk_transfer_order_trace_20260718.sql` | `knowledge/metrics/qingcheng_tmk_transfer_order_trace_metrics.md` | 已入库；复用已确认转移 Join，业财未回补使用三态和空金额 |
| 青橙年季月营收 raw | `resources/raw_sql/qingcheng_revenue_year_quarter_month_raw_20260522.sql` | `knowledge/metrics/qingcheng_revenue_year_quarter_month_metrics.md` | 已入库，raw SQL 存在平台函数风险 |
| 青橙团队完成度【月】 | `resources/raw_sql/data_center_qingcheng_2677.sql` | `knowledge/metrics/qingcheng_team_completion_month_metrics.md` | 当前 canonical SQL；service 主金额字段为 `income_all/refund_all`，finance 仅补 service 缺失链路和规则字段 |
| 青橙团队完成度【期】 | `resources/raw_sql/data_center_qingcheng_2680.sql` | `knowledge/metrics/qingcheng_team_completion_period_metrics.md` | 当前 canonical SQL；service 主金额字段为 `income_all/refund_all`，finance 仅补 service 缺失链路和规则字段 |
| 青橙个人转化 | `resources/raw_sql/data_center_qingcheng_2769.sql` | `knowledge/metrics/qingcheng_personal_conversion_metrics.md` | 当前 canonical SQL；service 主金额字段为 `income_all/refund_all`，finance 仅补 service 缺失链路和规则字段 |
| 青橙转化宽表-市场渠道 raw | `resources/raw_sql/data_center_qingcheng_2834.sql` | `knowledge/metrics/qingcheng_conversion_wide_table_market_channel_metrics.md` | 已入库，100+ 分支 CASE WHEN 渠道映射，含 AND/OR 优先级风险 |

## 4. 入库规则

- 新表必须先写入 `knowledge/tables/<库名.表名>.md` 或 `knowledge/temp_tables/<库名.表名>.md`。
- 表索引只做入口导航，不承载完整字段说明。
- 如果表来自历史 SQL 解析但尚未核对字段，状态写“字段待表结构确认”。
- 不得把市场顾问部专属临时表写入本索引，除非用户明确确认青橙项目部也复用且口径一致。
