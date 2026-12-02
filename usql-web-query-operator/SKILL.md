---
name: usql-web-query-operator
description: Execute governed USQL, templates, Data Center and BI operations, maintain an owned Tiangong2 task, and query/export OES achievements through Outlook Excel to full Feishu Base replacement. Business SQL and metric semantics come from the resolved domain Skill.
---

# USQL Web Query Operator

## 角色

本 Skill 是公司 SQL、Data Center 和 Taitan BI 的平台执行层。它管理浏览器登录态、页面/API 适配、运行状态、结构化错误、Hash、回读、回执和生产写入门禁。

业务 SQL、指标、范围、渠道、期次和 Join 语义必须由领域 Skill 提供：

- `market_consultant`：`market-consultant-dashboard-sql`
- `qingcheng`：`qingcheng-dashboard-sql`
- `jingpin_department`：`jingpin-dashboard-sql`（仅查询，不注册 Dashboard/Data Center 写适配器）

域未解析时只允许读取中立物理事实，不得生成或执行生产 SQL。

## 先读路由

按任务只读取对应 reference，不要全量打开脚本或全部文档：

| 任务 | 必读 reference | 稳定入口 |
|---|---|---|
| OES 登录态、日期筛选、分批导出、Outlook Excel 下载、Base 全量覆盖与便携运行包 | [oes_achievement_export.md](references/oes_achievement_export.md) | `scripts/oes_achievement.py`；`scripts/run_oes_base_job.py`；`scripts/build_oes_deployment.py` |
| CAS CLI 与 Agent 网关只读查询、完整小结果和文件、按已签发回执续查、精确表结构及分区/枚举探查 | [agent_gateway_query.md](references/agent_gateway_query.md) | `scripts/usql_web_query.py` 的 doctor、login、run、resume、read-result、probe |
| SQL 执行、错误、小结果下载 | [sql_query_execution.md](references/sql_query_execution.md)；有 QueryPlan 再读 [query_plan_contract.md](references/query_plan_contract.md)；追踪和结果工件见 [text2sql_runtime_artifacts.md](references/text2sql_runtime_artifacts.md) | `scripts/usql_web_query.py` |
| 模板 SQL、永久参数化模板创建/发布/回读、模板市场、Skill stable canonical 同步、大结果下载 | [template_query.md](references/template_query.md) | `scripts/usql_web_query.py` |
| 手工临时表检查或上传 | [manual_temp_table_registry.md](references/manual_temp_table_registry.md) | `scripts/usql_web_query.py` |
| 已确认临时表更换维护账号后的本地知识迁移、重复文档合并 | [temp_table_knowledge_migration.md](references/temp_table_knowledge_migration.md) | `scripts/usql_web_query.py` |
| 数据地图/Data Center 本地知识同步 | [data_knowledge_sync.md](references/data_knowledge_sync.md) 和 [domain_adapters.md](references/domain_adapters.md) | `scripts/usql_web_query.py` |
| 远端既有数据集替换 | [data_center_replacement.md](references/data_center_replacement.md) | `scripts/usql_web_query.py` |
| 已启用但过期的数据集同步周期续期 | [data_center_schedule_renewal.md](references/data_center_schedule_renewal.md) | `scripts/usql_web_query.py` |
| 同时明确授权收紧时间/期次下限和过期续期，需先实测候选的独立恢复 | [data_center_period_renewal.md](references/data_center_period_renewal.md) | `scripts/usql_web_query.py` |
| 远端新建数据集与首抽 | [data_center_creation.md](references/data_center_creation.md) | `scripts/usql_web_query.py` |
| 看板扫描、配置画像、编辑页公式 | [platform_profile.md](references/platform_profile.md) | `scripts/read_dashboard.py` |
| 青橙转化数据 2460 的共享接量人力兼容字段切换与版本回读 | [dashboard_receiving_key_workflow.md](references/dashboard_receiving_key_workflow.md) | `scripts/read_dashboard.py` |
| 既有看板设计、Diff、草稿 Apply、同模型透视表追加、发布 | [dashboard_change_workflow.md](references/dashboard_change_workflow.md) | `scripts/read_dashboard.py` |
| P4A/P4B 写能力和沙箱取证 | [dashboard_write_capabilities.md](references/dashboard_write_capabilities.md) | `scripts/read_dashboard.py` |
| P4C 从零构建看板 | [dashboard_build_workflow.md](references/dashboard_build_workflow.md) | `scripts/read_dashboard.py` |
| Tiangong2 数据开发项目/文件夹/任务/代码/版本/调度只读探查 | [tiangong2_task_exploration.md](references/tiangong2_task_exploration.md) | `scripts/tiangong2_task.py` |
| Tiangong2 自有 Python 任务 query_sql 限定保存、非敏感源码精确补丁、周期调度单阶段保存、一次维护会话、版本提交、发布、受控调试执行、执行记录与日志回读 | [tiangong2_task_operations.md](references/tiangong2_task_operations.md)；诊断与端到端验收另读 [tiangong2_python_task_diagnostics_acceptance.md](references/tiangong2_python_task_diagnostics_acceptance.md) | `scripts/tiangong2_task.py` |
| 所有命令的快速索引 | [command_reference.md](references/command_reference.md) | 三个入口的 `--help` |

