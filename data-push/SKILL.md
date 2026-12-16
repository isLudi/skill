---
name: data-push
description: 按部门、渠道与执行面设计和维护本地 Python/Windows 及飞书妙搭数据推送。用于推送配置、预览、调度、投递、回执、迁移和渠道配置 Base；青橙本地批次按审定时段启动并每两分钟重试；业务口径与渠道特例从对应知识库读取。
metadata:
  short-description: "按部门与执行面隔离数据推送的配置、运行和回执"
---

# data-push

数据推送使用显式地址：本地为 `domain/local/channel_id`，妙搭为 `domain/miaoda/deployment_id/workflow_id`。先确认部门，再确认执行面与已登记资源；不要从群名、任务名、配色或现有代码反推归属。未登记的地址保持未就绪，不自动继承其他部门的口径或执行资源。

## 路由与知识库

| 目标 | 入口 |
|---|---|
| 市场顾问部 | [部门边界与渠道索引](references/departments/market_consultant.md)；业务语义走 [市场顾问部 SQL Skill](../market-consultant-dashboard-sql/SKILL.md) |
| 青橙项目部 | [部门边界与渠道索引](references/departments/qingcheng.md)；业务语义走 [青橙 SQL Skill](../qingcheng-dashboard-sql/SKILL.md) |

部门文件负责引导到对应渠道、报表及执行面的专项规则。指标定义、筛选范围、排名提醒、图片列与配色、群和时点、源表身份、任务状态及故障历史只写在所属部门或渠道知识库及受治理配置中，不写进本入口。

