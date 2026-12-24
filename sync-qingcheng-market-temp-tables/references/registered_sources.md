# 已登记来源、目标与质量门禁

本页是人工可读索引；`workflow_registry.json` 是机器执行真源。历史消息 ID 和行数只是设计证据，运行时必须重新检索对应精确群聊中的最新匹配消息。

## 固定身份与群聊

| 领域 | 群聊 | 精确 chat_id | 默认来源人 | open_id |
|---|---|---|---|---|
| 青橙项目部 | 青橙数据对接 | `oc_e604e064976c022ab4289fc2fb979332` | 郅玲玉、崔浩（全部六类表） | `ou_bf111effd2d71a52ee40c58c7cb4d105`、`ou_6ed2164f47fc0634ca45fd3cb02fa384` |
| 市场顾问部 | 市场顾问部临时表上传 | `oc_7b9873ee89b18d11cf60c8768c6eba9e` | 张君言 | `ou_04f543bec3cdd195bbdd53a582f68443` |
| 青橙行课显式来源名单 | 青橙数据对接 | 同上 | 郅玲玉、崔浩 | 同上 |

来源人、文件名和内容同时匹配，但群 ID 不匹配时必须拒绝。历史私聊仅用于建立市场映射和阈值，不是生产取件源；市场生产附件只能来自新群。

2026-12-10 起，郅玲玉和崔浩同时列入青橙六类表的维护人登记。前五类继续采用注册表现有的 `any_group_member` 来源接收策略，维护人列表用于审计；行课表继续按两人的显式名单校验。崔浩的上传审批身份单独登记于运行配置 `approver_ids_by_chat` 的青橙群项，仅在该群有效。

## 青橙七类表

| family_id | 登记源 | 本地累计工作簿 | 平台临时表 | 合并作用域 |
|---|---|---|---|---|
| `personal_period_goal` | `个人期度目标表.xlsx` / `个人期次目标表.xlsx` | `D:\GAOTU\19003_青橙项目部看板维护表格\qing_goal.xlsx` | `lvshuai01_qing_goal` | 源 `qici` 切片 |
| `team_period_goal` | `团队期度目标表.xlsx` / `团队期次目标表.xlsx` | `...\qing_team_goal_qi.xlsx` | `lvshuai01_qing_team_g_qi` | 源 `qici` 切片 |
| `team_month_goal` | `团队月度目标表.xlsx` / `月度目标表.xlsx` | `...\qing_team_goal_moth.xlsx` | `lvshuai01_qing_team_goal` | 源 `month` 切片 |
| `result_architecture` | `全员结果数据架构.xlsx` | `...\qing_team_jg.xlsx` | `lvshuai01_qing_team_jg` | 源 `qici` 切片 |
| `period_architecture` | 青橙带班架构文件 | `D:\GAOTU\19002_市场顾问部看板维护表格\jiagou_db.xlsx` | `lvshuai01_jiagou_db` | `dept_1=青橙项目部` 且源 `qici` |
| `course_schedule` | 郅玲玉或崔浩发送的群内 Excel 附件（文件名含行课语义，见 `course_schedule_source.md`） | `D:\GAOTU\19003_青橙项目部看板维护表格\qing_daoke.xlsx` | `lvshuai01_qing_daoke` | 历史累计源按 `qici` 切片追加 |
| `qing_channel` | 崔浩或吕帅发送的 `qing_channel.xlsx` / 渠道映射表 | `...\qing_channel.xlsx`（`data`） | `lvshuai01_qing_channel` | 按 `rule_name` 更新/追加，保留未出现的旧规则 |

2026-12-11 新增 `qing_channel`：仅接受青橙群内崔浩、吕帅的附件，两人均可预检和确认上传。附件活动工作表必须具有三列 `rule_name、channel_map、channel`，不使用期次字段；业务确认按新增/修改行维护。`rule_name` 必须唯一且三列均非空；同名规则更新其映射，新规则追加，源中未出现的历史规则不删除。`rule_name` 改名会新增规则，删除或改名清理须单独评审。平台上传仍覆盖合并后的完整本地工作簿，不能把增量附件直接 append 到平台。初始本地基线 `data` 为 127 行；不存在有效基线时继续阻断，不自动创建空基线或平台表。

