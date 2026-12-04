# bdg_ba.app_crm_trace_lead_full_link_data_hf

## 1. 中文名称

CRM全量留痕小时宽表

## 2. 表用途

数据地图说明：全量trace_id粒度，当前留痕渠道、三种期、留痕统计标签和首次/业财承接/末次分配分列；按小时全量快照

本域：青橙项目部。根据用户提供的上游迁移通知，本表是 `service_dw.dm_crm_trace_lead_full_link_data_hf` 的替代候选；当前登记不表示新旧统计口径已验证等价，也不表示生产消费者已切换。

## 3. 数据粒度

数据地图声明以 `trace_id` 为业务记录标识、按小时保存全量快照；主键唯一性及部门范围待同快照数据核验。

## 4. 查询引擎

Presto_lakehouse。引擎读取能力需结合本次账号实际查询验证。

## 5. 分区字段

`dt`、`hour`。字段类型及说明由下方数据地图同步章节提供；读取须同时限定日期、小时和本域业务范围。

## 6. 强制范围限定字段

本次平台读取探查明确要求出现 `trace_effective_period_first_level_department_name` 的范围限定；两个目标部门的H业务线场景使用 `'H业务线'`。这是2026-12-04观测到的查询策略要求，不代表所有账号的永久授权。仍须同时固定 `dt`、`hour` 并限定本域业务人群；仅提供线索ID子查询不能替代该范围条件。

本表物理结构来源于天工数据地图，采集日期为2026-12-04，tableId为 `38017`。部门过滤、关联键和新旧字段映射须分别遵守本域口径；尚未验证的字段不得直接替代既有生产指标。

## 7. 字段清单

字段由受治理的 `sync-datamap-fields` 从数据地图补齐。

### 7.1 数据地图字段补充（2026-12-04）

> 来源：天工2数据地图字段信息。该补充段只补齐平台已登记字段、类型和字段说明；具体业务口径仍以本 Skill 已沉淀的 SQL 和指标规则为准。