只有修改命令、排查 selector 漂移或文档不足时，才读取对应 `scripts/**/commands/*.py` 和邻近 helper。

## 不可绕过的安全边界

- 密码、Cookie、Token、登录态、截图、SQL 结果和下载文件不得进入 Skill 目录。
- SQL 网页登录态固定保存在 `C:\Users\Ludim\.codex\runtime\usql-web-query-operator\state.json`；通用 Playwright 不得读取、替换或管理它。
- Tiangong2 任务入口只读取 `usql_api.env` 的 `# tiangong2 Web Query (Playwright) credentials` 精确区段，并使用独立 `runtime\usql-web-query-operator\tiangong2-task\state.json`；不得复用 USQL/Data Map 状态或普通 dotenv 的首个同名账号。
- OES 和公司 Outlook 均读取 `# mi.gaotu100.com OES Web Query (Playwright) credentials` 精确区段，分别使用独立 `oes-achievement/state.json` 和 `oes-outlook/state.json`。邮件下载仅匹配本人邮箱中的 OES 导出；超过 1 万条按连续毫秒时间区间分批，每批以稳定 `--run-key` 保存单次提交和续跑回执，所有附件及合并 XLSX 必须与完整 OES 查询核验后才能报告完成。
- OES `sync-base` 从 Base“导出配置”读取固定开始时间，截止本次运行时刻；原表完整备份/删除与 OES/邮件链路并行，确认表空后原生批量写入全部 Excel 字段。写入/删除每批最大 500 条、完整读取每页 2000 条且检查 `has_more/next_offset` 和版本；完整远端回读 13 个字段的多重集合一致才完成。同一表写请求串行，结果不确定时停止自动重复操作。便携包内置私有 Python/依赖，优先使用 Edge 和官方 CLI，不含凭据或登录态；Python 业务命令本身不注册任务。
- OES Base 同步按完成时刻自动清理本目标已完成且全字段核验成功、超过 7 天的完整任务缓存，精简完成索引另存并长期保留，防止旧标识重复导出；失败/待恢复任务及凭据/登录态不清理。每天保存元信息 JSONL 日志，默认保留 30 个日历日；`clean-cache` 为共用目标锁的本地维护入口，不访问远端。配置、保留边界、索引与日志路径见 OES reference 和部署说明。
- OES 便携包含 `Install.cmd` 图形安装/维护向导、固定版本离线运行时、每 30 分钟任务模板及只生成 XML 的配置脚本。未来执行电脑由部署者确认目标覆盖、完成本人授权/验证码与首次 13 字段验收后，向导才注册/启用 pythonw、Hidden、InteractiveToken、IgnoreNew 任务；电源备份/调整须勾选并经 UAC，支持恢复。官方 CLI 使用本安装专属 profile，密钥经 stdin 传入。只读检查不启停任务；制作交付包、PrepareOnly 和测试不注册真实任务或修改开发机电源。详细部署边界见 OES reference。
- Tiangong2 探查客户端仍只有读取接口白名单；`explore` 递归读取当前代码、版本、调度、资源和项目质量清单，源码在 runtime 落盘前脱敏。探查路径上的 save/new/update/delete/run/submit/publish 等接口必须在网络调用前阻断，探查结果不得自动写入业务知识库。
- Tiangong2 运维读取使用独立的 Nezha 精确白名单；执行记录列表必须绑定当前账号拥有的精确项目/一级目录/menu/task，完整日志还必须绑定 exec/stage。记录与日志脱敏后只进入专用 runtime。`plan-task-query-update`/`apply-task-query-update` 只允许 Python 任务中唯一 `query_sql` 三引号正文变化，并证明其余 Python、公司默认参数块和资源语义不变。每次 query_sql 计划还必须提供与 SQL Hash 精确绑定的结构化质量审阅：先证明粒度、顺序列契约、不变量和证据，再用 `code-simplifier` 或等价结构化审阅消除重复处理；Spark AST 门禁不可绕过地拒绝多语句、物理表 `SELECT *`、`SELECT DISTINCT *`、占位符变化和输出契约漂移，并要求对重复物理扫描、三路以上同源 `UNION ALL`、大结果最终排序或结构复杂度回退逐项给出准确性必要说明。静态通过不得冒充运行时性能通过。
- Tiangong2 开发页调度保存使用 JSON `task/saveScheduleConfig`，只允许 `plan-task-schedule-update`/`apply-task-schedule-update` 修改 `scheduleType`、`firstRunTime`、`endRunTime`、`runInterval`、`timeUnit`；保存后必须回读开发页配置。Nezha 周期调度同步使用保留前端动作的 JSON `task/schedule`，只允许 `plan-nezha-schedule-update`/`apply-nezha-schedule-update` 修改 `firstRunTime`、`endRunTime`、`runInterval`、`timeUnit` 并强制 `periodic=true`；保存后必须回读 `getSchedule`、`getTaskAndSchedule` 和 `listTaskAndSchedule`。`nextRunTime`、`formatRunInterval`、调度记录 ID 是平台派生或维护字段，不能由补丁控制。两处或三重回读不一致时不得宣称完全生效。执行器、重试、依赖、并发、资源、源码、版本提交/发布和任务执行均不在该能力范围内。
- Tiangong2 非 SQL Python 修复只允许 `plan-task-python-patch`/`apply-task-python-patch` 的精确文本替换：每个旧片段必须唯一命中，补丁不得含疑似密钥、不得改变 `query_sql`、公司默认参数块或资源绑定，投影源码必须通过语法检查，完整含密钥源码始终只在内存中投影并提交，计划与工件只保存片段 Hash 和长度。本 Skill 仍不提供完整源码文件替换、凭据编辑或任意 Python 写入入口。
- Tiangong2 权限分为四级：R 级只读；P 级使用单阶段精确 Plan Hash 与该阶段确认，调度保存只允许此模式；M 级由 `plan-task-maintenance-session`/`authorize-task-maintenance-session` 经用户一次确认激活，绑定精确自有任务、基线默认块、资源、有效期、操作白名单和调试执行预算，会话内每阶段仍生成精确 Plan Hash、执行漂移门和回读，但不再要求用户重复确认；X 级永久禁止跨负责人/跨一级目录、默认块或凭据修改、资源/权限变更、下游触发、既有执行重跑和任意完整源码替换。M 级到期、预算耗尽或出现请求已发出但状态不确定时立即停止，不能把一次授权复用于其他任务或后续无关需求。
- `plan-task-submit`/`submit-task` 绑定已保存源码与版本说明；`plan-task-publish`/`publish-task` 发布并回读唯一匹配版本；`plan-task-execution`/`execute-task-once` 只允许最新已发布源码产生一个新执行，固定不触发下游、不注入参数、不禁用 stage。保存、提交、发布和执行继续使用相互独立的单用途单次客户端；P 级确认或同一 M 级会话只替代人工确认，不替代任何阶段 Plan、Hash、漂移门、单次调用或端到端验收。
- 调度保存后的同源码重提仅通过提交命令的回执绑定模式：必须提供同一任务此前成功提交回执和其后已验证的开发页调度保存回执，在线核验源码、唯一待发布版本及实际 Nezha 调度一致；保留普通重复提交阻断。每份调度保存计划最多一次重提请求，须独立 P 级确认，持久记录尝试且失败不自动重试；此能力不保存源码、不修改调度、不发布、不执行。
- QueryPlan 约束 `run` 以及 `run-with-fallback` 的每个独立 attempt：必须为受支持域、`status=executable`、`unresolved_slots=[]` 且 SQL SHA-256 完全一致。
- `run` 在浏览器启动前强制执行只读 SQL Policy；DDL/DML、命令语句、多语句、解析失败和未解析模板参数不得通过 audit 模式绕过。
- `run` 提交前必须稳定回读精确 SQL Hash 和引擎标签；一次运行只触发一次提交，平台受理后绑定一个新 Query ID，不得因页面响应慢而自动重复点击。
- 普通 `run` 永远只有一次 attempt，`fallback_once` 默认关闭。只有显式 `run-with-fallback` 才可创建最多两个相同 SQL Hash 的独立 attempt；每个 attempt 仍各自只提交一次并产生独立 QueryTrace 和 ResultArtifact，平台受理的 attempt 各自绑定独立 Query ID。
- `run-with-fallback` 只在 `result_unresolved` 或白名单明确暂态引擎错误后采用备用结果。`success_empty_verified` 默认停止；显式 `--empty-result-policy crosscheck-only` 只做一致性检查，备用结果不得下载或自动采用。
- SQL 结果以精确 Query ID 的结果 API 为主、对应 UI 面板为辅；只有 API/完成状态证明 0 行时才能报告已验证空结果，API 与 UI 均无法确认时必须返回 `result_unresolved`。
- QueryTrace、SQL Policy Report 和 ResultArtifact 只记录 Hash、状态、列级元数据与脱敏结果证据，不保存问题原文、SQL 文本或结果行，也不构成任何后续授权。
- QueryPlan 不授予下载、模板、临时表、数据集、看板或权限写入能力。
- 直接下载同时要求结果不超过 1000 行；携带 QueryPlan 时还要求 `execution_policy.allow_download=true`。
- `profile-*`、数据地图和 Data Center 本地同步默认只写 runtime/dry-run；领域知识落点只由 [domain_adapters.json](references/domain_adapters.json) 决定。
- 领域适配器解析成功不构成知识写入、Apply 或 Publish 授权；metadata、路径或域不匹配时必须失败，不得猜测回退目录。
- DashboardProfile、DesignSpec、ChangePlan、BuildPlan、Data Center Plan 和 Receipt 都是证据工件，不是下一阶段授权。
- 看板 Apply 只写 draft，Publish 必须独立命令和独立确认。
- P4B `apply-dashboard-change` 只允许九类 `verified/allowlisted` 既有对象窄修改；另有独立的 `sync-pivot-fields-draft` 专用透视表同步入口，必须通过其精确 manifest Hash 和专属 capability registry 门禁，不扩展通用 ChangePlan Apply。
- `plan-pivot-append` / `apply-pivot-append` 是独立草稿入口。在同域同模型看板间追加一张透视表，要求现有目标公式等价、一个局部动态筛选器、精确 Plan Hash、已验证 capability 和筛选结果回读。
- `plan-period-date-rebind` / `apply-period-date-rebind` 只处理市场顾问部同一模型的一个共享期次筛选器和它关联的日期维度。正式草稿写入须有完整画像、精确 Plan Hash、专属 capability、指定期次取值和已发布 schema 回读；沙箱验证必须恢复原始配置。
- `plan-pivot-ratio-draft` / `apply-pivot-ratio-draft` 只处理市场顾问部一张既有透视表的物理指标比率、目标列和百分比表头。当前只在明确命名的沙箱中验证；没有独立正式草稿证据前，生产 Apply 保持 blocked。使用独立 Plan Hash、owner 身份校验、回读对账和专属 capability；公式数据及写入回执留在 runtime。
- `plan-conversion-ratio-draft` / `apply-conversion-ratio-draft` 只处理市场顾问部已隔离草稿中现有转化率的达标量分母。当前只在明确命名的沙箱中验证；生产 Apply 保持 blocked，直到另有正式草稿验证证据。必须核对全部共享引用、原占比口径、保存前业务值及发布版公式隔离。
- P4C 使用独立创建 Saga；失败不自动删除资源，Receipt 必须列出孤立资源和人工清理要求。
- Data Center 替换和创建分别要求独立只读 Plan、精确 Hash、`--confirm-production-write`、保存后回读、立即执行和新的 `SUCCESS`。
- `sync-data-center-sql --write` 只写本地业务 Skill，绝不等于远端生产写入。
- 模板 SQL 写入 Skill 只允许通过 `sync-template-sql` 的精确模板 ID/名称、`published` 回读、计划 Hash 和 `--write` 门禁；canonical 文件必须是已登记域 `resources/raw_sql/template_query_<domain>_<name>.sql` 的稳定路径，日期副本会在同一 Apply 中清理，旧 SQL 文本不进入计划、回执或知识库。
- `fetch-template-sql` 和 `fetch-market-template-sql` 的输出仅属于 runtime 临时回读；若目标路径位于业务 Skill，会在浏览器写文件前阻断，避免绕过 stable canonical 同步。
- 永久参数化模板创建或原地更新必须依次经过只读 Plan、精确 Plan Hash 与生产写确认、未发布模板回读、独立 Publish 确认和发布后回读；原地更新必须绑定精确模板 ID、名称、当前状态及基线 SQL/元数据 Hash，保留模板 ID 与既有申请权限；创建、更新与发布失败均不得自动下线、删除或回滚远端模板。
- 模板大结果下载必须强制执行临时模板 `offline -> delete`；清理失败则整个命令失败。
- 只在显式 `--debug-artifacts` 时保存截图；CAPTCHA、MFA 和风控只识别并报告。

