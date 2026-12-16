---
name: sync-qingcheng-market-temp-tables
description: 受治理地预检、修订、合并并上传青橙项目部与市场顾问部的已登记临时表。适用于飞书群“青橙数据对接”或“市场顾问部临时表上传”中的最新 Excel 附件、本地工作簿与大航海 temp table 身份映射、来源新鲜度与行数/变化率/必要列空值门禁、本地累计工作簿候选生成、已有 USQL 临时表上传，以及 @管家 多群事件服务的配置、停启和审计。异常默认阻断上传。
---

# 青橙与市场顾问部临时表同步

这是两个部门共用的唯一临时表维护入口。它只处理注册表中的固定群聊、来源人、12 个自动维护文件族（青橙 7、市场 5）及本地↔平台身份映射，不生成业务 SQL，也不接受任意文件名、路径或表名。

机器可执行真源为 [workflow_registry.json](references/workflow_registry.json)。两部门路由边界：

- `qingcheng`：登记群“青橙数据对接”，原 6 类表由郅玲玉、崔浩维护；新增 `qing_channel` 由崔浩、吕帅发送增量附件，按 `rule_name` 更新或追加，保留未出现的旧规则。上传审批仍按当前群配置检查。具体来源接收策略以注册表为准。
- `market_consultant`：登记群“市场顾问部临时表上传”，来源人张君言，5 个自动维护文件族；另有 3 项 `mapping_only` 仅登记身份映射、禁止自动同步或上传；`pingyou_jg` 已退出本工作流。

## 按任务读取

按当前任务只读对应参考文档，无需通读全目录：

| 任务 | 必读参考 | 入口脚本 / 配置 |
|---|---|---|
| 核对群/来源人、全量表映射、四类质量门禁与切片基线 | [registered_sources.md](references/registered_sources.md)、[workflow_registry.json](references/workflow_registry.json) | — |
| 市场五类表的字段清洗、切片选择与阻断规则 | [market_transformations.md](references/market_transformations.md) | — |
| 青橙行课附件的文件名、字段与门禁契约 | [course_schedule_source.md](references/course_schedule_source.md) | — |
| 手动执行 `plan` / `apply-local` / `upload` 或上传超时恢复 | [cli_runbook.md](references/cli_runbook.md) | `scripts/governed_temp_table_sync.py` |
| 飞书多群 `@管家` 事件服务配置、停启与 `lark-cli` 升级八步门禁 | [event_service.md](references/event_service.md) | `scripts/governed_temp_table_event_service.py`、`scripts/manage_event_service.ps1`、`references/event_service_config.example.json` |
| 历史盘点、消息级例外评审、已退役表与历次 CLI 升级回执 | [audit_history.md](references/audit_history.md)（仅审计溯源时读取） | — |

## 不可跨越的边界

- 固定三阶段：`plan`（只读飞书与现有工作簿，下载到运行目录并生成候选和带哈希 Plan，不改本地维护目录或平台）→ 明确确认后 `apply-local`（校验 `ready` 精确 Plan 哈希，原目录备份、原子替换、读回校验，不授权上传）→ 再次明确确认后 `upload`（校验成功本地回执及其精确哈希，逐表调用 `usql-web-query-operator` 临时表适配器覆盖上传）。
- 默认阻断：来源过旧、行数越界、相对变化超限、必要列空值超限、键重复、列/切片不合法、来源身份或群聊不匹配、哈希漂移、验证回归，均默认阻断；取消人工来源消息白名单不会绕过这些门禁。任一失败使旧 Plan 失效，修复后必须重新发现来源并生成新 Plan。
- 跨部门与历史保护：共享 `jiagou_db.xlsx` 必须按 `dept_1` 隔离（青橙只改 `青橙项目部`，市场只改 `市场顾问部`，另一部门原样保留）；市场累计源中的人工历史修订不得被整表覆盖。
- 授权与服务隔离：分析、审计、设计或预检停在 `plan`。仅当用户明确授权且通过全部门禁后，才允许本地写入、平台上传、生成生产配置、安装/更新启动任务或恢复事件服务；`lark-cli` 升级后必须完整走完 [event_service.md](references/event_service.md#lark-cli-常态升级与生产重启固定八步) 的固定八步门禁。

## 完成与维护标准

- `plan` 列出消息 ID/时间/哈希、变换审计、切片选择、四类质量门禁、候选差异与阻断项；`apply-local` 必须有备份、替换结果、读回哈希与验证回执；`upload` 逐表返回平台验证/上传回执，任一失败即整体失败，不得将“候选已生成”或“本地已修改”表述为“平台已完成”。
- 按 [仓库维护验证](../references/maintenance-verification.md) 选择检查：纯文档修改只做相关引用、UTF-8 编码和 Skill 检查，不停用运行中的事件服务；转换、注册表、上传或事件服务执行逻辑变化运行受影响单测与适用离线回放；部署、CLI 升级或恢复生产走 `event_service.md` 停启门禁，生产状态变化须在授权范围内。
