# 临时表同步命令行手册

本页记录 `scripts/governed_temp_table_sync.py` 的标准调用方式、常用参数与上传入口超时恢复流程。来源身份、质量阈值与映射规则以 [workflow_registry.json](workflow_registry.json) 和 [registered_sources.md](registered_sources.md) 为准。

## Python 与脚本入口

按仓库规范从 `<codex-home>\machine.local.json` 的 `executables.python` 解析 Python，再调用同步脚本：

```powershell
$python = (Get-Content "$env:USERPROFILE\.codex\machine.local.json" -Raw -Encoding UTF8 | ConvertFrom-Json).executables.python
$syncScript = "$env:USERPROFILE\.codex\skills\sync-qingcheng-market-temp-tables\scripts\governed_temp_table_sync.py"
```

## 阶段一：`plan`（只读预检与候选生成）

`plan` 只读取飞书群消息与现有本地维护工作簿，下载附件到运行目录并生成 staged 候选与带哈希的 `sync_plan.json`；不得修改本地维护目录或平台临时表。

默认全量预检两部门已登记文件族：

```powershell
& $python $syncScript plan
```

按领域或文件族缩小范围（`--domain` 与 `--family` 均可重复传入）：

```powershell
& $python $syncScript plan `
  --domain market_consultant `
  --family market_cost `
  --family market_plan_id
```

其他常用选项：

- `--after <ISO时间或Unix时间戳>`：只检索严格晚于该时刻的群消息。
- `--message-id <family_id>=<om_message_id>`：将指定文件族精确绑定到某条飞书消息。
- `--force-upload`：本地数据无变化时仍为指定单表绑定实际上传。
- `--registry` / `--runtime-root` / `--source-baseline-seed` / `--source-baseline-state`：显式覆盖注册表、运行目录或来源切片基线路径（常用于隔离回放）。

## 阶段二：`apply-local`（明确确认后写入本地）

`apply-local` 只接受状态为 `ready` 的精确 Plan 哈希，并在来源、目标和基线均无漂移、质量门禁仍有效时，在原目录备份、原子替换并做读回哈希校验。本地写入成功不授权上传。

```powershell
& $python $syncScript apply-local `
  --plan <sync_plan.json> `
  --expected-plan-sha256 <plan_sha256> `
  --confirm-local-write
```

## 阶段三：`upload`（明确确认后上传平台）

`upload` 只接受成功的本地写入回执及其精确哈希（Plan 绑定信息已包含在本地回执中）。执行前重新校验本地读回一致且群内无更新，随后逐表调用 `usql-web-query-operator` 的既有临时表上传适配器，以完整本地累计工作簿、`target-mode=reuse`、`import-mode=overwrite` 覆盖平台表。

```powershell
& $python $syncScript upload `
  --local-receipt <local_apply_receipt.json> `
  --expected-receipt-sha256 <receipt_sha256> `
  --confirm-production-upload
```

可选排查参数：

- `--headed`：有头浏览器运行上传适配器。
- `--debug-artifacts`：为本次上传在 runtime 保存页面排查工件，默认不保存；工件不得发送到群或进入 Skill。
- `--timeout-seconds <秒数>`：调整单表上传超时时间。

多表平台覆盖不是原子事务；任一表失败即整体失败，失败回执必须明确列出已成功、失败和未执行表。

## 上传入口超时恢复 Plan

仅当本地 `apply-local` 已成功，但 `upload` 在打开平台“临时表”入口时超时、且已确认尚未提交导入时，才允许使用恢复 Plan：

```powershell
& $python $syncScript plan `
  --family <failed_family_id> `
  --recover-upload-receipt <failed_upload_receipt.json> `
  --expected-recovery-receipt-sha256 <failed_receipt_canonical_sha256>
```

恢复约束：

- 恢复 Plan 必须只包含该失败表，并重新发现最新来源、重新校验证据与现有质量门禁。
- 来源消息、来源文件哈希、本地目标哈希与待处理切片必须与原应用回执精确匹配。
- 后续仍按 `apply-local`（校验回执）→ `upload` 执行；即使本地无变化，`upload` 也必须实际调用上传适配器并核对平台导入回执。
- 其他阶段失败或导入结果不确定的情况不适用此恢复方式。
