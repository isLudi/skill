# 更新记录

## 2026-05-01

- 创建 `market-consultant-dashboard-sql` Skill。
- 复制初始 PDF：`resources/raw_pdfs/数据地图概览.pdf`。
- 渲染 PDF 页面到 `resources/rendered_pages/`。
- 初始化 9 张 PDF 表和 2 张稳定临时表的知识库。
- 标记 PDF 图片型字段页为低置信度，需人工复核。

## 2026-05-01 临时表 Excel 结构补充

- 从 `E:\2000_work\GAOTU\看板维护表格\jiagou_xian_zhengzhou.xlsx` 补充 `temp_table.dingxi01_jiagou_db` 字段结构。
- 从 `E:\2000_work\GAOTU\看板维护表格\daoke_t_one_six.xlsx` 补充 `temp_table.dingxi01_daoke_1_6_t` 字段结构。
- 更新临时表常用过滤条件、join key、SQL 片段和注意事项。
- 更新 `knowledge/joins/common_join_keys.md` 与 `knowledge/joins/table_relationships.md` 中的临时表关系说明。

## 2026-05-01 市场顾问转化看板 SQL 入库

- 新增原始 SQL：`resources/raw_sql/market_consultant_conversion.sql`。
- 新增看板文档：`knowledge/dashboards/market_consultant_conversion.md`。
- 新增指标集合：`knowledge/metrics/market_consultant_conversion_metrics.md`。
- 确认主表完整库名：`bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df`。
- 新增表知识：`bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df`、`temp_table.dingxi01_channel_group`、`temp_table.dingxi01_cost`、`temp_table.dingxi01_jiagou_zx`。
- 更新 join 知识和 department/virtual department 范围限定规则。

## 2026-05-01 15:34:37

- 规范化表结构文件：11 个。
- 更新 `knowledge/01_table_index.md`。

## 2026-05-01 15:35:24

- 规范化表结构文件：11 个。
- 更新 `knowledge/01_table_index.md`。

## 2026-05-01 15:35:47

- 规范化表结构文件：11 个。
- 更新 `knowledge/01_table_index.md`。

## 2026-05-01 15:54:31

- 规范化表结构文件：2 个。
- 更新 `knowledge/01_table_index.md`。

## 2026-05-01 16:10:55

- 规范化表结构文件：4 个。
- 更新 `knowledge/01_table_index.md`。

## 2026-05-01 16:31:45 百家字段目录与权限整合

- 从 `table_fields_full_20260420_092405.json` 补全/新增表文档：14 张。
- 从 `row_permissions.json` 更新真实历史权限切分字段和值。
- 更新 `knowledge/01_table_index.md` 与 `knowledge/03_range_limit_rules.md`。
- 重命名表文档 `service_dw.dim_cstm_active_user_c_appliction_mb_df` -> `dw.dim_cstm_active_user_c_appliction_mb_df`。
- 重命名表文档 `service_dw.dws_user_active_user_c_appliction_hf` -> `dw.dws_user_active_user_c_appliction_hf`。
- 重命名表文档 `unknown.app_user_attribute_label_gaia_wide_df` -> `service_dw.app_user_attribute_label_gaia_wide_df`。
- 移除重复且字段目录未确认的表文档 `service_dw.dm_crm_lead_cost_gmv_communication_learn_full_link_df`，保留 `bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df`。

## 2026-05-01 外呼过程数据看板 SQL 入库

- 新增原始 SQL：`resources/raw_sql/outbound_call_process_dashboard.sql`。
- 新增看板文档：`knowledge/dashboards/outbound_call_process_dashboard.md`。
- 新增指标集合：`knowledge/metrics/outbound_call_process_metrics.md`。
- 更新 dashboards 与 metrics README 索引。
- 更新 `knowledge/joins/table_relationships.md` 中的外呼过程看板关系。
- 标记主表 `dt/hour` 偏移、数值/字符串比较、首呼时差求和、外呼和首 call CTE 部门过滤、临时表 join 唯一性等待确认事项。
- 运行 `python scripts/validate_sql_rules.py --sql-file resources/raw_sql/outbound_call_process_dashboard.sql`；历史 SQL 保持原样，校验输出包含部门过滤解析告警、字符串数字混用、别名解析误报和 group by 解析告警。

## 2026-05-02 外呼过程数据看板 SQL 更新

- 按用户提供的新版本覆盖 `resources/raw_sql/outbound_call_process_dashboard.sql`。
- 更新 `knowledge/dashboards/outbound_call_process_dashboard.md`，同步 `sbb` 双表发送关联、`yi_shuanggou`、`yi_huishou`、到课最终层去重计数和新版过滤条件。
- 同步更新 `knowledge/metrics/outbound_call_process_metrics.md` 与 `knowledge/joins/table_relationships.md` 中的相关指标和 join 关系。
- 新版在 `data` CTE 中新增一段读取 `service_dw.app_h_crm_lead_task_process_info_detail_hf` 的 `sbb` 关联；该物理表旧版已用于 `f_call0` 首 call 统计，本次新增用途为双表发送/回收标记。
- 运行 `python scripts/validate_sql_rules.py --sql-file resources/raw_sql/outbound_call_process_dashboard.sql`；校验仍提示部门字段解析告警、数值/字符串混用、别名解析误报和 group by 解析告警，已在看板文档待确认事项中保留。

## 2026-05-02 顾问销售评优 SQL 入库

- 从 `D:\Feishu\评优.txt` 规范化入库原始 SQL：`resources/raw_sql/consultant_sales_ranking_evaluation.sql`。
- 新增看板文档：`knowledge/dashboards/consultant_sales_ranking_evaluation.md`。
- 新增指标集合：`knowledge/metrics/consultant_sales_ranking_evaluation_metrics.md`。
- 新增表结构文档：`knowledge/tables/finance_dw.app_finance_performance_extend_details_hf.md`、`knowledge/tables/temp_table.zhangjunyan01_pingyou_jg.md`。
- 更新 `knowledge/01_table_index.md`、dashboards/metrics README、`knowledge/joins/common_join_keys.md`、`knowledge/joins/table_relationships.md`、`knowledge/03_range_limit_rules.md`。
- 标记该 SQL 与市场顾问转化看板同属顾问销售数据计算，但本 SQL 以财务流水和评优临时表为基础，分别按期次、月度、季度、半年聚合排名。
- 运行 `python scripts/validate_sql_rules.py --sql-file resources/raw_sql/consultant_sales_ranking_evaluation.sql`；校验提示课程部门字段被选出但未单独过滤，已写入看板待确认事项。

## 2026-05-02 业绩归属信息扩展表字段补充

- 根据 `E:\2000_work\GAOTU\新建 Microsoft Word 文档.docx` 补充 `knowledge/tables/finance_dw.app_finance_performance_extend_details_hf.md`。
- 确认分区字段 2 个：`dt`、`hour`。
- 补全非分区字段 145 个，并记录字段类型、字段描述、常见用途和是否常用。
- 补充该表的强制范围限定字段，包括 `employee_*_department_name`、`course_*_department_name`、`pre_course_*_department_name` 以及组织架构 path 字段。
- 更新 `knowledge/01_table_index.md` 中该表的中文名、粒度说明和字段校验状态。

## 2026-05-02 临时表 Excel 结构复核补充

- 从 `E:\2000_work\GAOTU\看板维护表格\daoke_t_one_six.xlsx` 更新 `knowledge/tables/temp_table.lvshuai01_daoke_1_6_t.md`，确认数据行 2862 行、字段 7 个、空行 1 行。
- 从 `E:\2000_work\GAOTU\看板维护表格\jiagou_xian_zhengzhou.xlsx` 更新 `knowledge/tables/temp_table.lvshuai01_jiagou_db.md`，确认数据行 5017 行、字段 10 个、空行 7 行。
- 从 `E:\2000_work\GAOTU\看板维护表格\jiagou2026_zx.xlsx` 更新 `knowledge/tables/temp_table.lvshuai01_jiagou_zx.md`，确认数据行 885 行、字段 7 个。
- 从 `E:\2000_work\GAOTU\看板维护表格\pingyou_jg.xlsx` 更新 `knowledge/tables/temp_table.zhangjunyan01_pingyou_jg.md`，确认数据行 1220 行、有效字段 14 个，并忽略 1 个空表头列。
- 四张临时表均补充字段样例、Excel 推断类型、强制范围限定字段、常用过滤条件、常用 join key、key 重复检查和去重 join 模板。
- 更新 `knowledge/01_table_index.md` 中四张临时表的数据规模、字段来源和校验状态。

## 2026-05-02 Word 表结构补充：首call、员工维表、归因流水

- 根据 `E:\2000_work\GAOTU\顾问首call数据分析表.docx` 新增 `knowledge/tables/gaotu_crm_offline_statistics.app_mcrm_first_call_task_hf.md`，确认分区字段 2 个、非分区字段 19 个。
- 根据 `E:\2000_work\GAOTU\员工维表.docx` 更新 `knowledge/tables/finance_dw.dim_finance_employee_df.md`，确认分区字段 1 个、非分区字段 42 个。
- 根据 `E:\2000_work\GAOTU\归因流水粒度统计明细表.docx` 更新 `knowledge/tables/service_dw.dws_crm_order_lead_attribute_income_refund_stats_detail_hf.md`，确认分区字段 2 个、非分区字段 184 个。
- 更新 `knowledge/01_table_index.md`，登记首 call 新表并刷新员工维表、归因流水表的字段来源和校验状态。
- 更新 `knowledge/joins/common_join_keys.md` 与 `knowledge/joins/table_relationships.md`，补充 `account_id`、`biz_number`、`performance_employee_email_prefix` 与员工维表、首 call 任务、归因流水的关系。
- 明确外呼过程看板的首 call 任务推荐从 `gaotu_crm_offline_statistics.app_mcrm_first_call_task_hf` 读取，并通过 `finance_dw.dim_finance_employee_df.account_id` 桥接员工信息；禁止将 `bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df.ad_account_id` 当成员工 `account_id` 使用。

## 2026-05-03 Skill 封装与调用模板补充

- 将 `metadata.json` 版本更新为 `0.2.0`，补充 `docs/USAGE_PROMPTS.md` 和 `scripts/check_skill_integrity.py` 元信息。
- 在 `SKILL.md` 增加“加载与封装边界”，明确新对话加载入口、知识库读取顺序、禁止编造字段和维护自检规则。
- 新增 `docs/USAGE_PROMPTS.md`，提供标准加载、简短加载、SQL 报错修复、看板 SQL 改写和知识库维护模板。
- 新增 `scripts/check_skill_integrity.py`，用于检查入口文件、metadata、知识库目录、核心脚本、表文档结构和表索引覆盖。
- 更新 `README.md` 和 `scripts/README.md`，补充新对话调用方式和结构自检命令。

## 2026-05-03 外呼过程数据看板期次映射二级部门口径更新

- 根据排查确认，市场顾问外呼看板允许主线索 `period_mapping_second_level_department_name = '精品班学部'`，不能只保留 `市场部`。
- 更新 `resources/raw_sql/outbound_call_process_dashboard.sql`，将主线索范围从 `period_mapping_second_level_department_name = '市场部'` 改为 `period_mapping_second_level_department_name in ('市场部','精品班学部')`。
- 更新 `knowledge/dashboards/outbound_call_process_dashboard.md`、`knowledge/metrics/outbound_call_process_metrics.md` 与 `knowledge/joins/table_relationships.md`，同步记录截面分配在 `市场部/市场顾问部`、期次映射二级部门允许 `市场部` 和 `精品班学部` 的口径。

## 2026-05-07 顾问部门任职期销售 SQL 入库

- 新增原始 SQL：`resources/raw_sql/data_center_market_2727_20260705.sql`，来源为用户提供的“伙伴在部门开始时间”SQL。
- 新增看板文档：`knowledge/dashboards/consultant_sales_department_tenure.md`。
- 新增指标集合：`knowledge/metrics/consultant_sales_department_tenure_metrics.md`。
- 新增最小表结构文档：`knowledge/tables/dw.dim_employee_chain.md`，记录该 SQL 中使用的组织链字段，并标记真实 DDL、字段类型、数据粒度和权限范围待人工确认。
- 更新 `knowledge/01_table_index.md`，登记 `dw.dim_employee_chain`。
- 更新 `knowledge/dashboards/README.md` 与 `knowledge/metrics/README.md`，补充新看板和指标集合索引。
- 更新 `knowledge/joins/common_join_keys.md` 与 `knowledge/joins/table_relationships.md`，补充组织链 `path_name` 范围限定、`email_prefix` 优先关联建议、`name` 关联风险和顾问部门任职期销售统计关系。
- 记录待确认事项：`org_t.name = dd_0.name` 是否可改为邮箱前缀关联、在职员工 `end_time` 为空处理、是否补充 `employee_third_level_department_name = '市场顾问部'`、课程部门是否需要单独范围限定、`promit/pmit` 命名和口径。
- 运行 `python scripts/validate_sql_rules.py --sql-file resources/raw_sql/data_center_market_2727_20260705.sql`；校验提示课程部门字段未过滤、部门字段解析误报和 `org_t` group by 解析误报，已写入看板待确认事项。
- 运行 `python scripts/check_skill_integrity.py`；结构自检通过，表索引覆盖正常。

## 2026-05-07 员工信息表 Word 字段补充

- 根据 `E:\2000_work\GAOTU\员工信息表.docx` 更新 `knowledge/tables/dw.dim_employee_chain.md`。
- 确认分区字段 1 个：`dt`。
- 补全非分区字段 33 个，包括 `biz_type`、`employee_id`、`email_prefix`、`role_id`、`department`、`phase`、`path_name`、`name`、`job_number`、`leader`、`source_hr_status`、`begin_time`、`end_time` 等。
- 更新 `knowledge/01_table_index.md`，将 `dw.dim_employee_chain` 从 SQL 推断字段升级为 Word 字段说明来源。
- 更新 `knowledge/joins/common_join_keys.md`，补充 `employee_id`、`job_number/display_number`、`leader` 等员工关联键。
- 更新 `knowledge/joins/table_relationships.md`、`knowledge/dashboards/consultant_sales_department_tenure.md` 和 `knowledge/metrics/consultant_sales_department_tenure_metrics.md`，将组织链字段来源改为 Word 文档，保留主键唯一性、行权限、姓名关联和 `end_time` 空值处理待确认事项。

## 2026-05-08 市场顾问线索转化到课 SQL 入库

- 新增原始 SQL：`resources/raw_sql/market_consultant_lead_conversion_attendance.sql`，来源为用户提供的市场顾问线索转化、到课、深沟、AB 意向和成本目标 SQL。
- 新增看板文档：`knowledge/dashboards/market_consultant_lead_conversion_attendance.md`。
- 新增指标集合：`knowledge/metrics/market_consultant_lead_conversion_attendance_metrics.md`。
- 新增表结构文档：`knowledge/tables/temp_table.shenbaoxin_channel_group.md`，记录 SQL 中使用的 `channel` join key，并将完整字段、字段类型、维护来源和唯一性标记为待人工确认。
- 更新 `knowledge/01_table_index.md`，登记 `temp_table.shenbaoxin_channel_group`。
- 更新 `knowledge/dashboards/README.md` 与 `knowledge/metrics/README.md`，补充新看板和指标集合索引。
- 更新 `knowledge/joins/common_join_keys.md` 与 `knowledge/joins/table_relationships.md`，补充 `channel + grade + begin_time` 到课映射、`shenbaoxin_channel_group` 渠道分组关联、成本目标和架构临时表关系。
- 记录待确认事项：`temp_table.shenbaoxin_channel_group` 字段结构、`temp_table.dingxi01_daoke_1_6_t` 使用 `channel` 还是 `qudao`、`AB_zhuanhua` 字符串数字比较、`temp_table.dingxi01_jiagou_db` join 但未输出字段是否为预期。
- 运行 `python scripts/validate_sql_rules.py --sql-file resources/raw_sql/market_consultant_lead_conversion_attendance.sql`；校验提示部门字段解析告警、`conversion_lead_count = '1'` 字符串数字混用、`sale_flow_stage_sequence` 字段类型待确认、派生字段误报和 `select distinct` group by 解析误报，已在看板文档待确认事项中保留。
- 运行 `python scripts/check_skill_integrity.py`；结构自检通过，新增表文档存在待人工确认项属预期。

## 2026-05-08 顾问部门任职期销售 20260424 期版本入库

- 新增原始 SQL：`resources/raw_sql/data_center_market_2742_20260705.sql`，来源为用户提供的“伙伴在部门开始时间”SQL。
- 新增看板文档：`knowledge/dashboards/consultant_sales_department_tenure_period_20260424.md`。
- 新增指标集合：`knowledge/metrics/consultant_sales_department_tenure_period_20260424_metrics.md`。
- 更新 `knowledge/dashboards/README.md` 与 `knowledge/metrics/README.md`，补充该期次过滤版本索引。
- 更新 `knowledge/joins/table_relationships.md`，记录该 SQL 继承 `data_center_market_2727_20260705.sql` 的组织链、财务流水和专项架构关系，仅在最终输出层增加 `qici = '20260424期'`。
- 记录待确认事项：`name` 关联唯一性、`end_time` 为空处理、是否补充 `employee_third_level_department_name = '市场顾问部'`、课程部门是否需要单独范围限定、`promit/pmit` 命名和口径。
- 运行 `python scripts/validate_sql_rules.py --sql-file resources/raw_sql/data_center_market_2742_20260705.sql`；校验提示课程部门字段未过滤、员工部门字段解析误报和 `org_t` group by 解析误报，已在看板文档待确认事项中保留。
- 运行 `python scripts/check_skill_integrity.py`；结构自检通过，表索引覆盖正常。

## 2026-05-08 顾问部门任职期销售通用 SQL 排名增强

- 按用户提供的新版本覆盖 `resources/raw_sql/data_center_market_2727_20260705.sql`。
- 更新 `knowledge/dashboards/consultant_sales_department_tenure.md`，同步新版 CTE 链路、邮箱前缀关联、三层员工部门限定、日维度排名和期次维度排名逻辑。
- 更新 `knowledge/metrics/consultant_sales_department_tenure_metrics.md`，补充 `day_dept_period_rank_scope`、`day_dept_period_rank_no`、`day_dept_period_need_pmit_to_previous`、`period_dept_rank_scope`、`period_dept_rank_no`、`period_dept_need_pmit_to_previous`、`period_income`、`period_refund`、`period_pmit` 等指标。
- 更新 `knowledge/joins/table_relationships.md`，将任职期过滤 join 从 `org_t.name = dd_0.name` 改为 `org_t.email_prefix = dd_0.email_prefix`，并记录日维度和期次维度排名关系。
- 新版财务流水范围补充 `employee_third_level_department_name = '市场顾问部'`。
- 记录待确认事项：`end_time` 为空处理、`temp_table.dingxi01_jiagou_zx.employee_email_name = rd.name` 姓名关联唯一性、排名是否允许并列、固定期次版本 `data_center_market_2742_20260705.sql` 是否需要同步新版排名增强逻辑。
- 运行 `python scripts/validate_sql_rules.py --sql-file resources/raw_sql/data_center_market_2727_20260705.sql`；校验提示 `employee_*_department_name` 已过滤但被脚本解析为未过滤、`org_t` 中 `name` group by 解析误报，已在看板文档待确认事项中保留。
- 运行 `python scripts/check_skill_integrity.py`；结构自检通过，表索引覆盖正常。

## 2026-05-08 date_add 平台兼容规则

- 扫描 `resources/raw_sql/` 中的 `date_add` 用法，确认多份历史 SQL 仍存在 Presto 三参数写法 `date_add('day', n, expr)`，不能将历史 SQL 视为平台兼容模板直接照抄。
- 基于 DLC/Presto 报错 `date_add() requires 2 argument, got 3`，在 `SKILL.md` 增加平台兼容规则：生成新 SQL 时禁止使用三参数 `date_add`，日期偏移优先使用 `interval`。
- 在 `knowledge/sql_patterns/dashboard_query_patterns.md` 增加期次计算的 `interval` 模板。
- 在 `scripts/validate_sql_rules.py` 增加三参数 `date_add` 检查，避免后续生成 SQL 再触发同类平台解析错误。
- 同步更新 `docs/USAGE_PROMPTS.md` 标准加载模板中的 SQL 生成规则。

## 2026-05-08 排名粒度与顾问名单来源规则补充

- 根据暑期激励看板转化指标联调问题，补充排名、比率、目标、差值类指标的“计算粒度 vs 最终输出粒度”规则：若期次粒度指标输出到日维度结果，必须提示前端聚合风险，并提供期次粒度最终查询或 `*_once` 防重复字段方案。
- 明确 `temp_table.dingxi01_pingyou_jg` 只在评优/参评名单/评优架构/人产口径下使用；该表含 `qici`，会限制结果落在已维护期次内。
- 补充 `temp_table.dingxi01_jiagou_zx` 作为在职架构顾问名单替代来源的使用模板，要求限定在职和郑州/西安顾问部范围，并按 `employee_email_name` 去重。
- 同步更新 `SKILL.md`、`docs/USAGE_PROMPTS.md`、`knowledge/sql_patterns/dashboard_query_patterns.md`、`knowledge/tables/temp_table.zhangjunyan01_pingyou_jg.md`、`knowledge/tables/temp_table.lvshuai01_jiagou_zx.md`。

## 2026-05-09 线索分配计划与实际有效量 SQL 入库

- 新增原始 SQL：`resources/raw_sql/lead_assign_plan_actual_valid_count.sql`，来源为用户提供的“实际有效数量/计划分配数量”SQL。
- 新增看板文档：`knowledge/dashboards/lead_assign_plan_actual_valid_count.md`。
- 新增指标集合：`knowledge/metrics/lead_assign_plan_actual_valid_count_metrics.md`。
- 新增表结构文档：`knowledge/tables/service_dw.dim_crm_assign_rule_plan_item_info_hf.md`、`knowledge/tables/temp_table.lvshuai01_plan_id.md`，记录 SQL 中使用的最小字段和待确认项。
- 更新 `knowledge/01_table_index.md`、`knowledge/dashboards/README.md`、`knowledge/metrics/README.md`。
- 更新 `knowledge/joins/common_join_keys.md` 与 `knowledge/joins/table_relationships.md`，补充分配规则 `rule_id + plan_id`、`group_id`、实际量 `rule_name + employee_email_name`、架构 `employee_email_name + substr(qici, -5)` 等关联关系。
- 更新既有表文档 `bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df.md`、`service_dw.dim_crm_assign_rule_lead_detail_hf.md`、`temp_table.lvshuai01_jiagou_db.md`，补充该 SQL 的使用注意事项。
- 记录待确认事项：计划 item 表真实 DDL、`temp_table.dingxi01_plan_id` 维护来源和唯一性、`assign_lead_count` 含义、实际量与计划侧小时偏移不一致、规则名拆分格式、期次尾号关联跨年份重复风险。
- 将用户 SQL 中的 `group by 1,2` 和 `group by 1..12` 改为显式字段/表达式分组，便于作为后续模板复用。
- 运行 `python scripts/validate_sql_rules.py --sql-file resources/raw_sql/lead_assign_plan_actual_valid_count.sql`；当前脚本对多 CTE 的 `group by` 片段存在串段解析限制，仍提示 `employee_email_name` 未分组，实际 `vd` CTE 已显式按 `rule_name, employee_email_name` 分组。
- 运行 `python scripts/check_skill_integrity.py`；结构自检通过，新增表文档包含待人工确认项属预期。

## 2026-05-09 plan_id Excel 来源补充

- 根据用户提供路径 `E:\2000_work\GAOTU\20002_市场顾问部看板维护表格\plan_id.xlsx` 更新 `temp_table.dingxi01_plan_id` 表知识。
- 确认 Excel sheet `Sheet1` 字段为 `year`、`qici`、`group_id`、`group_name`，非空数据行 51 行，字段 4 个，当前年份均为 2026。
- 更新 `knowledge/tables/temp_table.lvshuai01_plan_id.md`，补充字段样例、常用过滤、SQL 片段和 key 重复检查。
- 更新 `knowledge/01_table_index.md`、`knowledge/joins/common_join_keys.md`、`knowledge/joins/table_relationships.md`、`knowledge/dashboards/lead_assign_plan_actual_valid_count.md` 和 `knowledge/metrics/lead_assign_plan_actual_valid_count_metrics.md`。
- 记录唯一性：`qici + group_id`、`year + qici + group_id` 唯一；`group_id` 单字段不全局唯一，`15175` 出现在 `0501期`、`0508期`、`0515期`；`group_name` 单字段也不唯一。

## 2026-05-09 渠道 CASE 口径归档

- 根据用户提供路径 `D:\Feishu\0508.txt` 归档最新渠道 CASE 片段到 `resources/raw_sql/market_channel_case_when_0508.sql`。
- 新增渠道 CASE 知识文档：`knowledge/sql_patterns/channel_mapping_case_when.md`，记录来源、输出字段 `qudao`、依赖字段、关键抖音私信规则、复用模板和定期更新流程。
- 统计当前片段：198 行、197 个 `then` 分支、128 个去重渠道输出值。
- 更新 `knowledge/sql_patterns/dashboard_query_patterns.md`，补充市场顾问渠道 CASE 映射入口。
- 更新市场顾问转化、市场顾问线索转化到课、线索分配计划实际有效量相关 dashboard/metrics 文档，提示后续改写 SQL 优先引用独立渠道 CASE 资源。
- 记录关键排查口径：`抖音私信` 不应只依赖 `rule_name`，还需检查 `source_manager_name = '韩正卿'`，以及 `channel_name_1 = '信息流'` 且 `put_plan_name` 命中 `抖音私信/初三0元/高中0元` 的 `信息流-抖音私信` 规则。

## 2026-05-09 流量画像 SQL 入库

- 新增原始 SQL：`resources/raw_sql/data_center_market_2683_20260705.sql`，来源为用户提供的“流量画像”原始查询代码。
- 新增看板文档：`knowledge/dashboards/traffic_profile.md`，记录 APP 登录、最新设备渠道、外呼、深沟、到课、成交科目档位、成本目标和城市等级等 CTE/指标口径。
- 新增指标集合：`knowledge/metrics/traffic_profile_metrics.md`。
- 更新 `knowledge/dashboards/README.md` 与 `knowledge/metrics/README.md`，补充流量画像入口。
- 更新 `knowledge/joins/common_join_keys.md` 与 `knowledge/joins/table_relationships.md`，补充用户 APP 登录、外呼工作量、行课到课、财务成交科目数、成本目标和架构临时表的关联关系。
- 更新相关表文档：主全链路表、C 端应用登录日表、私海明细、外呼工作量、行课明细、财务业绩明细、到课映射、渠道分组、成本目标和架构临时表，补充流量画像 SQL 使用备注。
- 更新 `knowledge/03_range_limit_rules.md`，补充流量画像看板的历史范围限定；更新 `knowledge/sql_patterns/dashboard_query_patterns.md`，补充流量画像增强模式。
- 记录待确认事项：原始 SQL 存在三参数 `date_add` 历史写法、主表 `dt/hour` 偏移不一致、`call_c` join 未带 `lead_id`、成交科目数 join 未带顾问名、`podan` 注释与代码不一致、临时表唯一性和数值/字符串比较风险。
- 运行 `python scripts/validate_sql_rules.py --sql-file resources/raw_sql/data_center_market_2683_20260705.sql`；历史 SQL 保持原样，校验提示三参数 `date_add`、数值/字符串比较、部门过滤解析告警、派生字段误报和 `select distinct` group by 解析告警，已写入看板待确认事项。
- 运行 `python scripts/check_skill_integrity.py`；结构自检通过，既有表文档含待人工确认项属预期。

## 2026-05-09 changelog 正序规则补充

- 调整 `knowledge/update_log/changelog.md` 展示顺序，改为按日期从旧到新正序排列。
- 明确后续更新 changelog 必须按日期向后追加在文件末尾；同一天多次更新按发生顺序继续追加，必要时使用 `YYYY-MM-DD HH:mm:ss` 标题区分顺序。
- 更新 `SKILL.md`、`docs/USAGE_PROMPTS.md`、`knowledge/sql_patterns/channel_mapping_case_when.md` 和 `scripts/check_skill_integrity.py`，固化 changelog 正序追加和校验规则。
- 排查其他 Markdown 日期标题顺序，未发现除 `knowledge/update_log/changelog.md` 外的同类时间排序问题。

## 2026-05-09 退费分析 SQL 入库

