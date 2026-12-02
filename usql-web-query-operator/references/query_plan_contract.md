# QueryPlan 执行契约

`run --query-plan` 和显式 `run-with-fallback --query-plan` 为 SQL 页面执行增加一个可选的只读前置契约。它用于确认上游业务 SQL skill 产出的 QueryPlan 与每次提交的 SQL 完全对应，并且已经达到可执行状态。

该能力只验证计划，不生成或修改 SQL，不修复 QueryPlan，也不打开任何新的看板、模板、临时表、数据集或权限写入能力。Web 通道允许沿用原有无计划入口。显式网关与 auto 要求精确 QueryPlan。预览、完整小结果和文件按原计划的输出契约及实际调用权限执行，详见[输出与路由](agent_gateway_query.md)。

## 命令

```powershell
D:\anaconda3\python.exe scripts\usql_web_query.py run `
  --sql-file C:\path\to\query.sql `
  --query-plan C:\path\to\query_plan.json `
  --no-download
```

`--sql-file` 仍是实际提交到 SQL 页面中的内容；QueryPlan 不能内嵌或替代 SQL 文件。

`run-with-fallback` 最多产生两个独立 attempt。两次都必须重新校验同一 QueryPlan 与完全相同的 SQL SHA-256，各自产生 QueryTrace/ResultArtifact；QueryPlan 不会授权第三次执行、备用引擎结果采用或越过下载门禁。引擎回退规则见 [sql_query_execution.md](sql_query_execution.md)。

## 必需契约

QueryPlan 根对象必须满足：

| 字段 | 必需值或规则 |
|---|---|
| `schema_version` | 必须等于 `2.0.0` |
| `domain` | 只允许 `market_consultant`、`qingcheng` 或 `jingpin_department` |
| `status` | 必须等于 `executable` |
| `unresolved_slots` | 必须存在且为空数组 |
| `diagnostics` | 必须存在且为数组，不得包含 `severity=error` |
| `sql_sha256` | 必须与本次提交的完整 SQL 文本 SHA-256 完全一致 |
| `execution_policy` | 必须存在且为 JSON 对象 |
| `execution_policy.allow_download` | 必须为布尔值；请求 `--download` 时必须严格等于 `true` |
| `execution_policy.max_direct_download_rows` | 必须为 1 到 1000 的整数 |
| `execution_policy.requires_preview` | 必须严格等于 `true` |
| `execution_policy.execution_mode` | 只允许 `production` 或 `exploratory` |

SQL Hash 不做去空格、去注释、大小写转换或结尾分号归一化。SQL 中的空白、注释和末尾换行发生变化后，应由上游重新生成 QueryPlan，不能手工沿用旧 Hash。

## 执行顺序

1. 读取 `--sql-file`。
2. 读取并校验 QueryPlan 的版本、业务域、状态和未解析槽位。
3. 校验 `sql_sha256` 是否匹配本次完整 SQL 文本。
4. 请求下载时，先检查 `execution_policy.allow_download`。
5. 继续执行原有本地下载预检查。
6. 生成并校验 SQL Policy Report；只读语句硬门禁通过后才继续。
7. 创建或续写 QueryTrace，并校验 domain、plan hash 与 SQL hash 连续性。
8. 只有以上校验通过后才导入 Playwright、打开浏览器并提交 SQL。
9. 查询成功后，下载仍要通过结果页行数策略，并生成不含结果行的 ResultArtifact。

契约无效时，命令返回使用错误并在浏览器启动前停止。不要把这类错误当成平台 SQL 报错重复提交。

## 下载双重门禁

携带 QueryPlan 的 `--download` 必须同时满足：

1. `execution_policy.allow_download=true`；
2. 最终结果受计划的 max_direct_download_rows 和 1000 行共同约束。SQL 最外层明确包含 `LIMIT 1000` 或更低限制，或者成功结果页能证明结果不超过 1000 行。

QueryPlan 只会收紧下载权限，不会放宽原有 1000 行限制。未携带 QueryPlan 时，现有下载策略保持不变。超过 1000 行且已获明确授权的具体 SQL，应继续走 `template-download` 及其独立清理流程。

## 运行摘要

契约通过后，`RunSummary` JSON 会增加紧凑的 `query_plan_contract`：

- QueryPlan 文件路径；
- `schema_version`；
- `domain`；
- `status`；
- `sql_sha256`；
- `allow_download`。
- canonical QueryPlan `source_sha256`、可选 `plan_id` 和预期输出列数量。

摘要不会复制完整 QueryPlan，也不会写入 SQL、凭证、cookie 或浏览器状态。不使用 `--query-plan` 时，不输出该字段，从而保持原有 summary 结构。

`RunSummary` 还会新增 `provenance`，只包含 QueryTrace、Policy Report、ResultArtifact 的路径、ID、Hash 与校验状态；详见 [text2sql_runtime_artifacts.md](text2sql_runtime_artifacts.md)。

## 看板边界

QueryPlan 契约只适用于 `usql_web_query.py run`。它不会授权 `read_dashboard.py` 修改任何内容：

- `profile-edit-dashboard` 仍为只读；
- `edit-public-filters` 是 legacy dry-run-only 命令，任何 `--apply`、`--publish` 或 `--confirm-publish` 都会在浏览器启动前拒绝；
- 新草稿变更必须走 stable-ID `DashboardChangePlan`，再由独立 `apply-dashboard-change` 消费精确 Hash；
- 发布必须由独立 `publish-dashboard-change` 消费成功 ApplyReceipt 并显式 `--confirm-publish`，不得与 Apply 合并。