前三类目标表保留数字月份前缀：`1月`–`12月`，并兼容 `01月`–`09月`。其他允许的名称装饰见下方统一规则；`0月`、`13月`、中文数字月份和其他扩展名仍不匹配。

青橙带班架构文件名同时接受四位和八位期次加“期”，例如 `0101期带班架构.xlsx`、`20270101期带班架构.xlsx`；名称前后已有的日期、版本及副本装饰继续适用。附件数据中的 `qici` 仍须为八位日期加“期”，来源、质量阈值、部门隔离、业务键及上传目标沿用原有门禁。

### 青橙文件名兼容

2026-12-10 起，青橙六类表同时接受以下本地维护名和业务名称，不需要先改回固定中文文件名：

| 文件族 | 可使用的维护名与补充业务名 |
|---|---|
| 个人期度目标 | `qing_goal.xlsx`、`qing_qici_goal.xlsx`、个人期度/期次目标（可省略“表”） |
| 团队期度目标 | `qing_team_goal_qi.xlsx`、`qing_team_g_qi.xlsx`、团队期度/期次目标（可省略“表”） |
| 团队月度目标 | `qing_team_goal_moth.xlsx`、`qing_team_goal_month.xlsx`、`qing_team_goal.xlsx`、团队月度目标（可省略“表”） |
| 全员结果数据架构 | `qing_team_jg.xlsx`、结果数据架构、全员结果架构（均可带“表”） |
| 期次带班架构 | `jiagou_db.xlsx`、`qing_daiban.xlsx`、`daiban.xlsx`、带班架构表 |
| 到课/行课 | `qing_daoke.xlsx`、`daoke_t_one_six_qing.xlsx`，以及既有到课/开课/行课语义名称 |

上述名称可带青橙部门前缀、八位日期（支持 `YYYY-MM-DD`）、四位期次加“期”、合法数字月份前缀；可带日期、期次、`v2`/`v1.1`、最新/更新/修订/最终版、`副本`/`copy`、`(1)`/`（1）` 后缀，并兼容空格、下划线、短横线、英文大小写。仍只接受 `.xlsx`，随机名称、非法月份、双扩展名不匹配；一条消息命中多个文件族仍阻断。`qing_team_jg` 只对应结果数据架构，不能路由到带班架构。

结果数据架构允许累计来源按 `qici` 整期维护：来源总行数为 50–10000，逐期变化率仍为 35%，必要列、期次、前缀与重复键检查保持有效。2026-12-10 复核的崔浩附件为 34 期、4042 行；3922 行历史数据与当前目标一致，仅新增 `20261211期` 120 行。

初始盘点行数与历史探针证据归档于 [audit_history.md](audit_history.md)，不得替代运行时新鲜度检查。

## 市场本地工作簿与平台临时表全量映射

以下 8 个参与本工作流的本地文件与平台表名各自唯一，组成严格一一映射。`pingyou_jg` 已退出群内预检和上传，由张君言直接维护 `zhangjunyan01_pingyou_jg`；本地旧文件不自动映射到该表。

| 本地文件 | 大航海完整表名 | 当前用途 |
|---|---|---|
| `ceshiqudao_pingyou.xlsx` | `temp_table.lvshuai01_ceshiqudao_pingyou` | 仅登记映射 |
| `cost.xlsx` | `temp_table.lvshuai01_cost` | 自动维护文件族 `market_cost` |
| `daoke_1_6_t.xlsx` | `temp_table.lvshuai01_daoke_1_6_t` | 自动维护文件族 `market_attendance_schedule` |
| `jiagou_db.xlsx` | `temp_table.lvshuai01_jiagou_db` | 自动维护文件族 `market_period_architecture`；与青橙按 `dept_1` 共享 |
| `jiagou_xinren.xlsx` | `temp_table.lvshuai01_jiagou_xinren` | 仅登记映射 |
| `jiagou_zx.xlsx` | `temp_table.lvshuai01_jiagou_zx` | 仅登记映射 |
| `jinliang_goal.xlsx` | `temp_table.lvshuai01_jinliang_goal` | 自动维护文件族 `market_lead_goal` |
| `plan_id.xlsx` | `temp_table.lvshuai01_plan_id` | 自动维护文件族 `market_plan_id` |