- 新增原始 SQL：`resources/raw_sql/data_center_market_2350_20260705.sql`，来源 `E:\2000_work\GAOTU\多科用户退费占比.txt`。
- 新增原始 SQL：`resources/raw_sql/data_center_market_2349_20260705.sql`，来源 `E:\2000_work\GAOTU\退费_科目_产品.txt`。
- 新增原始 SQL：`resources/raw_sql/data_center_market_2353_20260705.sql`，来源 `E:\2000_work\GAOTU\退费原因分析.txt`。
- 新增看板文档：`knowledge/dashboards/refund_multi_subject_user_ratio.md`、`knowledge/dashboards/refund_subject_product.md`、`knowledge/dashboards/refund_reason_analysis.md`。
- 新增指标集合：`knowledge/metrics/refund_analysis_metrics.md`，记录 `zong_price`、`name_total_price`、`refund_amount`、`refund_total`、多科分层、标准科目、产品分类和退费原因等口径。
- 新增表文档：`knowledge/tables/finance_dw.dwd_finance_order_refund_df.md`，根据退费原因分析 SQL 补充 `dt`、`order_number`、`refund_reason`、`refund_type` 最小字段，真实 DDL 和 `refund_type = '1'` 含义待人工确认。
- 更新 `knowledge/dashboards/README.md`、`knowledge/metrics/README.md`、`knowledge/01_table_index.md`、`knowledge/joins/common_join_keys.md`、`knowledge/joins/table_relationships.md`、`knowledge/03_range_limit_rules.md` 和相关表文档。
- 记录关键关联：财务业绩明细通过 `user_id1 + name` 关联归因流水 `original_order_user_number + performance_employee_email_name` 获取最新 `lead_id`，再通过 `lead_id + account_domain` 关联分配规则；退费原因通过 `order_number` 关联退款明细表。
- 运行三份 SQL 的 `scripts/validate_sql_rules.py`；历史 SQL 原样归档，校验提示三参数 `date_add` 和窗口函数/`select distinct` 导致的 group by 解析告警，已在看板文档待确认事项中保留。

## 2026-05-14 结果缺失与未来期次排查规则补充

- 根据外呼过程看板排查沉淀“某期次/经理/顾问查不到”的诊断流程：先判断 SQL 是事实主表驱动还是名单/架构表驱动。
- 在 `knowledge/sql_patterns/dashboard_query_patterns.md` 新增“结果缺失与未来期次排查”，强调临时架构表有目标期次不代表事实主表已经产出目标期次数据。
- 增加指定期次事实存在性验证模板，要求显式过滤事实主表派生 `qici`，避免只用目标期次架构名单查询出历史所有期次。
- 记录 `order by qici asc limit N` 会截断最新期次的误判风险；查最新期次应使用倒序或显式目标期次过滤。
- 更新 `knowledge/dashboards/outbound_call_process_dashboard.md`，说明外呼过程看板当前为事实主表驱动，未来期次仅在架构表维护但主表无数据时不会展示。
- 更新 `knowledge/tables/temp_table.lvshuai01_jiagou_db.md`，补充该表可能提前维护未来期次，排查时需单独验证事实主表派生期次和指标。
- 更新 `SKILL.md`，在加载边界中加入结果缺失排查入口提示。

## 2026-05-15 流量画像 city_channel SQL 更新

- 使用用户提供的 `D:\Feishu\city_channel.txt` 覆盖归档 `resources/raw_sql/data_center_market_2683_20260705.sql`，确认文件哈希与来源一致。
- 更新 `knowledge/dashboards/traffic_profile.md` 和 `knowledge/metrics/traffic_profile_metrics.md`，补充 `province_name`、`city_name`、`city_level_name` 城市渠道维度，移除旧版 `city_level_row` 结果指标说明。
- 更新期次范围口径：当前版本在 `base` CTE 使用 `period_name >= ${period_name1}` 且 `period_name < ${period_name2}`，执行前必须替换参数。
- 更新主表分区说明：当前版本主全链路表使用 `dt = now() - 2 hour` 且 `hour = now() - 2 hour`；旧版 `hour = now() - 3 hour` 仅作为历史变体风险保留。
- 更新 `knowledge/01_table_index.md`、`knowledge/joins/common_join_keys.md`、`knowledge/joins/table_relationships.md`、`knowledge/03_range_limit_rules.md`、`knowledge/sql_patterns/dashboard_query_patterns.md`、`knowledge/dashboards/README.md`、`knowledge/metrics/README.md` 和相关表文档。
- 待人工确认：省市归属和城市等级字段口径、三参数 `date_add` 平台兼容性、`call_c` 未带 `lead_id` join 的重复风险、`dd` 未带 `employee_email_name` join 的重复风险、临时表唯一性、`podan` 注释与代码不一致。
- 运行 `python scripts/validate_sql_rules.py --sql-file resources/raw_sql/data_center_market_2683_20260705.sql`；历史 SQL 原样归档，校验提示三参数 `date_add`、数值/字符串比较、部门过滤解析告警、派生别名 `channel_map/grade_1` 误报和 `select distinct` group by 解析告警，已在看板待确认事项中保留。
- 运行 `python scripts/check_skill_integrity.py`；结构自检通过，既有表文档含待人工确认项属预期。

## 2026-05-21 渠道 CASE 0515 来源更新

- 使用用户提供的 `D:\Feishu\0515.txt` 覆盖归档 `resources/raw_sql/market_channel_case_when_0515.sql`，确认文件 SHA256 与来源一致。
- 将最新渠道 CASE 归档文件从旧后缀 `market_channel_case_when_0508.sql` 修正为 `market_channel_case_when_0515.sql`，并同步更新知识库中的活跃引用。
- 更新 `knowledge/sql_patterns/channel_mapping_case_when.md`，将最新来源文件改为 `D:\Feishu\0515.txt`，记录来源文件最后修改时间 `2026-05-21 18:10:45`。
- 统计当前片段：198 行、197 个 `then` 分支、129 个去重渠道输出值；输出字段仍为 `qudao`。
- 在 `SKILL.md` 和渠道 CASE 知识文档中补充维护规则：后续更新最新渠道 CASE 时，归档 SQL 文件名后缀必须与来源文件日期后缀一致，例如 `D:\Feishu\MMDD.txt` 对应 `market_channel_case_when_MMDD.sql`。

## 2026-05-22 首 call 任务指标口径更新

- 将 `is_f_call`、首 call 任务数、首 call 任务率的默认口径更新为 `gaotu_crm_offline_statistics.app_mcrm_first_call_task_hf` 加 `finance_dw.dim_finance_employee_df.account_id` 桥接员工信息。
- 明确新 SQL 禁止使用 `service_dw.app_h_crm_lead_task_process_info_detail_hf.call_answer_lead_count` 作为首 call 任务来源；该旧过程表仅保留双表发送/回收、任务过程和电话接通等非首 call 任务用途。
- 新增 `knowledge/sql_patterns/first_call_task_metric_pattern.md`，沉淀首 call 任务标准 CTE、join key、部门范围、前端聚合方式和待确认口径。
- 更新 `knowledge/01_table_index.md`、`knowledge/metrics/outbound_call_process_metrics.md`、`knowledge/dashboards/outbound_call_process_dashboard.md`、`knowledge/joins/table_relationships.md` 以及两张相关表文档，确保后续生成新 SQL 默认走首 call 任务表 + 员工维表口径。

## 2026-05-22 渠道 CASE 0522 版本更新

- 使用用户提供的 `D:\Feishu\0522.txt` 新增归档 `resources/raw_sql/market_channel_case_when_0522.sql`。
- 相比 `market_channel_case_when_0515.sql` 的变更：
  - **新增**：`when flow_pool_name like '%星义大大%' then '赵星义'` 渠道规则（1 条）。
  - **修改**：「进校私域合作」（`third_department_name = '私域运营部'` 分支）的 `source_manager_name` 名单追加 `'王绍阳'`。
  - **移位**：「信息流-抖音私信」（`channel_name_1='信息流' and put_plan_name like ...`）从原第 72 位移至倒数第 3 位（`途途私域` 之前），CASE WHEN 优先级大幅降低。此规则在 0515 版本位于 `APP` 规则之前，0522 版本移至近末尾，可能影响同时命中 `APP` 和其他条件的记录的渠道归类。
- 当前片段：199 行、198 个 `then` 分支、130 个去重渠道输出值；输出字段仍为 `qudao`。
- 注意：`0522.txt` 首部新增的 `qici`（当期/非当期）和 `xiansuo`（0/1）CASE WHEN 块已在后续“市场顾问转化看板 0522 口径更新”中落入转化看板。

## 2026-05-22 市场顾问转化看板 0522 口径更新

- 根据用户指定的 `D:\Feishu\0522.txt` 更新 `resources/raw_sql/market_consultant_conversion.sql`；当前 raw_sql 目录中该文件缺失，本次按既有看板结构重新落回完整 SQL。
- 将 `0522.txt` 中输出别名为 `qici` 的当期/非当期 CASE 落到转化看板历史字段 `d_w`，并按表字段类型将 `assign_lead_count`、`valid_lead_count`、`merge_valid_lead_count` 的 `'1'` 比较改为数字 `1`。
- 新增 `xiansuo` 底层 0/1 标记，并在 `zhuanhua` CTE 中以 `sum(xiansuo) as xiansuo` 聚合后通过最终 `zz.*` 输出；未把 `xiansuo` 放入 group by，避免拆分既有维度。
- 渠道映射使用 `resources/raw_sql/market_channel_case_when_0522.sql`，仅将片段输出别名从 `qudao` 改为转化看板使用的 `channel_map`。
- 将期次计算中的三参数 `date_add` 改为 `interval` 写法，将最终 `sx_qi` 中的 `substring_index` 改为 Presto `split_part`，并将 `nvl` 改为 `coalesce`。
- 更新 `knowledge/dashboards/market_consultant_conversion.md`、`knowledge/metrics/market_consultant_conversion_metrics.md` 和 `knowledge/sql_patterns/channel_mapping_case_when.md`，同步 `xiansuo`、`pp_pmit`、`ww_pmit`、0522 渠道 CASE 和最终期次过滤口径。

## 2026-05-24 市场顾问转化看板 0524 口径更新

- 使用用户提供的最新 SQL 覆盖 `resources/raw_sql/market_consultant_conversion.sql`，来源为 `D:\Feishu\0524.txt`。
- 渠道 CASE 同步更新到 `resources/raw_sql/market_channel_case_when_0524.sql`，201 行、200 个 `then` 分支、132 个去重渠道输出值。
- 相比 0522 的渠道 CASE 变更：
  - **新增** `周帅-百度数字人`：`when third_department_name = '直播部' and sku_id_name like '%周帅%' and channel_name_2 in ('百度','B站') then '周帅-百度数字人'`。
  - **新增** `途途私域`：`when rule_name like '%途途私域%' or (rule_name like '%私域%' and first_department_name = 'TT') then '途途私域'`。
  - **修改** `B站信息流-亚飞`：条件追加 `or rule_name like '%亚飞%' or page_id_name like '%初中-0元%'`。
- 转化看板 SQL 结构变更：
  - `zhuanhua` CTE 的 `group by` 新增 `rule_name`，输出粒度从渠道级别细化到规则级别。
  - `data` CTE 新增字段 `merge_assign_lead_count`、`merge_valid_lead_count`、`lead_period_income_amount`、`lead_period_refund_amount`。
  - `lead_count` 和 `can_renew_ds_count_a` 对抖音私域使用合并字段口径。
  - 新增 `sx_qi` 字段，从 `rule_name` 中用 `split_part` 提取筛选期次标签。
  - 新增 `jingli_1` 字段，从 `temp_table.dingxi01_jiagou_zx.jingli` 补充经理维度。
  - `cost` join 条件从 `ct.grade = zz.grade_1` 放宽为 `(ct.grade = zz.grade_1 or ct.grade = '0')`，年级无匹配时回退到通配 `'0'`。
  - 最终期次过滤更新为 `zz.period_name > '20260424期'`。
- 更新 `knowledge/dashboards/market_consultant_conversion.md`、`knowledge/sql_patterns/channel_mapping_case_when.md`，同步 0524 版本号、CASE 变更、新增字段和粒度变化。
- 待确认：`rule_name` 加入 `group by` 后导致输出行数增加，前端看板是否需要同步调整聚合逻辑；`jingli_1` 与既有 `jingli` 字段是否含义一致；成本表 `grade = '0'` 通配逻辑是否覆盖所有未匹配年级。

## 2026-05-24 H业务线二级部门转化看板 SQL 入库

- 新增原始 SQL：`resources/raw_sql/h_biz_line_department_conversion.sql`，来源为平台数据集最新查询，用于查询整个 H业务线二级部门的转化数据。
- 新增看板文档：`knowledge/dashboards/h_biz_line_department_conversion.md`。
- 新增指标集合：`knowledge/metrics/h_biz_line_department_conversion_metrics.md`。
- 看板特点：
  - 覆盖四个二级部门：`section_assign_employee_second_level_department_name in ('市场部','精品班学部','青橙项目部','菁英班学部')`，虚拟三级部门限制 `学习顾问部/市场顾问部/中价产品项目部`。
  - 聚合粒度为**部门级别**（`depart_1 + dept_name + depart`），无顾问个体维度（不含 `employee_email_name` / `jingli` / `zhuguan`）。
  - 主表 `dt/hour` 均使用 `now - 3h`（一致偏移），与市场顾问转化看板的 `2h/3h` 偏移不同。
  - 期次映射一级部门允许 `null`（`period_mapping_first_level_department_name = 'H业务线' or is null`）。
  - 首 call 任务使用 `gaotu_crm_offline_statistics.app_mcrm_first_call_task_hf` → `finance_dw.dim_finance_employee_df` 桥接模式，与 2026-05-22 强制口径一致；但首 call 表未限定 `task_generate_rule_type = 2`。
  - 渠道分组使用 `temp_table.shenbaoxin_channel_group`（而非市场顾问转化看板的 `dingxi01_channel_group`）。
  - 不含 `d_w`（当期/非当期）、`xiansuo`、`pp_pmit`/`ww_pmit`、`merge_*`、`sx_qi`、`jingli_1` 等市场顾问转化看板独有字段。
  - 使用 `nvl` 做空值处理（Hive 兼容，Presto 标准版为 `coalesce`）。
- CTE 结构：`data_base`（`select t1.*`）→ `data` → `first_call_task` + `employee_map` + `f_call0` → `data_with_process` → `zhuanhua` → final select。
- 更新 `knowledge/dashboards/README.md`、`knowledge/metrics/README.md`、`knowledge/joins/common_join_keys.md`、`knowledge/joins/table_relationships.md`、`knowledge/03_range_limit_rules.md`。
- 更新 `temp_table.shenbaoxin_channel_group` 表文档，补充该看板的使用场景。
- 待确认：`data_base` 使用 `select t1.*`、双层 `select distinct`、首 call 未限定 `task_generate_rule_type = 2`、`valid_lead_count`/`can_renew_ds_count_a` 重复输出为同一聚合、员工维表 `account_id` 去重逻辑（取字典序第一个 `employee_email_name`）、`channel_group` 字段是否真实存在、`period_mapping_first_level_department_name is null` 放宽条件、渠道 CASE 同层引用 `period_name` 是否可解析。

## 2026-05-24 顾问销售评优-自然月份排名 SQL 覆盖更新

- 使用平台数据集最新查询覆盖 `resources/raw_sql/consultant_sales_ranking_evaluation_month_clean.sql`，SQL 标题含 `-- 更新时间：2026-05-24`。
- 该变体与主 `consultant_sales_ranking_evaluation.sql` 的核心差异：
  - **聚合周期**：按自然月份聚合（多期次合并为一个自然月），而非按期次/月/季/半年分层。
  - **顾问名单来源**：使用 `temp_table.dingxi01_jiagou_zx`（`zaizhi='1'`，郑州/西安部门优先级去重），而非 `temp_table.dingxi01_pingyou_jg`。
  - **组织链过滤**：新增 `dw.dim_employee_chain` 取 `高途-H业务线-市场部-市场顾问部` 路径，按 `email_prefix` 内连接任职期间流水（`org_t.begin_time <= trade_time <= org_t.end_time`）。
  - **自然月派生**：统一 `day_of_week` 公式推导 `trade_qici`（无硬编码特殊日期）；`20260731期` 特殊映射为自然月 `202608`。
  - **转化侧完整链路**：包含 `conversion_base` → `conversion_data` → `conversion_by_channel` → `conversion_with_target` → `conversion_agg` → `conversion_metric_base` 全链路，补充线索、转化、成本目标、目标完成率和拓科率指标。
  - **渠道 CASE**：完整 200 分支 CASE，但版本为 pre-0524（不含 王绍阳/途途私域/周帅-百度数字人，信息流-抖音私信 位于旧位置 APP 之前）。
  - **成本维度**：`temp_table.dingxi01_cost` 按 `trim(channel)` 取 `try_cast(cost as double) > 0` 的 `max(cost)`，计算 `receive_target = leads_count * cost`。
  - **双排名体系**：pmit 排名 + 目标完成率排名，各带 lag 差值。
  - **新增指标**：`natural_month`、`qici_list`、`target_completion_rate`、`target_completion_period_dept_rank_no`、`target_completion_need_rate_to_previous`、`receive_target`、`tuoke_rate`。
- 更新 `knowledge/dashboards/consultant_sales_ranking_evaluation.md`，新增 §12 变体 SQL 章节，记录 CTE 结构、差异指标和待确认事项。
- 待确认：channel_map 版本未同步 0524、`period_mapping_* is null` 放宽条件、`conversion_base` 使用 `select fl.*`、`temp_table.dingxi01_cost` 中 `cost` 字段为字符串需 `try_cast`、`jiagou_zx_active` 部门优先级去重逻辑、`20260731期 → 202608` 硬编码、`day_of_week` 期次公式与业务周五对齐口径。

## 2026-05-28 转化与过程看板前端展示公式补充

- 根据用户确认截图和本地数据集校验结果，更新 `knowledge/metrics/market_consultant_conversion_metrics.md` 与 `knowledge/dashboards/market_consultant_conversion.md`，补充前端展示派生公式：人头转化率、订单转化率、单效、破蛋率、拓科率、退费率、mroi、smroi、gmv完成度、人产。
- 明确 `cb_cb` 为单例子成本、`gl_gl` 为单例子目标，mroi 使用 `trade_profit / (lead_count * cb_cb)`，gmv完成度使用 `trade_profit / (lead_count * gl_gl)`。
- 明确 smroi 公式为 `trade_profit / (lead_count * cb_cb + 人力成本)`，但当前数据集未维护人力成本字段。
- 更新 `knowledge/metrics/outbound_call_process_metrics.md` 与 `knowledge/dashboards/outbound_call_process_dashboard.md`，补充过程看板派生公式：6h/12h/24h外呼率、外呼频次、首call率、5min比例、深沟率、双沟率、好友率、40min占比、40min转化率。
- 明确 5min比例使用 `is_long_call / valid_lead_count`，不要误用 `first_call_in_5min`；40min占比/转化率依赖转化数据侧补充 `is_40m_call`、`call_40m_z` 字段，当前外呼过程 SQL 和过程数据集未直接输出。

## 2026-05-28 查询平台权限解析误拦截规则补充

- 更新 `knowledge/sql_patterns/dashboard_query_patterns.md`，新增“调试字符串与权限解析误拦截”规则。
- 明确排查 SQL 中不要使用 `concat('jingli=', coalesce(jingli, '<null>'))`、`concat('zhuguan=', ...)` 等 `字段名=字段值` 字符串拼接，避免查询平台权限解析器误判为无权限 SQL。
- 建议排查字段拆成独立列输出，例如 `coalesce(cast(jingli as varchar), '空值') as sample_jingli`，并使用中文空值占位替代 `'<null>'`。

## 2026-05-28 多检查项排查 SQL stage 超限规则补充

- 根据查询平台报错 `Number of stages in the query exceeds the allowed maximum`，更新 `knowledge/sql_patterns/dashboard_query_patterns.md`，新增“多检查项排查 SQL 的执行计划控制”规则。
- 明确不要在多个 `union all` 分支中反复引用重 CTE；应先计算 `flag_*` 字段，再用 `cross join unnest` 将检查项转成长表。
- 补充减少多个 `distinct` 聚合的建议，优先用 `min(path) <> max(path)` 判断多架构。

## 2026-05-29 顾问销售评优季度/半年度离职顾问过滤

- 更新 `resources/raw_sql/consultant_sales_ranking_evaluation_quarter_clean.sql` 与 `resources/raw_sql/consultant_sales_ranking_evaluation_year_clean.sql`。
- 在季度和半年度 clean 脚本中新增 `jiagou_zx_active` CTE，从 `temp_table.dingxi01_jiagou_zx` 取 `cast(zaizhi as varchar) = '1'` 且部门为 `郑州顾问部`、`西安一部`、`西安二部` 的当前在职顾问，并按 `employee_email_name` 去重。
- 在 `process` CTE 中增加 `inner join jiagou_zx_active`，保留原 `temp_table.dingxi01_pingyou_jg` 参评口径的同时，额外剔除当前已离职顾问，避免跨季度/半年度聚合把历史期次曾在职顾问带入看板。
- 将两处三参 `date_add('day', ...)` 改为等价 `interval` 日期偏移写法，规避查询平台按 Hive 两参函数解析导致的校验风险。
- 更新 `knowledge/dashboards/consultant_sales_ranking_evaluation.md`，补充季度/半年度 clean 脚本的当前在职过滤口径。

## 2026-05-31 全链路主表最新分区产出排查模板

- 更新 `knowledge/sql_patterns/dashboard_query_patterns.md`，在“结果缺失与未来期次排查”中新增 `bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df` 最新分区产出排查模板。
- 明确当涉及 join 该主表的看板整体查不到数据、结果集为空或核心指标突然大面积为 0 时，应优先按 `dt/hour` 汇总最近分区行数和 `lead_count`，判断最近 2-3 小时是否无数据产出。
- 模板中的 `dt >= '<排查起始日期YYYYMMDD>'` 必须按用户提问当天或排查当天动态替换，通常取当天或往前 1 天，跨零点或怀疑延迟时扩大到最近 2 天；不得固定沿用历史日期。
- 更新 `knowledge/tables/bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df.md`，在主表历史备注中增加该排查模板入口。

## 2026-05-31 删除 USQL RestAPI 调用路径

- **删除** `knowledge/sql_patterns/usql_rest_api_python.md`：USQL RestAPI Python 调用规则文档。
- **删除** `knowledge/sql_patterns/usql_permission_boundaries.md`：USQL RestAPI 权限边界探查记录。
- **原因**：查询执行路径已完全迁移至 Playwright Web 自动化（`usql-web-query-operator` Skill），Web 路径覆盖所有表的完整用户权限，不再需要 RestAPI 路径。RestAPI 权限覆盖率仅 27 张表中 13 张可读，关键表无法使用，不具备作为备选路径的价值。
- **关联变更**：
  - `SKILL.md`：§0、§3.B 不再引用 RestAPI 文档。
  - `knowledge/sql_patterns/web_query_playwright.md`：移除 RestAPI 对比章节。
  - `knowledge/sql_patterns/web_permission_guide.md`：简化为纯 Web 权限指南。
  - `knowledge/quick_reference.md`、`knowledge/decision_tree.md`：移除 RestAPI 入口。
  - `knowledge/01_table_index.md`：移除 `USQL状态` 列。
  - 所有表文档：移除 USQL RestAPI 备注。
  - `scripts/check_skill_integrity.py`：移除 USQL 列强制检查。

## 2026-06-01 自助 BI 看板结构快照入库

- 通过 `usql-web-query-operator/scripts/read_dashboard.py profile-folder` 逐个打开 `市场顾问数据` 文件夹下 7 个重点看板，并等待页面刷新后抽取 Web BI 结构。
- 新增 `knowledge/dashboard_web_profiles/`，保存自助 BI 页面结构摘要：dashboard_id、打开入口、全局筛选器、组件单元、字段 ID、指标/序列名、刷新 task_id、行数/序列计数。
- 已入库看板：外呼过程数据看板、市场顾问部_行课报表、运营侧数据看板、转化数据、市场顾问-进量节奏、市场顾问--评优看板、昆仑山战役-暑期激励数据看板。
- 更新 `knowledge/dashboards/README.md`、`knowledge/quick_reference.md`、`knowledge/decision_tree.md`，将“页面筛选器/字段 ID/组件结构”路由到 `knowledge/dashboard_web_profiles/README.md` 和对应快照。
- 结构快照只保存字段和刷新元数据，不保存返回结果明细行；业务口径仍以 `knowledge/dashboards/*.md` 与 `knowledge/metrics/*.md` 为准。

## 2026-06-05 渠道 CASE 顺序抢先命中规则补充

- 更新 `knowledge/sql_patterns/channel_mapping_case_when.md`，新增“超长 CASE 顺序风险”，明确维护 `channel_map` / `channel_map_1` / `qudao` 时，特异规则必须先于宽泛规则。
- 更新 `knowledge/pitfalls/common_join_failures.md`，新增“daoke 表有渠道，但看板渠道消失”排查项：当临时到课表已维护渠道但看板缺失时，优先模拟现有 CASE 输出，检查是否被前序分支归到相邻渠道。
- 更新 `knowledge/decision_tree.md`，将“某渠道某期次消失”和到课指标异常路由到渠道 CASE 顺序排查。
- 已验证案例：`0529期/0605期-孟亚飞ip99元-孟亚飞ip99元-*` 被前序 `孟亚飞9元` 宽泛规则抢先命中；修复应将 `when lower(f.rule_name) like '%孟亚飞ip99%' then '孟亚飞IP99元'` 放在 `孟亚飞9元` 宽泛规则之前。

## 2026-06-05 市场顾问线索转化到课 raw SQL 覆盖

- 使用用户提供的最新到课 SQL 覆盖 `resources/raw_sql/market_consultant_lead_conversion_attendance.sql`。
- 同步更新 `knowledge/dashboards/market_consultant_lead_conversion_attendance.md` 和 `knowledge/metrics/market_consultant_lead_conversion_attendance_metrics.md`，将旧版“转化 + GMV + 成本目标 + 首节到课”口径改为“有效线索 + 第 1-6 节到课 + 第 1-6 节有效到课”口径。
- 更新 `knowledge/joins/table_relationships.md`，明确当前到课映射使用 `qici + channel_map_1 + grade_1 + begin_time` 关联 `temp_table.dingxi01_daoke_1_6_t`，且渠道字段使用 `qudao` 而不是 `channel`。
- 更新 `knowledge/01_table_index.md` 和 `knowledge/tables/temp_table.shenbaoxin_channel_group.md`，说明最新到课 raw SQL 已不再 join `temp_table.shenbaoxin_channel_group`。
- 记录渠道 CASE 顺序风险：`孟亚飞IP99元` 等特例必须放在泛化的 `孟亚飞9元`、`信息流` 等规则之前；后续排查“某渠道从某期开始消失”应优先检查 rule_name 变化和 CASE 顺序。

## 2026-06-05 外呼过程期次导出模板补充

- 新增 `knowledge/sql_patterns/outbound_call_process_export_template.md`，保存用户提供的外呼过程查询为模板取数格式，不覆盖 `resources/raw_sql/outbound_call_process_dashboard.sql`。
- 增加 `${period_name1}`、`${period_name2}` 参数，分别在 `jg_market` 架构 CTE 和 `prc` 线索宽表 CTE 中限制 `qici` 半开区间：`qici >= ${period_name1}` 且 `qici < ${period_name2}`。
- 更新 `knowledge/quick_reference.md`、`knowledge/decision_tree.md`、`knowledge/sql_patterns/dashboard_query_patterns.md`，将外呼过程期次导出和模板取数需求路由到该模板文档。

## 2026-06-06 市场渠道用户画像分析三数据集入库

- 新增三份原始 SQL：
  - `resources/raw_sql/data_center_market_2836_20260705.sql`
  - `resources/raw_sql/data_center_market_2885_20260705.sql`
  - `resources/raw_sql/data_center_market_2883_20260705.sql`
- 新增看板文档：`knowledge/dashboards/market_channel_conversion_profile.md`。
- 新增指标集合：`knowledge/metrics/market_channel_conversion_profile_metrics.md`。
- 更新 `knowledge/dashboards/README.md` 与 `knowledge/metrics/README.md`，补充市场渠道用户画像分析入口。
- 更新 `knowledge/joins/common_join_keys.md`，新增：
  - `period_name + lead_id + user_id`：首 call 通时字段独立聚合后回连分桶。
  - `period_name + user_id`：上课时长按用户期次汇总后回连分桶。
  - `user_number + lead_id`：私海阶段按用户线索取最新阶段。