| 字段名 | 类型 | 中文含义 | 备注 |
|---|---|---|---|
| `dt` | string | 日期分区 yyyyMMdd | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `hour` | string | 小时分区 HH | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_id` | bigint | 留痕记录ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_scenario_type` | int | 留痕场景类型 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_scenario_type_name` | string | 留痕录入场景名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_create_time` | string | 留痕创建时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_update_time` | string | 留痕更新时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_state` | int | CRM留痕记录的状态编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_order_number` | bigint | 留痕关联订单编号 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_type` | int | 留痕类型 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_type_name` | string | 留痕类型名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `gy_trace_id` | bigint | 线索主归因留痕ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `is_gy_trace` | string | 是否为线索主归因留痕（Y是、N否） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_user_id` | bigint | 留痕记录用户ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_id` | bigint | 线索ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `user_id` | bigint | 线索用户ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_purchase_intention_id` | bigint | 购买意向ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_purchase_intention_name` | string | 购买意向名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_purchase_intention_level1_category_id` | bigint | 购买意向一级品类 ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_purchase_intention_level1_category_name` | string | 购买意向一级品类名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_create_time` | string | 线索创建时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_update_time` | string | 线索更新时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_state` | int | 线索状态编码（1待分配、2已分配、3分配失败、4关闭） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_state_name` | string | 线索状态名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_state_change_reason` | int | 线索状态变更原因编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_state_change_reason_name` | string | 状态变更原因名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_assign_plan_id` | bigint | 线索分配计划ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_derivative_dependence_leads_id` | bigint | 衍生依赖线索ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_org_id` | bigint | 线索组织ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_core_id` | bigint | 线索核心ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_model_type` | int | 线索模型类型编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_model_type_name` | string | 线索模型类型名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_previous_model_id` | bigint | 线索前置模型ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_source` | string | CRM线索记录的来源标识 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `union_id` | string | 微信unionId | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `wechat_id` | string | 微信号 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `is_rq_trace` | string | 是否入群留痕 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `chatroom` | string | 群号 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `passage_id` | bigint | 通道ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `rq_time` | string | 入群时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `rq_clazz_biz_number` | string | 入群班级业务编号 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `rq_clazz_number` | bigint | 入群班级编号 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_number` | bigint | 引流课订单编号 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_pay_number` | bigint | 引流课支付单编号 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_biz_line_type` | bigint | 引流课订单业务线类型 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_mark` | bigint | 订单标记 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_price` | decimal | 当前引流课订单金额（分） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_bind_type` | bigint | 联报订单类型 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_bind_main_order_number` | bigint | 引流课-联报主课订单编号 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_status` | bigint | 引流课-订单状态 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_pay_success_timestamp` | timestamp | 当前引流课订单支付成功时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_full_refund_timestamp` | timestamp | 当前引流课订单全部退款时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_is_pay_success_order` | int | 订单是否曾支付成功 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_is_part_refund_order` | int | 订单是否部分退款 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_is_full_refund_order` | int | 订单是否全部退款 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_original_order_number` | bigint | 引流课-原始父订单订单编号 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_original_order_price` | decimal | 原始父订单金额（分） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_original_order_pay_number` | bigint | 引流课-原始父订单支付单编号 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_original_order_activity_number` | bigint | 引流课-原始父订单联报活动编号 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_original_order_activity_price` | decimal | 原始父订单活动优惠价格（分） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_original_order_pay_success_timestamp` | timestamp | 原始父订单支付成功时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_latest_order_number` | bigint | 引流课-最新子订单编号 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_latest_order_full_refund_timestamp` | timestamp | 最新子订单全部退款时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_latest_order_is_pay_success_order` | int | 引流课-最新子订单是否支付成功订单 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_latest_order_is_part_refund_order` | int | 引流课-最新子订单是否部分退款订单 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_latest_order_is_full_refund_order` | int | 引流课-最新子订单是否全部退款订单 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_original_order_activity_name` | string | 原始父订单联报活动名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_original_order_activity_total_price` | bigint | 原始父订单联报活动标价（分） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_course_number` | bigint | 引流课课程编号 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_clazz_number` | bigint | 引流课班级编号 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_clazz_name` | string | 引流课-班级名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_clazz_biz_number` | string | 引流课-班级业务编号 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_clazz_type` | bigint | 引流课-班级类型 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_clazz_begin_timestamp` | timestamp | 班级开课时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_clazz_end_timestamp` | timestamp | 班级结课时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_main_teacher_number` | bigint | 引流课-主讲老师编号 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_main_teacher_nickname` | string | 引流课-主讲老师昵称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_main_teacher_email_name` | string | 引流课-主讲老师员工名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_main_teacher_email_prefix` | string | 引流课-主讲老师邮箱前缀 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_course_top_level_department_code` | bigint | 引流课-课程顶级部门代码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_course_top_level_department_name` | string | 引流课-课程顶级部门名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_course_first_level_department_code` | bigint | 引流课-课程一级部门代码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_course_first_level_department_name` | string | 引流课-课程一级部门名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_course_second_level_department_code` | bigint | 引流课-课程二级部门代码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_course_second_level_department_name` | string | 引流课-课程二级部门名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_course_third_level_department_code` | bigint | 引流课-课程三级部门代码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_course_third_level_department_name` | string | 引流课-课程三级部门名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_course_first_level_subject_code` | bigint | 引流课-课程一级品类代码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_course_first_level_subject_name` | string | 引流课-课程一级品类名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_course_second_level_subject_code` | bigint | 引流课-课程二级品类代码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_course_second_level_subject_name` | string | 引流课-课程二级品类名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_course_third_level_subject_code` | bigint | 引流课-课程三级品类代码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_course_third_level_subject_name` | string | 引流课-课程三级品类名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_course_name` | string | 引流课-课程名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_course_category_code` | bigint | 引流课-课程类型编号 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_course_biz_number` | string | 引流课-课程业务编号 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_school_department_code` | bigint | 引流课-学部代码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_school_department_name` | string | 引流课-学部名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_grade_code` | bigint | 引流课-年级代码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_grade_name` | string | 引流课-年级名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_school_subject_code` | bigint | 引流课-科目代码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_school_subject_name` | string | 引流课-科目名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_period_number` | string | 引流课订单自带期编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_order_period_name` | string | 引流课订单自带期名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_period_number` | string | 最终匹配到的期编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_period_name` | string | 最终匹配到的期名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_period_config_type` | string | 留痕期配置类型（1分配规则、2投放账户、3投放计划、4壳子期、5购买意向、9999订单自带期） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_top_level_department_code` | string | 留痕生效期归属顶级部门编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_top_level_department_name` | string | 留痕生效期归属顶级部门名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_first_level_department_code` | string | 留痕生效期归属一级部门编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_first_level_department_name` | string | 留痕生效期归属一级部门名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_second_level_department_code` | string | 留痕生效期归属二级部门编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_second_level_department_name` | string | 留痕生效期归属二级部门名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_section_time` | string | 生效期截面时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_clazz_begin_time` | string | 生效期开课时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_conversion_begin_time` | string | 生效期转化开始时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_conversion_end_time` | string | 生效期转化结束时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_school_department_code` | bigint | 生效期学部编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_school_department_name` | string | 生效期学部名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_biz_line_type` | bigint | 生效期业务类型（业务线） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_begin_time` | string | 生效期开始时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_end_time` | string | 生效期结束时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_service_begin_time` | string | 生效期服务开始时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_section_time_source` | string | 生效期截面时间来源 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_conversion_days` | bigint | 生效期转化期天数 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_school_year` | bigint | 生效期学年 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_course_category_code` | bigint | 生效期课程类型编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_course_label_code` | bigint | 生效期课程标签编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_course_label_name` | string | 生效期课程标签名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_course_project_code_path` | string | 生效期课程项目编码路径 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_subject_code_path` | string | 生效期品类编码路径 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_main_teacher_numbers` | string | 生效期主讲老师编号列表 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_main_teacher_nicknames` | string | 生效期主讲老师名称列表 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_create_time` | string | 生效期创建时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `trace_effective_period_update_time` | string | 生效期更新时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_number` | string | 归因期编号 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_name` | string | 归因期名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_trace_id` | bigint | 决定线索归因期的留痕ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_period_config_type` | string | 归因期配置类型 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `lead_relation_trace_id` | bigint | 线索主归因留痕对应的关联留痕ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `first_assign_employee_id` | int | 首次分配顾问ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `first_assign_account_id` | int | 首次分配顾问账号ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `first_assign_employee_email_prefix` | string | 首次分配顾问邮箱前缀 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `first_assign_employee_email_name` | string | 首次分配顾问姓名（带数字） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `first_assign_time` | string | 首次分配时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `first_assign_fall_time` | string | 首次分配掉海时间（2999-01-01 00:00:01 表示未掉海） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `last_assign_employee_id` | int | 末次分配顾问ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `last_assign_account_id` | int | 末次分配顾问账号ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `last_assign_employee_email_prefix` | string | 末次分配顾问邮箱前缀 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `last_assign_employee_email_name` | string | 末次分配顾问姓名（带数字） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `last_assign_time` | string | 末次分配时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `last_assign_fall_time` | string | 末次分配掉海时间（2999-01-01 00:00:01 表示未掉海） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `undertake_assign_employee_id` | int | 承接顾问ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `undertake_assign_account_id` | int | 承接顾问账号ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `undertake_assign_employee_email_prefix` | string | 承接顾问邮箱前缀 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `undertake_assign_employee_email_name` | string | 承接顾问姓名（带数字） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `undertake_assign_private_sea_id` | bigint | 承接私海记录ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `undertake_assign_source_type` | int | 承接顾问选择来源（1生效私海、2一对一期首次分配私海） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `undertake_assign_assign_time` | string | 承接结果选中的私海分配时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `undertake_assign_fall_time` | string | 承接顾问掉海时间（暂未提供） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `undertake_assign_employee_top_level_department_code` | bigint | 承接顾问顶级部门编码（映射后） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `undertake_assign_employee_top_level_department_name` | string | 承接顾问顶级部门名称（映射后） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `undertake_assign_employee_first_level_department_code` | bigint | 承接顾问一级部门编码（映射后） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `undertake_assign_employee_first_level_department_name` | string | 承接顾问一级部门名称（映射后） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `undertake_assign_employee_second_level_department_code` | bigint | 承接顾问二级部门编码（映射后） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `undertake_assign_employee_second_level_department_name` | string | 承接顾问二级部门名称（映射后） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `undertake_assign_employee_third_level_department_code` | bigint | 承接顾问三级部门编码（映射后） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `undertake_assign_employee_third_level_department_name` | string | 承接顾问三级部门名称（映射后） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `undertake_assign_employee_last_level_department_code` | bigint | 承接顾问末级部门编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `undertake_assign_employee_department_path_json` | string | 承接顾问部门路径（映射后） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `leads_id` | bigint | 本体流量ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `leads_id_create_timestamp` | timestamp | 本体流量产生时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `friend_status_name` | string | 流量记录的好友状态名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `ad_account_id` | string | 账户id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `ad_account_name` | string | 投放账户名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `ad_model_id` | int | 投放模式编码（暂未提供） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `ad_model_name` | string | 投放模式名称（暂未提供） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `project_id` | bigint | 项目id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `project_name` | string | 项目名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `put_plan_id` | string | 渠道属性-投放计划id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `put_plan_name` | string | 渠道属性-投放计划名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `source_put_plan_id` | string | 渠道来源码配置的投放计划ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `source_put_plan_name` | string | 渠道来源码配置的投放计划名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `plan_create_username` | string | 渠道属性-计划创建人用户名-邮箱前缀 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `plan_create_name` | string | 渠道属性-计划创建人-带数字名字 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `sku_id` | string | 流量关联的商品SKU编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `sku_id_name` | string | 流量关联的商品SKU名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `promoter_name` | string | 推广员姓名 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `page_id` | string | 落地页id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `page_id_name` | string | 落地页名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `page_type` | string | 页面类型 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `page_type_name` | string | 页面类型名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `leads_ad_account_id` | string | CRM留痕记录的投放账户ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `leads_put_plan_name` | string | CRM留痕记录的外部投放计划名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `mkt_leads_id` | bigint | CRM留痕记录的市场流量ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `leads_ip_country` | string | 留痕自身流量IP所属国家 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `leads_ip_province` | string | 留痕自身流量IP所属省份 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `leads_ip_city` | string | 留痕自身流量IP所属城市 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `self_source` | string | 留痕自身流量标识 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `final_new_source` | string | 用于查询渠道属性的最终来源码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `relation_trace_id` | bigint | 关联留痕id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `system_id` | bigint | 渠道属性-应用系统id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `system_name` | string | 渠道属性-投放系统名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `get_customer_way_id` | bigint | 渠道属性-获客方式id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `get_customer_way_name` | string | 渠道属性-获客方式 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `get_customer_way_parent_id` | bigint | 渠道属性-获客方式父级ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `get_customer_way_parent_name` | string | 渠道属性-获客方式父级名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_pool_id` | bigint | 渠道属性-流量池id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_pool_name` | string | 渠道属性-流量池名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_pool_type_id` | bigint | 渠道属性-流量池类型id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `flow_pool_type_name` | string | 渠道属性-流量池类型名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `resource_position_id` | bigint | 渠道属性-资源位id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `resource_position_name` | string | 渠道属性-资源位名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `resource_type_id` | bigint | 渠道属性-资源位类型id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `resource_type_name` | string | 渠道属性-资源位类型名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `channel_provider_id` | bigint | 渠道属性-业务渠道商id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `channel_provider_name` | string | 渠道属性-渠道商名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `channel_second_provider_id` | string | 渠道属性-二级渠道商id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `channel_second_provider_name` | string | 渠道属性-二级渠道商名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `channel_third_provider_id` | string | 渠道属性-三级渠道商id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `channel_third_provider_name` | string | 三级渠道商名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `channel_tree_name_level_1` | string | 一级渠道名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `channel_tree_name_level_2` | string | 二级渠道名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `first_department_code` | bigint | 渠道属性-一级部门id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `first_department_name` | string | 渠道属性-一级部门名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `second_department_code` | bigint | 渠道属性-二级部门id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `second_department_name` | string | 渠道属性-二级部门名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `third_department_code` | bigint | 渠道属性-三级部门id | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `third_department_name` | string | 渠道属性-三级部门名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `manager_type` | int | 渠道管理人来源类型（1信息流、2短直、3商务非KOL、4KOL/koc、-1未命中） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `manager_email_prefix` | string | 管理人邮箱前缀 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `manager_top_level_department_code` | bigint | 管理人-组织架构顶级部门编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `manager_top_level_department_name` | string | 管理人-组织架构顶级部门名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `manager_first_level_department_code` | string | 管理人-组织架构一级部门编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `manager_first_level_department_name` | string | 管理人-组织架构一级部门名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `manager_second_level_department_code` | string | 管理人-组织架构二级部门编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `manager_second_level_department_name` | string | 管理人-组织架构二级部门名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `manager_third_level_department_code` | string | 管理人-组织架构三级部门编码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `manager_third_level_department_name` | string | 管理人-组织架构三级部门名称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `business_id` | string | 流量池对应的业务账号ID（直播账号映射字段） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `business_name` | string | 流量池对应平台账号昵称 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `third_order_id` | string | 电商三方订单号 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `mk_order_id` | string | 与三方订单对应的市场订单ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `shop_id` | string | 市场订单所属店铺ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `live_lead_effect_timestamp` | string | 直播线索生效时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `third_order_room_id` | string | 三方订单回传的直播间ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `video_id` | string | 三方订单关联的短视频ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `ad_env_type` | string | 市场订单广告环境类型 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `author_id` | string | 市场订单对应的作者账号ID | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `order_scene` | string | 市场订单场景码 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `acquire_scene` | string | 市场订单获客场景 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `first_full_refund_timestamp` | timestamp | 当前引流课订单首次全额退款时间 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `is_trace` | int | 是否计入留痕统计（1是、0否） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `is_valid_trace` | int | 是否计入有效留痕统计（1是、0否） | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |
| `reject_reason` | string | 留痕统计的首个命中剔除原因 | 数据地图补充，业务口径需结合青橙 SQL 使用场景确认 |