以上 `lvshuai01_*` 目标均已按导入历史及字段类型核验，历史核验细节见 [audit_history.md](audit_history.md)。

机器真源是 `workflow_registry.json.local_temp_table_inventories.market_consultant`。加载注册表时必须同时验证：

- 本地文件名不重复；
- 平台 `lvshuai01_*` 名称不重复；
- 5 个 `managed` 映射与对应文件族的本地路径和平台目标完全一致；
- 3 个 `mapping_only` 映射没有 `workflow_family_id`，且继续处于延迟自动化列表。

`mapping_only` 只解决身份映射，不构成自动同步或上传授权。若以后要让张君言维护这 3 张表，必须先补齐精确来源文件规则、来源质量阈值、合并策略、验证规则和测试，再把范围改为 `managed`。

## 市场五类自动维护表

| family_id | 登记源文件名 | 本地累计工作簿 | 平台临时表 | 合并模式 |
|---|---|---|---|---|
| `market_cost` | `cost.xlsx` | `D:\GAOTU\19002_市场顾问部看板维护表格\cost.xlsx` | `lvshuai01_cost` | 源 `qici` 切片 upsert |
| `market_period_architecture` | `daiban_jg_db.xlsx` / `daiban.xlsx` / `MMDD期带班架构.xlsx` | `...\jiagou_db.xlsx` | `lvshuai01_jiagou_db` | 活动工作表可为 `zhengzhou` 或 `Sheet1`；只处理新增/变更源切片；目标限定 `dept_1=市场顾问部` |
| `market_attendance_schedule` | `daoke_1_6_t.xlsx`（兼容编号后缀） | `...\daoke_1_6_t.xlsx` | `lvshuai01_daoke_1_6_t` | 只处理新增/变更源切片 |
| `market_lead_goal` | `leads_goal.xlsx` / `MMDD期人产.xlsx` | `...\jinliang_goal.xlsx` | `lvshuai01_jinliang_goal` | 源 `qici` 切片 upsert |
| `market_plan_id` | `plan_id.xlsx`（兼容 `-N` 后缀） | `...\plan_id.xlsx` | `lvshuai01_plan_id` | 只处理新增/变更源切片 |

同名文件可能在同一期次内多次修订，选择必须以消息时间和位置确定最新版，不能按文件名首次命中。历史私聊盘点与初始样本回放记录见 [audit_history.md](audit_history.md)。

现有共享 `jiagou_db.xlsx` 的 operator 基线包含 1 个大写邮箱前缀错误和 231 个 `qici+employee_email_name` 重复键组。这些是已记录的目标基线，不得新增或扩大；架构候选采用前后错误签名和数量回归比较，若无法证明未回归则阻断，不得把基线问题解释为来源正常。

## 字段、键与共享表保护

完整字段顺序、别名、常量列和校验规则见注册表。关键保护如下：

- 所有文件族先校验登记业务键唯一；任何新增重复键阻断。
- `jiagou_db.xlsx` 是跨部门共享载体。青橙和市场分别按 `dept_1` 作用域替换，另一领域所有行必须字节语义等价地保留。
- 市场带班架构源缺少 `dept_1`，仅允许 `dept_2` 属于已登记市场组织集合的行进入候选，再补 `dept_1=市场顾问部`。
- 市场到课键为 `qici+qudao+grade+begin_time+dow+ke_1+channel`。
- 分配计划键为 `year+qici+group_id`。
- 平台上传总是使用验证后的完整本地累计工作簿、`target-mode=reuse`、`import-mode=overwrite`，禁止把单次附件直接按平台 append 上传。