- 更新 `knowledge/joins/table_relationships.md`，记录三数据集共同主表、范围限定、分桶逻辑、渠道组 join 和透视表指标使用风险。
- 更新 `knowledge/01_table_index.md` 与 `knowledge/tables/bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df.md`，补充该主表在市场渠道用户画像分析中的使用方式。
- 关键口径：
  - 三份数据集基础指标均来自 `bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df`，分桶差异分别来自首 call 通时、上课时长和私海阶段。
  - 首 call 通时字段 `section_assign_all_call_duration` 单独在 `call_duration_raw` 中按 `period_name + lead_id + user_id` 取 `max` 后回连，不参与业务指标底表 `select distinct`。
  - 透视表总计必须使用 `sum(conversion_user_cnt) / sum(bucket_user_cnt)`、`sum(order_cnt) / sum(bucket_user_cnt)`、`sum(section_profit_amt) / sum(bucket_user_cnt)` 重算人头转化率、订单转化率和截面单效；不得直接聚合 SQL 行级 `head_conversion_rate`、`order_conversion_rate`、`section_unit_efficiency`。
- 待人工确认：`section_assign_all_call_duration` 取 `max` 是否代表最终总通时；`bucket_user_cnt` 用 `lead_count` 是否可称为人数；金额字段 `/100` 单位；`conversion_lead_count`/`order_count` 是否均为正价课口径；`period_mapping_second_level_department_name is null` 放宽条件；`temp_table.shenbaoxin_channel_group` 字段结构和唯一性。

## 2026-06-06 16:37 市场渠道用户画像整体数据集入库

- 新增原始 SQL：`resources/raw_sql/data_center_market_2809_20260705.sql`。
- 该 SQL 属于 `market_channel_conversion_profile` 市场渠道用户画像分析看板的整体画像数据集，不是独立看板；与首 call 通时、上课时长、深沟阶段三份分桶数据集共同服务同一看板。
- 更新 `knowledge/dashboards/market_channel_conversion_profile.md`，补充整体画像数据集的 CTE 结构、输出粒度、修复点和待人工确认事项。
- 更新 `knowledge/metrics/market_channel_conversion_profile_metrics.md`，补充整体画像字段口径和透视表建议公式。
- 更新 `knowledge/joins/common_join_keys.md`，记录整体画像 `src` 阶段使用 `period_name + lead_id + user_id` 防止多线索被 `select distinct` 折叠，并记录 `period_name + channel_map + grade_name + manager_name` 为整体画像最终聚合键；该聚合键不是跨表 join key。
- 更新 `knowledge/joins/table_relationships.md`，补充整体画像数据集仅使用全链路主表、不做外部 join，并记录有效线索数修复口径。
- 更新 `knowledge/01_table_index.md` 与 `knowledge/tables/bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df.md`，补充该主表在整体画像数据集中的使用方式。
- 关键修复：
  - 主表范围新增 `virtual_third_department_name = '市场顾问部'`，与三份分桶画像数据集保持一致。
  - 整体画像有效线索数使用标准 `valid_lead_count`，不再对 `抖音私域`/`抖音私信` 切换 `merge_valid_lead_count`。
  - `src` 阶段新增 `lead_id` 防止同一用户多线索被 `select distinct` 折叠；最终结果不输出 `lead_id`。
- 待人工确认：整体画像中 `pay_user_head_count` 与 `regular_course_user_count` 的业务区别；科目档位 `subject_*` 是否按用户层 `sum(subject_count)` 分层；整体画像有效线索是否所有组件都应禁用 merge 口径；金额 `/100` 单位；`manager_name` 来自 `virtual_leader_email_name` 是否为经理展示最终口径。

## 2026-06-07 市场渠道用户画像多维退费率数据集入库

- 新增原始 SQL：`resources/raw_sql/data_center_market_2890_20260705.sql`，来源 `c:\Users\Ludim\.codex\runtime\data_center_market_2890_20260705.sql`。
- 该 SQL 属于 `market_channel_conversion_profile` 市场渠道用户画像分析看板的多维退费率数据集，不是独立看板；用于输出当期/截面 GMV 退费率、人头退费率、1科/2-3科/3科以上退费率所需分子和分母字段。
- 更新 `knowledge/dashboards/market_channel_conversion_profile.md`，补充多维退费率数据集的来源、CTE、输出粒度、透视表公式和待人工确认事项。
- 将 `refund_multi_subject_user_ratio.md`、`refund_reason_analysis.md`、`refund_subject_product.md` 调整为历史合并入口，默认路由到市场渠道用户画像分析看板；旧 raw SQL 仅保留追溯。
- 更新 `knowledge/metrics/market_channel_conversion_profile_metrics.md` 与 `knowledge/metrics/refund_analysis_metrics.md`，将退费率口径维护到画像指标集合，旧退费指标集合标记为历史。
- 更新 `knowledge/joins/common_join_keys.md`、`knowledge/joins/table_relationships.md`、`knowledge/01_table_index.md` 和相关表文档，记录该数据集仅使用 `bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df`，不再使用历史财务流水/退费原因/架构表 join。
- 新增通用规则：当 SQL 用于看板数据透视表且涉及比值指标时，优先输出英文分子和分母字段，透视表用 `sum(分子) / sum(分母)` 重算，不默认只输出行级比值。
- 待人工确认：金额字段 `/100` 单位、`subject_count` 是否代表最终购买科目数、单科/多科人头退费率分母是否应使用对应科目分层用户数、经理/主管/顾问字段最终展示口径。

## 2026-06-12 16:59:59

- 通过 `usql-web-query-operator/scripts/read_dashboard.py profile-all` 扫描 `市场顾问数据` 文件夹，并将原始 `profile.json` 写入本地 runtime 目录。
- 刷新 `knowledge/dashboard_web_profiles/README.md`，当前索引 15 个看板快照。
- 本次 profile 结果：成功 15 个，失败 0 个。

## 2026-06-12 18:16:48 CRM 开课后转移状态记录边界补充

- 更新 `knowledge/pitfalls/common_join_failures.md`，新增“CRM 开课后转移/退费状态无法回写导致顾问仍有退前/退后线索”排查规则。
- 更新 `knowledge/sql_patterns/dashboard_query_patterns.md`，补充运营侧个人数据、退前/退后线索、顾问流量归属排查时的 CRM 状态记录边界。
- 更新 `knowledge/tables/bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df.md`，记录线索转移必须在当期开课前完成才会被数据库记录；开课后退费或转移顾问可能导致 CRM 当前状态与看板/数据集结果不一致。
- 待人工确认：是否存在可记录开课后转移顾问或退费后状态变化的独立明细表；未确认前不得直接用 SQL join 改写该业务事实。

## 2026-06-12 22:14:50 市场顾问渠道 CASE 0612 版本归档

- 使用用户提供的 `D:\Feishu\0612.txt` 新增归档 `resources/raw_sql/market_channel_case_when_0612.sql`，并在文件头记录来源和统计信息。
- 更新 `knowledge/sql_patterns/channel_mapping_case_when.md`，将最新渠道 CASE 来源从 0524 切换为 0612；排除注释后当前版本为 172 个 `then` 分支、107 个去重渠道输出值。
- 0612 相比 0524 新增/细分 `孟亚飞-1组-抖音`、`孟亚飞-1组-视频号`、`孟亚飞-1组-B站`、`孟亚飞-1组-百度`、`孟亚飞-2组-百度`、`孟亚飞-2组-抖音`、`B站信息流-曹忆`、`B站信息流-汤学健`、`B站信息流-亚飞(1元)`、`进校直推`、`信息流-陈瑞春` 等输出值。
- 同步更新 `knowledge/quick_reference.md`、`knowledge/decision_tree.md`、`knowledge/joins/table_relationships.md`、相关 dashboards/metrics/table/pattern 文档中的最新渠道 CASE 活跃引用；历史 changelog 和旧 raw SQL 保留追溯。

## 2026-06-15 知识反向索引最小改造

- 新增 `scripts/build_reverse_indexes.py`，自动生成 `knowledge/reverse_index/field_to_metrics.md`、`metric_to_raw_sql.md`、`table_to_dashboards.md` 和 `join_risk_index.md`。
- 更新 `SKILL.md`、`metadata.json` 和 `scripts/check_skill_integrity.py`，将反向索引纳入加载顺序、维护流程和结构自检。
- 本次只增加字段/表/指标/debug 的反向定位层，不改写既有市场顾问指标口径、表语义或 raw SQL。

## 2026-06-17 模板取数时间区间参数规则补充

- 新增 `knowledge/sql_patterns/template_parameter_rules.md`，记录平台模板取数日期/时间区间参数标准写法：`字段名 >= ${字段名:1} and 字段名 < ${字段名:2}`。
- 更新 `knowledge/00_global_rules.md`，将模板取数时间参数规则纳入全局时间口径规则。
- 更新 `knowledge/03_range_limit_rules.md` 顶部必读核心规则，强调参数名必须与过滤列名一致，不得使用 `begin_xxx` / `end_xxx`，不得在模板参数或过滤列外层添加 `cast()`、`date()`、`substr()` 等函数。
- 更新 `knowledge/quick_reference.md` 强制前置规则，增加模板取数参数规则入口。
- 验证要求：如需网页端验证，可单独生成实际日期字面量版本执行；交付或写入模板的 SQL 仍必须恢复为无 `cast` 的 `${字段名:1}` / `${字段名:2}` 参数格式。

## 2026-06-17 数据地图字段说明补全

- 登录 `https://tiangong2.baijia.com/dataMap/dataMapNew`，使用数据地图 `tableV2/searchTableList`、`normalColumns`、`partitionColumns` 和 `getDdl` 接口刷新市场顾问 Skill 物理表字段信息。
- 覆盖 `knowledge/tables` 中 19 张物理表文档；其中 3 张表新增 `数据地图字段补充（2026-06-17）` 小节，追加 40 个数据地图字段。
- 以数据地图和 DDL 为准回填字段类型和说明占位；复扫结果为字段缺口 0、类型占位 0、说明占位 0。
- 未覆盖 `temp_table.*` 临时表文档；临时表字段仍以本地 Excel、SQL 使用场景和人工维护规则为准。

## 2026-06-17 数据中心数据集源 SQL 同步

- 从数据中心 `https://uanalysis.baijia.com/data-center/data-set` 同步数据集源 SQL，范围：市场顾问部目录下从 `(内部渠道)外呼过程数据` 开始到末尾的 SQL 数据集。
- 保存 37 个数据集源 SQL 到 `resources/raw_sql`，更新清单 `knowledge/dashboards/data_center_market_datasets.md`。
- 未改写 SQL 语义；后续字段、指标或临时表口径仍需基于源 SQL 和业务规则单独维护。

## 2026-06-17 数据中心源 SQL 对比与 canonical raw_sql 更新

- 将市场顾问部数据中心中已确认同源的 20 份源 SQL 映射并覆盖到现有 canonical raw_sql，包括外呼过程、到课衰减、转化、进量节奏、评优、退费和画像类数据集。
- 当时保留未能确认同源的数据中心 SQL 为 20260617 快照，不强行覆盖既有知识库口径；2026-06-24 刷新后旧快照已按最新数据中心 SQL 去重替换。
- 更新 `knowledge/dashboards/data_center_market_datasets.md`，记录每份数据中心 SQL 的用途、主要依赖和冲突处理原则。

## 2026-06-17 运营侧个人数据 2293 架构展示修正

- 使用 runtime 修正版覆盖当日的 2293 运营侧个人数据快照；该架构修正后续已由 `resources/raw_sql/data_center_market_2293_20260624.sql` 继承，旧快照去重删除。
- 修正原因：原最终层 `select zz.*` 会把事实宽表 `zz.jingli` / `zz.zhuguan` 原样输出；BI 透视表绑定 `jingli` 时会使用事实宽表 `virtual_leader_email_name`，导致顾问展示在旧经理或旧主管下。
- 修正逻辑：新增 `zx_active` 对 `temp_table.dingxi01_jiagou_zx` 做在职和部门过滤并按 `employee_email_name` 去重；最终层显式输出 `jingli`、`zhuguan`、`xiaozu`、`jingli_11`，优先级为 `temp_table.dingxi01_jiagou_db` 期次架构 > `temp_table.dingxi01_jiagou_zx` 当前在职架构 > 事实宽表 `virtual_*` 字段。
- 更新 `knowledge/dashboards/data_center_market_datasets.md`、`knowledge/tables/temp_table.lvshuai01_jiagou_db.md`、`knowledge/tables/temp_table.lvshuai01_jiagou_zx.md`、`knowledge/pitfalls/common_join_failures.md`、`knowledge/sql_patterns/dashboard_query_patterns.md`，记录 2293 同类架构错位的排查路径和修复模板。

## 2026-06-18 市场顾问渠道 CASE 孟亚飞视频号合并

- 按业务反馈修正 `resources/raw_sql/market_channel_case_when_0612.sql`：孟亚飞 1 组且 `channel_name_2 = '视频号'` 的分支不再输出 `孟亚飞-1组-视频号`，统一输出 `孟亚飞9元`。
- 更新 `knowledge/sql_patterns/channel_mapping_case_when.md`，记录 `孟亚飞-1组-视频号` 与 `孟亚飞9元` 为同一渠道，后续看板不应再把 `孟亚飞-1组-视频号` 作为独立展示渠道。
- 注意：已复制 0612 CASE 的数据集 SQL 需要单独同步该分支输出，否则不会自动继承独立 CASE 片段的修正。

## 2026-06-18 到课数据查询最新 SQL 覆盖

- 使用用户提供的粘贴 SQL 覆盖 `resources/raw_sql/market_consultant_lead_conversion_attendance.sql`，作为到课数据查询最新 canonical 代码。
- 与 2026-06-17 数据中心版本相比，SQL 内容差异为孟亚飞 1 组视频号分支从 `孟亚飞-1组-视频号` 合并为 `孟亚飞9元`；到课 CTE、自动/手工课次指标和输出粒度保持一致。
- 同步更新 `knowledge/dashboards/market_consultant_lead_conversion_attendance.md`、`knowledge/metrics/market_consultant_lead_conversion_attendance_metrics.md`、`knowledge/joins/table_relationships.md`、`knowledge/joins/common_join_keys.md`、`knowledge/tables/temp_table.lvshuai01_daoke_1_6_t.md` 和 `knowledge/dashboards/data_center_market_datasets.md`，明确最终输出包含自动课次 `ke_*` / `v_ke_*`、手工课次 `manual_*` / `manual_v_*` 以及自动/手工课次对照计数。

## 2026-06-19 市场顾问部模板取数源 SQL 同步

- 使用 `usql-web-query-operator` 的 `fetch-template-sql` 命令从模板取数页面抓取 7 个已发布模板的最新 `sqlDetail`：多科用户成单、分周期转化、转化、过程、到课、员工架构和进量数据。
- 新增 7 份模板取数 raw SQL，完整保存平台模板 SQL 原文，不改写 SQL 语义，不覆盖现有 canonical 看板或数据中心 SQL。
- 新增 `knowledge/dashboards/template_query_market_datasets.md`，记录模板 id、更新时间、raw SQL 路径、主要依赖表、模板参数和用途，并统一标记使用口径为“模板取数”。
- 更新 `knowledge/quick_reference.md` 与 `knowledge/decision_tree.md`，后续用户明确提到模板取数最新代码或 AI 分析市场顾问部模板时优先路由到模板取数清单，回答时必须说明口径来源。

## 2026-06-24 数据中心数据集源 SQL 同步

- 从数据中心 `https://uanalysis.baijia.com/data-center/data-set` 同步数据集源 SQL，范围：市场顾问部目录下从 `(内部渠道)外呼过程数据` 开始到末尾的 SQL 数据集。
- 保存 38 个数据集源 SQL 到 `resources/raw_sql`，更新清单 `knowledge/dashboards/data_center_market_datasets.md`。
- 未改写 SQL 语义；后续字段、指标或临时表口径仍需基于源 SQL 和业务规则单独维护。

## 2026-06-24 19:26:35

- 通过 `usql-web-query-operator/scripts/read_dashboard.py profile-all` 扫描 `市场顾问数据` 文件夹，并将原始 `profile.json` 写入本地 runtime 目录。
- 刷新 `knowledge/dashboard_web_profiles/README.md`，当前索引 17 个看板快照。
- 本次 profile 结果：成功 17 个，失败 0 个。

## 2026-06-24 市场顾问看板指标公式与数据集 SQL 联动

- 使用 `read_dashboard.py profile-edit-dashboard` 读取 `市场顾问数据` 文件夹下 16 个 dashboard 看板的编辑页配置，补充 `knowledge/dashboard_web_profiles/edit_metrics/`。
- 新增 `knowledge/metrics/market_consultant_dashboard_metric_formula_linkage.md`，按看板、透视表、`model_id`、前端指标公式和唯一数据中心 raw SQL 建立联动关系。
- 与 2026-06-24 数据中心同步结果对齐，联动文档默认指向 `resources/raw_sql/data_center_market_*_20260624.sql`；文本播报看板保留为 text-only，不强行绑定 SQL。
- 更新 `knowledge/quick_reference.md`、`knowledge/decision_tree.md`、`knowledge/metrics/README.md` 和 `knowledge/dashboard_web_profiles/README.md`，后续排查看板指标含义或公式时优先从联动索引进入。
- 完成 raw SQL 去重：删除 17 个 20260617 数据中心旧快照；对 14 个与 canonical SQL 完全一致的 20260624 数据中心副本，改由清单和联动文档指向 canonical 文件后删除副本；另将 2 个与数据中心/canonical 完全一致的模板取数 raw SQL 改为清单指向唯一 SQL 文件后删除副本。

## 2026-06-28 数据中心数据集源 SQL 同步

- 从数据中心 `https://uanalysis.baijia.com/data-center/data-set` 同步数据集源 SQL，范围：市场顾问部目录下从 `(内部渠道)外呼过程数据` 开始到末尾的 SQL 数据集。
- 保存 1 个数据集源 SQL 到 `resources/raw_sql`，更新清单 `knowledge/dashboards/data_center_market_datasets.md`。
- 未改写 SQL 语义；后续字段、指标或临时表口径仍需基于源 SQL 和业务规则单独维护。

## 2026-06-29 raw SQL 最新口径清理

- 删除已被最新版本替代的旧 raw SQL：`data_center_market_2132_20260624.sql`、`data_center_market_2253_20260624.sql`、`data_center_market_2293_20260624.sql`、`market_channel_case_when_0515.sql`、`market_channel_case_when_0522.sql`、`market_channel_case_when_0524.sql`、`market_consultant_conversion.sql`。
- 保留对应最新口径入口：`data_center_market_2132_20260705.sql`、`data_center_market_2253_20260628.sql`、`data_center_market_2293_20260628.sql`、`market_channel_case_when_0612.sql`。
- 将活跃知识库引用从旧文件迁移到最新 raw SQL，并重新生成反向索引。

## 2026-06-30 市场顾问到课 SQL 自动课次优化

- 使用网页端 Presto 已验证版本覆盖 `resources/raw_sql/market_consultant_lead_conversion_attendance.sql`，作为市场顾问到课 canonical raw SQL。
- 新口径不再把手工课次表或课程名称作为主课次来源；先以 `data` 中的 `qici + channel_map_1 + grade_1` 为准圈定用户行课候选，再按实际 `begin_time` 在同一期次、渠道、年级内自动排序生成课 1-课 6。
- 保留原看板最终输出字段，不在 SQL 中输出到课率或有效到课率；比例继续由看板用 `sum(ke_n) / sum(lead)`、`sum(v_ke_n) / sum(lead)` 计算。
- 清理知识库中旧的 `lesson_index` / `lesson_index_add` / 班级内顺序驱动主课次描述，更新到课看板、指标、join、临时课次表和常见 join 失败排查说明。
- 旧模板到课 raw SQL 日期副本已清理，不作为最新 canonical；模板清单仍以线上当前模板或对应业务 canonical 为准。

## 2026-07-02 市场顾问年级 `rule_name` 主留痕边界补充

- 更新 `knowledge/pitfalls/grade_extraction_gotchas.md`，明确业财宽表 `rule_name` 只记录主留痕分配规则，不等同于 CRM 当前页面可见的所有分配规则。
- 更新 `bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df` 表文档中 `rule_name` 字段说明：线索进量后经调课调班或后续流转才产生的分配规则可能不回写该字段。
- 更新市场顾问转化和 H业务线二级部门转化看板文档，记录当宽表 `rule_name` 缺失时，年级会回退到 `lead_purchase_intention_level2_category_name`；如需按 CRM 当前规则修正，应额外对比规则明细表和线索统计留痕表。

## 2026-07-02 数据中心数据集源 SQL 同步

- 从数据中心 `https://uanalysis.baijia.com/data-center/data-set` 同步数据集源 SQL，范围：市场顾问部目录下从 `(内部渠道)外呼过程数据` 开始到末尾的 SQL 数据集。
- 保存 1 个数据集源 SQL 到 `resources/raw_sql`，更新清单 `knowledge/dashboards/data_center_market_datasets.md`。
- 未改写 SQL 语义；后续字段、指标或临时表口径仍需基于源 SQL 和业务规则单独维护。

## 2026-07-02 评优临时表 `is_emp` 字段含义确认

- 明确 `temp_table.dingxi01_pingyou_jg.is_emp` 的业务含义为“是否参与评优”：`是` 表示参与，`否` 表示不参与。
- 更新评优临时表、顾问销售评优看板、评优指标和临时表 join 关系文档，避免将 `is_emp` 误解为是否在职；在职状态仍由 `zaizhi` 表示。

## 2026-07-03 评优临时表上传人变更

- 评优架构人产临时表后续由 `zhangjunyan01` 维护上传，评优看板相关 SQL 表名从 `temp_table.dingxi01_pingyou_jg` 调整为 `temp_table.zhangjunyan01_pingyou_jg`。
- 更新评优看板期次、月度、季度、半年度相关 raw SQL，以及表文档、看板文档、指标文档、join 文档和 SQL 生成入口说明。

## 2026-07-03 运营侧个人数据 2293 JOIN 放大修复

- 新增 `resources/raw_sql/data_center_market_2293_20260703.sql`，使用本次排查后的修正版作为 2293 运营侧个人数据最新 raw SQL。
- 修复点：`call_c` 回连主数据时补充 `lead_id`；`f_call0` 先按 `user_id + employee_email_name` 聚合；`dingxi01_cost` 拆为具体年级与 `grade='0'` 通配两路去重；`dingxi01_jiagou_db` 先按 `qici + department + employee_email_name` 去重后再 join。
- 更新 2293 相关看板指标联动、编辑页模型引用、临时架构表说明和 JOIN 踩坑文档，明确运营侧个人数据中 `lead_count`、`can_renew_ds_count_a`、收款和退款字段会被最终层 1:N join 同步放大。

## 2026-07-04 评优看板起始期次修正

- 核查 `temp_table.dingxi01_pingyou_jg` 已维护的 2026 年最早期次为 `20260101期`，不是 `20260102期`。
- 将评优看板期次、月度、季度、半年度相关 raw SQL 和口径文档中的起始过滤从 `20260320期` 统一调整为 `20260101期`，避免遗漏 2026 年 1-3 月已维护评优期次。

## 2026-07-04 数据中心数据集源 SQL 同步

- 从数据中心 `https://uanalysis.baijia.com/data-center/data-set` 同步数据集源 SQL，范围：市场顾问部目录下从 `(内部渠道)外呼过程数据` 开始到末尾的 SQL 数据集。
- 保存 2 个数据集源 SQL 到 `resources/raw_sql`，更新清单 `knowledge/dashboards/data_center_market_datasets.md`。
- 当前最新入口为 `data_center_market_2253_20260705.sql` 和 `data_center_market_2293_20260705.sql`；活跃知识库引用已统一迁移到 20260704 版本。
- 删除旧 raw SQL 快照：`data_center_market_2253_20260628.sql`、`data_center_market_2293_20260628.sql`、`data_center_market_2293_20260703.sql`。
- 未改写 SQL 语义；后续字段、指标或临时表口径仍需基于源 SQL 和业务规则单独维护。

## 2026-07-04 退费_科目_产品 2349 退款金额占比口径更新

- 将 `resources/raw_sql/data_center_market_2349_20260705.sql` 设为数据中心 2349「退费_科目_产品」当前知识库入口。
- 当时 2349 输出 `analysis_type`、`dim_value`、`refund_amount`、`total_refund_amount` 和 SQL 行级占比字段；该行级占比字段已在后续 2026-07-05 口径中废弃。
- 废弃旧 `refund_total` 负数输出和前端隐式占比口径；旧 `data_center_market_2349_20260705.sql` 仅保留为历史归档。
- 更新市场渠道用户画像、退费科目产品、退费指标、表关系、范围规则和相关表文档，后续排查不同科目/产品/年级退费占比优先读取 2349 数据中心 SQL。

## 2026-07-04 评优看板半年度归属逻辑修正

- 将半年度评优 SQL 中 `half_year` 归属从评优周期口径（4-9 月为上半年、10-次年 3 月为下半年）改为自然半年口径（1-6 月为上半年、7-12 月为下半年）。
- 同步更新用户粘贴 SQL、顾问销售评优看板文档和评优指标文档，保证出勤率分母按自然半年统计。

## 2026-07-05 市场顾问-用户画像分析看板画像刷新

- 使用 `usql-web-query-operator/scripts/read_dashboard.py profile-dashboard` 重新采集 `dashboard_3804681042591760385` 运行态 Web BI 结构，刷新 `knowledge/dashboard_web_profiles/market_consultant_user_profile_analysis_web_profile.md`。
- 使用 `profile-edit-dashboard` 重新采集 Taitan 编辑态指标配置，当前加载草稿 `html_3975684262305193985`，刷新 `knowledge/dashboard_web_profiles/edit_metrics/dashboard_3804681042591760385_edit_metrics.md`。
- 删除旧 2026-06-24 快照口径在该看板画像中的主入口，当前记录为 28 个运行态组件、8 个编辑态透视单元、99 个配置字段、52 个自定义公式。
- 更新 `knowledge/metrics/market_consultant_dashboard_metric_formula_linkage.md`：该看板当前映射 11 个模型，其中透视单元为 `2683/2809/2812/2836/2885/2883/2344/2890`，运行态图表/指标卡另含 `2349/2886/2353`。

## 2026-07-05 2344 分析--分周期转化截面净收款口径修正

- 将已验证的 2344 修正版 SQL 入库为 `resources/raw_sql/data_center_market_2344_20260705.sql`，删除旧入口 `resources/raw_sql/data_center_market_2344_20260624.sql`。
- 修正 `gmv_total` 最终输出口径：不再使用财务流水 `bucket_agg.sum(name_total_price)`，改为 `metric_agg.metric_gmv_total = sum(trade_profit)`，与转化看板 2253 和运营侧 2293 的截面净收款口径对齐。
- 退款分周期字段继续使用财务流水金额口径，`refund_total/refund_7/refund_14/refund_30/refund_n30/refund_7_p` 由 `name_total_price < 0` 的金额按 `week_diff` 分桶生成。
- 更新 2344 相关编辑页指标映射和 `market_consultant_dashboard_metric_formula_linkage.md`，旧 20260624 SQL 不再作为当前知识库入口。

## 2026-07-05 2344 分析--分周期转化退款分桶归期修正

- 排查发现此前 2344 修正版把 `bucket_agg` 输出期次从原始 `qici` 改成 `coalesce(friday_period, qici)`，并过滤 `friday_period is not null`，导致退款按规则期次重归属且总退款分母变窄，20260703 当期退款占比从原始约 37% 抬升到约 79%。
- 修正 `resources/raw_sql/data_center_market_2344_20260705.sql`：退款分桶恢复按财务交易期次 `b.qici` 聚合；`refund_total/refund_7/refund_14/refund_30/refund_n30/refund_7_p` 恢复保留负数金额；未匹配或不可解析的 `friday_period` 不再剔除，统一落入 `week_diff = 3` / 非30天桶。
- 验证 SQL：`runtime/tmp/validate_2344_refund_bucket_20260705_limit.sql`，USQL query_id=`1449456595`。验证结果：20260703 当期退款占比 37.54%、五个分桶合计占比 100.00%；20260626 当期退款占比 36.12%、五个分桶合计占比 100.00%；20260619 当期退款占比 36.65%、五个分桶合计占比 100.00%。

## 2026-07-05 2886 退费整体数据人头退费率分母修正

