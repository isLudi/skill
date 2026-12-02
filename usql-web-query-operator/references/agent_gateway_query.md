# SQL 网关、查询续查与有界探查

普通 `run` 默认走 Web。显式选择 `--transport agent-gateway` 可使用公司 CAS CLI 提交已审阅的只读 SQL，并按原计划读取预览、完整小结果或文件。网关通道独立于 SQL 网页、Data Map、Tiangong2 和 OES 的浏览器状态。已有看板、模板、数据集和大结果下载使用各自的操作入口。

## Windows 首次使用

使用机器配置指定的 Python 启动 `scripts/usql_web_query.py`。依赖是公司发布的 CAS CLI。Windows x64 可将已审阅的 `@gaotu/cas-cli@1.1.6` 安装在本机 operator 专用 runtime；该版本声明的 Windows 二进制包为 1.1.5。安装和升级是独立的本机维护操作。

```powershell
$casDir = Join-Path $env:USERPROFILE '.codex/runtime/usql-web-query-operator/cas-cli'
npm.cmd install --prefix $casDir --registry=https://npm.baijia.com/ --ignore-scripts --no-audit --no-fund --save-exact '@gaotu/cas-cli@1.1.6'
```

`doctor --transport agent-gateway` 检查本机依赖。`login --transport agent-gateway` 打开公司本人授权页，使用同一份 CAS 凭据核对门户 getAuth 返回的账号。命令按 `--username` 或精确 USQL 配置区段选择预期账号。`doctor --transport agent-gateway --verify-account` 核验本人身份和指定引擎，只读驱动目录。`doctor --transport agent-gateway --smoke` 明确提交固定的 `SELECT 1`，要求成功回执和一行值 1。普通诊断不提交查询。

## 运行与续查

```text
run --transport agent-gateway --query-plan PLAN.json --sql-file QUERY.sql --engine presto-lakehouse --no-download
resume --receipt PATH/TO/query_receipt.json
```

平台账号、可执行 QueryPlan、完整 SQL Hash 和 SQL Policy 均须通过验证，驱动树中指定引擎必须有唯一匹配。网关使用受信任 TLS、固定目标和一次提交。凭据只由官方 CAS CLI 管理。客户端记录平台受理任务 ID，引擎日志提供的 queryId 单独保存。已受理、超时、远端状态未知和结果未决可以从输出区分。

每次运行在提交前写入本机账本并签发 `query_receipt.json`，在开始轮询前登记受理 ID。续查用该回执找到本机原始记录，核对原账号、通道、SQL / 计划及 trace，仅读原任务。续查写入新的结果与 trace，保留首轮工件。进程中断后，账本没有已核实的任务 ID 时返回 `submission_unknown`；不能用任意任务 ID 拼成回执。此前的 1.1.0 和 1.2.0 ResultArtifact 仍支持验证，续查需要本功能签发的回执及本机账本。

## 输出契约和路由预判

领域 QuerySpec 可声明 `output_requirement`。字段 `caller` 识别固定调用方，`purpose` 取 `preview`、`rows` 或 `file`，`columns` 为必需列与类型映射。按需声明 `grain_keys` 或 `single_row`、`max_rows` 和文件格式 `csv` / `xlsx`。部门编译器把原 QuerySpec 或已登记固定报表绑定到计划。提交前重建并核验来源、范围、对应 SQL 及完整计划；现有无输出声明的 Web 调用沿用原有兼容契约。

`run --explain-route --transport auto --query-plan PLAN.json --sql-file QUERY.sql` 在本地核验计划、SQL Policy 和输出用途。预判不验证在线账号，也不发请求。省略 `--transport` 仍选择 Web。显式 `auto` 只对[试点登记](query_transport_pilots.json)中部门、引擎、用途、调用方四项及已灰度验证的计划 Hash 全部匹配，且本机 runtime 中有同一账号与引擎的对照证据时才选择网关。部署到另一台电脑后，复核该机的实际身份和权限，重新取得本机试点证据。未显式指定 auto 的调用仍使用 Web。兼容任务在提交前选定 Web，缺少可执行计划的新 auto 请求返回阻断原因。

