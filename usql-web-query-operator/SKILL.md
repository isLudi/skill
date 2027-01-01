---
name: usql-web-query-operator
description: 执行受治理的 USQL 查询与下载，管理 SQL 模板、临时表和 Data Center 数据集，探查、构建或修改 Taitan BI 看板，运维本人名下的 Tiangong2 任务，或导出 OES 业绩并同步飞书 Base。业务口径和 SQL 设计由对应领域 Skill 提供。
---

# USQL Web Query Operator

## 职责与范围

本 Skill 负责平台身份核验、查询执行、变更计划、受控写入、结果回读和回执。指标、渠道、期次、范围和 Join 口径由对应领域 Skill 确定；执行失败时将结构化错误交回原领域修正，不切换领域重试。

- `market_consultant` → [市场顾问部](../market-consultant-dashboard-sql/SKILL.md)
- `qingcheng` → [青橙项目部](../qingcheng-dashboard-sql/SKILL.md)
- `jingpin_department` → [精品班学部](../jingpin-dashboard-sql/SKILL.md)，仅支持查询，不提供看板或 Data Center 写入。

业务域未解析时，只查中立物理事实，不生成或执行生产 SQL。平台范围、知识目录和适配器由[领域注册表](references/domain_adapters.json)解析；身份、域、metadata 或路径不匹配时停止。

## 按任务选择入口

只读当前任务对应的操作文档。查命令用[命令索引](references/command_reference.md)，参数不明或版本有差异时核对当前 `--help`。具体看板、模型、字段、数量限制和验收样例以对应流程和已注册适配器为准。

### 查询与数据管理

使用 `scripts/usql_web_query.py`。

| 任务 | 操作文档 |
|---|---|
| 查询执行、错误诊断、引擎切换、小结果下载 | [SQL 执行](references/sql_query_execution.md)；按需查 [QueryPlan](references/query_plan_contract.md) 和 [追踪与结果工件](references/text2sql_runtime_artifacts.md) |
| CAS CLI、Agent 网关、完整行集与文件、按回执续查、表结构及分区或枚举探查 | [查询通道与有界探查](references/agent_gateway_query.md) |
| 读取模板、管理永久参数化模板、同步已发布版本、下载大结果 | [模板工作流](references/template_query.md) |
| 校验与上传手工临时表、迁移维护账号及合并本地表文档 | [检查与上传](references/manual_temp_table_registry.md) 或 [知识迁移](references/temp_table_knowledge_migration.md) |
| 同步数据地图字段、Data Center SQL 或看板画像到本地 | [知识同步](references/data_knowledge_sync.md) 与 [领域适配器](references/domain_adapters.md) |
| Data Center 数据集创建与首抽、既有 SQL 替换与刷新 | [新建](references/data_center_creation.md) 或 [替换](references/data_center_replacement.md) |
| 数据集续期 | [仅续调度](references/data_center_schedule_renewal.md) 或 [同时调整数据范围与续期](references/data_center_period_renewal.md) |

### 看板

使用 `scripts/read_dashboard.py`。先区分只读检查、修改既有看板和从零构建；修改前按[写能力说明](references/dashboard_write_capabilities.md)和[能力注册表](references/dashboard_write_capabilities.json)核对目标、操作、阶段和允许的接口。

| 任务 | 操作文档 |
|---|---|
| 扫描目录、读取看板结构、编辑页字段、公式、筛选器及取值，离线核对页签与透视表绑定 | [看板画像](references/platform_profile.md) |
| 设计变更、比较差异、追加或调整透视表、编排页签、关联筛选器、更新指标与展示、核验草稿及发布 | [既有看板变更](references/dashboard_change_workflow.md)；涉及共享字段迁移时查[字段切换与版本核验](references/dashboard_receiving_key_workflow.md) |
| 青橙运营侧分课程透视表、接量人力修复与独立沙箱演练 | [分课程透视表流程](references/dashboard_qingcheng_course_pivot_workflow.md) |
| 青橙「过程数据」渠道四页签、七个全局筛选器及独立沙箱演练 | [渠道模块流程](references/dashboard_qingcheng_process_channel_tabs_workflow.md) |
| 青橙「转化看板」渠道四页签对齐、全局筛选器、草稿 Apply 与独立发布核验 | [转化看板四页签流程](references/dashboard_qingcheng_conversion_tabs.md) |
| 既有看板草稿 SQL 数据集无损切换，含计算列与全局、局部筛选器 | [数据集切换流程](references/dashboard_dataset_rebind_workflow.md) |
| 新建看板、绑定数据集、创建组件并组装布局 | [新建看板](references/dashboard_build_workflow.md) |
| 评估接口支持范围、沙箱取证与恢复 | [写能力验证](references/dashboard_write_capabilities.md) |

数据集切换使用独立的 `plan-dataset-rebind`、`verify-dataset-rebind-sandbox`、`apply-dataset-rebind`。核对精确 Plan Hash、全量被引用物理列、专属 `verified/allowlisted/full` 能力、写前备份与漂移、全组件实时取值回读；只写草稿，失败时逆序补偿恢复，新建计算列不自动删除。通用 P4B `bind_dataset` 仍阻断。