- 修正 `resources/raw_sql/data_center_market_2886_20260705.sql`：新增与 2809 成单用户画像整体数据一致的用户层聚合，输出 `正价课人头`、`正价课人次`、`退费人次`、`GMV退费率`、`人头退费率`。
- `退费人头` 修正为正价课出单用户中的退费去重人数：同一 `period_name + channel_map + grade_name + jingli + user_id` 下 `regular_course_user_count > 0` 且截面退款金额大于 0 计 1；`人头退费率` 分母从旧的有效线索量调整为 `正价课人头`。
- `退费人次` 修正为发生退费的正价课出单用户对应的正价课科目人次：当前 2886 源表没有实际退款科目数字段，因此不能解释为精确退款科目数。
- 验证 SQL：`runtime/tmp/validate_2886_refund_head_rate_20260705.sql`，USQL query_id=`1449552739`。20260703 退费人头 41、退费人次 107、正价课人头 365、人头退费率 11.2%；20260626 退费人头 45、退费人次 102、正价课人头 396、人头退费率 11.4%。2809 对照 query_id=`1449489543`，20260703 `pay_user_head_count = 365`、`pay_subject_person_count = 810`，与 2886 正价课分母一致。

## 2026-07-05 2890 多科用户退费人头退费率分母修正

- 修正 `resources/raw_sql/data_center_market_2890_20260705.sql`：新增用户层 `user_base/user_agg`，按 `period_name + channel_map + grade_name + jingli + zhuguan + employee_email_name + user_id` 先聚合，再判断正价课出单与退费用户。
- 新增 `pay_user_head_count`，作为人头退费率推荐分母；`total_headcount` 保留为有效线索用户历史字段，不再作为人头退费率推荐分母。
- `refund_headcount_section` 修正为正价课出单用户中的截面退费去重人数；新增 `refund_subject_person_count_section` 表示这些退费正价课用户对应的正价课科目人次。
- 单科/多科退费人头分子改为用户层 `pay_subject_person_count` 分层后的正价课退费去重人数；GMV 金额类字段保持原金额汇总口径。
- 验证 SQL：`runtime/tmp/validate_2890_refund_head_person_times_20260705.sql`，USQL query_id=`1449584224`。20260703 正价课人头 365、退费人头 41、退费人次 107、人头退费率 11.2%；20260626 正价课人头 396、退费人头 45、退费人次 102、人头退费率 11.4%；20260619 正价课人头 290、退费人头 43、退费人次 87、人头退费率 14.8%。

## 2026-07-05 数据中心数据集源 SQL 同步

- 从数据中心 `https://uanalysis.baijia.com/data-center/data-set` 同步数据集源 SQL，范围：市场顾问部目录下从 `(内部渠道)外呼过程数据` 开始到末尾的 SQL 数据集。
- 保存 39 个数据集源 SQL 到 `resources/raw_sql`，更新清单 `knowledge/dashboards/data_center_market_datasets.md`。
- 未改写 SQL 语义；后续字段、指标或临时表口径仍需基于源 SQL 和业务规则单独维护。

## 2026-07-05 市场顾问-用户画像分析知识库全量刷新与 raw SQL 去重

- 使用 `usql-web-query-operator` 重新探查 `dashboard_3804681042591760385` 运行态和 Taitan 编辑态：运行态 28 个组件、23 个取值单元、18 个分析单元全部 ready；编辑态 8 个透视单元、99 个配置字段、52 个自定义公式。
- 将该看板 11 个模型统一映射到 20260705 数据中心 SQL：`2683/2809/2812/2836/2885/2883/2349/2886/2344/2890/2353`。
- 2349「退费_科目_产品」当前 SQL 只保留 `refund_amount` 和 `total_refund_amount` 分子/分母字段；删除旧 SQL 行级退款金额占比口径，要求看板自定义指标使用 `sum(refund_amount) / sum(total_refund_amount)`。
- 清理 37 个被 20260705 版本覆盖的旧 raw SQL 或语义重复 SQL 文件；保留 `data_center_market_*_20260705.sql` 作为当前 canonical 入口。
- 更新看板文档、指标文档、编辑页画像、Web BI 结构快照、表关系、范围规则、quick reference、decision tree，并重建反向索引后执行完整性校验。

## 2026-07-09 运营侧数据看板暑期期次热修

- 通过 `sync-data-center-sql` dry run 从数据中心确认 8 个运营侧相关数据集仍为当前网页端目标：`2054/2132/2293/2310/2344/2345/2423/2424`。
- 将 runtime 中已校验的热修 SQL 同步为知识库 canonical raw SQL：`resources/raw_sql/data_center_market_{2054,2132,2293,2310,2344,2345,2423,2424}_20260709.sql`，并更新 `knowledge/dashboards/data_center_market_datasets.md` 的文件映射。
- 修正原因：暑期运营排期后，期次不再稳定等同自然周周五；`2026-07-14` 至 `2026-07-18` 的业务期次应为 `20260716期`，旧周五推导会误显示为 `20260717期`。
- `2054 (内部渠道)外呼过程数据` 在本次入库版本中删除末尾 `where valid_lead_count > 0`，保留有效线索为 0 的外呼过程行；字段内部用于指标判定的 `valid_lead_count > 0` 条件不变。
- 新增 `knowledge/sql_patterns/market_summer_qici_corrections.md`，记录暑期期次改造原因、已修正数据集、短期 `case when 日期范围 then qici` 方案，以及后续用业务日历日期范围 join 统一取 `qici` 的生产改造方向。

## 2026-07-10 Text2SQL P0 注册、配置与验证门禁修复

- 移除 `SKILL.md` 文件头 BOM，修正 `agents/openai.yaml` 的 `$market-consultant-dashboard-sql` 调用入口，并将 metadata 版本更新为 `0.2.4`。
- 将 SQL 网页执行说明统一改为通过命令行 `--env-file` 或环境变量 `USQL_ENV_FILE` 指定凭证文件，不再在运行入口硬编码易漂移路径。
- 在 skills 仓库新增统一 Text2SQL 栈验证入口，串行运行三个 Skill 的 `quick_validate`、两个业务 SQL Skill 的 integrity、当前文档引用检查和 USQL P0 安全测试。
- 本次只修复 Skill 发现、运行配置和安全验证，不修改指标口径、表结构、看板 SQL、Raw SQL 或反向索引。

## 2026-07-11 Text2SQL P3A/P3B 市场顾问看板设计路由

- 新增 `knowledge/sql_patterns/dashboard_design_change_workflow.md`，明确市场顾问正向 `QuerySpec -> QueryPlan -> DashboardDatasetSpec -> DashboardDesignSpec -> DashboardChangePlan` 链路，以及从 live profile 反查 component/model/field/formula、市场顾问 contract、`source_path` 和 retained SQL 的反向链路。
- P3A 对 component、layout、formula、filter 开放画像、设计、结构化 diff 和 dry-run；所有业务字段和公式依赖必须引用 `market_consultant:*` 的 `confirmed` contract ID 与本域 `source_path`，不借用青橙同名口径。
- P3B 当前只允许 stable-ID `update_filter_dynamic_default`：必须同时定位 `relation_id + filter_id + field_id`。组件字段、布局、公式、数据集重绑、新建和删除均标为 `blocked_unsupported`；计划含任一 blocked operation 时整次 Apply 零写入。
- `apply-dashboard-change` 仅写 draft，`publish-dashboard-change --confirm-publish` 独立执行并校验成功 ApplyReceipt 与最新 profile hash。本 Skill 不保存登录态、不掌握写接口，也不把任何设计工件当授权。
- 同步 `agents/openai.yaml` 的描述和默认提示，使 Skill 入口能发现市场顾问域内 DashboardDesignSpec/ChangePlan 能力，同时保留 operator 写入门禁。
- 仅更新 Skill 路由、速查、决策树与工作流说明；未删除、覆盖或修改既有市场顾问指标、维度、范围、Join 契约及业务知识文档。

## 2026-07-11 10:01:17

- 通过 `usql-web-query-operator/scripts/read_dashboard.py profile-all` 扫描 `市场顾问数据` 文件夹，并将原始 `profile.json` 写入本地 runtime 目录。
- 刷新 `knowledge/dashboard_web_profiles/README.md`，当前索引 18 个看板快照。
- 本次 profile 结果：成功 18 个，失败 0 个。

## 2026-07-11 P3 看板探测器全量回归与编辑器知识刷新

- 只读刷新市场顾问数据文件夹 18 个 Web BI 结构快照；其中 home 测试入口仅保留视图快照，不进入编辑器设计目标。
- 刷新 17 个编辑页组件/字段快照：active=16，incomplete=1。
- 暑期激励看板存在两个组件对同一数据集缺失字段的悬空引用，P3 binding gate 标记 incomplete，未提升为可设计/可变更目标。
- 本次仅更新 dashboard_web_profiles、索引与生成清单；未修改市场顾问指标、范围、Join、语义契约或 retained SQL。

## 2026-07-11 canonical 知识唯一版本清理

- 删除数据中心 `2054`、`2132`、`2293`、`2310`、`2344`、`2345`、`2423`、`2424` 的 `20260705` 旧 SQL，仅保留已包含 `20260716期` 暑期业务日历修正的 `20260709` canonical 版本。
- 将看板、指标、Join 风险、查询模式和临时表文档中的活跃引用全部迁移到 `20260709`，历史更新日志仅承担审计说明，不作为 Text2SQL 当前入口。
- 保留“当期转化人数”和“当期转化科目人次”两个不同粒度契约；裸称“当期转化”继续阻断并要求消歧，不把业务差异误判为历史版本。
- 删除已被 2890 替代的 2350 多科退费 SQL、未同步当前逻辑的 2742 固定期次 SQL，以及六份仅作历史/重复说明的看板与指标文档；固定期次需求改由当前 2727 通用 SQL 加显式期次过滤生成。
- 以最新看板探测结果为准，2353 仍绑定“退费原因占比”组件，因此保留为当前模型；退费知识统一由 `market_channel_conversion_profile.md` 与同名 metrics 文档维护，不再保留多份解释入口。
- 新增仓库级唯一版本审计，阻断重复 canonical 文件、相同内容副本、重复契约 ID 和同类同表同字段的重复所有权。

## 2026-07-11 数据中心 stable canonical 原子同步

- 将 37 个市场顾问数据中心 SQL 一次性迁移为 `data_center_market_<model_id>.sql` 稳定路径；版本日期不再进入文件名，历史内容由 Git 与 changelog 追溯。
- 新增 `semantic/current_model_bindings.json`，登记 37 个 current model 的稳定路径、SQL SHA-256 和数据集元数据，并绑定 2349 退款金额结构、2890 多科退费、2353 退费原因三个当前语义槽位及看板证据。
- 数据中心更新改为 `dry-run plan -> exact plan hash -> atomic apply -> mandatory validation`；跨 model 替代必须同计划更新语义槽位并显式退役旧模型，任一维护门禁失败自动恢复写前快照。

## 2026-07-11 物理表字段来源收敛

- 退役初始数据地图 PDF、29 张页面渲染图、空图片目录、PDF 解析报告，以及 PDF/OCR/手工字段目录 JSON 解析脚本；历史 changelog 继续保留原始导入事实，但不再作为当前 Text2SQL 入口。
- 保留 `knowledge/tables` 已沉淀的全部表字段、业务备注和 confirmed contract，只删除当前文档中的低置信度 PDF/OCR 依赖说明；2026-06-17 数据地图回填记录已确认市场域 19 张物理表字段缺口、类型占位和说明占位均为 0。
- 物理表字段统一改由 `usql-web-query-operator sync-datamap-fields` 探查和维护；数据地图只提供表名、字段、类型、分区和 DDL 等物理事实，不替代市场顾问指标、范围、Join 或业务口径。
- 数据地图写入后的反向索引、共享 catalog、域内 integrity 和完整 Text2SQL stack 改为不可关闭的强制门禁，避免表字段更新后知识索引或 contract source hash 漂移。

## 2026-07-11 评优看板春节特殊期次运营区间校准

- 根据 `D:\Feishu\日期-期次对照.xlsx` 校准评优看板财务流水 `qici` 推导，保证与 `temp_table.zhangjunyan01_pingyou_jg` 的维护期次一致。
- 同步更新期次评优、月度评优、季度评优、半年度评优四个数据集 SQL，修正 `20260206期`、`20260213期`、`20260220期` 等不存在于 `pingyou_jg` 的派生期次。
- 校准后的特殊区间为：`20260123期` 覆盖 `2026-01-20` 至 `2026-01-26`，`20260130期` 覆盖 `2026-01-27` 至 `2026-02-02`，`20260205期` 覆盖 `2026-02-03` 至 `2026-02-08`，`20260211期` 覆盖 `2026-02-09` 至 `2026-02-15`，`20260227期` 覆盖 `2026-02-16` 至 `2026-03-02`。

## 2026-07-12 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2293`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-07-14 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2253, 2293`；每个 model_id 只保留稳定 canonical 路径。
- 在 `转化数据_市场顾问`（2253）和 `运营侧个人数据`（2293）的渠道映射 CASE 中，将“王容07 + 锋途项目组 + koc常规5元 + 帅师/周帅”规则置于通用 KOC-周帅分支之前，统一映射为 `KOC-周帅数学`；仅重分类渠道，不新增或复制订单行。
- 两个数据集均已在数据中心保存并触发刷新，新增刷新记录状态为 `SUCCESS`；刷新后两套数据按目标筛选结果一致，原 `未知` 的 14600 元迁移至 `KOC-周帅数学`，目标范围 GMV 总额保持不变。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-07-15 暑期运营期次补全 2026-07-19

- `转化数据_市场顾问`（2253）将 `lead_period` 的 `20260716期` 结束日期由 `2026-07-18` 延长至 `2026-07-19`。
- `运营侧个人数据`（2293）将 `lead_period`、`class_period` 的 `20260716期` 结束日期由 `2026-07-18` 延长至 `2026-07-19`。
- 修正 `group_period=20260719` 因日历缺口回退为自然周周五 `20260717期` 的问题；本次仅调整期次归属，不改变收款、退款事实行及总额。

## 2026-07-15 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2344, 2683, 2809, 2812, 2836, 2883, 2885, 2886, 2890`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-07-15 市场顾问-用户画像分析暑期期次修正

- 只读刷新 `dashboard_3804681042591760385`，确认 11 个生产模型和 5 组期次筛选；其中 4 组筛选包含并动态选中 `20260717期`，`2836/2883/2885` 对应筛选已正常显示 `20260716期`。
- 修正 `2344/2349/2353/2683/2809/2812/2886/2890` 的生产候选 SQL，将 `2026-07-14` 至 `2026-07-19` 统一归属 `20260716期`；退款模型同时修正财务 `trade_time`、归因流水 `trade_group_period` 和规则期次，避免只改线索期次后退款组件仍残留异常期次。
- 本次只重新分配期次标签，不新增、删除或复制订单、收款、退款和线索事实行；`20260722期` 继续从 `2026-07-20` 开始。
- 8 个生产数据集均完成完整 SQL 替换、预览、保存回读和立即抽数，新增成功任务分别为：`2344 -> 159010259`、`2349 -> 159010263`、`2353 -> 159010265`、`2683 -> 159010268`、`2809 -> 159010271`、`2812 -> 159010274`、`2886 -> 159010279`、`2890 -> 159010281`。
- 抽数后重新读取看板：5 组期次筛选均默认 `20260716期`，候选值均不再包含 `20260717期`；18 个看板数据单元全部 `data_ready`，以 `20260716期` 正向打开成功，以 `20260717期` 反向验证时提示筛选项不存在。
- 生产 SQL 回读已同步到稳定 canonical raw SQL，并更新当前模型绑定；反向索引、Text2SQL 目录、唯一版本审计、市场域 integrity 和完整 Text2SQL 栈验证全部通过。

## 2026-07-15 koc数据播报暑期期次补齐

- 更新数据中心模型 `2978`（`koc数据播报`）canonical SQL：新增 `biz_qici_calendar`，覆盖 `20260716期`、`20260722期`、`20260728期`、`20260803期`、`20260809期` 的暑期运营期次。
- `lead_base.period_name` 改为优先按业务日历日期范围取期次，未命中时才回退历史自然周周五推导逻辑；本次只修改期次派生，不改变 KOC 渠道映射、外呼 5min 率和经理聚合口径。
- 生产数据中心替换已完成：预览 task id `1474756048`，保存后 SQL hash 回读为 `b0e70665b7abcb76091cdc42fdde936e15e239a54c8bc867d653d05ba63a0c43`，立即执行新增同步记录 `159037651`，状态 `SUCCESS`。

## 2026-07-16 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2310`；每个 model_id 只保留稳定 canonical 路径。
- `分二级部门转化`仅对映射为“抖音私信”的记录使用承接二级部门作为 `dept_name`，其他渠道继续使用期次映射二级部门；同时补充“青橙项目部 + rule_name 包含抖音私信”的渠道判定，避免依赖单一来源负责人。
- 生产数据中心已完成完整 SQL 替换、预览和保存回读，SQL SHA-256 为 `df6ebc410af838facac0d05ca75ca9c7c2141b5f808a6bdb44fdcd881c3681b3`；立即执行新增同步记录 `159190179`，状态 `SUCCESS`。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-07-16 馒头订单明细支付时间模板同步

- 从模板取数平台重新读取 `馒头_订单明细_支付时间`（模板 ID `8735`）当前发布 SQL；发布时间为 `2026-07-16 20:01:40`，平台状态为 `published`。
- 新增稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_pay_time.sql`，完整保存线上 `sqlDetail`，SHA-256 为 `3781532fd35d262d615e1cabf9076567b5cbf92764ff7665af3139eed98c6aa0`；不再保留日期副本。
- 新增执行计划优化文档，记录旧版因重 CTE 多次内联产生 `197 > 130` stages 的原因，以及当前发布版使用窗口统计降低 `cs` 引用次数的修复。
- 当前发布 SQL 已使用 Presto 验证成功，query ID 为 `1477690051`；模板参数继续保留 `${day:1}`、`${day:2}` 半开区间形式。

## 2026-07-18 13:21:42 runtime 首批可复用查询模板入库

- 新增 M1 指定班级订单与暑秋联报报名类型模板，归档财务订单—班级明细和 service `bind_type` 报名类型两份验证 SQL；固定合并键为 `order_number + class_id`，并记录联报优先和跨班级金额重复风险。
- 新增 M2 财务归属正价课订单明细模板，分别保留精品班学部版与市场部版；明确支付期次、业务范围、订单/父订单去重字段和运营口径订单数的差异。
- 新增 M3 精品班初三整周期售卖科目占比模板；固定 `channel_group + top_order_number + course_subject` 净额大于 0 的整数计数口径，默认不增加日期粒度，占比由下游按可加和分子/分母重算。
- 三个模板均来自已产出并核对的 runtime SQL/Excel；作为复杂人工 SQL 证据入库，不提升为单表自动编译模板，也未修改任何线上数据集或看板。

## 2026-07-18 runtime 第二批可复用查询模板入库

- 新增 M4 指定渠道外部课表到课模板，复用现有普通/有效到课指标；历史陈瑞春只作为 worked example，渠道名称、识别谓词、课表、组织范围和时间窗口均定义为可替换参数。
- 新增 M5 初中期次×年级转化概览，保留人头转化、订单转化和单效的可加总分子/分母；历史跨二级部门范围不解释为单一市场顾问部口径。
- 新增 M6 财务正价课科目结构及 pending 指标组，明确与 2809 运营转化识别的差异、用户—科目粒度和重复分母风险。
- 新增 M7 渠道内 TOP N 顾问转化模板，固定“顾问层先聚合再排名”和确定性并列顺序；不归档历史 SQL 中的超长渠道 CASE，统一引用当前 canonical 渠道映射。
- 新增 M8 渠道专项科目/课程/班课 worked example，复用 M6 指标；“西安直播江苏”和“江苏专版”均为可替换的渠道/产品分类参数。
- M4、M5、M6、M8 归档历史验证 SQL；M7 仅沉淀排名层和调用约束，避免复制 dated 渠道 CASE。全部保持人工 SQL 门禁，未修改线上数据集或看板。

## 2026-07-20 P4B 九类窄写能力路由同步

- 同步 operator 已在青橙 P4C 沙箱完成的九类可补偿写能力：字段显示名、局部筛选标签、组件标题、公共筛选标题、Tab 标签、布局、既有公式表达式、公共筛选动态默认项和根背景色。
- 市场顾问 DashboardChangePlan 仍须绑定本域完整 Profile 与精确 Hash；每项只允许稳定 ID 下的单槽位修改，含任一 blocked operation 时整份 Apply 零写入。
- 本次仅同步业务设计路由与门禁，未修改市场顾问看板草稿或发布版本；后续实际批量术语调整仍须重新画像、生成并审阅 ChangePlan 后单独授权 Apply。

## 2026-07-20 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`3039`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-07-20 运营侧新老人转化对比暑期期次修正

- 修正数据中心模型 `3039`（`新老人转化对比`）不完整的 `biz_qici_calendar`：补齐三个单日缺口，并新增 `20260803期`、`20260809期`，使 `2026-07-14` 至 `2026-08-12` 按 5 个标准暑期期次连续覆盖。
- `lead_period` 和 `class_period` 同步使用相同日期边界；未命中业务日历时才回退历史自然周逻辑，避免 `20260717期`、`20260731期` 混入看板期次维度。
- 真实源表探针 query `1487378714` 验证 `calendar_miss=0`、旧映射异常分组 9 行、新映射异常分组 0 行；`2026-07-31` 的 1 条线索由 `20260731期` 正确归入 `20260728期`。
- 生产替换预览 task `1487387588` 成功，保存后 SQL SHA-256 回读为 `7ce4650fe63fa8ee7e88e9f1a89d520a3449b0a3f7ddd2fd96b90a8e6f9bc83d`；立即执行新增同步记录 `159936713`，状态 `SUCCESS`，receipt 标记 `fully_verified=true`。

## 2026-07-20 Skill 只读与知识维护边界收敛

- 市场顾问 Web BI 批量画像默认改为 runtime-only；只有用户明确要求知识维护并显式运行 `profile-all --write-knowledge --confirm-skill-maintenance` 才可写固定的市场顾问知识目标。
- 画像知识目标不再接受命令行覆盖，青橙快照不得写入本 Skill；任一画像失败时整批知识写入被阻断。
- 本次仅更新本地 Skill 路由、README 和生成索引，未修改市场顾问业务口径、远端数据集或看板。

## 2026-07-21 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2688`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-07-21 新人过程转化 `x_qi_count` 重复与临时表上传故障知识化

- 新增 `temp_table.dingxi01_pingyou_jg` 当前表文档和专项 pitfalls，确认模型 `2688` 直接透传 `x_qi_count`：`1`—`4` 是顾问前四个有效新人承接期次，`9` 为排除/第五期及以后；重复根因来自 Excel 手工序号，不是最终 join 放大。
- 记录 Excel 维护公式、保留原有 `9` 的重排规则、蔡铁骑/耿玉琳示例，以及“终版不得新增字段”的粘贴为值流程。
- 记录两类上传故障：多 sheet 首次仅导入 63 行；6 个空 `grade` 行导致线上字段错位和 `qici='1'`。固定终版仅保留 `Sheet4`、14 列全非空、邮箱前缀小写，并以 overwrite 回执和线上唯一性回读作为门禁。
- 记录 2688 暑期日历修复：线索、开课和员工入部门日期角色统一覆盖 `20260716期` 至 `20260809期`；生产 SQL SHA-256 `617cc607e7f584d165042a26a66f1d4ea4875390e07c0f62bb2cb97e54ee89ab`，同步记录 `160164366` 为 `SUCCESS`。
- 同步更新表索引、快速参考、需求路由、指标联动、通用 join 踩坑和暑期期次规则；本次只维护市场顾问知识库，未修改或发布看板。

## 2026-07-23 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2054, 2350, 2421, 2632, 2643, 2644, 2742, 2978, 3153`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-07-23 市场顾问渠道 CASE 0723 版本维护

- 将最新渠道入口从 `resources/raw_sql/market_channel_case_when_0612.sql` 提升为 `resources/raw_sql/market_channel_case_when_0723.sql`；基线仍来自 `D:\Feishu\0612.txt`，本次增量来自用户明确提供的规则。
- 在所有受管渠道 CASE 的最前面新增 `rule_name like '%北京直播江苏%' then '北京直播江苏'`，不写死 `0728期`、年级或未来期次，并确保其先于 `flow_pool_name like '%星义物理%' then '赵星义'` 等宽泛分支命中。
- 在线探针 query `1495639193` 验证最新可见分区 `dt='20260723' and hour='13'`：纯值等于 `北京直播江苏` 命中 0 条；用户指定的 `like '%北京直播江苏%'` 命中 15 条明细、`sum(lead_count)=14`、`sum(valid_lead_count)=14`。既有 query `1495469885` 进一步确认其中 8 条会被旧的星义物理宽泛分支抢先归为 `赵星义`。
- 本地共验收 42 个受管渠道 SQL、46 处可执行期次无关分支，其中包含 30 个当前数据中心模型、5 个独立模板 SQL，另有 1 个模板复用模型 2424 canonical SQL；仅引用上游渠道字段、按规则名拆分或使用独立播报渠道的文件不重复嵌入 CASE。
- 数据中心旧模型 `2625` 在 2026-07-23 全量扫描中已不存在，已从 current model registry 退役并在指标联动文档中保留为历史绑定；未执行线上删除。
- 30 个受影响数据中心模型均完成完整 SQL 替换、预览、保存回读、立即抽数与新 `SUCCESS`：`2054->160497731`、`2132->160497753`、`2253->160497755`、`2293->160497758`、`2310->160497760`、`2344->160497762`、`2345->160497764`、`2349->160497766`、`2350->160497778`、`2353->160497815`、`2423->160497858`、`2424->160497888`、`2461->160497917`、`2533->160497954`、`2623->160497994`、`2634->160498001`、`2683->160498024`、`2688->160498031`、`2751->160498047`、`2774->160498064`、`2809->160498069`、`2812->160498074`、`2836->160498078`、`2842->160498087`、`2883->160498091`、`2885->160363133`、`2886->160505124`、`2890->160505143`、`3039->160505149`、`3153->160505152`。
- `2350/2461/2623/2634` 的既有同步计划已仅续展有效日期至 `2026-10-20`，保留原小时、接收人和 task id；`2885` 因同小时立即执行去重，改以 `2026-07-23 18:13:02` 的下一计划任务 `160363133` 作为新 SQL 抽数成功凭证。最终只读审计再次逐个回读 30 份远端 SQL 哈希、目标分支、有效计划和最新成功记录，结果 `30/30 fully_verified`。
- 5 个有效模板取数均保持原模板 id 原位更新并处于 `published`：`8882`、`8866`、`8796`、`8797`、`8801`；因此已有申请关系继续绑定原模板，无需新建模板或重新申请。
- 模板最新版 SQL 的新查询均成功：`8882->379800 (2523 行)`、`8866->379801 (5237 行)`、`8796->379810 (1566 行)`、`8797->379812 (582 行)`、`8801->379804 (1053 行)`。`8796/8797` 的整月首轮仅因平台 5 分钟限制失败，改用已确认有数据的单期次半开范围 `20260710期 <= qici < 20260711期` 后成功。
- 最终 scoped 同步确认 30 份生产 SQL 与 Skill canonical SQL 哈希一致，并刻意排除 4 个无关评优数据集的外部漂移；反向索引、共享 catalog、唯一版本审计、市场域 integrity、163 个操作边界测试、69 个 SQL/QueryPlan 测试及完整 Text2SQL 栈全部通过。

## 2026-07-23 模板取数退役条目清理

- 从模板取数清单和历史同步记录中移除无现行 raw SQL 绑定的退役模板条目；其余有效模板及数据中心 canonical SQL 保持不变。
- 重建市场域反向索引和共享 Text2SQL catalog，并通过完整知识栈校验。

## 2026-07-26 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2054, 2132, 2253, 2293, 2310, 2344, 2345, 2424, 2461, 2533, 2623, 2634, 2683, 2688, 2751, 2774, 2809, 2812, 2836, 2842, 2883, 2885, 2886, 2890, 3039, 3153`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-07-26 市场顾问渠道 CASE 0726 与宽表维护