网关已核实账号、读取驱动目录时遇到可判定的网络中断或 502/503/504，且尚未预留提交、没有 SQL 请求发出，auto 可以转一次相同引擎的 Web。身份、TLS、权限、限流或执行阶段错误均保留原状态。普通 run 的通道兜底与显式 run-with-fallback 的引擎策略分别记账。

`preview` 返回有限预览。完整行集和文件按原任务 ID 逐页读取，逐次核对字段、类型、偏移、总行数和结束标记，并检查声明的粒度键。完整交付上限为计划上限、输出上限、1000 行三者的最小值。超过上限、列缺失、页读取失败或计数冲突会返回 `delivery.status=blocked`；可交付的完整结果为 `ready`。预览即便运行成功仍为 `preview_only`。文件还须有原计划 `allow_download=true` 和显式 `--download`，生成后复读列、行和值，文件 Hash 写入 ResultArtifact。上述完整性针对已提交 SQL 的实际结果。若原 SQL 明确限制 Top N，交付保留该范围。大结果沿用经过授权的临时模板及清理流程。

`read-result --receipt PATH/TO/query_receipt.json` 只读取原账号、SQL、计划及原通道已受理的任务，并执行原始完整行集契约。若原用途为文件，再加 `--download`。只有预览授权或旧式未声明输出的回执只能用 `resume` 读预览。原始结果行留在显式请求的输出中；Trace 和 ResultArtifact 保存结果状态、行数和摘要 Hash。

## 登记业务样本

部门脚本 `scripts/text2sql.py prepare-report --report NAME --param KEY=VALUE --sql-output PATH --plan-output PATH` 生成新的 runtime SQL 和计划。市场 `period_conversion_preview` 和青橙 `period_leads` 接收 `snapshot`、`hour`、`period`，其中 period 必须是查询范围内实际观测的完整 period_name（包括学段、课程等），内部图书模型的短期次 qici 单独处理。精品班 `verified_course_scope_probe` 复用登记的课程范围核查 SQL，可使用经审阅的快照日期与小时参数。青橙内部图书的 SQL 分支仍从在线 Data Center 核对 2064/2460 身份与 SQL Hash；仅使用固定投影、期次和渠道的完整行集契约。Base 来源及推送任务使用各自配置。

## 探查

```text
probe --kind schema --domain unresolved --table DB.TABLE
probe --kind enum --domain qingcheng --table DB.TABLE --field CHANNEL --partition-field dt --start 20261101 --end 20261102 --prepare-only --save-sql PROBE.sql
probe --kind enum --domain qingcheng --table DB.TABLE --field CHANNEL --partition-field dt --start 20261101 --end 20261102 --query-plan PLAN.json --transport agent-gateway
```

`schema` 通过独立 Data Map 状态验证账号后准确匹配库表，返回字段、类型、分区字段和 DDL 摘要。`partitions`、`enum` 查询固定分区范围内最多 10 个去重值，可用 `--scope-filter FIELD=VALUE` 绑定额外部门等值条件。两端日期均包含在范围内，窗口最多 31 天。`--partition-type` 支持紧凑日期字符串、ISO 日期字符串、DATE 和整型日期。准备模式只生成模板和 Hash；实际读取需要同部门、相同 SQL Hash 的 exploratory QueryPlan，并核验真实字段和分区类型。元数据、旧样例和准备回执均不授予正式取数权限。

探查缓存按核实的账号、部门和表隔离，有效期为一小时。值探查还绑定 schema、查询计划、SQL、引擎和通道。复用时重新核验账号并读取原任务，缓存文件只保存结构事实或回执引用。需要检查今天新产出的分区、近期枚举或新的查询权限时使用 `--fresh`。受限的去重样例只用于确认观测到的值。

公司设计参考来自 [SQL 执行包](https://tech.baijia.com/ai-agent-platform/api/skills/market/manifest?slug=bdg-ai-skill-bdg-sql-execute) 和 [数据访问包](https://tech.baijia.com/ai-agent-platform/api/skills/market/manifest?slug=bdg-ai-skill-bdg-data-agent-analysis-query)。