## 8. 常用过滤条件

- 物理字段权威来源：数据地图 `searchTableList`、`normalColumns`、`partitionColumns`、`getDdl`。
- 保留期以数据地图当前元信息为参考；实际可查询分区需要在线核验。
- 业务数据、样本、查询回执及账号权限只保存在本次 runtime，不写入本表文档。


## 9. 常用 join key

候选主键为 `trace_id`。新旧表对账按同一 `dt`、`hour` 下的 `trace_id` 关联；先检查空值、重复与覆盖，再判断能否使用一对一关联。该候选键不构成已确认生产 Join 契约。

## 10. 常用 SQL 片段

先对已核实的固定日期、小时和本域范围做有界探查，再生成字段兼容层与下游指标对照 SQL。执行 SQL 和结果保存于 runtime；本页不保存含业务数据的临时查询。

## 11. 注意事项

本页登记的是源表物理字段。旧表统计字段、期次归属、分配顾问选择、有效量标签和数值类型必须逐项核验；同名字段不自动等价，暂未验证的差异不得提升为生产口径。

### 迁移使用边界（2026-12-04）

- 本表是一条留痕一行；线索或顾问期次指标需要先明确 `trace_id` 到 `lead_id` 的统计层级。`is_trace`、`is_valid_trace` 是留痕统计标签，不直接等同于线索层 `is_lead`、`is_valid_lead` 或看板退后分母。
- `flow_order_period_*`、`trace_period_*`、`lead_period_*` 分别表达订单自带期、留痕匹配期与线索归因期，不能只按字段名相近互换。
- 首次分配 `first_assign_*`、业财承接 `undertake_assign_*`、末次分配 `last_assign_*` 分列。顾问归属应沿用本域已确认的统计截面，不能自动把首次、承接或末次归属互换。
- 与新线索维表的主归因留痕桥为候选 `dim_crm_lead_info_hf.gy_trace_id = app_crm_trace_lead_full_link_data_hf.trace_id`，需要核对同快照唯一性、`lead_id` 一致及可读业务范围；不据样本提升为全域已确认Join。
- 元数据保留期与旧表可能不同。当前快照中的历史期次存量，与按历史 `dt/hour` 回溯快照是两种需求，迁移时分别验证。