- 以 0723 版为基线生成 `resources/raw_sql/market_channel_case_when_0726.sql`：保留“北京直播江苏”和“孟亚飞视频号归入孟亚飞9元”口径，吸收新的区域、KOC、进校规则，并按审阅结果移除 34 个旧规则实例。标准 CASE 共 156 个分支、98 个输出值，SHA-256 为 `ae19deefce5c646b51c85e51e7df7f5449161d3f0c3d36dab07723e05ead443d`。
- 26 个实际嵌入流量池渠道 CASE 的数据中心模型完成完整 SQL 替换、回读和立即抽数，全部产生新的 `SUCCESS`；仅按 `rule_name` 取值且不嵌入 CASE 的 `2349/2350/2353/2423` 保持不变。
- 模板取数本轮仅原位更新 `AI分析市场顾问部_宽表`（模板 id `9002`）。渠道归因按宽表已有 27 个源字段别名和 12 个辅助字段整合，未直接替换整段 CASE；模板 id、权限关系、`${qici:1}`/`${qici:2}` 参数及 122 个最终字段保持不变。
- 为避免主线索链扫描超出平台 5 分钟限制，将既有期次半开区间同步下推至 `lead_raw`；最终 SQL SHA-256 为 `444df1af42594534d06f1afc78549c76aabc75a35ff487632efa2fb922289a9c`。验证查询 `381050` 使用 `20260728期 <= qici < 20260729期`，返回 373 行并于 `2026-07-26 20:04:38` 完成，状态为 `SUCCESS`；此前较宽历史区间超时属于执行规模问题，不是 SQL 语法失败。
- 按用户最终范围，另外四个既有模板不再重复查询或验证。本次宽表历史版本已从知识库清理，当前线上版本统一路由到 `resources/raw_sql/template_query_market_wide.sql`。

## 2026-08-01 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2054, 2132, 2253, 2293, 2310, 2344, 2345, 2533, 2688, 2751, 2774, 2809, 2812, 2836, 2842, 2883, 2885, 2886, 2890, 2978, 3039, 3153`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-08-01 0728 期退款复用渠道归因修正

- 业务确认 `20260803期 + 线上商务部 + source负责人(曲默晗/何木玲) + 0728期SKU(帅师/孟帝)` 是 0728 期退款后的线索复用，不属于 `KOC-周帅数学` 或 `KOC-孟亚飞数学`；旧归因错误来自这批线索先命中 KOC SKU/source 负责人分支。
- 在 22 个受影响模型的渠道 CASE 中前置精确批次规则，统一输出 `退款订单复用`，且不放宽期次、来源部门、source 负责人和 SKU 边界；model `2344` 的 3 处同义 CASE 均已同步，model `2978` 中该批次按新归因退出 KOC-only 播报范围。
- 修正前精确批次 `sum(lead_count)=1444`，旧分布为 `KOC-周帅数学=1121`、`KOC-孟亚飞数学=323`；修正后 query `1514422403` 验证 1444 全部归入 `退款订单复用`，两个错误 KOC 渠道残留为 0。截至 2026-08-01，该次变更未调整 `20260728期` 的周帅 KOC 209；该批次于 2026-08-02 按新的退款池证据另行重分类，见下节。
- 22 个模型均完成完整 SQL 替换、预览、保存哈希回读、立即抽数和 `SUCCESS`：`2054->162138997`、`2132->162139001`、`2253->162139003`、`2293->162139005`、`2310->162139036`、`2344->162145743`、`2345->162145769`、`2533->162145777`、`2688->162145779`、`2751->162145780`、`2774->162146129`、`2809->162145786`、`2812->162145796`、`2836->162145832`、`2842->162145892`、`2883->162145914`、`2885->162007606`、`2886->162146050`、`2890->162146063`、`2978->162146068`、`3039->162146077`、`3153->162146086`。其中 `2774` 在同步周期续期后完成最终写入和首轮成功抽数。
- 线上版本按本地同步计划 `964191c106d16b4c20017f97d4216240876d1bb9782b02a3784720dc1f3981fe` 回写 Skill canonical SQL；渠道规则的长期维护说明已补入 `knowledge/sql_patterns/channel_mapping_case_when.md`。

## 2026-08-02 20260728 期线上商务部退款复用渠道归因修正

- 业务确认 `20260728期 + 线上商务部 + 电商退款用户池 + 0728期退款用户计划 + 内部/流量复用 + source负责人曲默晗 + 0728期帅师SKU` 是退款后的线索复用，不属于 `KOC-周帅数学`。旧归因错误来自通用退款分支未覆盖 `线上商务部`，随后被“曲默晗 + 帅师 SKU”的 KOC 宽泛分支抢先归类。
- 在 22 个实际使用该流量池归因 CASE 的当前模型中，将精确分支置于既有 20260803 退款覆盖和所有 KOC 分支之前，输出 `退款订单复用`；model `2344` 的 3 处同义 CASE 均同步。model `2978` 为支持该精确条件，仅在内部 `lead_base` 补投影 `put_plan_name`、`channel_name_1`，最终输出字段保持不变。
- 上线后 query `1517735633` 验证：退款池 214 个源行/214 个去重线索，`sum(lead_count)=209`、`sum(valid_lead_count)=209`，全部归为 `退款订单复用`；原无年级异常队列中的 1 条 `金榜题火箭班 + 商务/KOL + 何木玲` 线索仍归为 `KOC-周帅数学`，没有被退款覆盖误伤。
- 22 个模型均完成完整 SQL 预览、保存后哈希回读和新 `SUCCESS` 抽数：`2054->162316119`、`2132->162316123`、`2253->162316125`、`2293->162316126`、`2310->162316132`、`2344->162316171`、`2345->162316217`、`2533->162316281`、`2688->162316316`、`2751->162316345`、`2774->162316357`、`2809->162316378`、`2812->162316386`、`2836->162316391`、`2842->162316400`、`2883->162316415`、`2885->162316734`、`2886->162323233`、`2890->162323239`、`2978->162323250`、`3039->162323253`、`3153->162323255`。
- 生产异常处置：`2533` 首次预览 400 后原计划重试成功；`2978` 因内部 CTE 缺少两列导致预览 400，补齐内部投影并重新生成哈希绑定计划后成功；`2885` 的时点/taskId 为 `23:00 -> 12:00` 倒序，UI 对整串 taskId 两次返回成功但均未生成执行记录，最终只对已过时点 `15:00` 对应 taskId `61493` 执行一次并读回 `162316734 / SUCCESS`，未修改其同步周期、时点集合或 SQL。
- 线上回读计划 `a863a94f145880b141ed466764eb25ee03f69a02c64dda65a0cd90c1e9d0db3e` 确认 22 个远端 SQL 与 canonical 一致（`raw_sql_changed=0`），随后刷新数据集目录、当前模型绑定哈希和生成 manifest；反向索引、共享 catalog、唯一版本审计、市场域 integrity 与完整 Text2SQL 栈全部通过。

## 2026-08-02 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2421, 2632, 2643, 2644`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-08-02 暑期运营期次 20260809 更名为 20260808

- 业务确认暑期运营周期仍为 `2026-08-07` 至 `2026-08-12`，但正式期次名称应为 `20260808期`；原 `20260809期` 是展示名称错误。本次只改期次名称，不改变日期范围、字段角色、自然周回退、指标、Join 或最终字段。
- 覆盖 31 个当前 Data Center 模型：`2054, 2132, 2253, 2293, 2310, 2344, 2345, 2349, 2353, 2421, 2423, 2424, 2533, 2632, 2643, 2644, 2683, 2688, 2727, 2751, 2809, 2812, 2836, 2842, 2883, 2885, 2886, 2890, 2978, 3039, 3153`。共替换 66 处标签，覆盖线索期、行课期、交易/退款期和规则期次；旧标签残留为 0。
- 写入前线上回读发现 `2421, 2632, 2643, 2644` 有较新 SQL，先用精确计划 `bece39ca86f7072e854634e3f81b2040c2b0b9ebfd7b9f364fd84183bff3b52c` 同步回 canonical，再在最新基线上更名，保留了这些数据集的其他线上修改。
- 31 个模型均完成预览、保存响应、保存后 SQL 哈希回读、立即抽数和新 `SUCCESS`：`2054->162323589`、`2132->162323593`、`2253->162323595`、`2293->162323598`、`2310->162323599`、`2344->162323602`、`2345->162323603`、`2349->162323606`、`2353->162323608`、`2421->162323609`、`2423->162323612`、`2424->162323614`、`2533->162323618`、`2632->162323620`、`2643->162323626`、`2644->162323627`、`2683->162323628`、`2688->162326214`、`2727->162330284`、`2751->162330355`、`2809->162330360`、`2812->162330363`、`2836->162330365`、`2842->162330369`、`2883->162330372`、`2885->162194179`、`2886->162330398`、`2890->162330419`、`2978->162330464`、`3039->162330494`、`3153->162330506`。其中 `2727` 在用户续期后完成，`2885` 的新记录相对其同任务基线 `162194178` 为 `162194179`，开始时间晚于本次触发时间。
- 上线后全量回读计划 `bbbd733cf8ad7c266a6269360dfead2c90f407d0daf0167b79339204d60fd55a` 确认 31 个远端 SQL 与 Skill canonical 一致（`raw_sql_changed=0`）；随后刷新数据集目录、模型绑定哈希和生成 manifest，并执行反向索引、共享 catalog、唯一版本审计、市场域 integrity 与完整 Text2SQL 栈校验。

## 2026-08-02 运营侧个人数据 2293 年级回退修正

- 排查确认 `20260803期` 空年级展示的 1407 条有效线索不是 join 放大：源层有 1466 个物理 lead，其中 `sum(lead_count)=1407`、`sum(valid_lead_count)=1407`；这 1407 条的业财宽表主留痕 `rule_name` 和 `lead_purchase_intention_level2_category_name` 均为空。
- 模型 `2293` 的 `grade_1` 保持原有 `rule_name` 年级关键词优先，并保持非空购买意向二级品类优先；只在二者均为空时回退同一业财宽表已有的 `stats_grade_name`。未新增表或 join，最终字段结构、聚合粒度、渠道归因和指标公式均未修改。
- 上线前 query `1518276925` 验证宽表 `stats_grade_name` 可覆盖目标批次；候选 query `1518286219` 验证高一 1066、初三 294、高二 38、高三 9，合计 1407，空年级有效线索量为 0。剩余 2 个空年级物理行的 `lead_count`、`valid_lead_count` 均为 0。
- 远端数据中心预览 task `1518299829` 成功，保存后 SQL SHA-256 为 `65445d00a60c84fa066763d04a7c7e6c3d7d8dae1edbb351983384c99bf18878`，新抽数记录 `162344821` 为 `SUCCESS`；只读回查确认当前远端 SQL Hash 一致。
- 使用 scoped 同步计划 `be2dfdd1f15606131e97f17cb68081b92a5df622220e17a4a0c0dbaa9005e854` 更新 canonical SQL、数据集目录、current-model binding 和生成 manifest；随后重建反向索引与共享 catalog，并通过唯一版本审计、市场域 integrity 和完整 Text2SQL 栈校验。

## 2026-08-03 业财用户出单明细渠道 CASE 同步

- 线上模板 `业财用户出单明细`（id `7689`）仍使用旧渠道 CASE：196 个分支中仅 100 个与 `market_channel_case_when_0726.sql` 完全一致，缺少 56 个最新分支并保留 96 个旧/已改分支；其中 2 条条件相同但输出值不同。
- 仅将 `channel_map` 替换为 0726 共享基线的 156 条分支，别名由 `qudao` 等价适配为 `channel_map`；`${dt}`、暑期期次表达式、来源表、模板身份/申请关系和 26 个最终字段均保持不变，未新增 JOIN。
- 上线前旧/新探针 query `1522210028`、`1522214548` 均为 `SUCCESS`。20260728 期的 9354 行、9269 个去重线索、8639 条线索量、6964 条有效线索、363 个转化和 244825893 收入逐项守恒，仅渠道桶由 26 个重分配为 34 个。
- 按计划 hash `0a6b9d75502e8a0b085508cd7384edb3caf5673b43af86099c8fe228a825714a` 原位保存并重新发布；线上回读 SQL 文本 SHA-256 为 `8704c71c2962a75173e66873e3b9d5388d63e7eb0623bfa7b5ae35ad37a38cfa`。发布后模板查询 `384631` 为 `SUCCESS`，返回 9354 行并命中新规则渠道 `锋途KOC`。
- 将发布 SQL 归档为稳定入口 `resources/raw_sql/template_query_market_finance_order_detail.sql`，补充模板清单、快速路由、渠道维护流程和 Skill 强制规则：以后每次更新共享渠道 CASE，必须同步维护模板 7689，并保持同 id/申请关系后完成回读和真实查询验证。

## 2026-08-05 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`3202`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-08-06 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2054, 2132, 2253, 2293, 2310, 2344, 2345, 2424, 2461, 2533, 2623, 2634, 2683, 2688, 2751, 2774, 2809, 2812, 2836, 2842, 2883, 2885, 3039, 3153, 3202`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-08-06 市场顾问 0805 渠道 CASE 融合、数据中心性能优化与模板同步

- 从 `C:\Users\Ludim\Desktop\CASE.txt` 读取 0805 版本，源文件 SHA-256 为 `7ae55aa357ac5f27b23a7f1e82a609c5479ca473667e758667191f42869b3842`。按 0726 基线与 0805 的顺序、新增、删除、同条件输出变化逐分支审计后，生成 `resources/raw_sql/market_channel_case_when_0805.sql`：保留 0805 原始优先级，最终 170 个 `WHEN` 分支、109 个唯一输出值，融合 CASE SHA-256 为 `73bc9bdc26c7719640c6a66352f1675743ae1f7655221e197ab87865068f236e`；未使用固定行号切片删除或机械替换。
- 旧版 `market_channel_case_when_0726.sql` 已重命名为 `market_channel_case_when_0726_legacy.sql`，原文件内容和哈希保持不变，仅从当前 canonical ownership 中退役，避免 0726 与 0805 被版本审计误判为两个当前入口。
- 融合审计识别出相对 0726 的 30 个新增、16 个既有分支删除、7 个同条件输出变化、公开分支顺序移动及 15 个相邻同输出候选。经 2054 真实预览探针验证，安全相邻合并版本出现 Doris JDBC 无结果集，故生产 SQL 统一使用 0805 的精确 170 分支版本；性能优化只作用于分区/期次下推、显式字段投影、重复 CTE/无用字段/Join、最终展示排序等，不改变 CASE 优先级和业务口径。
- 27 个完整渠道归因数据中心目标中，25 个完成候选 SQL 的语义投影修正与按数据集性能优化，并完成预览、保存/回读、立即抽数和新的 `SUCCESS`；覆盖 `2054, 2132, 2253, 2293, 2310, 2344, 2345, 2424, 2461, 2533, 2623, 2634, 2683, 2688, 2751, 2774, 2809, 2812, 2836, 2842, 2883, 2885, 3039, 3153, 3202`。其中 `3039` 直接验证 query `1531295146` 成功并将执行时间降至约 130.735 秒，`2886` 的候选 SQL query `1531232671` 成功约 24.14 秒，`2890` 去除仅用于展示的最终排序后 query `1531304557` 成功约 38 秒。
- `2886`、`2890` 已确认当前 SQL 哈希读回正确且候选 SQL 可直接执行，但数据中心刷新触发后在等待窗口内均未产生新的执行记录，不能以 SQL 可执行或保存回读替代数据中心 `SUCCESS`；两者保留为平台同步待处理项，未写入本轮已成功 canonical 清单，也未继续重复刷新。
- 8 个现有模板 `5962, 6529, 7689, 7808, 8006, 8101, 8882, 9002` 均按原模板 id 原位 Apply、独立 Publish，并在发布后读回 `status=2`；模板权限/申请关系、参数契约、输出字段和模板身份保持不变，线上 SQL hash 与候选 hash 全部一致，因此已申请用户无需重新申请。其日期副本已在后续 canonical 清理中移除，当前只保留无日期 stable 入口；直接 Presto 探针遇到平台编译器/执行限制的结果未被冒充为上线 `SUCCESS`，不作为替换失败。
- 按同步计划 `95d4c6352788af185f9afa471bddbd80adbb5e9fdffbafc7f7fae1defd9edf48` 回写 25 份数据中心 canonical SQL、当前模型绑定和数据集目录；随后重建市场反向索引、共享 Text2SQL catalog、唯一版本审计和市场域 integrity，完整 Text2SQL 栈校验通过。

## 2026-08-07 市场顾问两个模板渠道 CASE 编译优化与发布

- 延续 0805 逐分支融合结果：两个模板的渠道规则均核对为 170 条 `WHEN`，与 `resources/raw_sql/market_channel_case_when_0805.sql` 条件/输出/顺序逐条一致，未通过机械切片删除、相邻同值合并或规则重排改变渠道优先级。
- `AI分析市场顾问部_宽表`（模板 `9002`）保留 `${qici:1}`/`${qici:2}`、122 个最终字段、owner `lvshuai01`、`dlc_presto` 和已有申请/权限关系；原地更新计划 hash 为 `c3cc8c12da577aa92d3e914a606de6b306f90266d2ee605dcd73a97ea3e07475`，Apply receipt `9d09b8856d68618723270495381bd13da2ad71f72c1ff84360ce068a6af00a3d`，Publish receipt `e22322b68ab0d26e67e83fdd24ce191b9fab5474e6aaff0c22357bfee6a9a0c2`；发布后 SQL SHA-256 为 `8d8391d22112ccc6bb9a46bd24bb92eb520fd0ee34f2206e7b89708baac08c10`。
- `AI分析市场顾问部多科用户成单数据`（模板 `8882`）保留 22 个最终字段、owner `lvshuai01`、`dlc_presto` 和已有申请/权限关系；因永久模板发布门禁要求 SQL 至少有一个参数，将固定起始期次改为 `${qici:1} <= period_name < ${qici:2}`。原地更新计划 hash `ab0326e51e32457c18ad5537ca21cb586d9a02020f0855bb8ce90ccde1f49211`，Apply receipt `6c4b77ebef64583b69ab305e06355bb463f8b1c43474f08fe9e5fffd9a4197e7`，Publish receipt `5a57a85b91e911f53b137c2e464f3c6a83616c107814b688858b0a41e953bf26`；发布后 SQL SHA-256 为 `19804a820cb1a6dbd17e6b2fb7dde4747ae722df911fc6f5704c0b910bbf5fc6`。
- 两个模板均使用五组连续 CASE（每组 34 条）+ `UNION ALL` + `min_by(channel, rule_group)`，并用覆盖全部规则字段的 NULL 安全、长度前缀 `mapping_key` 左连接回源行；六组方案已知为 132 stages、超过 130 上限，因此没有采用。该结构只降低编译字节码和重复规则展开，不改变 0805 first-match 语义、fallback `其他未知流量`、原始粒度或重复源行。
- 发布后真实查询验收：`9002` query `1535311064` 返回 `success_with_rows`、122 列，约 109.578 秒；`8882` query `1535349113` 返回 `success_with_rows`、22 列，约 33.656 秒。两次均以 Result API 的 HTTP 200、error code 0 和字段元数据为成功证据；UI 结果面板缺失不改变查询成功判定。
- 将线上回读 SQL 写入稳定入口 `resources/raw_sql/template_query_market_wide.sql` 和 `resources/raw_sql/template_query_market_multi_subject_order_user.sql`，并新增 `knowledge/sql_patterns/market_template_channel_case_bytecode_optimization.md`，记录规则审计、性能结构、参数约束、准确性和发布验收门禁。

## 2026-08-07 市场顾问模板 raw SQL stable canonical 清理与保存逻辑治理

- 逐个只读回读线上 `published` 模板并按模板 ID/名称核对 SQL SHA-256：保留 11 个仍有效模板的线上最新版，统一写入无日期 stable canonical 文件；7689、7808、8006、8101 和 8878 使用线上回读内容覆盖本地过期候选，9002/8882/5962/6529/8735/8866 与线上哈希一致。
- 清理 `template_query_market_*` 的日期副本和 8796/8797/8801 三个当前模板列表已不存在的旧代码；历史验证记录保留在文字层面，但不再提供旧 SQL 文件或路由入口。唯一版本审计确认 `duplicate_template_versions=[]`、`legacy_versioned_template_files=[]`。
- operator 新增 `sync-template-sql`：仅接受 `published` 线上回读，绑定精确模板 ID/名称、稳定路径和 reviewed plan SHA-256；原位覆盖 stable 文件、删除同逻辑日期副本，计划/回执只保留哈希和路径，不留存旧 SQL 文本；`fetch-template-sql` 直接写入 Skill 路径将被阻断。

## 2026-08-08 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2054, 2132, 2253, 2293, 2310, 2344, 2345, 2349, 2353, 2421, 2423, 2424, 2461, 2533, 2623, 2632, 2634, 2643, 2644, 2683, 2688, 2727, 2751, 2774, 2809, 2812, 2836, 2842, 2883, 2885, 2886, 2890, 2978, 3039`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-08-08 模板取数 stable canonical SQL 同步（模板 7689）

- 线上 `published` 模板 `业财用户出单明细`（id `7689`）回读 SQL SHA-256 为 `81c24d5a21dd747807e3641f2edd882693cd6cec50a60fb6a60f91a0f4e4394d`，只保留稳定入口 `resources/raw_sql/template_query_market_finance_order_detail.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-08-08 模板取数 stable canonical SQL 同步（模板 7808）

- 线上 `published` 模板 `市场运营专用_多维全链路分析`（id `7808`）回读 SQL SHA-256 为 `4f10fa2f7d76db7e3dd49aee115f78b539f19e69e82d04431c4bdbb769c5bf01`，只保留稳定入口 `resources/raw_sql/template_query_market_wide_analysis.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-08-08 模板取数 stable canonical SQL 同步（模板 8735）

- 线上 `published` 模板 `馒头_订单明细_支付时间`（id `8735`）回读 SQL SHA-256 为 `8c98bc59e61535395be51a77dd78b6a5637ec29ce56fba7a7e32a7104c13fc48`，只保留稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_pay_time.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-08-08 模板取数 stable canonical SQL 同步（模板 8882）

- 线上 `published` 模板 `AI分析市场顾问部多科用户成单数据`（id `8882`）回读 SQL SHA-256 为 `0a410a877c5895dae41f3bd46241a6fe003f2a20d7c2bf77f0e72fa87aa811ff`，只保留稳定入口 `resources/raw_sql/template_query_market_multi_subject_order_user.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-08-08 模板取数 stable canonical SQL 同步（模板 8948）

- 线上 `published` 模板 `馒头_订单明细_流水时间`（id `8948`）回读 SQL SHA-256 为 `79e98bd31a718e383adb97b238abd1b9527a1f5a4282b26aa8d136172694c84a`，只保留稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_trade_time.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-08-08 模板取数 stable canonical SQL 同步（模板 9002）

- 线上 `published` 模板 `AI分析市场顾问部_宽表`（id `9002`）回读 SQL SHA-256 为 `71274379824c29b4216041b0841a3696a41525589d80075fd3ca536941356138`，只保留稳定入口 `resources/raw_sql/template_query_market_wide.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-08-08 市场顾问 0808 渠道归因、0815 暑期期次与当前模板路由收口

- 从 `C:\Users\Ludim\Desktop\新建 文本文档.txt` 读取 0808 渠道规则，来源文件 SHA-256 为 `654eddfdf3bf0e4d334f0b1e976cb664dc9bc7ee6c0829603a4e3525bd2c6761`。与 0805 逐分支审计确认新增 15、删除 10、160 个公共分支顺序不变、同条件输出变化 0；当前共享 CASE 为 175 个 `WHEN`、118 个去重渠道值，CASE 文本 SHA-256 `136accb16cf81580f2a2f97198a91225c174a5ee01b27ca6b9327ceac45df7e5`，唯一当前入口为 `resources/raw_sql/market_channel_case_when_0808.sql`。
- 27 个完整 CASE 初始数据中心目标中，25 个仍在线模型均完成预览、保存、SQL 哈希回读和新 `SUCCESS`；远端已删除的 `3153/3202` 已从 current binding 与 canonical SQL 退役。定向退款覆盖继续只保留在已确认模型内，没有错误提升为共享模板规则。
- 新增 `20260815期=2026-08-13..2026-08-18`，`2026-08-19` 起恢复正常周五期次，首个正常期次为 `20260821期`。30 个当前数据中心模型完成 65 处既有 0808 映射核对和 65 处 0815 映射新增，全部完成哈希回读及保存后的新 `SUCCESS`；`2885` 最终以运行 `163307503`（18:07:02 开始、12 秒）补齐 30/30。
- 当前有效渠道模板只维护 `7689, 7808, 8735, 8882, 8948, 9002`；两个馒头模板永久纳入 `market_consultant` 域。六个模板均按原 ID 更新/发布、线上哈希回读并实际查询成功：`7689->386621/11057`、`7808->386596/9623`、`8735->386603/141`、`8882->386604/102`、`8948->386605/243`、`9002->386622/540`。原模板身份和已有申请/权限关系保持不变。
- 超长模板不删除规则：`8882/9002` 及两个馒头模板按连续 5×35 CASE、`UNION ALL`、`min_by(rule_group)` 保持 first-match，使用长度前缀无碰撞键回连；期次/日期过滤下推并去除重复源扫描。数据中心继续使用完整有序 CASE，只做已验证的分区、投影、去重源和无用 CTE/JOIN 优化。
- 远端已删除模板 `5962, 6529, 8006, 8101` 不恢复、不再同步；其四份 stable raw SQL 及所有 current route 已删除，历史事件只留在 changelog。operator 的 `sync-template-sql` 改为按模板 ID 读取详情，并在 fetch 与 hash-bound plan 两层拒绝 `isDel=1`，防止逻辑删除模板因 `status=2` 被重新写回。
- 当前模板 stable SQL、数据中心 canonical、共享 CASE、期次文档、模板清单与路由均已同步；随后重建反向索引/共享 catalog，并执行版本审计、市场域 integrity、operator 测试和完整 Text2SQL 验证。

## 2026-08-08 18:46:49

- 通过 `usql-web-query-operator/scripts/read_dashboard.py profile-all --write-knowledge --confirm-skill-maintenance` 扫描 `市场顾问数据` 文件夹，并将原始 `profile.json` 写入本地 runtime 目录。
- 刷新 `knowledge/dashboard_web_profiles/README.md`，当前索引 15 个看板快照。
- 本次 profile 结果：成功 15 个，失败 0 个。

## 2026-08-13 数据地图字段补充

- 使用数据地图 `tableV2/searchTableList`、`normalColumns`、`partitionColumns` 和 `getDdl` 接口刷新物理表字段信息。
- 覆盖 `knowledge/tables` 中 3 张物理表文档；追加 42 个数据地图字段，回填类型 0 处、字段说明 0 处。
- 复扫结果为字段缺口 0、类型占位 0、说明占位 0。
- 未覆盖 `temp_table.*` 临时表文档；临时表字段仍以本地 Excel、SQL 使用场景和人工维护规则为准。

## 2026-08-13 市场顾问两张获批表 Join、唯一性与 1:N 探查

- 为 `gaotu_hl.ods_mkt_h_channel_group_df` 补齐 Data Map 字段文档，并记录其 `dt`、`department_name='all'`、`channel` 约束。
- 确认 `gaotu_hl.dim_mkt_h_period_map_df` 与 `bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df` 的 Join key 为 `concat(group_period_year, group_period_term) + period_mapping_second_level_department_name` 对 `source_period_name + department`；禁止使用 verbose 的 `group_period_name` 或不稳定的 `period_name`。
- `dt='20260812'` 期次映射联合键 845/845 唯一；市场顾问部宽表 `dt='20260813', hour='11'` 1,587,881 行 Join 后行数不变，市场部子集 210,630 行、29 个键全部命中。
- 确认渠道组安全 Join path 为“0808 CASE 派生 `channel_map` → `ods.channel`”，不得把渠道组表直接 Join 到宽表 `channel_name_1/2/3`。渠道组快照 143/143 唯一；五段式完整 175 分支 bounded 探针 50,000 个物理字段组合中命中 49,765 行，渠道组侧最大匹配数为 1。
- 完整 CASE 单体探针 Query `1545581106` 触发平台编译器限制，未作为业务结论；拆分探针 Query `1545605539` 成功。同步更新表文档、表索引、Join 关系、常用 Join key 和宽表注意事项。

## 2026-08-13 市销线索渠道维表替换可行性门禁

- 权限开通后确认 `gaotu_hl.dim_mkt_h_lead_channel_df` 最新分区为 `20260812`；该分区 3,305,571 行且 `lead_id` 3,305,571 个、空值 0，单分区按 `lead_id` Join 不会由维表侧放大。
- 对 `bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df` 的 `20260813/hour=13` 市场顾问范围做覆盖探针：1,497,182 个去重线索仅命中 364,326 个，覆盖率 24.3341%。
- `20260815期` 未命中 265 个线索，并实际承载 251 个线索量、227 个有效线索量；替换会改变业务指标，未通过上线前守恒门禁。
- 两条 Data Center 专属退款复用规则在最新快照中均无精确命中样本，无法证明维表已吸收；超长共享 CASE 的值级探针也未产出成功结果。
- 因覆盖、指标守恒和专属规则等价均未全部通过，未生成生产替换计划，未执行任何 Data Center Apply/刷新或模板 Apply/Publish。更新线索渠道维表文档、表索引、Join key 和 Join 风险结论，明确禁止当前批量替换。