通用变更和专用适配器各有适用范围。只使用与目标匹配、已验证且列入白名单的草稿写入路径。没有匹配项时，停在只读画像或方案阶段。不得借用其他看板的 ID、计划或回执，不能把沙箱验证当作生产许可。

### 任务运维与业绩导出

| 任务 | 入口与操作文档 |
|---|---|
| Tiangong2 项目、代码、版本和调度探查 | `scripts/tiangong2_task.py` · [只读探查](references/tiangong2_task_exploration.md) |
| 本人任务的 SQL 与 Python 受限补丁、调度、版本、执行和日志 | `scripts/tiangong2_task.py` · [任务运维](references/tiangong2_task_operations.md) 与 [诊断验收](references/tiangong2_python_task_diagnostics_acceptance.md) |
| OES 业绩查询、Outlook Excel 分批下载与合并、飞书 Base 全量替换及便携部署 | [OES 工作流](references/oes_achievement_export.md) · 按需使用 `scripts/oes_achievement.py`、`scripts/run_oes_base_job.py`、`scripts/build_oes_deployment.py` |

## 执行与验收

**身份与数据隔离。** 按各平台规定的精确凭据区段和独立登录态核验实际账号。通用 Playwright 不接管平台登录态。登录失效、验证码、MFA 或风控需要本人处理。凭据、登录态、查询结果、下载文件与截图不得进入 Skill；只在显式 `--debug-artifacts` 时保存调试截图。追踪工件只保留 Hash、状态、列级元数据与脱敏证据。

**查询。** 执行前核对领域、引擎、只读 SQL Policy 和精确 SQL SHA-256。QueryPlan 必须满足 `status=executable`、`unresolved_slots=[]`，每次尝试分别校验。审计模式不能放行写语句、多语句、解析失败或未解析参数。

- 默认 Web、`presto-lakehouse`。普通 `run` 只提交一次；通道选择与[引擎备用策略](references/query_engine_fallbacks.json)分开。仅显式 `run-with-fallback` 可按策略用相同 SQL 最多尝试两个引擎，各自保留 Query ID 和回执。
- 已受理的请求按原回执续查，不因超时重复提交。以精确 Query ID 的结果接口为主，页面为辅；无证据时报告 `result_unresolved`，不得当作零行。已验证空结果默认停止，交叉检查不自动采用或下载备用结果。
- 预览不等于完整交付。直接下载须由最外层 LIMIT 或可靠行数证据证明不超过 1000 行及计划上限，携带计划时还须 `allow_download=true`。大结果经授权走临时模板，必须完成 `offline -> delete`，清理失败须报告失败。

**写入。** 只读探查、生成计划、应用变更、发布分别处理。计划和回执是证据，不授予下一阶段权限。写前核对授权、目标身份、最新基线、精确计划 Hash 和差异；写后按目标回读并保存回执。发现漂移、超出范围或结果不确定时停止，不自动重试。

- 看板 Apply 只改草稿。核对受影响组件、共享引用、筛选结果、指标值及发布版隔离；失败只恢复确认为本次写入的状态，并验证原基线。新建资源不自动删除，回执列出遗留项。发布须独立授权和命令；缺少线上版本证据时不得以草稿回读宣称发布已验证。
- 修改既有数据集 SQL 前，先读取目标线上最新已保存的完整 SQL，按身份、时间和 Hash 固化基线，再编辑副本。创建或替换须明确生产写入授权，保存回读并核验新的抽取 `SUCCESS`。永久模板先回读未发布版本，再独立发布和核验，原地更新须保留原 ID 与申请权限。
- 画像、模板读取和知识同步默认只写 runtime 或预演。本地知识写回须明确授权，使用对应适配器、源 Hash、独占锁和失败回滚；本地同步不修改线上资源。
- Tiangong2 探查只读。运维绑定本人任务、目录、版本和执行阶段；单阶段授权或限时限额维护会话均须逐阶段计划、校验、单次调用和回读。调度变更和调度后重提仅限单阶段授权。禁止跨负责人、改凭据或默认块、替换完整源码、变更资源权限、重跑既有执行或触发下游。
- OES 导出按运行标识续跑，核对本人邮箱附件和合并结果。Base 全量替换须另获授权，先备份、清空并确认，再串行写入、完整分页回读并按全字段核对。制作部署包和离线测试不启用调度或改变电源设置。

## 维护

按[仓库验证规则](../references/maintenance-verification.md)选择检查。新增场景的目标限制、参数和验收步骤写入对应操作文档，入口只保留共性能力和路由。修改 CLI 时同步 [命令登记](references/command_capabilities.json) 并运行 `scripts/build_command_reference.py --check`；修改写适配器时核对证据 Hash，涉及共享契约、看板或 Data Center 时运行完整 Text2SQL 验证。