## 四类来源质量门禁

| 文件族 | 最大年龄 | 总行数下界–上界 | 最大逐切片相对变化 |
|---|---:|---:|---:|
| 青橙个人期度目标 | 360 小时 | 50–2000 | 50% |
| 青橙团队期度目标 | 360 小时 | 10–500 | 50% |
| 青橙团队月度目标 | 840 小时 | 5–200 | 50% |
| 青橙全员结果架构 | 360 小时 | 50–10000（累计） | 35% |
| 青橙带班架构 | 360 小时 | 20–800 | 35% |
| 青橙行课 | 240 小时 | 20–10000 | 50% |
| 青橙渠道映射 | 360 小时 | 1–2000（增量附件） | 50%（逐 `rule_name`，唯一键各 1 行） |
| 市场成本 | 360 小时 | 10–200 | 60% |
| 市场带班架构 | 360 小时 | 100–9000 | 35% |
| 市场到课 | 360 小时 | 下界 5000；上界随累计基线增长 | 35% |
| 市场进量目标 | 360 小时 | 5–100 | 50% |
| 市场计划 ID | 360 小时 | 50–200 | 50% |

相对变化优先使用目标同一切片；新切片使用目标最新切片。必要列空值阈值按文件族登记在注册表，大多数关键字段为 0；青橙个人目标的少数组织层级列允许 2%。任何阈值缺失、来源过期、行数越界、变化超限、必要列空值超限或无可用基线都阻断。

市场到课为完整累计来源：总行数上界等于已接受的来源切片基线总行数，加上最多 3 个变更期次的增长余量；每个期次的余量为基线最新期次行数乘以 1.35 后向上取整。基线缺失、切片行数不完整或总数不一致时阻断；来源不得删除历史切片，新增或变更期次仍须通过原有切片、键、空值及相对变化门禁。基线仅在成功上传后更新，Plan 继续绑定基线文件哈希。

这些阈值是异常阻断线，不是业务目标。已确认的组织扩张或课程规模变化必须先评审并修改注册表和测试，再生成新 Plan；运行时不得临时放宽。历史上针对单条来源消息登记过的有限范围例外评审记录归档于 [audit_history.md](audit_history.md#来源消息级有限例外评审记录)。

## 来源切片基线

`source_slice_baselines.json` 保存市场带班架构、到课和计划 ID 的初始来源切片行数与 SHA-256，不保存业务行内容。只有成功完成生产上传后，运行时基线才能原子更新。

初始种子只用于尚无该状态文件更新回执的新环境。如果运行时状态文件缺失，而标准运行目录中存在指向该状态文件的有效历史更新回执，预检必须阻断并提示恢复经核验的基线，不得静默回退到旧种子。恢复时只更新已核对的文件族，保留其他文件族的现有状态，并重新生成 Plan。

- 来源删除任一登记历史切片：阻断。
- 单次变更切片数超过登记上限：阻断。
- 非最近窗口的历史切片发生变化且不在审查白名单：阻断。
- `market_plan_id` 的 0529/0605 两期有一次性 `bootstrap_pending`，用于修复现有目标中 6 条期次前缀错误；只有成功上传后该标记才消失。

## 阶段边界

- `plan`：读飞书、下载到 runtime、读目标、生成 staged 候选与哈希；不改本地维护工作簿、不上传。
- `apply-local`：精确 Plan 哈希、来源/目标/基线无漂移、质量门禁仍有效，才可备份并原子替换。
- `upload`：精确本地回执哈希、目标读回一致、群内无更新，才可逐表上传。
- 多表平台覆盖不是原子事务。失败回执必须明确已成功、失败和未执行列表。
- 若本地应用成功，但上传仅在打开“临时表”入口时超时且确认尚未提交导入，按 [cli_runbook.md](cli_runbook.md#上传入口超时恢复-plan) 生成单表恢复 Plan；其他阶段或结果不确定的失败不适用此恢复方式。