## 2026-08-13 非 lead_id 渠道 Join 可行性探查

- 验证 `gaotu_hl.dim_mkt_h_lead_channel_df` 的来源期、统计期、部门、归一年级组合不能函数决定 `channel_map`：最细组合仍有 760/1,136 个多渠道键，单键最多 43 个渠道，97.7151% 的维表记录位于歧义键。
- 用宽表最接近字段回连时，仅 233/1,587,930 行落入唯一渠道键；直接连接原始维表理论会放大到 1,844,968,031 行。规则名、流量池和 15 字段签名也未形成可全量迁移的稳定映射。
- 数据地图新增确认 `gaotu_hl.ods_mkt_h_channel_rule_df` 与 `da.app_dim_jp_channel_case_version_df` 字段；两表均保存整段 `channel_case_when` 文本，不是逐规则明细。进一步关键词搜索未发现 H 业务线关系化规则条件表。
- `gaotu_hl.ods_mkt_h_channel_rule_df` 的 Presto 数据探针仍被查询权限门禁阻断；仅记录 Data Map 字段/DDL，不虚构分区、唯一性或覆盖结论。
- 当前没有可安全上线的非 `lead_id` Join。上游需直接产出 `channel_map`，或提供双方共享的稳定 `rule_code` 和版本化关系规则表后，才能重新进入全量等价与生产改造门禁。

## 2026-09-06 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2054, 2132, 2253, 2293, 2310, 2344, 2345, 2461, 2533, 2623, 2683, 2688, 2751, 2774, 2809, 2812, 2836, 2842, 2883, 2885, 2886, 2890, 3039`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-09-06 模板取数 stable canonical SQL 同步（模板 7689）

- 线上 `published` 模板 `业财用户出单明细`（id `7689`）回读 SQL SHA-256 为 `0c675a3a3636aefea157856a071873b128454883313db764915e46c2e96e5c8a`，只保留稳定入口 `resources/raw_sql/template_query_market_finance_order_detail.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-09-06 模板取数 stable canonical SQL 同步（模板 7808）

- 线上 `published` 模板 `市场运营专用_多维全链路分析`（id `7808`）回读 SQL SHA-256 为 `0630782e751a18bbe8728e19deec53cd935d5b50cd70ae4b4673b1004f5f9546`，只保留稳定入口 `resources/raw_sql/template_query_market_wide_analysis.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-09-06 模板取数 stable canonical SQL 同步（模板 8735）

- 线上 `published` 模板 `馒头_订单明细_支付时间`（id `8735`）回读 SQL SHA-256 为 `2129a0192897d6f72cdd20236b5fb19e49dd540b25053660a3d280e4b6cb9849`，只保留稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_pay_time.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-09-06 模板取数 stable canonical SQL 同步（模板 8882）

- 线上 `published` 模板 `AI分析市场顾问部多科用户成单数据`（id `8882`）回读 SQL SHA-256 为 `342b3621923098fdbf543478272be431388618df3dff3f11217eba1e63e21a6d`，只保留稳定入口 `resources/raw_sql/template_query_market_multi_subject_order_user.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-09-06 模板取数 stable canonical SQL 同步（模板 8948）

- 线上 `published` 模板 `馒头_订单明细_流水时间`（id `8948`）回读 SQL SHA-256 为 `1c68c5845d32354c278efaf9c377feb86dfa77300f6f59a9e0afa5c264c933a0`，只保留稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_trade_time.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-09-06 模板取数 stable canonical SQL 同步（模板 9002）

- 线上 `published` 模板 `AI分析市场顾问部_宽表`（id `9002`）回读 SQL SHA-256 为 `a600d63ea627446b85aa3387ec6bc3214599d381971cc300223edfa4c42ee23b`，只保留稳定入口 `resources/raw_sql/template_query_market_wide.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-09-06 市场顾问 0904 渠道归因全量更新

- 从飞书多维表格 `市场顾问部0904最新`（记录 `recvshnqnG0Jl2`）读取最新规则；与 0808 逐分支审计为新增 12、删除或替换 4、公共 171 且公共规则发生顺序调整。当前共享 CASE 为 183 个 `WHEN`、127 个去重渠道值，唯一最新入口为 `resources/raw_sql/market_channel_case_when_0904.sql`，文件 SHA-256 `8df7e7b422c52ca3a9987588c8804f2c330ec3dc2a0b2f9989c98501d3f942a7`。
- 23 个渠道消费者 Data Center 数据集 `2054, 2132, 2253, 2293, 2310, 2344, 2345, 2461, 2533, 2623, 2683, 2688, 2751, 2774, 2809, 2812, 2836, 2842, 2883, 2885, 2886, 2890, 3039` 均完成预览、完整 SQL 保存与回读，并取得新的 `SUCCESS`。重新配置的 `2812/2886/2890` 最新运行分别为 `169247943/169247946/169247954`。
- 六个永久模板保持原 ID 原位更新和独立发布，既有申请关系与权限主体不变；发布后真实查询全部成功：`7689->397410/0行/28秒`、`7808->397411/351行/60秒`、`8735->397412/20行/95秒`、`8882->397413/79行/21秒`、`8948->397414/264行/63秒`、`9002->397415/270行/131秒`。
- 超长模板完整保留 183 条 first-match 规则，按 `37/37/37/36/36` 连续分组，通过 `UNION ALL + min_by(rule_group)` 降低 Presto 字节码/stage 与 504 风险；`AI分析市场顾问部_宽表` 保留 28 字段紧凑别名、无碰撞键和原 fallback，没有进行不完整片段替换。
- 23 份 Data Center canonical SQL 与 6 份模板 stable canonical SQL 已经由 operator 的 Hash-bound dry-run/write 流程同步到本 Skill；随后重建反向索引和共享 catalog，并执行市场域 integrity、完整 Text2SQL 栈、UTF-8 与 Git 检查。

## 2026-09-10 0904 渠道 CASE first-match 修复

- 修复 0904 渠道映射中 5 条“河南进校/集团私域”宽规则提前截获 8 条“进校私域合作”细分候选的问题；保留 183 个 `WHEN` 与 127 个输出，仅给冲突宽规则增加显式排除。
- 全量覆盖 23 个生产 Data Center、6 个原 ID 永久模板和天宫2 `market2lark.py`；模板完成发布与真实查询，天宫 V7 即时执行实例 `169905915` 为 `SUCCESS`，每 4 小时周期配置未改。
- 在 `resources/raw_sql/market_channel_case_when_0904.sql` 文件头和渠道映射知识中固化异常与防回归约束：后续更新必须检查 first-match 相对顺序、宽/细规则重叠及代表性 lead 逐条归因，不能只校验分支数量。
- 20260911 线索量差异复核：9560/9847/9841 分别来自 `20260908/20`、`20260909/09`、`20260909/08` 三个源小时快照；281 是 134 名顾问正负变化净额（+465、-184），不是负责人映射缺失。按生产组织回退规则，负责人为空且有效线索大于 0 的记录为 0。

## 2026-09-10 模板取数 stable canonical SQL 同步（模板 7689）

- 线上 `published` 模板 `业财用户出单明细`（id `7689`）回读 SQL SHA-256 为 `e124245f589414bdc99e36fe287f8b20d95738691c0fd869dd1b85515baf7407`，只保留稳定入口 `resources/raw_sql/template_query_market_finance_order_detail.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-09-10 模板取数 stable canonical SQL 同步（模板 7808）

- 线上 `published` 模板 `市场运营专用_多维全链路分析`（id `7808`）回读 SQL SHA-256 为 `d6692d4531099c63836668d4ea43b245076a52ae2249723e99105455aca1a089`，只保留稳定入口 `resources/raw_sql/template_query_market_wide_analysis.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-09-10 模板取数 stable canonical SQL 同步（模板 8735）

- 线上 `published` 模板 `馒头_订单明细_支付时间`（id `8735`）回读 SQL SHA-256 为 `f9d30fd3a89f02cf5207af225c020b403c52f38485ecaa02e5f9b0498ba4ee4a`，只保留稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_pay_time.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-09-10 模板取数 stable canonical SQL 同步（模板 8882）

- 线上 `published` 模板 `AI分析市场顾问部多科用户成单数据`（id `8882`）回读 SQL SHA-256 为 `7977320aeb6b522608ed8b7a2b9ce751ca27b1cbf61b8916368a3db622d0b3ec`，只保留稳定入口 `resources/raw_sql/template_query_market_multi_subject_order_user.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-09-10 模板取数 stable canonical SQL 同步（模板 8948）

- 线上 `published` 模板 `馒头_订单明细_流水时间`（id `8948`）回读 SQL SHA-256 为 `ec8d40c6d5e2359ff85aefbec27bfef55fb5d05731a6bc0d4eb5b6a4c08bb918`，只保留稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_trade_time.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-09-10 模板取数 stable canonical SQL 同步（模板 9002）

- 线上 `published` 模板 `AI分析市场顾问部_宽表`（id `9002`）回读 SQL SHA-256 为 `40d1068f98e8dacd5001f44511b8931773807e851fa250d54846340d5afc0835`，只保留稳定入口 `resources/raw_sql/template_query_market_wide.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-09-11 抖音私信有效线索口径修复与端到端验收

- 根因不是 0904 渠道 CASE 的 first-match 顺序，而是渠道 CASE 与有效指标 CASE 的目标集合不一致：渠道已按 `source_manager_name = '韩正卿'` 归为“抖音私信”，指标层却额外要求 `channel_name_1 = '市场私域'`；实际目标记录为 `信息流/今日头条`，因此错误回退到普通 `lead_count` / `valid_lead_count` 并在看板显示 0。修复为同一源谓词下退前取 `merge_assign_lead_count`、退后取 `merge_valid_lead_count`。
- 生产门禁 Query `1584564188` 验证 20260911 期目标源行 149、去重 lead 11978/总源行 11981、目标退前/退后 `142/142`、7 条 merge 双零保持无效；非目标渠道退前/退后差异均为 0，订单 48、收入 14146990 不变。四个目标 SQL 未新增 join。
- 四个 Data Center 数据集完成 SQL Hash 回读、立即抽取和新 `SUCCESS`：外呼 2054 `8dc877655394f6a010e411d300b487961718193286bf4b54356ed22a0e16b80c` / `170112794`，到课 2132 `63cf535ad08c2b288b64febc4ac80f53af37a09c54b82133698af7cc4f74e5cb` / `170112796`，转化 2253 `ae879f4e0e29ebccdb5c271ac752a1ff14d87e1ffb9e1afd3d202336afd34808` / `170112799`，运营侧个人 2293 `2a5071a3214848695de469e088da681b6637c93ac4dbac737b230a07ad8d4698` / `170112811`。
- 运营侧看板以明确请求态过滤 `20260911期 + 抖音私信` 验收：分团队转化组件 `unit_3788931121683902464` 退前/退后 `142/142`；专用组件 `unit_3889082426239688709` 退前/退后 `142/142`，最新查询任务 `1584600558,1584600556`。公共期次下拉未预取 20260911 期，官方截图命令仍不能选中该期次；该前端筛选可用性问题不影响组件数值回读结论。
- 天宫2 `market2lark` V9 已保存、提交、发布为版本 `205398`，完整源码 Hash `ae78c13a392253528ea073f332019b270f8d9a38b8f84d183833ffddbd039d4d`，规范化查询 Hash `bbb08d9ab16126d7ac6b4f8bb71d08bf304ef85c232a50c2d2b84ffed865f6cb`；唯一手工执行 `170112837` 为 `SUCCESS`，`triggerSuccessor=false`。周期配置 `53831 / 4h` 未改，17:00 后由既有周期自然产生新实例 `170118934`。
- 飞书 Base `市场顾问部_全渠道线索播报` 表 `tbljWRvaqKTdrCx4` 对同一 V9 快照完成独立全量回读：过滤 `20260911期 + 抖音私信` 得 215 条、`has_more=false`，与任务快照渠道计数一致；退前/退后 `207/207`，8 条双零，记录键与 record_id 重复均为 0。Base 明细范围比看板数据集更宽，因此 `207/207` 不要求等于看板的 `142/142`；两条消费链路均按各自范围恢复且未见 1:N 放大。
- 在 0904 CASE 文件头、渠道映射模式与指标契约中固化防回归要求：渠道和指标必须共享目标集合，同时检查退前、退后及加微/外呼/到课派生指标；平台 `SUCCESS` 之后仍须按明确期次和渠道回读看板及承接 Base。

## 2026-09-17 数据地图字段补充

- 使用数据地图 `tableV2/searchTableList`、`normalColumns`、`partitionColumns` 和 `getDdl` 接口刷新物理表字段信息。
- 覆盖 `knowledge/tables` 中 3 张物理表文档；追加 48 个数据地图字段，回填类型 0 处、字段说明 0 处。
- 复扫结果为字段缺口 0、类型占位 0、说明占位 0。
- 未覆盖 `temp_table.*` 临时表文档；临时表字段仍以本地 Excel、SQL 使用场景和人工维护规则为准。

## 2026-09-17 17:10:41 AI 通话三表探查

- 新增 ASR、通话记录、AI 通话分析结果三张表文档和 `knowledge/joins/ai_call_asr_relationship.md`；字段与类型来自天工数据地图，探查聚合来自 `20260915` 分区的 Query `1591080868`、`1591083960`、`1591084542`、`1591086950`。
- 依用户提供的预期 SQL 核验 `dt + call_id` 和 `call_url = origin_file_url` 两条候选关联。88 条非市场专属诊断通话中，AI 结果没有多匹配，ASR 有 3 条多匹配，直接连接使样本通话时长从 7,887 秒放大到 9,484 秒；ASR 去重规则及市场顾问范围内覆盖仍待确认，不升级为 confirmed contract。
- 表结构同步的本域反向索引已生成；共享 catalog 构建被青橙域已有文档的 source Hash 失效阻断。未修改青橙知识，后续以本域完整性与离线解析检查补充验证；共享 catalog 仍待青橙域单独维护后重建。

## 2026-09-17 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2054, 2132, 2253, 2293`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。
- 本轮精确回读 6 个模型；`2344/2812` 的 SQL 已与远端一致，仅校正 current-model 登记。上述 4 份 SQL 只同步远端当前版本到本地 Skill，未修改远端数据集或触发抽数。
- 先前 AI 通话探查记录中的共享 catalog 阻断已由独立的青橙 source Hash 与生成索引维护解除；本域和完整栈验证均已通过。

## 2026-09-19 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2054, 2132, 2253, 2293, 2310, 2344, 2345, 2461, 2623, 2683, 2688, 2751, 2774, 2809, 2812, 2836, 2842, 2883, 2885, 2886, 2890, 3039`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-09-19 模板取数 stable canonical SQL 同步（模板 7689）

- 线上 `published` 模板 `业财用户出单明细`（id `7689`）回读 SQL SHA-256 为 `f8171688d4a74f4827648772eb04a5f723e1503763e7b9e4452b5781566eaff7`，只保留稳定入口 `resources/raw_sql/template_query_market_finance_order_detail.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-09-19 模板取数 stable canonical SQL 同步（模板 7808）

- 线上 `published` 模板 `市场运营专用_多维全链路分析`（id `7808`）回读 SQL SHA-256 为 `db109cf07779b300fb1dd8791beef2d1120478c15a53288f3d8c7908471fc8fb`，只保留稳定入口 `resources/raw_sql/template_query_market_wide_analysis.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-09-19 模板取数 stable canonical SQL 同步（模板 8735）

- 线上 `published` 模板 `馒头_订单明细_支付时间`（id `8735`）回读 SQL SHA-256 为 `8e580b5411d6b93a9cc547aace3d62b22caeba73fa9490f03267c20e22cbf0b5`，只保留稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_pay_time.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-09-19 模板取数 stable canonical SQL 同步（模板 8882）

- 线上 `published` 模板 `AI分析市场顾问部多科用户成单数据`（id `8882`）回读 SQL SHA-256 为 `a02eb572d77d8d971b5256bb01a24c81a3d78ae4f32da7fc119ed5b9bd45ef31`，只保留稳定入口 `resources/raw_sql/template_query_market_multi_subject_order_user.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-09-19 模板取数 stable canonical SQL 同步（模板 8948）

- 线上 `published` 模板 `馒头_订单明细_流水时间`（id `8948`）回读 SQL SHA-256 为 `be99aa368462212436947ed20df0962509e0b75f1650012a4cc3a5d01ae94643`，只保留稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_trade_time.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-09-19 模板取数 stable canonical SQL 同步（模板 9002）

- 线上 `published` 模板 `AI分析市场顾问部_宽表`（id `9002`）回读 SQL SHA-256 为 `be3da6a346ca64f90128c79b24053073d99d4847062821a03bcf6f765330adf2`，只保留稳定入口 `resources/raw_sql/template_query_market_wide.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-09-19 市场顾问部 0918 渠道归因全链路同步

- 从飞书多维表格 `20260918期`（记录 `recvtOopW7sPfH`）读取规则，以 0918 顺序融合线上消费者差异：canonical CASE 为 179 个分支、123 个结构化去重输出，文件 SHA-256 `db88ab003aa18607f205a07663305fa05bc67dac415089aac3c62050691a884f`；新增 `喻新娇` 到本地化市场，删除河南进校、小写 app、微信私域直映射和七池平台自播曹忆 4 条规则，并保留 3 条宽规则对后续 8 条进校私域细分候选的排除保护。
- 当前 22 个 Data Center 完整 CASE 消费者全部完成保存哈希回读及新 `SUCCESS`；模型 `2533` 已远端删除并从 current binding 退役，未重建。模型 `2885` 触发后延迟建单，最终运行 `171482346` 成功。全部当前调度已启用、未过期，因此无需三个月续期。
- 模板 `7689/7808/8735/8882/8948/9002` 保留原 ID 原位发布，发布 SQL 哈希与计划一致；发布后真实查询 `401698/401699/401700/401701/401702/401706` 分别返回 `10126/8606/77/155/110/586` 行并全部成功。原申请与权限关系保持不变，无需重新申请；9002 使用 28 字段无碰撞键及 36/36/36/36/35 分组结构，142 秒成功，未出现 504。
- 线上回读 SQL 已同步至 22 个 Data Center、6 个模板 stable canonical 文件及最新共享入口 `resources/raw_sql/market_channel_case_when_0918.sql`；远端已删除资源不恢复，无关历史模型 `2978` 保持不变。

## 2026-09-24 数据地图字段补充

- 使用数据地图 `tableV2/searchTableList`、`normalColumns`、`partitionColumns` 和 `getDdl` 接口刷新物理表字段信息。
- 覆盖 `knowledge/tables` 中 1 张物理表文档；追加 81 个数据地图字段，回填类型 0 处、字段说明 0 处。
- 复扫结果为字段缺口 0、类型占位 0、说明占位 0。
- 未覆盖 `temp_table.*` 临时表文档；临时表字段仍以本地 Excel、SQL 使用场景和人工维护规则为准。

## 2026-09-24 订单交易表与 GMV Communication 关系探查

- 新增 `finance_dw.app_finance_order_income_refund_info_df` 数据地图字段文档，并明确本任务“业财表”为 `bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df`。
- USQL Query ID `1599192970` 验证 `user_number + email_prefix` 对 `user_id + employee_email_prefix` 命中 83/85 个键、覆盖 604/614 条流水，但直接 Join 放大为 1,839 行（3.0447 倍），禁止明细金额直连。
- Query ID `1599194950` 证明 GMV 表不存在 `section_assign_employee_email_prefix`；同步记录 `flow_order_number` 仅为引流课订单号，不能关联正价交易订单号。

## 2026-09-24 DWS 订单流水与 MBR 双事实口径确认

- 新增 bdg_ba.dws_crm_order_income_refund_period_detail_hf 表文档和索引：数据地图表 ID 36724，订单 + 交易时间 + 收退款类型粒度，dt/hour 全量快照。
- 市场 MBR 订单流水由 DWS 正价课与 GMV Communication 促销课分别生成后 UNION ALL；禁止金额事实明细直连。
- Query ID 1599327539 完成 8 月模板复核：70 行 × 36 列、五项汇总一致；一笔 GMV 退款时间相对历史模板漂移 54 秒，Query ID 1599324316 已证明当前源记录唯一。
- 完整周期任务 ID 1599331293 返回 2,708 行，临时模板已下线并删除；运行结果未作为业务数据写入知识库。

## 2026-09-25 模板取数 stable canonical SQL 同步（模板 7808）

- 线上 `published` 模板 `市场运营专用_多维全链路分析`（id `7808`）回读 SQL SHA-256 为 `37769e3b07dfff595de8c1cec88ee44493cb981747c962020c8aba1f74432b25`，只保留稳定入口 `resources/raw_sql/template_query_market_wide_analysis.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-09-25 模板取数 stable canonical SQL 同步（模板 8735）

- 线上 `published` 模板 `馒头_订单明细_支付时间`（id `8735`）回读 SQL SHA-256 为 `b180f3a49a793ffaa7d0f98925158ea6e1f869a52ce455e72755b5a7f05499a1`，只保留稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_pay_time.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-09-25 模板取数 stable canonical SQL 同步（模板 8866）

- 线上 `published` 模板 `AI分析市场顾问部分周期转化数据`（id `8866`）回读 SQL SHA-256 为 `6a14d38bc36fd7bce00a4dbb26673630cd11ac8ce4d6ed76944739243e524291`，只保留稳定入口 `resources/raw_sql/template_query_market_period_conversion.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-09-25 模板取数 stable canonical SQL 同步（模板 8882）

- 线上 `published` 模板 `AI分析市场顾问部多科用户成单数据`（id `8882`）回读 SQL SHA-256 为 `20633753ee6e1930d1431ad4fffa9573f1ee629c4614e3735917ef8e49c1dee6`，只保留稳定入口 `resources/raw_sql/template_query_market_multi_subject_order_user.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-09-25 模板取数 stable canonical SQL 同步（模板 8948）

- 线上 `published` 模板 `馒头_订单明细_流水时间`（id `8948`）回读 SQL SHA-256 为 `2455410757c1871e926e4685da070378b49e18eb1e53f872985528a960e14a3d`，只保留稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_trade_time.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-09-29 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2054, 2132, 2253, 2293, 2310, 2344, 2345, 2349, 2350, 2353, 2421, 2423, 2424, 2461, 2623, 2632, 2634, 2643, 2644, 2683, 2688, 2727, 2742, 2751, 2774, 2809, 2812, 2836, 2842, 2883, 2885, 2886, 2890, 3039`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-10-01 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2054, 2132, 2253, 2293, 2310, 2344, 2345, 2349, 2350, 2353, 2423, 2424, 2461, 2623, 2634, 2683, 2688, 2751, 2774, 2809, 2812, 2836, 2842, 2883, 2885, 2886, 2890, 3039`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-10-01 0925 渠道映射 CASE 全量融合与生产联动

- 以 Bitable `20260925期` 规则为共同主序，与 0918 线上消费者差异融合；canonical CASE 为 183 个分支、129 个去重输出。保留 3 条历史 `集团私域` 排除保护，修正负责人名称，并按规则删除/新增渠道；5 个专用 CASE 在无专属归类时保留 0925 原标签。
- 更新市场顾问部全部 28 个 Data Center SQL 消费者与 7 个既有 published 模板；过期调度检查均在近三个月范围内，无需续期，也未重新申请已授权模板。
- 模板发布后取数均成功：7689/Query405860（9145 行，37 秒）、7808/405862（8800 行，201 秒）、8735/405863（172 行，128 秒）、8866/405859 与 405867（8130/8128 行，15/18 秒）、8882/405864（130 行，36 秒）、8948/405865（236 行，84 秒）、9002/405866（513 行，182 秒）。两份大 CASE 用 37/37/37/36/36 连续分组并以 `min_by` 保序，未出现 504。
- `market2lark` V22（版本 `207461`、执行文件 `832776`、源码 SHA-256 `828873a2a0287ca28ad339742d457cddc004b2bddc28cd9046bb3439f57554bb`）发布后手动执行 `173741335` 成功；随后 01:00 和 09:00 的 `SCHEDULE` 执行 `173748173`、`173806554` 均成功。日志标记 `0925`，45 字段，未识别渠道 0、组织未匹配 0，并通过 Base 全量回读；最新 09:00 快照为 5845 行、20261002期与 20261009期、29 个渠道。
- 九个市场顾问部本地群配置和 `market2lark` release 已同步到版本 `207461`/执行文件 `832776`/渠道映射 `0925`；按验收要求，release 绑定 01:00 成功定时执行 `173748173`（`2026-10-01T01:00:30+08:00`）。09:00 执行 `173806554` 作为最新 Base 数据的抽数及 no-send 预检依据。所有九份有效 `--show-config` 回读一致，未发送群消息。
- Data Center 本地知识同步覆盖 36 个数据集，其中 28 个 canonical SQL 更新；唯一版本审计、市场 Skill integrity、语义评测和完整 Text2SQL 栈通过。历史 0918 CASE 副本移出 `resources/raw_sql`，SHA-256 保持不变并归档于 runtime history，避免两个版本同时被识别为当前 canonical CASE。

## 2026-10-03 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2054, 2424, 2634`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-10-03 模板取数 stable canonical SQL 同步（模板 7689）

- 线上 `published` 模板 `业财用户出单明细`（id `7689`）回读 SQL SHA-256 为 `920c0b74323571c02ddd215f97c2c62a7a854058812d96952c980062cd6a6b13`，只保留稳定入口 `resources/raw_sql/template_query_market_finance_order_detail.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-03 模板取数 stable canonical SQL 同步（模板 7808）

- 线上 `published` 模板 `市场运营专用_多维全链路分析`（id `7808`）回读 SQL SHA-256 为 `bdcd65850678a9f44e37a36697b6fd560800ab2a6dfac9d24849f6d26e90c7e4`，只保留稳定入口 `resources/raw_sql/template_query_market_wide_analysis.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-03 模板取数 stable canonical SQL 同步（模板 8735）

- 线上 `published` 模板 `馒头_订单明细_支付时间`（id `8735`）回读 SQL SHA-256 为 `cdadd1beaf593631fa74341b58df298f9dcc114360785c271beedcdd006809f0`，只保留稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_pay_time.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-03 模板取数 stable canonical SQL 同步（模板 8866）

- 线上 `published` 模板 `AI分析市场顾问部分周期转化数据`（id `8866`）回读 SQL SHA-256 为 `9714cd4b2f22a1c02cff6e859c4da9b1ddfbe50aace021ded5fe69df38fad1e0`，只保留稳定入口 `resources/raw_sql/template_query_market_period_conversion.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-03 模板取数 stable canonical SQL 同步（模板 8882）

- 线上 `published` 模板 `AI分析市场顾问部多科用户成单数据`（id `8882`）回读 SQL SHA-256 为 `c4a66422fccedc99113a9c15bc65dc161ebd2203e2de85e20b338542cccd2d0e`，只保留稳定入口 `resources/raw_sql/template_query_market_multi_subject_order_user.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-03 模板取数 stable canonical SQL 同步（模板 8948）

- 线上 `published` 模板 `馒头_订单明细_流水时间`（id `8948`）回读 SQL SHA-256 为 `fa3fb810f4a542ffb95c98654e18d8190032c7566555b8b5e39a17ffa9d44ba4`，只保留稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_trade_time.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-03 模板取数 stable canonical SQL 同步（模板 9002）

- 线上 `published` 模板 `AI分析市场顾问部_宽表`（id `9002`）回读 SQL SHA-256 为 `274d12a9b47e83d944c7ce5c0cda546e0b7d2f74eb0541dfb0d79edb90137591`，只保留稳定入口 `resources/raw_sql/template_query_market_wide.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-08 12:25:27

- 通过 `usql-web-query-operator/scripts/read_dashboard.py profile-all --write-knowledge --confirm-skill-maintenance` 扫描 `市场顾问数据` 文件夹，并将原始 `profile.json` 写入本地 runtime 目录。
- 刷新 `knowledge/dashboard_web_profiles/README.md`，当前索引 12 个看板快照。
- 本次 profile 结果：成功 12 个，失败 0 个。

## 2026-10-09 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2132, 2253, 2293, 2344, 2345, 2349, 2350, 2353, 2423, 2424, 2461, 2623, 2634, 2683, 2688, 2774, 2812, 3039`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-10-09 模板取数 stable canonical SQL 同步（模板 7689）

