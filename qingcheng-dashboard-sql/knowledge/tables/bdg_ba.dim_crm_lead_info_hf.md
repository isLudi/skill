# bdg_ba.dim_crm_lead_info_hf

## 1. 中文名称

CRM线索信息维表

## 2. 表用途

数据地图说明：CRM线索信息维表，按 lead_id 汇总线索、渠道、归属期、私海、统计口径、订单和成本信息

本域：青橙项目部。根据用户提供的上游迁移通知，本表是 `service_dw.dm_crm_lead_stats_detail_hf` 的替代候选；当前登记不表示新旧统计口径已验证等价，也不表示生产消费者已切换。

## 3. 数据粒度

数据地图声明以 `lead_id` 为业务记录标识、按小时保存全量快照；主键唯一性及部门范围待同快照数据核验。

## 4. 查询引擎

Presto_lakehouse。引擎读取能力需结合本次账号实际查询验证。

## 5. 分区字段

`dt`、`hour`。字段类型及说明由下方数据地图同步章节提供；读取须同时限定日期、小时和本域业务范围。

## 6. 强制范围限定字段

本表物理结构来源于天工数据地图，采集日期为2026-12-04，tableId为 `36956`。部门过滤、关联键和新旧字段映射须分别遵守本域口径；尚未验证的字段不得直接替代既有生产指标。

## 7. 字段清单

字段由受治理的 `sync-datamap-fields` 从数据地图补齐。

### 7.1 数据地图字段补充（2026-12-04）

> 来源：天工2数据地图字段信息。该补充段只补齐平台已登记字段、类型和字段说明；具体业务口径仍以本 Skill 已沉淀的 SQL 和指标规则为准。

