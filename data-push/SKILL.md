---
name: data-push
description: 按部门、渠道与执行面设计和维护本地 Python/Windows 及飞书妙搭数据推送。用于推送配置、预览、调度、投递、回执、迁移和渠道配置 Base；本地群播报按五个批次启动，进程内有限等待；业务口径与渠道特例从对应知识库读取。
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

市场顾问部[现行 11 项常规渠道](references/departments/market_consultant.md#现行本地推送设置2026-10-29)分两个 Windows 批次。两个高阳 KOC 每日 13:20、17:20，后者另含 APP、人工外呼进量。每日 14:00、19:00 覆盖初三主管、高中主管、本地化顾问、抖音私信主管及[B 站初三主管和顾问](references/departments/market_consultant/bstation_grade9.md)；[朱汉祺 IP](references/departments/market_consultant/zhu_doctor_ip.md)（沿用 `supervisor_chenruichun`）周一至周五 14:00、19:00，周六、周日 14:00、18:00、22:00，转化无文字提醒。同期对比继续退役。

## 按任务选择参考

抖音私信跨学部退后单效播报使用独立 Windows 任务 `Codex-Lark-Market-Douyin-AfterRefund`。部署到其他电脑、迁移推送日志和防重台账、校验定时设置时，先读[抖音私信退后单效部署与交接](references/departments/market_consultant/douyin_after_refund.md)。该任务在已发布看板上取数，独立于下方的常规 Base 播报批次。

| 工作 | 读取顺序 |
|---|---|
| 架构改造、执行面迁移或性能优化 | [业务规则回归验收](references/operations.md#业务规则回归验收) → [架构与隔离](references/architecture.md) → 目标部门知识库；新增接入另读[扩展指南](references/extension-recipes.md) |
| 新增或修改本地渠道 | [本地渠道配置](references/channel-configuration.md) → [接口契约](references/interfaces.md) → 目标部门和渠道知识库 |
| 新增或修改妙搭部署 | [妙搭部署配置](references/deployment-configuration.md) → [妙搭云端播报](references/workflows/miaoda-broadcast-migration.md) → 目标部门知识库；平台操作走 lark-apps |
| 运营申请与技术参数 Base | [渠道配置中心 Base](references/channel-registry-base.md) → 目标部门知识库；Base 操作走 lark-base |
| 本地调度、重试、回执、状态与日志落盘 | [运行与验收](references/operations.md)（含日志存储规范）→ 目标渠道知识库 |
| Excel 按人私聊 | [Excel 分发](references/workflows/excel-distribution.md) |
| 妙搭静态看板刷新 | [妙搭看板](references/workflows/miaoda.md) |

只读取当前任务所需的参考文件；遇到缺失、过期或矛盾证据时再向对应部门知识库扩展。

## 配置与执行边界

2026-12-16 起，市场和青橙现行本机定时群播报按 [P1 日常群播报](references/operations.md#2026-12-16-p1-日常群播报) 读取 Base 共享快照。此规则覆盖旧说明中的日常天宫实时检查、全字段发布清单和发前逐条版本探测。发布与生产审计仍独立执行，原时段、机器人、群、业务规则、幂等键与回执机制不变。

- **全局业务规则保护（2026-12-18）**：任何推送脚本的架构改造、重构、迁移、共用逻辑调整或性能优化，实施前必须逐渠道核对当前生效配置、部门及渠道知识库、Base 配置台账，确认实际业务规则及受影响的全部消费者。保留各渠道独立的期次规则、数据口径、筛选聚合、指标、排序提醒、图片及汇总、目标群、调度、无数据回退、异常隔离和幂等机制；只有用户明确授权的业务规则变更可以改变既有结果。改造完成后必须逐渠道、逐报表执行回归测试，用相同数据对比改造前后结果，并验证渠道特例和边界场景。共用入口或数据源的变更须覆盖所有受影响渠道，包括其他部门的消费者。受影响渠道回归未通过或未经验证时不得将改造认定为验收完成，按[业务规则回归验收](references/operations.md#业务规则回归验收)修复并复测。
- **全局配置同步与双重复核（2026-12-18）**：推送改造须同步维护 data-push 的现行配置、渠道知识库及配置中心 Base 中对应运营申请和技术记录，登记实际生效的规则、入口、宿主、调度与验收状态，逐记录读回核对，保持三者一致。对期次、渠道或年级范围、指标口径、聚合逻辑、关键门槛、目标群或时点等根本业务规则的修改，必须进行独立的两次核验（double check）：实施前确认用户授权的具体业务差异及所有受影响渠道，实施后从真实脚本入口逐渠道复算和对比，再核对 Base 回写及知识库。发现未经授权的规则漂移必须按已确认的业务规则修复；有差异或同步未核验的渠道不得登记为改造验收完成。具体步骤见[业务规则回归验收](references/operations.md#业务规则回归验收)。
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

### 本地调度收敛（2026-12-16）

[五个 Windows 批次及切换步骤](references/operations.md#五个批次与宿主切换)以宿主 Apply 回读为生效依据。由 pythonw 直连，旧包装链和两分钟重复触发退役。原 11 个市场入口和 5 个青橙脚本（含两个转化受众）保留诊断与回滚能力。日常 Base-First，天宫实时请求为 0，审计使用独立维护工具。4B 在原窗口内有限等待，按子任务隔离锁、状态和回执。

青橙三个批次包括周二至周四普通过程和伙伴过程（13:50、17:50、21:50，专项仅午间）、周二至周日 SEC 八报告（12:00、16:00、20:00）、周五至周一转化（13:50 专项，普通最早 13:52，另有 17:52、21:52）。周一转化回溯上周五。3A 只把完整当期快照证实的公海过程空切片记为终态，有过程但零转化仍按原规则出图。详见[青橙接入边界](references/departments/qingcheng.md)。

本地化误入SEC/app、merge与抖音私信回补的业务判断读取[青橙归因排查记录](../qingcheng-dashboard-sql/knowledge/sql_patterns/qingcheng_local_merge_attribution_20261016.md)；本地绑定及预排执行ID顺序的门禁见[青橙播报规则](references/departments/qingcheng/local_broadcast_rules.md)。不能按顾问名单/app来源过滤，也不能未经独立口径确认增加抖音merge有效量。

## 离线验证

按变更范围运行受影响测试、`scripts/validate_layout.py` 和对应渠道的无发送预览。Python 使用机器本地 `machine.local.json` 中的 `executables.python`。验证不发送消息，不启停任务，不修改上游生产资源。

run 驱动脚本（`run_*.py`）改造后除 py_compile/单测外，必须再做两项：① `pyflakes` 或等价静态检查——py_compile 查不出函数体内未定义名（2026-10-02 转化批次因漏 import `retry_transport` 首轮调度 8 个 level 全 blocked）；② 盯改造后首个调度窗口的 push_log result（`machine.local.json` 的 `paths.push_log_root` 下按日期落盘）。新任务设置 `MultipleInstances=IgnoreNew`，批次锁及子任务锁同时保留。

新增或修改计划任务取数链路时，Python 子进程必须显式设置 UTF-8 输出，父进程按同一编码解码；使用真实后台启动方式完成无发送探针，在独立探针环境中移除父进程的编码变量。查询成功但 stdout 解析失败时，先依据持久化查询工件恢复原 Query ID；仅有 `started` 的未知尝试不得直接重新提交。具体要求见 [计划任务编码与结果恢复](references/operations.md#计划任务编码与结果恢复)。