- 线上 `published` 模板 `业财用户出单明细`（id `7689`）回读 SQL SHA-256 为 `f5b5a0bc63f21e9e45e7abcffcb4832654a7d8db145842c8fc3f5cb2d093e216`，只保留稳定入口 `resources/raw_sql/template_query_market_finance_order_detail.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-09 模板取数 stable canonical SQL 同步（模板 7808）

- 线上 `published` 模板 `市场运营专用_多维全链路分析`（id `7808`）回读 SQL SHA-256 为 `49b5b9cf4a5bb82afaa5e788650c5ec5ef8fcfc3125d8d98d63cf802bcff4865`，只保留稳定入口 `resources/raw_sql/template_query_market_wide_analysis.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-09 模板取数 stable canonical SQL 同步（模板 8735）

- 线上 `published` 模板 `馒头_订单明细_支付时间`（id `8735`）回读 SQL SHA-256 为 `0cfe5463306277749238d69b1e3ae353c41bf67dc2fabf85c75a655739ea8776`，只保留稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_pay_time.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-09 模板取数 stable canonical SQL 同步（模板 8948）

- 线上 `published` 模板 `馒头_订单明细_流水时间`（id `8948`）回读 SQL SHA-256 为 `80e029e2f733d867512df6976bbf59416e57122bc5eb1d3ddad765bcd41bb1df`，只保留稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_trade_time.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-09 模板取数 stable canonical SQL 同步（模板 8866）

- 线上 `published` 模板 `AI分析市场顾问部分周期转化数据`（id `8866`）回读 SQL SHA-256 为 `b71105d287e16ffa189705d2a5df3bd1f0021fbb86a7aadc99eeef9e7d3848fe`，只保留稳定入口 `resources/raw_sql/template_query_market_period_conversion.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-09 21:42:12 渠道 CASE 1002 融合与生产部分验收

- 从飞书 20261002期 / all 记录 `recvwIc5LGMZ90` 读取完整源 CASE（SHA-256 `721a6bb817df544a182413012db717c6883ca9554e90c65a8c365db2c48af699`），按历史分支/注释/顺序融合 188 条规则；新 canonical `resources/raw_sql/market_channel_case_when_1002.sql` SHA-256 `62959e364212092c93ba4f361ed432b6189e80a7ba4f2c9da45d2d31f5df8b56`，旧 0925 入口退役，更新引用与受影响契约源 Hash，保留 pending 状态。
- AST 重算 WHEN 输出值为 131（含兜底 132）；旧 0925 为 127（含兜底 128），纠正此前输出计数。新增 5 个分支、4 个标签，保留 3 个进校私域合作 first-match 排除条件及实时专用 CASE/退款覆盖。
- 所有生产 SQL 修改均从当次实时完整 SQL immutable baseline 起步，保持已有二级部门条件。原本缺少且被平台要求的目标按用户确认补充市场部，保留三级市场顾问部。
- 18/28 个数据集完成预览、SQL 保存哈希回读与新 SUCCESS，并通过 operator 原子同步 canonical；10 个仍被原一级 OR/NULL 权限校验阻挡，未替换。所有发现调度未过期，没有更改周期。
- 模板 7689/7808/8735/8948/8866 保持原 ID 发布并实际查询成功（407937/407930/407931/407932/407933）；8882/9002 保留原生产范围，权限阻塞未替换。7689 移除重复键/扫描/回连，保持五组 COALESCE first-match 和最终输出，7 秒返回 7,381 行；900 秒失败的旧查询不作为验收。
- market2lark task 47252 发布 V23 / version 207832 / exec_file 835583 / source SHA-256 `e86aa2e02adbd0c02a885c5a457d0e731302d07b93527c5cdea4b901ecd39750`，立即执行 175403906 与自动 SCHEDULE 175410072 都成功，Base 完整回读 7,937 行/45 列。执行适配器初始 period_time 匹配失败的回执保留，后续仅只读定位同一次执行，没有重复触发。9 份本地群推送配置和 release 绑定最新版本，完整日志解析及 --show-config 验证通过；没有发送群消息或更改调度。
- 同步清单明确保留上述权限待办；本轮尚未全部验收。反向索引、catalog、唯一版本审计、integrity 与完整 Text2SQL 栈按治理流程验证，失败则回滚本批本地知识候选。

## 2026-10-09 22:42:39 市场顾问数据集期次映射二级部门范围修正

- 对刚完成渠道更新且原生产未限定期次映射二级部门的六个数据集（2253、2293、2344、2634、2688、3039）重新拉取实时 SQL 基线，按用户明确要求将本次新增的仅市场部条件扩展为精品班学部、市场部、菁英班学部、本地化大班学部、一对一学部。其余 SQL 语义及既有二级部门条件保持原状。
- 六个数据集均经 operator 预览、保存 Hash 回读、立即抽数和新 SUCCESS 验收，canonical 通过 sync-data-center-sql 精确计划同步；同步转化范围文档、confirmed scope、source Hash 和生成索引。
- 截面分配到市场顾问部不等于期次映射学部仅市场部；后续维护需先量化部门范围差额，不能以抽数 SUCCESS 代替口径一致性验收。五部门显式范围未覆盖空值或其他学部。
- 诊断查询、金额结果、上线前后对照和逐数据集回执保留在 runtime；知识库只记录范围和操作边界。

## 2026-10-09 市场顾问 SQL 校验器与临时表目录修复

- 在用户明确授权本地校验维护后，按 Presto AST 查询块分别检查物理表、分区、部门范围、字段和 GROUP BY，修复跨 CTE、窗口函数及重复别名引起的误报；仍拒绝真实缺失分组、借用其他查询块的范围、未知表/字段、三参数 date_add 和数字字符串比较。新增 19 个正反例测试，均通过。
- 根据现有临时表 Registry 和在线 Query `1622218726` 登记 `temp_table.dingxi01_ceshiqudao_pingyou` 的六个生产相关字段，在线类型均为 string；未取得完整 DDL，不推断唯一键或新的指标含义。
- 按用户要求只维护市场顾问文件：市场目录与当时 fetch 的 origin/main 无差异；仅重建市场顾问反向索引和域内生成目录，不重写共享物理目录或青橙文件。
- 2424、2634 的原部门条件保留，不新增二级部门筛选；本地维护不授权剩余数据集 Apply，也不修改临时表数据、参评名单或已保存的生产 SQL。

## 2026-10-10 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2310`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-10-10 10:36:06 一级部门空值范围授权调整与渠道补充验收

- 重新拉取剩余十个数据集的实时生产 SQL，以 1002 的 188 分支渠道规则结合历史注释、顺序和 first-match 保护条件逐项融合；一级 H业务线 OR 空值按用户明确授权改为仅 H业务线，排除一级空值记录。
- 2310、2886 完成预览与保存 Hash 回读，通过 operator 精确计划同步 stable canonical；2310 新抽数 SUCCESS，2886 已保存并回读新 SQL，但尚未取得新抽数 SUCCESS，不计为验收完成。累计 19/28 个渠道消费者通过验收，20/28 个已保存新 SQL。2310 的已有二级六部门保持原状；2886 缺少二级条件，补充此前授权的五部门。
- 其余八个数据集仍被已有二级 IN/OR 空值行权限条件拒绝，未保存替换；二级空值范围未经授权不移除。模板仍 5/7 个通过，本轮未修改 market2lark 或推送配置。
- 修复 operator 对编辑页已知“知道了”错误确认按钮的精确识别，仍只处理错误框，不触碰保存或调度确认；相关回归检查及知识完整栈按变更范围验证。

## 2026-10-10 模板取数 stable canonical SQL 同步（模板 8882）

- 线上 `published` 模板 `AI分析市场顾问部多科用户成单数据`（id `8882`）回读 SQL SHA-256 为 `b24be7c569a4d7e3313c1a97d7529221247388bb0d9d2a4a73c7a58714d1581b`，只保留稳定入口 `resources/raw_sql/template_query_market_multi_subject_order_user.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-10 模板取数 stable canonical SQL 同步（模板 9002）

- 线上 `published` 模板 `AI分析市场顾问部_宽表`（id `9002`）回读 SQL SHA-256 为 `b5441add2c85a4948e7eb77a6438d992701f34bc752bf7c9b3b5235307325fe2`，只保留稳定入口 `resources/raw_sql/template_query_market_wide.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-10 13:48:25 二级空值范围授权调整与剩余渠道验收

- 用户明确授权八个指定数据集移除二级 IN/OR 空值分支，严格保留每份原部门名单；与已有一级 H业务线授权合并。每个候选从当次实时完整生产 SQL 生成，结合 1002 分支、历史注释及 first-match 排除保护融合，结构比对确认其他过滤、公式、关联、粒度、期次和输出未改变。
- 八个新 SQL 全部保存并回读一致，经官方 sync-data-center-sql 精确计划同步；八个均完成预览、保存 Hash 回读及保存后新抽数 `SUCCESS`。2886 保留原轮询失败回执，后续只读证明新执行 175430352 SUCCESS，补足验收。累计 28/28 个数据集完成、28/28 个保存新渠道 SQL。
- 空值排除属于已确认的范围缩小；不声称与原含空值范围等价，不擅自扩充既有二级名单。调度未过期，未修改周期或重复触发失败回执。模板 7/7；8882/9002 也已获单独范围授权，保持原 ID、参数、输出和申请关系原位发布，发布后真实查询均 SUCCESS。market2lark 与本地群推送版本维持原已验收配置。
- 复核 channel_map 契约来源、更新部署证据 Hash，保持 pending_confirmation；反向索引、catalog、领域完整性及完整 Text2SQL 栈在独占锁与可回滚事务中验证。
- 9002 模板本地同步完整输出定位到 AGENTS 隔离测试临时目录清理的 Windows 占用错误，修复测试资源清理为受边界校验的有限重试；持续占用仍报错，原断言不变，新增三项回归，13 项专项测试通过。随后官方同步及最终完整栈均保持全门禁验证；未修改生产服务、全局配置或跳过检查。

## 2026-10-12 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2054, 2132, 2253, 2293, 2310, 2344, 2345, 2349, 2350, 2353, 2423, 2424, 2461, 2623, 2634, 2683, 2688, 2751, 2774, 2809, 2812, 2836, 2842, 2883, 2885, 2886, 2890, 3039`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-10-12 模板取数 stable canonical SQL 同步（模板 7689）

- 线上 `published` 模板 `业财用户出单明细`（id `7689`）回读 SQL SHA-256 为 `766170fb3eb82bcc2dca3b01519a4c037fe9e4598390fec4de5f0ce5e31f153c`，只保留稳定入口 `resources/raw_sql/template_query_market_finance_order_detail.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-12 模板取数 stable canonical SQL 同步（模板 7808）

- 线上 `published` 模板 `市场运营专用_多维全链路分析`（id `7808`）回读 SQL SHA-256 为 `78eb10726ebcc4a33b7b600c5efc5e40a210a817cef459df88867406f38cbffb`，只保留稳定入口 `resources/raw_sql/template_query_market_wide_analysis.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-12 模板取数 stable canonical SQL 同步（模板 8735）

- 线上 `published` 模板 `馒头_订单明细_支付时间`（id `8735`）回读 SQL SHA-256 为 `e3c3ea703f0163f1ddacb4e05e8e0fad13df39b5d64ca95a327430d19637cd9b`，只保留稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_pay_time.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-12 模板取数 stable canonical SQL 同步（模板 8866）

- 线上 `published` 模板 `AI分析市场顾问部分周期转化数据`（id `8866`）回读 SQL SHA-256 为 `ae77dfa98af3f3bcc618f20e5c113afa58ac0c7f47072779f30697697b21202a`，只保留稳定入口 `resources/raw_sql/template_query_market_period_conversion.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-12 模板取数 stable canonical SQL 同步（模板 8882）

- 线上 `published` 模板 `AI分析市场顾问部多科用户成单数据`（id `8882`）回读 SQL SHA-256 为 `a628acbd4e587c985c849a412ce107190dd44c906b05c19b9cd4319e4d6e8e34`，只保留稳定入口 `resources/raw_sql/template_query_market_multi_subject_order_user.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-12 模板取数 stable canonical SQL 同步（模板 8948）

- 线上 `published` 模板 `馒头_订单明细_流水时间`（id `8948`）回读 SQL SHA-256 为 `b045570607c9cdac927103c5625695a410948e6838d2dae14997399dbbb51b97`，只保留稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_trade_time.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-12 模板取数 stable canonical SQL 同步（模板 9002）

- 线上 `published` 模板 `AI分析市场顾问部_宽表`（id `9002`）回读 SQL SHA-256 为 `22dd76462e114d76f7473f6cc6d8747f67346ac427034f600a825e846301f284`，只保留稳定入口 `resources/raw_sql/template_query_market_wide.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-12 11:32:57 20261009渠道全量融合与验收

- 完整读取渠道Base48条记录，rev27，1009/all记录recvuUR0GOFrL9，源SHA-25645bff075b86e30fd4d9d55f64a756918758724c9dd230de0a275defff617add2。1002→1009从188增至193条WHEN，新增图书解密、市场私域会话两个标签，5条新增分支及2处条件扩展；没有删除标签，公共分支相对顺序不变。
- 共享融合归档resources/raw_sql/market_channel_case_when_1009.sql，SHA-256793a9e1141b44e646056257b3fbd291c2a698e6c31b76df7b35f78ffe3844a23，133个WHEN输出值、含兜底134。保留3处历史保护、现有注释和2344三处专用退款覆盖；旧1002活跃入口退役，当前路由更新到1009，历史证据保留。契约源Hash同步，channel_map仍pending。
- 从各目标当次生产完整保存SQL起稿；28个数据集全部预览、保存Hash回读，19/28个数据集最新抽数SUCCESS；其余2774,2809,2812,2836,2842,2883,2885,2886,2890等待保存后的新SUCCESS；7个永久模板全部原ID发布且真实查询SUCCESS，canonical由operator来源绑定计划同步。现有部门/NULL范围、参数、公式、关联、粒度、期次、分区和输出本轮不变，调度均未过期。整体任务是否验收成功以完整生产回执为准。
- 专用CASE逐项融合两种新标签，并以新实时基线修正精确标签在APP宽规则之前的优先级，保留北京直播江苏和其余旧顺序；6个数据集再次抽数、8866再次发布查询408743成功。11个共享与22个专用代表性样例通过，不声称已统计真实影响人数或金额。
- 五组193规则保持39/39/39/38/38及既有单源COALESCE/组序选择结构；本轮无SQL504，模板真实查询最长267秒。解析接口45000ms超时与SQL执行终态分开。早先未建新抽数记录的失败回执保留，后续仅只读取得新SUCCESS，没有重复触发。
- market2lark47252发布V26/version207988/exec_file837025/source SHA-2566a718d8314b89251a3a4365cdc66f58b2d2e627934228ad45209196baba85c79；立即执行175897952成功，Base完整回读12158行/45字段，两期6733/5425，另7页键集合/渠道/截面独立核验一致。10份本地渠道与release绑定最新版本，9个入口、30字段投影、9个Windows任务动作核验。未手工发群消息或更改调度。原立即执行适配器的期次匹配失败回执保留，通过只读精确执行和完整日志补充验收，没有再次执行。
- 本地知识同步初次因0字节根AGENTS.md重复入口而回滚；用户单独授权将空文件保留到runtime备份，WORKSPACE_AGENTS.md、skills/AGENTS.md及校验代码未改动。重复入口校验通过后按原完整门禁重试本地同步。
- 反向索引、catalog、唯一版本审计、integrity与完整Text2SQL栈按治理流程验证；本地事务失败时回滚本批候选。

## 2026-10-12 13:11:13 1009延迟抽数回核与全量验收完成

- 既有28个Data Center已保存1009规则，本次只读完整回核确认全部最新执行记录为保存后SUCCESS；9个先前受理后未建单的目标按原12:00/13:00调度产生新记录，没有再次触发抽数。当前SQL Hash、目标身份、调度ID及本地canonical逐项一致，36个目录目标及8个排除项保持完整核验。
- 延迟目标运行ID：2774=175809415、2809=175809692、2812=175809427、2836=175809705、2842=175809716、2883=175809727、2885=175809750、2886=175809621、2890=175809752。
- 7个永久模板已保持原ID发布并真实查询成功；market2lark V26/version207988/exec_file837025、立即执行175897952及Base完整回读已验收；10份本地渠道和release使用最新执行文件/版本/source Hash。部门与NULL范围本轮不变，未手工发群消息或更改调度。
- 共享CASE、raw SQL不再改动，只把此前19/28待抽数状态补足为28/28；相关文档与契约源Hash更新，跨看板channel_map等价性仍pending。原失败/待验收阶段记录保留为历史；全部知识通过原完整门禁后，整体任务方可标记成功。

## 2026-10-16 数据地图字段补充

- 使用数据地图 `tableV2/searchTableList`、`normalColumns`、`partitionColumns` 和 `getDdl` 接口刷新物理表字段信息。
- 覆盖 `knowledge/tables` 中 1 张物理表文档；追加 51 个数据地图字段，回填类型 0 处、字段说明 0 处。
- 复扫结果为字段缺口 0、类型占位 0、说明占位 0。
- 未覆盖 `temp_table.*` 临时表文档；临时表字段仍以本地 Excel、SQL 使用场景和人工维护规则为准。

## 2026-10-18 数据地图字段补充

- 使用数据地图 `tableV2/searchTableList`、`normalColumns`、`partitionColumns` 和 `getDdl` 接口刷新物理表字段信息。
- 覆盖 `knowledge/tables` 中 1 张物理表文档；追加 25 个数据地图字段，回填类型 0 处、字段说明 0 处。
- 复扫结果为字段缺口 0、类型占位 0、说明占位 0。
- 未覆盖 `temp_table.*` 临时表文档；临时表字段仍以本地 Excel、SQL 使用场景和人工维护规则为准。

## 2026-10-19 数据地图字段补充

- 使用数据地图 `tableV2/searchTableList`、`normalColumns`、`partitionColumns` 和 `getDdl` 接口刷新物理表字段信息。
- 覆盖 `knowledge/tables` 中 1 张物理表文档；追加 12 个数据地图字段，回填类型 0 处、字段说明 0 处。
- 复扫结果为字段缺口 0、类型占位 0、说明占位 0。
- 未覆盖 `temp_table.*` 临时表文档；临时表字段仍以本地 Excel、SQL 使用场景和人工维护规则为准。

## 2026-10-19 AI 外呼数据集探查与候选通话表登记

- 登记 data_lake_fuwu.dwd_crm_call_tmk_record_rt 的 11 个数据地图字段，并明确交接稿三段名精确未命中、短名回退及缺少 predict_task_id 的边界。
- 记录策略 4214/4235 的触达时长分布、两级线索挂接基数和业财组织维度覆盖；新增候选数据集探查说明。
- data_lake_ods.ods_ones_business_agent_ai_add_friend_record_rt 与 data_lake_fuwu.dwd_crm_call_tmk_record_rt 的实际值查询均被平台权限阻断，未生成 Query ID；不将权限异常解释为零值。

## 2026-10-19 模板取数 stable canonical SQL 同步（模板 7689）

- 线上 `published` 模板 `业财用户出单明细`（id `7689`）回读 SQL SHA-256 为 `f9abc4ec4aa26db0457bbdae76341b851376278297883e2e0de879f7ac230ec0`，只保留稳定入口 `resources/raw_sql/template_query_market_finance_order_detail.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-19 模板取数 stable canonical SQL 同步（模板 7808）

- 线上 `published` 模板 `市场运营专用_多维全链路分析`（id `7808`）回读 SQL SHA-256 为 `22435ef3153a4d0c2f8ea0df4ae342671742015f0a37d289a81d4c6fef3d4fbf`，只保留稳定入口 `resources/raw_sql/template_query_market_wide_analysis.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-19 模板取数 stable canonical SQL 同步（模板 8735）

- 线上 `published` 模板 `馒头_订单明细_支付时间`（id `8735`）回读 SQL SHA-256 为 `c1fa0b1b7f21d8054dead250926f96506625ddfbddbce721142c110b0598440f`，只保留稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_pay_time.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-19 模板取数 stable canonical SQL 同步（模板 8866）

- 线上 `published` 模板 `AI分析市场顾问部分周期转化数据`（id `8866`）回读 SQL SHA-256 为 `12580f75958d09a05d431ac702d1c495b786e8a2cb9c514781894adec43d467f`，只保留稳定入口 `resources/raw_sql/template_query_market_period_conversion.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-19 模板取数 stable canonical SQL 同步（模板 8882）

- 线上 `published` 模板 `AI分析市场顾问部多科用户成单数据`（id `8882`）回读 SQL SHA-256 为 `74da608dcdfddb7b6a23494170b665b0ab7069c100b45818fa1d95438dd11501`，只保留稳定入口 `resources/raw_sql/template_query_market_multi_subject_order_user.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-19 模板取数 stable canonical SQL 同步（模板 8948）

- 线上 `published` 模板 `馒头_订单明细_流水时间`（id `8948`）回读 SQL SHA-256 为 `ba621ae54d5f6b8359ce3a212fa3a64b0967e91868667817479b1cf76a8c45d4`，只保留稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_trade_time.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-19 模板取数 stable canonical SQL 同步（模板 9002）

- 线上 `published` 模板 `AI分析市场顾问部_宽表`（id `9002`）回读 SQL SHA-256 为 `0d23c8cd65cb901fa81547fd187c7e6e260b4b1c0dee29d18c7c4637a34cbda2`，只保留稳定入口 `resources/raw_sql/template_query_market_wide.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-19 模板取数 stable canonical SQL 同步（模板 10477）

- 线上 `published` 模板 `市场_B转A过程_转化数据`（id `10477`）回读 SQL SHA-256 为 `7eb952c8d966b66a732421188f1702f1665abf6267488872df2439e9deec09d4`，只保留稳定入口 `resources/raw_sql/template_query_market_b_to_a_process_conversion.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-19 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2054, 2132, 2253, 2293, 2310, 2344, 2345, 2349, 2350, 2353, 2423, 2424, 2461, 2623, 2634, 2683, 2688, 2751, 2774, 2809, 2812, 2836, 2842, 2883, 2885, 2886, 2890, 3039`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-10-19 13:21:42 20261016渠道四处扩展与全链路验收

- 完整读取指定渠道规则视图49条、rev30，1016记录recvxEbftY7d1f，department为空，依据用户明确指定期次采用；源SHA-256 1185346d0def24194ff460bc66e0dd2bd1fd254bbac3a37090b63dacf5ea64ca。较1009扩展广东专版图书、数理系统运营部、朱汉祺199/49，共享193WHEN和133标签及公共顺序保持，无标签增删。
- 共享入口resources/raw_sql/market_channel_case_when_1016.sql，SHA-256 8f251df1d26021f8645b51735b16bc6fb90692eb83c56d5f88b4286d9610803d；保留历史三处NOT COALESCE、现有注释、2344当前退款定向覆盖。旧1009入口退役，历史证据保留。11处专用规则名CASE补齐199/49识别，保留其他分类与旧分支顺序；8个共享样例、240组合、6个扩展重叠样例、44个专用样例及36个消费者规则序列核验通过，不推断实际影响金额/人数。
- 所有SQL从本次实时线上完整基线修改，28/28数据集预览、保存Hash回读及最新新抽数SUCCESS，8/8模板原ID发布并真实查询成功；7808保留10月18日线上修改，新增盘点消费者10477保留40/40/40/40/33分组、_map_输入映射及原B转A/周期逻辑。原部门/NULL范围、时间/分区、公式、关联、粒度、参数、输出与原性能优化结构保留。canonical使用operator来源Hash计划同步，契约状态不提升。
- market2lark发布V28/version208938/exec_file842143/source cb55d1306ec9def6f30e9d738ec5c6807cd37cc9e591290ec5983df7a865267e；单次执行177223044成功，Base全量16890行/45字段及独立分页核验。10份本地配置和release、10兼容入口、30字段投影、10实际Windows任务动作核验，未手工发群或调整调度。原执行适配器回读失败回执保留，以只读唯一新执行及日志/Base补足验收，未重复执行。
- 自然SCHEDULE执行177243804成功，使用已发布执行文件842143，通过未修改的生产SCHEDULE门禁；最新Base独立全量回读17090行/45字段，与该次执行的键、渠道和分区一致。补充目录盘点中的12个历史消费者经用户明确确认已退役，本轮仅更新现有主目录，保留核查SQL且未写远端。
- 本地事务按精确计划Hash、独占锁、备份及失败回滚执行；重建反向索引/catalog，通过integrity、唯一版本审计及完整Text2SQL栈。

## 2026-10-22 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2344`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-10-24 模板取数 stable canonical SQL 同步（模板 7808）

- 线上 `published` 模板 `市场运营专用_多维全链路分析`（id `7808`）回读 SQL SHA-256 为 `683ff344f9142a15589e3158f94e8ec67871acaaba94daceafb7b2dbf091829f`，只保留稳定入口 `resources/raw_sql/template_query_market_wide_analysis.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-24 模板取数 stable canonical SQL 同步（模板 7689）

- 线上 `published` 模板 `业财用户出单明细`（id `7689`）回读 SQL SHA-256 为 `0103423ea1a5f65be78cbd34f25ce134d73753418e4dac99392332fb00876b38`，只保留稳定入口 `resources/raw_sql/template_query_market_finance_order_detail.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-24 模板取数 stable canonical SQL 同步（模板 10477）

- 线上 `published` 模板 `市场_B转A过程_转化数据`（id `10477`）回读 SQL SHA-256 为 `e1f35af0a5cf2ba8ecf4c1ed4ac49af925732c4659a2097d79756101bf838869`，只保留稳定入口 `resources/raw_sql/template_query_market_b_to_a_process_conversion.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-24 模板取数 stable canonical SQL 同步（模板 9002）

- 线上 `published` 模板 `AI分析市场顾问部_宽表`（id `9002`）回读 SQL SHA-256 为 `3e8ce94f0ad12b7acc5a3a4356fb77b9fb186ae3ae2d4c91ea3a1f23792f6bc7`，只保留稳定入口 `resources/raw_sql/template_query_market_wide.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-24 模板取数 stable canonical SQL 同步（模板 8948）

- 线上 `published` 模板 `馒头_订单明细_流水时间`（id `8948`）回读 SQL SHA-256 为 `6508afd9350dc66ac31a0cee994922e71672f59e3a1ee0b6fb067db49dffcf00`，只保留稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_trade_time.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-24 模板取数 stable canonical SQL 同步（模板 8882）

- 线上 `published` 模板 `AI分析市场顾问部多科用户成单数据`（id `8882`）回读 SQL SHA-256 为 `3c59bc878f4cfcaf0b8ea5afb635152ac5d70a5f4fa5b1c58203c631da0270f2`，只保留稳定入口 `resources/raw_sql/template_query_market_multi_subject_order_user.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-24 模板取数 stable canonical SQL 同步（模板 8866）

- 线上 `published` 模板 `AI分析市场顾问部分周期转化数据`（id `8866`）回读 SQL SHA-256 为 `cdfe298d28ec91314f716d72f108ee6460aa9f59914aaf691836ee2ea376e7fd`，只保留稳定入口 `resources/raw_sql/template_query_market_period_conversion.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-24 模板取数 stable canonical SQL 同步（模板 8735）