| 字段名 | 类型 | 中文含义 | 备注 |
|---|---|---|---|
| `dt` | string | 日期分区 yyyyMMdd | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `hour` | string | 小时分区 HH | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_id` | bigint | 线索id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `user_id` | bigint | 用户id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `union_id` | string | 微信unionId | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_core_id` | bigint | 线索唯一标致ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_model_type` | int | 线索模型类型 0:线索 1:潜客 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_previous_model_id` | bigint | 线索上阶段模型ID(线索表的id) | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_derivative_dependence_leads_id` | bigint | 衍生依赖的线索ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_org_id` | bigint | 线索部门 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_create_time` | string | 线索创建时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_update_time` | string | 线索更新时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_state` | int | 线索状态 1待分配 2已分配 3分配失败 4close线索生命周期结束 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_state_change_reason` | int | 线索状态变更原因 1.待分配：初始状态 2.分配失败：未配置规则（未在执行期）3.分配失败：未分配规则执行失败 4.正常分配 5.close:掉海 6.close:修改购买意向 7.close:顾问无服务能力 8.close:微信线索合并 9.异常中断导致分配失败 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_assign_plan_id` | bigint | 线索分配应用的规则下的计划id 只记录第一次分配计划id因为后面会走唯一性 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_purchase_intention_id` | bigint | 线索购买意向 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_purchase_intention_name` | string | 线索意向name | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_purchase_intention_level1_category_id` | bigint | 线索意向一级品类id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_purchase_intention_level1_category_name` | string | 线索意向一级品类name | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `wechat_id` | string | 留痕用户wxid，入群或加好友后匹配 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `gy_trace_id` | bigint | 线索归因留痕id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `latest_trace_id` | bigint | 主留痕最新子订单留痕 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_scenario_type` | int | 留痕录入场景，线上(1)/线下(2) | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_create_time` | string | 留痕创建时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_update_time` | string | 留痕更新时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_state` | int | 留痕分配状态，0:初始状态，1:待分配，2:已分配，3:分配失败 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_order_number` | bigint | 留痕订单号 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_type` | bigint | 留痕类型：1.引流课 2.手动录入 3.公海领取 4.主管分配 5.批量导入 6.留单 7.销售分边 8.正价课 9.微信私域 10.修改意向 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `is_rq_trace` | string | 留痕是否入群留痕，eg: Y-入群 \| N-未入群 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `rq_time` | string | 入群时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `chatroom` | string | 留痕所属群 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `passage_id` | bigint | 留痕入群通道id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_provider_type` | int | 线索分配类型 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_rule_id` | bigint | 留痕分配规则id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_rule_name` | string | 留痕分配规则name | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_assign_way` | int | 留痕分配方式 1 权重平均 2 完全平均 3 顺序分配 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `relation_trace_id` | bigint | 关联留痕id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `self_source` | string | 留痕自身的source | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `final_new_source` | string | 线索留痕source | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `get_customer_way_id` | bigint | 渠道属性-获客方式id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `get_customer_way_name` | string | 渠道属性-获客方式 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `get_customer_way_parent_id` | bigint | 渠道属性-获客方式父级ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `get_customer_way_parent_name` | string | 渠道属性-获客方式父级名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `channel_tree_name_level_1` | string | 一级渠道名称-sourceV4 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `channel_tree_name_level_2` | string | 二级渠道名称-sourceV4 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `channel_tree_name_level_3` | string | 三级渠道名称-sourceV4 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `channel_name_1` | string | 渠道属性-渠道树一级名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `channel_name_2` | string | 渠道属性-渠道树二级名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `channel_name_3` | string | 渠道属性-渠道树三级名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `first_department_code` | bigint | 渠道属性-一级部门id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `first_department_name` | string | 渠道属性-一级部门名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `second_department_code` | bigint | 渠道属性-二级部门id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `second_department_name` | string | 渠道属性-二级部门名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `third_department_code` | bigint | 渠道属性-三级部门id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `third_department_name` | string | 渠道属性-三级部门名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_pool_type_id` | bigint | 渠道属性-流量池类型id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_pool_type_name` | string | 渠道属性-流量池类型名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_pool_id` | bigint | 渠道属性-流量池id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_pool_name` | string | 渠道属性-流量池名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `channel_provider_id` | bigint | 渠道属性-业务渠道商id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `channel_provider_name` | string | 渠道属性-渠道商名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `channel_second_provider_id` | string | 渠道属性-二级渠道商id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `channel_second_provider_name` | string | 渠道属性-二级渠道商名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `put_plan_id` | string | 渠道属性-投放计划id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `put_plan_name` | string | 渠道属性-投放计划名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `source_put_plan_id` | string | source上的put_plan_id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `source_put_plan_name` | string | source上的put_plan_name | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `plan_create_username` | string | 渠道属性-计划创建人用户名-邮箱前缀 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `plan_create_name` | string | 渠道属性-计划创建人-带数字名字 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `source_manager_username` | string | 渠道属性-source管理人邮箱前缀 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `source_manager_name` | string | 渠道属性-source管理人-带数字名字 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `business_id` | string | 其他业务系统对该流量池定义的id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `ad_account_id` | string | 账户id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `ad_account_name` | string | 平台账户名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `ad_model_id` | int | 投放模式 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `ad_model_name` | string | 投放模式名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `sku_id` | string | sku_id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `sku_id_name` | string | sku_id_name | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `promoter_name` | string | 推广员姓名 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `friend_status_name` | string | 好友状态名（流量表字段） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `platform_nickname` | string | 平台账号昵称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `page_id` | string | 落地页id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `page_id_name` | string | 落地页名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `page_type` | string | 页面类型 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `page_type_name` | string | 页面类型名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `manager_type` | int | 1-xxl、2-sw、3-dzhk、4-sn、5-source | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `manager_email_prefix` | string | 管理人邮箱前缀 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `manager_first_level_department_code` | string | 管理人-组织架构一级部门编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `manager_first_level_department_name` | string | 管理人-组织架构一级部门名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `manager_second_level_department_code` | string | 管理人-组织架构二级部门编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `manager_second_level_department_name` | string | 管理人-组织架构二级部门名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `manager_third_level_department_code` | string | 管理人-组织架构三级部门编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `manager_third_level_department_name` | string | 管理人-组织架构三级部门名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_number` | string | 线索归属期number | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_name` | string | 线索归属期name | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_course_tag` | bigint | 线索归属期 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_course_category_code` | bigint | 课程类型，eg：10-公开课｜20-体验课｜30-专题课｜40-系列课 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_school_year` | bigint | 线索归属期 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_department` | bigint | 线索归属期 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_start_time` | string | 线索归属期 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_end_time` | string | 线索归属期 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_create_time` | string | 线索归属期 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_update_time` | string | 线索归属期 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_biz_type` | bigint | 线索归属期 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_project_id_path` | string | 线索归属期 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_show_category_id_path` | string | 线索归属期 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_clazz_begin_time` | string | 线索归属期 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_service_begin_time` | string | 线索归属期 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_conversion_begin_time` | string | 线索归属期 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_conversion_end_time` | string | 线索归属期 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `period_section_time` | string | 线索归属期映射 期截面时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `mapping_top_level_department_code` | string | 线索归属期映射 top部门code | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `mapping_top_level_department_name` | string | 线索归属期映射 top部门name | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `mapping_first_level_department_code` | string | 线索归属期映射 一级部门code | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `mapping_first_level_department_name` | string | 线索归属期映射 一级部门name | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `mapping_second_level_department_code` | string | 线索归属期映射 二级部门code | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `mapping_second_level_department_name` | string | 线索归属期映射 二级部门name | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_first_level_course_project_code` | bigint | 课程一级项目编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_first_level_course_project_name` | string | 课程一级项目名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_second_level_course_project_code` | bigint | 课程二级项目编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_second_level_course_project_name` | string | 课程二级项目名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_third_level_course_project_code` | bigint | 课程三级项目编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_third_level_course_project_name` | string | 课程三级项目名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_first_level_subject_code` | bigint | 课程一级品类编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_first_level_subject_name` | string | 课程一级品类名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_second_level_subject_code` | bigint | 课程二级品类编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_second_level_subject_name` | string | 课程二级品类名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_third_level_subject_code` | bigint | 课程三级品类编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_third_level_subject_name` | string | 课程三级品类名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_main_teacher_numbers` | string | 主讲老师编号列表，逗号分隔 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_main_teacher_nicknames` | string | 主讲老师名称列表，逗号分隔 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_group_period_year` | string | 分组期年，具体定义见文档：https://wiki.baijia.com/pages/viewpage.action?pageId=280567818 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_group_period_term` | string | 分组期次，具体定义见文档：https://wiki.baijia.com/pages/viewpage.action?pageId=280567818 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_group_period_name` | string | 分组期名，具体定义见文档：https://wiki.baijia.com/pages/viewpage.action?pageId=280567818 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `real_section_private_sea_id` | bigint | 截面分配-实际私海id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `valid_private_sea_id` | bigint | 有效私海id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `conversion_last_assign_private_sea_id` | bigint | 转化期内最新分配私海id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `section_assign_employee_id` | int | 截面分配-顾问employee_id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `section_assign_employee_email_name` | string | 截面分配-分配顾问员工带数字名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `section_assign_employee_email_prefix` | string | 截面分配-分配顾问邮箱前缀 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `section_assign_stage` | int | 截面分配-线索状态 我的线索(4) 我的客户(5) 我的成单(6) | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `section_assign_time` | string | 截面分配-分配时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `section_assign_fall_time` | string | 截面分配-掉海时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `section_assign_employee_top_level_department_code` | string | 截面分配-分配顾问头部门编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `section_assign_employee_top_level_department_name` | string | 截面分配-分配顾问头部门名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `section_assign_employee_first_level_department_code` | string | 截面分配-分配顾问一级部门编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `section_assign_employee_first_level_department_name` | string | 截面分配-分配顾问一级部门名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `section_assign_employee_second_level_department_code` | string | 截面分配-分配顾问二级部门编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `section_assign_employee_second_level_department_name` | string | 截面分配-分配顾问二级部门名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `section_assign_employee_third_level_department_code` | string | 截面分配-分配顾问三级部门编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `section_assign_employee_third_level_department_name` | string | 截面分配-分配顾问三级部门名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `is_blacklist_user` | string | 是否黑名单用户，eg: Y-是 \| N-不是 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `is_lead` | string | 是否计算线索数。同时满足以下条件：1.排除黑名单用户；2.如果主留痕类型为 微信私域，限制入群成功。eg: Y-算 \| N-不算 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `is_assign_lead` | string | 是否计算分配线索数。同时满足以下条件：1.排除黑名单用户；2.如果主留痕类型为 微信私域，限制入群成功；3.截面分配顾问不为空。eg: Y-算 \| N-不算 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `is_valid_lead` | string | 是否计算有效线索数。同时满足以下条件：1.排除黑名单用户；2.如果主留痕类型为 微信私域，限制入群成功；3.截面分配顾问不为空；4.线索是否有效为是。 eg: Y-算 \| N-不算 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `stats_flow_order_grade_name` | string | 统计口径线索引流课年级：定义：取主留痕引流课订单的年级（特殊处理：flow_order_course_first_level_department_name = "H业务线" and flow_order_course_second_level_subject_name = "初级" and flow_order_grade_name = "高一" then "初三"）。 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `stats_lead_purchase_intention_level2_category_name` | string | 统计口径线索购买意向二级品类。定义：购买意向第一个设置的二级品类 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `stats_grade_name` | string | 统计口径线索年级。定义：nvl(stats_flow_order_grade_name，stats_lead_purchase_intention_level2_category_name) | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_latest_order_number` | bigint | 引流课-最新子订单编号 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_original_order_activity_number` | bigint | 联报活动编号 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `live_order_id` | string | 电商订单ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `third_order_id` | string | 电商订单号（不带skuid） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `live_account_id` | string | 直播账号id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `live_lead_effect_timestamp` | string | 直播线索生效时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_cost` | double | 线索成本（单位：元） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_income_amount` | double | 线索引流课收款金额（单位：分） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_refund_amount` | double | 线索引流课退款金额（单位：分） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `third_order_room_id` | string | 三方订单回传直播间ID，来源bdg_ba.dwd_mkt_market_order_oes_order_relation_hf.third_order_room_id；NULL、空字符串和0已在来源清洗为NULL，其他值原样继承 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `video_id` | string | 短视频id，来源dw_noumenon_mkt.mkt.dim_mkt_nou_mkt_order_rt.video_id；原样透传，保留NULL和空字符串 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `ad_env_type` | string | 广告来源 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `author_id` | string | 直播账号id（神农author_id，抖音无主播写"0"） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `order_scene` | string | 订单场景码（视频号专有：1,4,6其他 2直播 3短视频 5橱窗） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `acquire_scene` | string | 获客场景（直播/短视频/橱窗/非直播/其他/未知/未定义） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |

## 8. 常用过滤条件

- 物理字段权威来源：数据地图 `searchTableList`、`normalColumns`、`partitionColumns`、`getDdl`。
- 保留期以数据地图当前元信息为参考；实际可查询分区需要在线核验。
- 业务数据、样本、查询回执及账号权限只保存在本次 runtime，不写入本表文档。


## 9. 常用 join key

候选主键为 `lead_id`。新旧表对账按同一 `dt`、`hour` 下的 `lead_id` 关联；先检查空值、重复与覆盖，再判断能否使用一对一关联。该候选键不构成已确认生产 Join 契约。

## 10. 常用 SQL 片段

先对已核实的固定日期、小时和本域范围做有界探查，再生成字段兼容层与下游指标对照 SQL。执行 SQL 和结果保存于 runtime；本页不保存含业务数据的临时查询。

## 11. 注意事项

本页登记的是源表物理字段。旧表统计字段、期次归属、分配顾问选择、有效量标签和数值类型必须逐项核验；同名字段不自动等价，暂未验证的差异不得提升为生产口径。

### 迁移使用边界（2026-12-04）

- 当前物理结构未提供旧表的 `section_assign_first_call_time`、`section_assign_first_call_connected_time`、`section_assign_call_connected_count`、`section_assign_all_call_duration` 等截面通信统计字段。需要这类指标时须另行取得同统计截面的通信来源，不能填0或空值冒充口径一致。
- 同名分配时间和最新留痕ID仍须核实业务截面；补通信来源时需要同时核验分配段起止、顾问和线索关联，不能只按用户取最早一次电话。
- 本域迁移评审目标：`2064` 青橙过程的首次接通时效依赖缺失字段；`2460` 转化数据使用合并根键及去重顺序列，可在保留原分支、架构和财务规则的前提下单独评估。
- `lead_core_id`、`latest_trace_id`、`trace_update_time` 的类型和源字段存在，不等于所有消费者已验证等价；应保持已有空值处理和稳定去重顺序，并核对键覆盖与重复。
- 当前评估只替换旧线索统计表的辅助关联，不重定义主事实、渠道映射、期次或人力架构。新维表统计标签不能直接替代含潜客、合并线索回补等分支的看板分母。