## 领域注册适配器

执行器代码不得直接硬编码业务 Skill 根目录。统一通过 `_shared/domain_adapters.py` 加载 `references/domain_adapters.json`：

- 验证 target、domain、Skill 名称和 metadata；
- 验证相对知识路径不能包含绝对路径或 `..`；
- 验证看板知识文件夹归属唯一；
- 为看板画像写回、数据地图同步、Data Center canonical SQL 同步和 P4C 上游绑定提供同一领域根目录。

注册表只保存路由和平台范围，不保存业务指标或 SQL 语义。新增领域必须先有独立业务 Skill、稳定 `domain_id`、领域测试和经审阅的知识写回范围。

SQL 取数接口默认使用 `presto-lakehouse`，并由 `references/query_engine_fallbacks.json` 与 CLI 一致性校验共同约束。当前用户已确认 `presto` 与 `presto-lakehouse` 使用等价目录：显式 `run-with-fallback` 时，默认 primary `presto-lakehouse` 的一次性备用为 `presto`；显式选择 `presto` 时仍可反向使用 `presto-lakehouse`。`doris-presto` 只能由 `--engine`/`--fallback-engine` 显式选择，或经审阅写入领域 override。注册表解析不扩大 SQL、下载或生产写权限；普通 `run` 始终只有一次 attempt。