- 线上 `published` 模板 `馒头_订单明细_支付时间`（id `8735`）回读 SQL SHA-256 为 `0e82620d982330358f8789fa50ae11f68b266a5f935f476a911d4ad2e8785ba9`，只保留稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_pay_time.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-10-24 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2054, 2132, 2253, 2293, 2310, 2344, 2345, 2349, 2350, 2353, 2423, 2424, 2461, 2623, 2634, 2683, 2688, 2751, 2774, 2809, 2812, 2836, 2842, 2883, 2885, 2886, 2890, 3039`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。


## 2026-10-24：20261023渠道规则全链路融合验收

- 以飞书49条完整记录/rev33的唯一1023期规则比对1016：193→197条WHEN，133→137个分支输出值，含ELSE138。新增浙江首考、广东本地化、市场二部-汤雪健、市场私域首期掉海，并扩展西安直播江苏-抖音的江苏百事条件；无标签删除、公共旧分支相对顺序保留。
- 28个主目录数据集均从完整实时生产基线融合、预览、保存Hash回读及新的最新SUCCESS；6个过期数据集先独立续期90天、回读后再重新拉取SQL更新。8个原ID永久模板独立发布并真实查询成功，原申请者无需再次申请。部门/NULL范围和财务业务定义不变；2344保留财务重构后的两处199条CASE及19字段。
- 11处专用CASE按用户明确授权增加规则名识别，保留原首条覆盖/旧分支全序，不提升跨看板pending合同。保留三处历史first-match排除。15/720/55样例与36消费者审计通过，7个共享模板连续40/40/40/40/37组，最大查询175秒，无SQL504。
- market2lark V30/version219244/exec_file856137，源码6b6514a4508e8e64c53e19b6ab58d82172583fa6a8cd0684863acf5ca7665111；一次立即执行178257016终态SUCCESS，完整日志及独立Base8页回读14262行/45字段。11配置和shared release绑定新版本，11入口/33投影/11实际Windows任务核验，无手工群发送或调度变更；本轮自然SCHEDULE尚未观察，保持原门禁。
- 用官方源Hash同步28个数据集及8个模板canonical；更新活跃渠道片段与引用、当前模板清单、性能记录及合同source Hash，保留1016及更早文字历史与0726_legacy。上游2344说明的三处旧source Hash另经实际语义审查修复，不改变公式、范围或确认状态。新增USQL独立续期Plan/Apply能力，原过期SQL替换门禁仍保留。

## 2026-11-01 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2054, 2132, 2253, 2293, 2310, 2344, 2345, 2349, 2350, 2353, 2423, 2424, 2461, 2623, 2634, 2683, 2688, 2751, 2774, 2809, 2812, 2836, 2842, 2883, 2885, 2886, 2890, 3039`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-11-01 模板取数 stable canonical SQL 同步（模板 8866）

- 线上 `published` 模板 `AI分析市场顾问部分周期转化数据`（id `8866`）回读 SQL SHA-256 为 `83e69a8de6361049b0764132b8dd76678672a58839b09cc3d62e436885763217`，只保留稳定入口 `resources/raw_sql/template_query_market_period_conversion.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-11-01 模板取数 stable canonical SQL 同步（模板 8882）

- 线上 `published` 模板 `AI分析市场顾问部多科用户成单数据`（id `8882`）回读 SQL SHA-256 为 `8523e6d5a43ac53774f20292f0505eb5220179d1c997664784e4c0902ead4af2`，只保留稳定入口 `resources/raw_sql/template_query_market_multi_subject_order_user.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-11-01 模板取数 stable canonical SQL 同步（模板 8948）

- 线上 `published` 模板 `馒头_订单明细_流水时间`（id `8948`）回读 SQL SHA-256 为 `bb27ea60087aff92485eec3989ad79ff08a362f4281f5dee52f05a7c8babc1c5`，只保留稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_trade_time.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-11-01 模板取数 stable canonical SQL 同步（模板 7689）

- 线上 `published` 模板 `业财用户出单明细`（id `7689`）回读 SQL SHA-256 为 `c0eacb313e26a6f9d020dafa088a8b593580085005c3127e502c051c092a3e64`，只保留稳定入口 `resources/raw_sql/template_query_market_finance_order_detail.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-11-01 模板取数 stable canonical SQL 同步（模板 7808）

- 线上 `published` 模板 `市场运营专用_多维全链路分析`（id `7808`）回读 SQL SHA-256 为 `3ab1da86c565c0b1bf964fea6b0e26fac751c89fe1f7a04f628e24c717cf0de5`，只保留稳定入口 `resources/raw_sql/template_query_market_wide_analysis.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-11-01 模板取数 stable canonical SQL 同步（模板 9002）

- 线上 `published` 模板 `AI分析市场顾问部_宽表`（id `9002`）回读 SQL SHA-256 为 `d255963cf8baf4ac9f704b9a10256709dbd61ef14dd09962c2d1e1c4581bce04`，只保留稳定入口 `resources/raw_sql/template_query_market_wide.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。


## 2026-11-01：20261030渠道规则与现有消费者全链路验收

- 完整读取飞书50条/rev37并收尾复读：共享WHEN197→200，实际部署输出137→138、含ELSE139；SKU广东专版中考放宽广东专版，新增两条B站信息流1980及武汉KOC分支。1023历史行的广东输出已被外部追改，比较明确区分历史行现状与上次已部署版本；部署仅净新增武汉KOC标签，无删除，共有分支顺序保留。
- 从各自完整实时生产基线更新主目录28个CASE数据集，保存Hash回读和更新后新的最新SUCCESS全部通过；2774先独立续期90天至2026-11-01..2027-01-30，再重新读取SQL更新。2054保留20260925期起、35字段和原部门范围；2344保留财务重构、19字段及两处202条CASE；CASE外部门/NULL范围、参数、关联及财务定义不变。
- 5个CASE模板7689/7808/8866/8882/8948原ID发布后真实查询成功，4个共享模板顺序分组40/40/40/40/40。9002保持10月29日已上线D-1维表实现并查询成功，不回退旧CASE；8735/10477已下线，不恢复，历史canonical备份至runtime并退出当前路由。全量已发布模板30→29的其他差异为青橙10401被外部下线，已只读确认不干预。
- 9处专用CASE按用户明确授权融合广东专版和帅师规则名分类，保留独立B站分类、原首条覆盖及旧相对顺序。18共享样例/2592空值重叠组合/63专用样例/33消费者审计通过，所有模板实际查询SUCCESS，最长95秒，无SQL504；不量化未实际统计的渠道人数或金额影响。
- market2lark发布version_id223539/exec_file865669，源码8a385a3e0edb44599cf2ecb8aa285498491f3abfe3040ef72f17b69b3086b50c；一次立即执行179735667终态SUCCESS，Base独立8页14065行/45字段、rev29090，全字段指纹与日志一致。当前7配置及shared release绑定新版本，36字段投影、7实际Windows任务回读通过，保留调度/启停/群和原SCHEDULE门禁，无手工群发送或额外执行。
- 使用官方源Hash绑定适配器同步28个Data Center和6个当前模板canonical；刷新1030活跃片段、文档/契约source Hash及索引。保留0726_legacy和旧文字历史，不提升pending合同。续期适配器修复原生日期变更后的预览/保存顺序及INT/NUM等价读回，保留精确类型码、字段、Hash与原过期SQL替换门禁。

## 2026-11-06 AI 好友记录业务枚举

- 根据用户确认补充 [AI 好友记录表](../tables/data_lake_ods.ods_ones_business_agent_ai_add_friend_record_rt.md) 的业务枚举。`source_type=2` 为私海全AI外呼，`source_type=3` 为公海全AI外呼。
- 记录 `status=3` 为调用加好友接口失败，`status=99` 为已经好友无需添加。该表的业务枚举和数据地图原始字段说明分别登记。

## 2026-11-08 市场顾问 AI 策略名录与原始通话对账

- 登记用户确认启用的策略 `4214/4235/4255/4288`。Query `1690988948` 核实四个编码是触达 `plan_id`，批次关联使用 `outer_channel_task_id` 和接收人双键。
- 对 [原始通话记录表](../tables/data_lake_fuwu.dwd_crm_call_tmk_record_rt.md) 复查数据地图，确认 11 个普通字段和 0 个分区字段。按 Query `1690945713`、`1691003845` 补录逐通 ID、状态、时间及录音对账。两批 AI 接通的原始时长均为 0，Query `1690989217` 的 80 通正值对照验证原始 `call_type=4` 的秒值。

## 2026-11-14 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2054, 2132, 2253, 2293, 2310, 2344, 2345, 2424, 2461, 2623, 2634, 2683, 2688, 2751, 2774, 2809, 2812, 2836, 2842, 2883, 2885, 2886, 2890, 3039`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-11-14 模板取数 stable canonical SQL 同步（模板 7808）

- 线上 `published` 模板 `市场运营专用_多维全链路分析`（id `7808`）回读 SQL SHA-256 为 `e166dd4c8843ed072ddd95010d9cf0701448e34a7aa2510065f5f4719c987465`，只保留稳定入口 `resources/raw_sql/template_query_market_wide_analysis.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-11-14 模板取数 stable canonical SQL 同步（模板 8948）

- 线上 `published` 模板 `馒头_订单明细_流水时间`（id `8948`）回读 SQL SHA-256 为 `a93b45dd4336922d934a6ee86edae3f53a252393e2e5e779a3255547150144b9`，只保留稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_trade_time.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-11-14 模板取数 stable canonical SQL 同步（模板 7689）

- 线上 `published` 模板 `业财用户出单明细`（id `7689`）回读 SQL SHA-256 为 `418db771255f58f6630142a0c25e2e6b65a2237c35c5b259e54b82decc0df548`，只保留稳定入口 `resources/raw_sql/template_query_market_finance_order_detail.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-11-14 模板取数 stable canonical SQL 同步（模板 9002）

- 线上 `published` 模板 `AI分析市场顾问部_宽表`（id `9002`）回读 SQL SHA-256 为 `dd677a87e9f7d74cabda75279fc10a792ad735b999ddf6b141df8c8e05537f42`，只保留稳定入口 `resources/raw_sql/template_query_market_wide.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-11-14 模板取数 stable canonical SQL 同步（模板 8866）

- 线上 `published` 模板 `AI分析市场顾问部分周期转化数据`（id `8866`）回读 SQL SHA-256 为 `4c57511cd3f5ecda347aae95539ee62006538def398259dccbcfcfadac4921cd`，只保留稳定入口 `resources/raw_sql/template_query_market_period_conversion.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-11-14 模板取数 stable canonical SQL 同步（模板 8882）

- 线上 `published` 模板 `AI分析市场顾问部多科用户成单数据`（id `8882`）回读 SQL SHA-256 为 `033763f2c29c80e9af6652445dfef203f21fa42662c016c79de5d7aa3ec5546e`，只保留稳定入口 `resources/raw_sql/template_query_market_multi_subject_order_user.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。


## 2026-11-14，20261113渠道规则与当前消费者验收

- 完整读取飞书52条记录，收尾rev为40，1113原始SHA为a506a4e5ceaeeef9330b5e90e603fae3b53389592d1e1b12c613d37f2ff3cc76。两期均200条WHEN、138个分支标签及含ELSE139个输出，15处条件更新及3处历史保护名单联动，四条历史注释保留。共享融合SHA为494c38681730c9b997fd68a5ecf908c2777218953e7bbd846ee6e786b7f5275a，29样例和12,624组空值及重叠组合验证通过。
- 从本轮完整实时基线完成24个Data Center SQL条件更新和4个原SQL刷新，28个目标均取得新的最新SUCCESS，目标均处于有效周期。2054维持20260925期起点、2026-09-21源扫描下限和35字段，2344两处202条CASE及19字段按实时定义验收。
- 三个共享CASE模板7689、7808、8948原ID发布后真实查询成功，三个维表模板8866、8882、9002按当前线上实现查询成功。六条验收查询最大耗时55秒。模板发现使用创建列表、市场搜索及注册ID精确detail联合范围，收尾38条，当前独立用户创建列表11条。10125为独立上层标签分类，8735、10477为OFFLINE。9002旧42CTE说明标记为2026-10-29历史版本并链接最新stable。
- 专用CASE实际8处完成120项适用性审阅，用户选择现有专用分类，保留既有广东专版和帅师代理。完整字段CASE严格采用本期来源属性条件。
- market2lark发布version_id 226075、exec_file 879603，源码b11552e3697f8432e179b69abf5b190638bf4f24def7949dedba944961091986，唯一立即执行182214113和自然SCHEDULE执行182220317均终态成功。当前自然执行的Base独立全量回读为14494行、45字段、8页，分期为20261113期10462行、20261120期4032行。manage_push_upstream受控adopt登记market_consultant.leads共享release，7个线索消费者运行时解析新绑定，8个实际Windows任务定义已回读，APP进量使用独立volume生产者。
- 以官方源Hash适配器同步28个Data Center及6个当前模板canonical，更新1113活跃片段、当前清单、性能记录、契约来源Hash与生成索引。渠道跨看板等价性合同仍为pending_confirmation，0726_legacy及历史文字保留。受控producer工具按1113源码、日志和登记版本一致性执行，相关57项测试通过。

## 2026-11-28 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2054`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-11-28 模板取数 stable canonical SQL 同步（模板 7689）

- 线上 `published` 模板 `业财用户出单明细`（id `7689`）回读 SQL SHA-256 为 `15fe435e0d63411e869c12618f6bfbc6cef4a9cefa083c18905b8b386cbb005d`，只保留稳定入口 `resources/raw_sql/template_query_market_finance_order_detail.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-11-28 模板取数 stable canonical SQL 同步（模板 7808）

- 线上 `published` 模板 `市场运营专用_多维全链路分析`（id `7808`）回读 SQL SHA-256 为 `32380e9ec0ea9e7443cad6a52a0e77bbfd6fdbbeae879e114dbcfbc1b77146dc`，只保留稳定入口 `resources/raw_sql/template_query_market_wide_analysis.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-11-28 模板取数 stable canonical SQL 同步（模板 8866）

- 线上 `published` 模板 `AI分析市场顾问部分周期转化数据`（id `8866`）回读 SQL SHA-256 为 `6a2fa0d5cf4837ff953aec6e3744b8d1cdb0638197b4dc90f8c11489e95a1581`，只保留稳定入口 `resources/raw_sql/template_query_market_period_conversion.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-11-28 模板取数 stable canonical SQL 同步（模板 8882）

- 线上 `published` 模板 `AI分析市场顾问部多科用户成单数据`（id `8882`）回读 SQL SHA-256 为 `033763f2c29c80e9af6652445dfef203f21fa42662c016c79de5d7aa3ec5546e`，只保留稳定入口 `resources/raw_sql/template_query_market_multi_subject_order_user.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-11-28 模板取数 stable canonical SQL 同步（模板 8948）

- 线上 `published` 模板 `馒头_订单明细_流水时间`（id `8948`）回读 SQL SHA-256 为 `35890e9e21a5b31d6484004ae68459752f1d31ee3cb8fda0838f9316609cd99b`，只保留稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_trade_time.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-11-28 模板取数 stable canonical SQL 同步（模板 9002）

- 线上 `published` 模板 `AI分析市场顾问部_宽表`（id `9002`）回读 SQL SHA-256 为 `dfcaad21fc30d4159d57f6c497021a222490629ccbb732184c0c6e7d05fb91df`，只保留稳定入口 `resources/raw_sql/template_query_market_wide.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。


## 2026-11-28 14:23:03 20261127渠道映射与当前生产消费者验收

- 1127较1113新增9条WHEN并将KOC-下引改名为KOC-下引0元，209条WHEN、145个分支标签、含ELSE146个；原200条条件和共同顺序保留。来源记录reczz28eGSZopxRQ、原始SHA 03e3e53b454f4ca283da85de5a3f6c69fab2b946ded99efc48c36e3803952ef5，共享融合SHA 8c7d56ebedcc931b599f98dceee8440f2a51ed0a1d5a9ee5f5bb707c4ff0d860，收尾rev 47。44个例子与21,048组边界通过，8处专用CASE完成80项评审并保持独立分类。
- 实时主目录34个数据集，本轮22个共享SQL更新、4个专用SQL刷新、3669维表SQL刷新，27个目标全部取得新的最新SUCCESS。2836先续期90天至2027-02-26再重新取生产SQL；2054保留20260925期、2026-09-21扫描下限与当前36字段（历史35字段加生产原有first_call_in_2h），本轮未增删；2344两处各211条CASE及19字段。CASE外部门、NULL、Join、分区与财务定义保留。
- 3个共享模板原ID发布后查询成功，3个维表模板按现行实现查询成功，参数及申请关系保留。已通过官方适配器同步27个Data Center及6个模板canonical。历史暑期激励2727/2751/2842本轮不可见，未恢复生产或删除其历史知识。
- market2lark version 236204、exec_file 909661、源码 289db4f763a0110d82ea3313fc1ea5cdaa5f9558235e13f1bc6ac3491ffed486；唯一立即执行184910621与自然SCHEDULE均终态成功，最新执行184953522的Base独立完整回读15718行、45字段、8页，分期为20261127期12226行、20261204期3492行。受控adopt登记1127，7个线索消费者解析新绑定，9个Windows任务XML及消费者配置保持，独立volume登记保持。
- 维护当前1127片段、清单、字段与性能说明、契约来源Hash及全域生成catalog。渠道等价性合同仍为pending_confirmation；历史注释、0726_legacy与既有历史记录保留。

## 2026-11-28 临时表维护账号知识更新

按平台 SQL 解析结果核对旧表与现行维护表字段及类型，更新本域表文档、索引和关联契约；历史 SQL 和样本保留原样。结构一致不证明数据一致。

## 2026-11-28 临时表维护账号迁移

- 核实 8 张新表身份，合并重复表文档并把当前知识和契约迁移为 lvshuai01；映射见 `knowledge/temp_table_maintenance.md`。
- 保留历史 Query、线上/历史 SQL 快照及原有业务边界；未上传、删除或修改任何线上表/数据集。

## 2026-11-28 临时表维护账号迁移

- 核实 1 张新表身份，合并重复表文档并把当前知识和契约迁移为 lvshuai01；映射见 `knowledge/temp_table_maintenance.md`。
- 保留历史 Query、线上/历史 SQL 快照及原有业务边界；未上传、删除或修改任何线上表/数据集。

## 2026-11-28 临时表维护账号迁移

- 核实 1 张新表身份，合并重复表文档并把当前知识和契约迁移为 lvshuai01；映射见 `knowledge/temp_table_maintenance.md`。
- 保留历史 Query、线上/历史 SQL 快照及原有业务边界；未上传、删除或修改任何线上表/数据集。

## 2026-11-28 临时表知识维护

- 按精确源 Hash 审阅修订本地知识文档，刷新契约和生成目录；不改变业务口径。
- 保留历史 Query、线上/历史 SQL 快照及原有业务边界；未上传、删除或修改任何线上表/数据集。

## 2026-12-01 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2054, 2132, 2253, 2293, 2310, 2344, 2345, 2349, 2350, 2353, 2423, 2424, 2461, 2623, 2634, 2683, 2688, 2774, 2809, 2812, 2836, 2883, 2885, 2886, 2890, 3039`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-12-01 模板取数 stable canonical SQL 同步（模板 7689）

- 线上 `published` 模板 `业财用户出单明细`（id `7689`）回读 SQL SHA-256 为 `e04af9184a11a8b3627214734ae32c1d962d53d03e1daa553fd6d3253403c64f`，只保留稳定入口 `resources/raw_sql/template_query_market_finance_order_detail.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-12-01 模板取数 stable canonical SQL 同步（模板 7808）

- 线上 `published` 模板 `市场运营专用_多维全链路分析`（id `7808`）回读 SQL SHA-256 为 `67e7e37bd18a4cb996280dff3c83f2d59d11dbd1c9170d61996850d9af13d382`，只保留稳定入口 `resources/raw_sql/template_query_market_wide_analysis.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-12-01 模板取数 stable canonical SQL 同步（模板 8866）

- 线上 `published` 模板 `AI分析市场顾问部分周期转化数据`（id `8866`）回读 SQL SHA-256 为 `6a2fa0d5cf4837ff953aec6e3744b8d1cdb0638197b4dc90f8c11489e95a1581`，只保留稳定入口 `resources/raw_sql/template_query_market_period_conversion.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-12-01 模板取数 stable canonical SQL 同步（模板 8882）

- 线上 `published` 模板 `AI分析市场顾问部多科用户成单数据`（id `8882`）回读 SQL SHA-256 为 `033763f2c29c80e9af6652445dfef203f21fa42662c016c79de5d7aa3ec5546e`，只保留稳定入口 `resources/raw_sql/template_query_market_multi_subject_order_user.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-12-01 模板取数 stable canonical SQL 同步（模板 8948）

- 线上 `published` 模板 `馒头_订单明细_流水时间`（id `8948`）回读 SQL SHA-256 为 `844cfdb352b242842ff3afecf5e49e36a6f924f5cac43e554d4b1578bfefc333`，只保留稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_trade_time.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-12-01 模板取数 stable canonical SQL 同步（模板 9002）

- 线上 `published` 模板 `AI分析市场顾问部_宽表`（id `9002`）回读 SQL SHA-256 为 `dfcaad21fc30d4159d57f6c497021a222490629ccbb732184c0c6e7d05fb91df`，只保留稳定入口 `resources/raw_sql/template_query_market_wide.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。


## 2026-12-01 21:20:16 20261204渠道映射与生产验收

- 较1127仅新增陕西、山西两条，211条WHEN、147个分支标签、含ELSE148个；原209条及相对顺序、历史保护和注释保留。原始SHA 0ec56c7315c512c205fe1fe3afb036a90d60856fe2ab00c853c2187f843c81aa，融合SHA 556708e4b567c0662c5fee81d7116b38318d337df3e9268e6b8ddf0f56380e6c，收尾rev 50。
- 49个定向例子、21,228组边界及8处专用CASE的120个例子通过；专用分类只补入可独立表达的山西规则名OR条件，无流量池代理。22个共享及4个纯专用数据集更新、3669原SQL刷新，27个目标新SUCCESS；当前目标均未过期，未续期。2054实时36字段、起始期次及扫描下限不变；2344两处各213条CASE、19字段不变。部门、NULL、Join、分区、财务及CASE外SQL保持。
- 3个共享模板候选实测、原ID发布及发布后查询成功，3个维表模板查询成功；参数及申请关系保留。通过官方适配器同步27个数据集和6个模板canonical。
- market2lark version 238372、exec_file 915692、源码 b75bc89592913dff3f26cbcc24e03db3428a1fd500e123ae9dea433d58e89c57；唯一立即执行185633773及自然SCHEDULE成功，最新Base绑定执行185647392，全量20603行、45字段、11页，分期为20261127期12905行、20261204期7698行。受控adopt为1204，7个线索消费者解析新版本，9个实际Windows路由、原配置和独立进量绑定保持；本轮无手动群消息。
- 更新1204当前片段、清单、指标说明、契约来源Hash和生成索引/catalog；渠道等价性仍为pending_confirmation，历史记录及0726_legacy保留。

## 2026-12-04 数据地图字段补充

- 使用数据地图 `tableV2/searchTableList`、`normalColumns`、`partitionColumns` 和 `getDdl` 接口刷新物理表字段信息。
- 覆盖 `knowledge/tables` 中 2 张物理表文档；追加 428 个数据地图字段，回填类型 0 处、字段说明 0 处。
- 复扫结果为字段缺口 0、类型占位 0、说明占位 0。
- 未覆盖 `temp_table.*` 临时表文档；临时表字段仍以本地 Excel、SQL 使用场景和人工维护规则为准。

## 2026-12-04 CRM Lakehouse迁移候选表登记与使用边界

- 本域新增 `bdg_ba.app_crm_trace_lead_full_link_data_hf`、`bdg_ba.dim_crm_lead_info_hf` 物理表文档，分别依据数据地图表ID `38017`、`36956` 登记255、173个字段（含分区），并更新表索引。
- 记录留痕粒度、三类期次、三个分配角色、查询范围要求与新线索表缺少截面通信字段的迁移限制；保留本域独立的消费场景。
- 字段、索引、manifest和共享中性物理catalog按受治理流程生成与验证。业务样本、指标对账结果和账号权限回执留在本次runtime，不作为永久业务等价契约。

## 2026-12-18 模板取数 stable canonical SQL 同步（模板 7689）

- 线上 `published` 模板 `业财用户出单明细`（id `7689`）回读 SQL SHA-256 为 `9509e341ca26e066465a5e5c09b74035adf95e7e3c4cd9a03b4afd9e544cc414`，只保留稳定入口 `resources/raw_sql/template_query_market_finance_order_detail.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-12-18 模板取数 stable canonical SQL 同步（模板 7808）

- 线上 `published` 模板 `市场运营专用_多维全链路分析`（id `7808`）回读 SQL SHA-256 为 `86213a5883ef5620f524dfe50ea237ca6de4742fbf7d694dec6fbf18ee885278`，只保留稳定入口 `resources/raw_sql/template_query_market_wide_analysis.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-12-18 模板取数 stable canonical SQL 同步（模板 8866）

- 线上 `published` 模板 `AI分析市场顾问部分周期转化数据`（id `8866`）回读 SQL SHA-256 为 `6a2fa0d5cf4837ff953aec6e3744b8d1cdb0638197b4dc90f8c11489e95a1581`，只保留稳定入口 `resources/raw_sql/template_query_market_period_conversion.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-12-18 模板取数 stable canonical SQL 同步（模板 8882）

- 线上 `published` 模板 `AI分析市场顾问部多科用户成单数据`（id `8882`）回读 SQL SHA-256 为 `033763f2c29c80e9af6652445dfef203f21fa42662c016c79de5d7aa3ec5546e`，只保留稳定入口 `resources/raw_sql/template_query_market_multi_subject_order_user.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-12-18 模板取数 stable canonical SQL 同步（模板 8948）

- 线上 `published` 模板 `馒头_订单明细_流水时间`（id `8948`）回读 SQL SHA-256 为 `979f10a42007350e45c9d50dfe6f4d50c9393ae19de862c4d4a79b4b47f62e74`，只保留稳定入口 `resources/raw_sql/template_query_market_mantou_order_detail_trade_time.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-12-18 模板取数 stable canonical SQL 同步（模板 9002）

- 线上 `published` 模板 `AI分析市场顾问部_宽表`（id `9002`）回读 SQL SHA-256 为 `b38369975e5fb37cea601619c03002455a295cfbbe4710603386d4b0f1b5631c`，只保留稳定入口 `resources/raw_sql/template_query_market_wide.sql`。
- 本次清理日期后缀历史副本 0 个；历史 SQL 文本不进入知识库，也不作为路由入口。
- 保存后已重建反向索引、共享 catalog、唯一版本审计、域内 integrity 和完整 Text2SQL 栈。

## 2026-12-18 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2054, 2132, 2253, 2293, 2310, 2344, 2345, 2424, 2461, 2623, 2634, 2683, 2688, 2774, 2809, 2812, 2836, 2883, 2885, 2886, 2890, 3039`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。


## 2026-12-18 17:19:14 20261218渠道规则与生产验收

- 当前飞书1204历史行已追改为212条；1218较当前1204新增4条修改5条，较上次实际部署211条新增5条修改7条。共享规则216条、149个分支标签、含ELSE150个文本标签。末条菁英市场流量与第7条菁英自然流条件相同，保持来源优先级。原始1218 SHA 69540f1c4badf3287eea3e7b44d0266c8503768e5a3b635800d2a8810f782cc2，融合SHA 2ed1a7ba64cae9937fd7cc8947ae1b1940c556a608a6bdcb29d2dd1563c7ccef，收尾rev 58。
- 39个定向例子、13,068组空值和重叠组合通过。7处独立专用CASE的84项适用性检查保留现有分类。实时22个共享SQL更新、4个独立专用SQL和3669维表SQL刷新，27个目标全部最新SUCCESS；2886及2890续期至2027-03-18。2054实时39字段与起点保留；2344实时25字段与两处218条CASE及原退款覆盖保留。原部门、NULL、Join和粒度保留。
- 3个共享模板原ID发布、候选及发布后实测，3个维表模板查询成功，已有参数和申请关系保留。7808首次336秒，单行COALESCE优化同分区12,514条归因差异0，原ID再次发布后43秒成功。官方适配器同步27个Data Center、6个模板canonical。
- market2lark version 248155、exec_file 961853、源码 bf5b539c834457510459190f5f3ded333db521f1ae64712109e5990b631fc086；立即执行189054372及SCHEDULE 189075892终态成功，当前Base全量16684行、47字段、9页，分期20261218期13300行、20261225期3384行。兼容45字段清单及47字段完整清单、READY标记均核对通过。最新1218共享release完成受控登记，9个线索入口、11个渠道入口、2个启用Windows批次及原配置回读通过。
- 同步1218规则片段、清单、说明、合同来源Hash及生成索引/catalog。channel_map等价性仍为pending_confirmation，历史记录及0726_legacy保留。

## 2026-12-19 数据中心 stable canonical SQL 同步

- 按已审阅同步计划原子更新 model_id：`2054`；每个 model_id 只保留稳定 canonical 路径。
- 写入后已强制重建反向索引和目录，并运行唯一版本审计、域内 integrity 与完整 Text2SQL 栈验证。

## 2026-12-19 外呼过程数据看板服务阶段漏斗

- [数据集 2054](../../resources/raw_sql/data_center_market_2054.sql) 按最新私海阶段累计。690 与 700 计入深沟、双沟和到课，950 与 1050 计入所有五层，955 不计入。五层共用有效线索数作分母。
- [五项口径](../metrics/outbound_call_process_metrics.md#2054-外呼服务阶段累计漏斗)与[飞书说明](https://gaotuedu.feishu.cn/wiki/SrwRwdncuieawjkt1IMckqcfnpd)同步。新增本模型五项指标的语义契约和检索用例，区分服务阶段到课与首节行课到课。