市场顾问部本地现行清单于2026-11-14登记8项任务，包含2项年级分块群播报、1项高中渠道分条播报、1项抖音私信全部年级合并播报、两个高阳团队、朱汉祺IP顾问播报（2026-12-03替换原陈瑞春IP任务）及APP进量播报。其余旧主管/顾问任务及上周同期对比继续退役；不能根据历史说明恢复17:50对比或旧13/17/21点群调度。现行设置统一从[本部门当前设置](references/departments/market_consultant.md#现行本地推送设置2026-10-29)与 `config/channels.json` 读取。

2026-12-11 新增 [B站初三主管和顾问](references/departments/market_consultant/bstation_grade9.md) 两项独立本地任务。两群每天14:00、19:00，周一至周四过程，周三至周日转化。两项外呼指标使用 `market2lark` 的47字段全量写入清单，原市场消费者的45字段清单继续适用。

## 按任务选择参考

| 工作 | 读取顺序 |
|---|---|
| 设计架构或迁移执行面 | [架构与隔离](references/architecture.md) → [扩展指南](references/extension-recipes.md) → 目标部门知识库 |
| 新增或修改本地渠道 | [本地渠道配置](references/channel-configuration.md) → [接口契约](references/interfaces.md) → 目标部门和渠道知识库 |
| 新增或修改妙搭部署 | [妙搭部署配置](references/deployment-configuration.md) → [妙搭云端播报](references/workflows/miaoda-broadcast-migration.md) → 目标部门知识库；平台操作走 lark-apps |
| 运营申请与技术参数 Base | [渠道配置中心 Base](references/channel-registry-base.md) → 目标部门知识库；Base 操作走 lark-base |
| 本地调度、重试、回执、状态与日志落盘 | [运行与验收](references/operations.md)（含日志存储规范）→ 目标渠道知识库 |
| Excel 按人私聊 | [Excel 分发](references/workflows/excel-distribution.md) |
| 妙搭静态看板刷新 | [妙搭看板](references/workflows/miaoda.md) |

只读取当前任务所需的参考文件；遇到缺失、过期或矛盾证据时再向对应部门知识库扩展。

## 配置与执行边界

- **2lark 原生 Base 批次默认值（2026-10-12）**：新开发及维护的 2lark 任务使用独立参数 `DELETE_BATCH_SIZE = 500`、`CREATE_BATCH_SIZE = 1000`，分别用于原生 `records/batch_delete` 与 `records/batch_create`；不要让删除和写入共用一个 `BATCH_SIZE`。这两个值分别是飞书官方[批量删除](https://open.feishu.cn/document/server-docs/docs/bitable-v1/app-table-record/batch_delete)和[批量新增](https://open.feishu.cn/document/server-docs/docs/bitable-v1/app-table-record/batch_create)接口的单次记录上限。所有正常删除和失败回滚删除都按最多 500 条切片，写入按最多 1000 条切片，尾批次取剩余记录。同一数据表串行请求，保留幂等、回执数量核验及完整读回；CLI 或其他封装接口按其自身限额处理。发布后用新计划执行、完整 stage 日志和独立 Base 回读核验写入，再按[上游绑定维护](references/operations.md#天宫版本与本地配置联动)一次更新该生产者的本地发布登记。消费者按稳定键读同一份登记。
- **全局提醒兜底（2026-10-11）**：提醒人不在群、无法唯一解析、账号无效、通讯录查询失败或群成员分页不完整时，保留该人的姓名文字；其他已核验且在群的人员正常使用原生 @。准备、发送前复核和回执校验均不得把这些人员异常作为阻断消息的条件，不要求手工开启开关，不自动邀请入群。所选提醒名单必须由「已核验 @＋姓名文字」完整覆盖。该规则适用于全部部门、渠道及后续新增推送，覆盖旧的「全部提醒人必须能 @」要求和自动邀请流程。机器人身份、目标群 ID、数据源、期次、发送窗口、幂等和实际投递回读继续独立核验。
- `config/channels.json` 登记本地渠道，部门配置位于 `config/departments/<domain>/<channel_id>.json`，入口位于 `scripts/channels/<domain>/<channel_id>.py`。`config/deployments.json` 登记妙搭部署和 workflow。两个注册表互不继承目标群、发送身份、任务、状态或授权。
- 聚合、指标、日历、图片、配色、排名和文案归部门 adapter 或部署模块所有；`scripts/lark_delivery/common/` 只承载中性传输能力。任务名、应用、自动化、台账和状态目录必须有明确且唯一的所有者。
- 纯计算、只读取数、预览、真实投递、启用调度、妙搭发布和启用自动化分别验收。前一阶段的成功不自动授权后一阶段；维护与测试不授权群消息、生产任务或发布。
- 群以稳定 ID 绑定，发送身份与源表分别核验。完整分页、同快照、上游证据、新鲜度、群成员、幂等、结果读回和不确定结果处理见 [运行与验收](references/operations.md) 与目标渠道规则。
- 2026-12-03以用户最终确认为准，高中主管APP改发APP高阳市场业务对接群，人工外呼改发自营TMK高阳群，KOC仍推原核心主管群；只换群，原文字提醒、原生@及人员姓名兜底均保留。各渠道和目的群独立准备、认领、幂等、回读及重试。先前私信要求撤销，旧私信认领不重放。APP与人工外呼进量群和时点不变，图片删除线索留存率列，详见市场部门当前配置。
- 每次运行的日志按 [运行与验收](references/operations.md) 的日志存储规范追加到机器本地 `paths.push_log_root`（数据盘、非系统盘、且在 `D:\GAOTU` 之外）；写日志失败只降级告警，不得阻断投递。任何跳过路径都必须留下可事后还原的记录。
- 同群多个渠道分别生成、发送和记回执；空渠道跳过必须有当期上游证据。失败、跳过和重试按渠道隔离，规则见 [本地渠道配置](references/channel-configuration.md)。
- Base 是需求和实施台账；生产事实源仍是受治理的本地配置。角色权限按部门失败关闭，只读候选不直接发布或启用推送；具体字段和权限方案见 [渠道配置中心 Base](references/channel-registry-base.md)。
- 飞书 Base、联系人、消息、身份和妙搭平台操作分别走 [lark-base](../lark-base/SKILL.md)、[lark-contact](../lark-contact/SKILL.md)、[lark-im](../lark-im/SKILL.md)、[lark-shared](../lark-shared/SKILL.md)、[lark-apps](../lark-apps/SKILL.md)。不要把凭证写入配置或预览产物。

### 青橙本地批次（2026-10-08 调整）

青橙项目部当前启用的本地过程批次：公海/私域/抖音私信六群及伙伴三群为周二至周四 `13:50`、`17:50`、`21:50`；专项三渠道仅 `13:50`（2026-11-26 取消图书，保留私域、抖音私信、公海）。每两分钟重试，窗口持续 50 分钟，跨小时归一化为原始槽位，最晚为 `14:40/18:40/22:40`。SEC 八报告（2026-12-04 新增进校复用、一对一复用顾问，原五条及内部图书继续）在周二至周日 `12:00/16:00/20:00` 启动、每两分钟重试至 `:50`；内部图书当前规则见所属渠道知识库。

转化使用同一 `run_qingcheng_transformation.py`，两类独立任务：普通主管/顾问九条报告（2026-10-18 移除内部图书转化）由 `Codex-Lark-Qingcheng-Transformation-GroupPush` 在周五至次周周一每天 `13:52/17:52/21:52` 启动，保留两分钟错峰；专项学部三条报告（2026-11-26 取消图书）由 `Codex-Lark-Qingcheng-Special-Transformation-GroupPush` 通过 `--audience dept` 每天仅 `13:50` 启动。取消周一凌晨单档，周一期次仍回溯到上周五。两类任务使用独立锁、源分页目录、批次和回执，每两分钟重试，窗口持续 53 分钟；普通末次有效重试为 `14:44/18:44/22:44`，专项为 `14:42`。配置以 `transformation_batch.json` 的 `business_calendar` / `dept_schedule.business_calendar` 为准，与 Base 配置时点保持一致。各群准备、解析、发送失败独立记录，正常推送不回写配置 Base。

四个过程批次引用 `qingcheng.process`。转化按源角色同时引用 `qingcheng.process` 和 `qingcheng.transformation`。物理任务、版本、Hash 与执行文件均集中在 `config/release/`，技术 Base 记录实施与验收状态。上游改版按[运行与验收](references/operations.md#天宫版本与本地配置联动)更新发布登记。

本地化误入SEC/app、merge与抖音私信回补的业务判断读取[青橙归因排查记录](../qingcheng-dashboard-sql/knowledge/sql_patterns/qingcheng_local_merge_attribution_20261016.md)；本地绑定及预排执行ID顺序的门禁见[青橙播报规则](references/departments/qingcheng/local_broadcast_rules.md)。不能按顾问名单/app来源过滤，也不能未经独立口径确认增加抖音merge有效量。

普通、专项、伙伴过程按固定槽位减 20 分钟后向下取整到小时：`13:50/17:50/21:50` 对应 Nezha `13:00/17:00/21:00`，跨小时重试仍使用原槽位审计。SEC 八条使用当前业务期最近一次写完并全量回读通过的 Base 快照，核对最新生产者执行、完整 stage 和当前期全量分页，同一 Base revision 用于各报告的取数与发送前复核。SEC 发送回执仍按原槽位记账。

2026-11-12 生效调度回读显示过程与转化均为每 4 小时一次，在 `01:40/05:40/09:40/13:40/17:40/21:40` 运行。开发页与 Nezha 调度变更分别由 USQL operator 计划和核验，并在变更验收时同步生产者的调度合同。

## 离线验证

按变更范围运行受影响测试、`scripts/validate_layout.py` 和对应渠道的无发送预览。Python 使用机器本地 `machine.local.json` 中的 `executables.python`。验证不发送消息，不启停任务，不修改上游生产资源。

run 驱动脚本（`run_*.py`）改造后除 py_compile/单测外，必须再做两项：① `pyflakes` 或等价静态检查——py_compile 查不出函数体内未定义名（2026-10-02 转化批次因漏 import `retry_transport` 首轮调度 8 个 level 全 blocked）；② 盯改造后首个调度窗口的 push_log result（`machine.local.json` 的 `paths.push_log_root` 下按日期落盘）。注意任务 MultipleInstances=Parallel：手动触发与自动触发并行时，第二个实例被 `_single_instance()` 文件锁拒绝会以 exit 1 + 空 outcomes 退出，这是防重发保护不是故障。

新增或修改计划任务取数链路时，Python 子进程必须显式设置 UTF-8 输出，父进程按同一编码解码；使用真实后台启动方式完成无发送探针，在独立探针环境中移除父进程的编码变量。查询成功但 stdout 解析失败时，先依据持久化查询工件恢复原 Query ID；仅有 `started` 的未知尝试不得直接重新提交。具体要求见 [计划任务编码与结果恢复](references/operations.md#计划任务编码与结果恢复)。