## 标准协作顺序

1. 用领域 Skill 解析需求并生成经验证的 SQL/QueryPlan/DesignSpec。
2. 用本 Skill 运行只读 Plan、画像、探查或 SQL。
3. 审阅精确身份、Hash、差异和 capability。
4. 用户可选择单阶段 P 级授权，或对一个精确自有任务给出一次 M 级维护会话授权；后者在有效期与预算内覆盖已声明的源码保存、提交、发布和调试执行，不重复追问。调度保存是独立 P 级阶段，不由 M 级会话覆盖。
5. 回读目标并生成 Receipt。
6. Publish 或生产刷新仍是独立技术阶段；P 级需要单独确认，已激活的同一 M 级会话无需再次向用户确认，但必须重新计划、校验 Hash 并回读。

SQL 执行失败必须把结构化错误交回原领域 Skill 修复，不能通过切换领域绕过。登录过期时请求手工登录，不暴露凭据。

## 维护与验证

按 [仓库维护验证](../references/maintenance-verification.md) 选择与改动相关的检查。文档修改校验引用和 Skill frontmatter；代码修改运行受影响测试。Tiangong2 修改先覆盖对应身份、隔离、Hash、漂移、预算、单次调用与回读行为；全量测试已覆盖这些用例时不再单跑子集。

修改 CLI 或能力声明时，更新 `references/command_capabilities.json` 并运行 `scripts/build_command_reference.py` / `--check`。领域注册、知识同步、QueryPlan、看板或 Data Center 流程变化运行仓库完整 stack；它已经包含 operator 测试和两领域完整性检查，不叠加重复命令。

命令用法不明确、CLI 版本变化或已有参考与错误冲突时读取当前 `--help`；同一任务已确认且未变化的签名可复用。reference 不得扩大 CLI、Hash、授权或 capability registry 的权限。
