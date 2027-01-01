# 飞书多群临时表事件服务

`governed_temp_table_event_service.py` 是统一 Skill 的事件入口。它监听一个飞书应用机器人，但按注册表把两个精确群隔离成两个领域适配器。

## 路由和隔离

| 群 | 可识别文件族 |
|---|---|
| 青橙数据对接 | 7 个 `qingcheng` 文件族，含 `qing_channel` |
| 市场顾问部临时表上传 | 5 个 `market_consultant` 文件族 |

服务同时要求：

- `chat_id` 属于配置的 `chat_ids`，并与文件族注册的群完全一致；
- 来源人 open_id 与文件族一致；
- 文件名与注册规则一致；
- 同一命令只能选择当前群的文件族；
- 任务、状态查询、取消和审批按创建任务的群隔离；
- 机器人/应用自己发送的消息不再触发任务。

历史私聊不在监听范围。相同文件名从错误群或错误来源人发出时，不进入待处理队列。

## 运行模式

### shadow

安全默认值：

- 自动识别附件后只生成 Plan；
- 上传指令降级为 Plan；
- `allow_local_apply=false`；
- `allow_production_upload=false`；
- 推荐初次联调时 `send_replies=false`。

### production

只有全部条件同时满足才可能写入：

- `mode=production`；
- `allow_local_apply=true`；
- `allow_production_upload=true`；
- 指令发起人或确认人位于全群通用的 `approver_ids`，或位于当前精确群对应的 `approver_ids_by_chat`；
- Plan、来源质量、来源消息、目标工作簿和来源切片基线均未漂移。

崔浩（`ou_6ed2164f47fc0634ca45fd3cb02fa384`）已获授权维护青橙七类登记表：运行配置应将其加入青橙群 `oc_e604e064976c022ab4289fc2fb979332` 的 `approver_ids_by_chat`，不得放入全群通用 `approver_ids`。她可在青橙群预检、确认上传以及直接发起登记表上传；市场群审批权限仍独立配置。`qing_channel` 的附件来源仅登记崔浩和吕帅，两人均可预检及确认上传。

渠道映射表首次接入时，先在青橙群发送 `qing_channel.xlsx`（三列 `rule_name`、`channel_map`、`channel`；活动工作表可为 `data` 或 `Sheet1`），再发送 `@管家 预检 qing_channel`，或回复该附件发送 `@管家 预检此表`。预检通过后发送 `@管家 确认上传 <本次任务ID>`。附件只需含新增或修改行：同一 `rule_name` 更新映射，新规则追加，未出现的旧规则保留；不要求 `qici`。上传使用合并后的完整表。首次附件到达前不视为已完成群内预检或平台导入。

生产命令仍按 `plan → apply-local → upload` 顺序执行。服务配置只是开启门禁，不替代每个任务的哈希和审批检查。

默认的 `explicit` 策略下，`production_source_message_ids` 必须逐表登记已预检的准确 `om_` 来源消息 ID。需要让所有已登记表按每次最新预检自动进入生产流程时，可将 `production_source_policy` 设为 `registered_sources`，并将来源消息清单置空。此模式仍要求表族来自注册表和当前群、来源人/文件名匹配、Plan 与来源哈希一致、质量门禁通过、目标未漂移，并由审批人确认；它只取消人工维护“本次来源消息 ID 白名单”，不取消来源身份、质量、哈希、目标漂移或审批门禁。预检继续覆盖两群所有登记表。

## 固定指令

在任一登记群中：

- `@管家 帮助`
- `@管家 预检最新临时表`
- `@管家 预检 <表名或别名>`
- 回复一个已登记源附件：`@管家 预检此表`
- `@管家 状态 [job_id]`
- `@管家 取消 <job_id>`

仅审批人：

- `@管家 上传最新临时表`
- `@管家 确认上传 <job_id>`

群内来源人连续发送附件时，服务等待 `attachment_quiet_seconds`，按同一群分别成批；每个文件族只取本批最新消息并绑定精确 message_id。

同一群、同一文件族范围且附件绑定完全一致的在途预检只执行一次。手动“预检此表”会覆盖该附件尚未入队的自动预检；若匹配的单附件自动预检已排队或正在运行，手动指令会接管其回复目标并复用任务 ID，不再提交第二次执行。重复手动指令会直接回复复用的任务 ID。已完成的旧计划不按此机制复用，跨群、不同附件或不同批次范围也不合并。延迟到达的附件事件若已被手动任务覆盖，不再创建自动任务。

队列优先处理已确认上传，其次为手动预检，最后为自动附件预检；同一优先级保持先入先出，不抢占已经执行中的任务。来源、质量、审批、目标漂移及逐表回执检查仍在原阶段执行。

青橙与市场共用精简提示。人工预检通过后回复业务表名、行数和一条确认指令。上传按表回复导入行数或无变更跳过，失败返回结构化原因。自动附件预检默认静默。开启 `reply_progress_updates` 后，预检、本地合并或上传任一阶段超过 60 秒，整条任务最多主动提示一次“处理中”。发送前在任务账本标记，跨阶段、重复确认、发送结果不明时都不重复提醒。群内主动查询 `@管家 状态 <任务ID>` 可查看实时环节。进度发送时限 15 秒，失败记录账本并继续执行业务。

计划任务使用 Windows PowerShell 5.1。启动器保持 ASCII，按 UTF-8 读取 `machine.local.json` 的 `executables.python` 和 `credential_file_paths.usql_env`，避免中文路径受系统代码页影响。受治理的后台上传遇到登录页而缺少凭据时立即返回平台登录异常。进入平台适配器只表示开始处理登录、字段映射和导入流程，实际导入以回执为准。

累计表重建在清空原数据区后按连续行号追加，并保留原有样式、过滤范围、公式及外部链接处理；避免每写一行重新遍历所有单元格求 `max_row`。

## 配置

运行时配置位于：

`C:\Users\lvshuai01\.codex\runtime\sync-qingcheng-market-temp-tables\event-service\config.json`

Skill 中只保存安全示例：

`references/event_service_config.example.json`

初始化：

```powershell
D:\anaconda3\python.exe C:\Users\lvshuai01\.codex\skills\sync-qingcheng-market-temp-tables\scripts\governed_temp_table_event_service.py init-config `
  --output C:\Users\lvshuai01\.codex\runtime\sync-qingcheng-market-temp-tables\event-service\config.json
```

必要字段：

- 两个精确 `chat_ids`；
- 郅玲玉、崔浩、张君言的 `source_sender_ids`；
- 吕帅等被明确授权人的 `approver_ids`；
- 可选的 `approver_ids_by_chat`，将精确群 ID 映射为只在该群有效的审批人 open_id 列表；未登记群、非法 ID、空列表或重复 ID 均拒绝加载。入队确认、直接上传、取消和执行前再次使用当前群权限核验；
- 管家机器人的 `bot_open_id` 和 `bot_names`；
- Python、同步脚本、注册表和两个 runtime 根路径。

配置不得包含飞书密钥或 USQL 凭据。身份、授权和缺失 scope 由 `lark-shared` 处理；USQL 凭据仍只通过 operator 的 env file。

## 配置验证和离线事件测试

验证不启动服务：

```powershell
D:\anaconda3\python.exe C:\Users\lvshuai01\.codex\skills\sync-qingcheng-market-temp-tables\scripts\governed_temp_table_event_service.py validate-config `
  --config C:\Users\lvshuai01\.codex\runtime\sync-qingcheng-market-temp-tables\event-service\config.json
```

离线处理一个已保存事件时会强制 shadow、禁回复、禁本地写入和禁上传：

```powershell
D:\anaconda3\python.exe C:\Users\lvshuai01\.codex\skills\sync-qingcheng-market-temp-tables\scripts\governed_temp_table_event_service.py process-event `
  --config <config.json> `
  --event-file <event.json>
```

必须分别覆盖：

1. 青橙合法附件进入青橙文件族；
2. 市场合法附件进入市场文件族；
3. 同名文件发到错误群被拒绝；
4. 两群附件不会合并成同一批；
5. 一群无法查询、取消或审批另一群任务；
6. shadow 上传命令只生成 Plan；
7. 非审批人不能发起或确认生产上传。

## 安全停启

管理脚本：

```powershell
$manager = 'C:\Users\lvshuai01\.codex\skills\sync-qingcheng-market-temp-tables\scripts\manage_event_service.ps1'
& $manager -Action status
& $manager -Action logs
& $manager -Action stop
& $manager -Action start
```

`stop` 写入持久暂停标记和停止请求，等待当前任务结束，不强杀进程；暂停期间定期恢复触发器不会重启服务。`start` 验证配置并清除暂停标记，优先由匹配配置的 Windows 任务启动，再等待真实进程进入运行状态。

事件消费者意外退出时，服务先将状态标为 `reconnecting`、`event_ready=false`，关闭旧消费者，再按 1 至 30 秒退避重建订阅；原有任务工作线程和账本继续使用，订阅就绪后恢复 `running`。连续快速退出会延长重试间隔，停止请求可中断等待。只有确认旧消费者已退出才允许启动新消费者。

附件回复消息读取、群消息搜索与分页、附件下载遇到 TLS 握手超时、DPoP 认证时钟同步/密钥引用保存的连接超时、连接重置或只读子进程超时，可分别等待 1、2、4 秒后重试，最多执行四次。每次请求仍受原单次时限约束，总预算为两倍单次时限加 7 秒退避，剩余时间不足时缩短最后尝试。权限错误、非暂态错误及已产生部分文件的下载不重试；部分文件保留在任务运行目录供排查。群消息发送、本地写入和平台上传不使用该重试机制，避免重复副作用；所有来源身份、质量和哈希门禁仍然有效。

统一启动任务名：

`Codex-Governed-TempTables-LarkEvent`

启动任务保留用户登录触发器，并增加每天运行、每两分钟重复的 `CodexEventRecovery` 触发器；`IgnoreNew` 避免正常运行时启动第二个实例。父进程意外退出后，下一次触发会重新运行服务。服务运行时，重复触发被 `IgnoreNew` 拒绝可能使任务的 `LastTaskResult` 显示 `0x800710E0`；应结合实际进程、`event_ready`、消费者数量和事件丢弃数判断健康状态。更新现有任务使用 `manage_event_service.ps1 -Action ensure-autorestart`，并核对任务身份、动作、设置和触发器；执行前会保存原任务 XML。事件断线期间的消息不保证由飞书补发，恢复后应核对账本并对遗漏的预检命令重新发送。

Windows 启动任务必须使用当前用户的 `Interactive` 登录令牌，服务进程的 `SessionId` 必须大于 0。`Password` / `S4U` 登录会把服务放入 Session 0；该环境下 Excel COM 可启动但可能在 `Workbooks.Open` 拒绝暂存工作簿。管理脚本在 Session 0 启动时直接报错，避免把无公式表的成功预检误判为整条 Excel 重算链路可用。用户注销后交互式任务不会继续运行；重新登录后由登录触发器恢复。

安装或删除登录启动任务属于外部状态变更，必须有明确授权：

```powershell
& $manager -Action install-startup
& $manager -Action uninstall-startup
```

从旧 Skill 迁移时，旧任务 `Codex-Qingcheng-LarkEvent` 不得与新任务并存；先确认旧服务已停止，再删除旧启动任务。不要在验证完成前安装或启动新任务。

## 账本和回执

runtime 中保存：

- `status.json`：服务状态和 PID；
- `jobs.sqlite3`：事件幂等键、群隔离任务、待批附件、出站消息审计；
- `service.log`：详细错误；
- 同步脚本生成的 Plan、staged 工作簿和回执。

两群的预检、上传和附件识别失败统一输出：任务 ID（已受理时）、阶段、问题分类、可公开的具体原因、下一步处理和错误编号 `TT-XXXXXXXXXX`。规则性问题可显示登记字段、期次、行数、阈值和最多五个参考 Excel 行号，禁止显示人员行内容、账号凭据、本地路径、哈希、请求 URL 或原始堆栈。子进程的结构化阻断项必须传递到服务层，不能只保留“command failed”。多项问题最多展示三类；查询失败任务状态时也返回同样的处理说明。

分类覆盖附件与来源群、操作权限、任务状态、服务写入配置、来源范围、登录、连接、附件有效期、空表、行数、逐期变化、必填空值、重复键、期次/日期、计划组前缀、表结构、历史期次、目标/来源/规则变更、本地文件、公式、基线、平台导入及未知执行异常。完整分类及文案真源为 `scripts/failure_messages.py`。上传已提交但结果未核验、导入后核验或收尾异常时，必须明确要求核对平台导入历史，不得提示运营直接重复上传；多表批次已有成功记录时提示已成功数量。

预期示例（演示内容）：

```text
任务失败：tt_示例任务
阶段：预检
分类：必要字段为空
原因：附件中存在必填字段或业务键空值。 字段：qici（期次）；涉及数量：2。
处理：补齐对应字段的每条记录，检查合并单元格和公式空值，保存后重新发送文件。
错误编号：TT-示例编号
```

## 启用前门禁

本节适用于部署、CLI 升级后恢复或明确请求启用服务。普通文档修改与离线检查不授权停用、启动或重启生产服务；已在同一版本通过的完整检查不重复运行其子集。进入生产恢复阶段时必须全部通过：

1. 同步脚本和事件服务 `py_compile`；
2. Skill 全部单测；
3. 市场五个已登记文件族离线回放；
4. 两群 shadow 离线事件回放；
5. 注册表、示例配置、运行配置的群/来源覆盖验证；
6. UTF-8、乱码、`git diff --check` 和仓库级验证；
7. 用户明确同意重新启用。

任何一项失败都保持服务停用。

## lark-cli 常态升级与生产重启（固定八步）

每次 `lark-cli` 升级都必须依次执行以下八步。任一步失败都阻断生产恢复，不得跳步、调序或使用历史成功回执替代当前版本验证。恢复生产只恢复升级前已审阅的配置和权限，不自动改变 `mode`、回复策略或两道写入门禁。

> **Windows 生产硬门禁**：版本一致不代表回复链路安全。Windows 上必须直接解析 npm 包内的原生 `node_modules\@larksuite\cli\bin\lark-cli.exe`；解析为 `.cmd` / `.bat`、检测到本地/全局原生包版本漂移、缺少多行及 `< > | &` 元字符 dry-run、或未在登记群验证“帮助/状态”真实回复，均阻断生产恢复。历次事故与 `1.0.81`–`1.0.102` 升级绑定回执归档于 [audit_history.md](audit_history.md#lark-cli-升级与绑定历史记录)。

### 1. 冻结生产并记录基线

- 读取管理器状态和 SQLite 账本；存在 `queued`、`planning`、`applying_local` 或 `uploading` 任务时，等待安全结束并人工核验，不得直接升级。
- 记录实时配置 SHA-256，以及 `mode`、全部回复开关、两道写入门禁、群和角色 ID；逐字节备份配置到本次 runtime 维护目录。
- 记录当前消费者数量、`received`、`dropped`、失败出站消息数和最近错误；验证副本必须使用独立 runtime，并强制 `shadow`、禁本地 Apply、禁生产 Upload。

### 2. 固化升级前版本、路径和回滚证据

- 记录 `Get-Command lark-cli -All`、本地/全局 `package.json` 版本、原生 `lark-cli.exe` 路径和 SHA-256。
- 调用同步脚本的 `resolve_lark_cli()` 并记录真实解析路径；Windows 结果若以 `.cmd` / `.bat` 结尾，立即阻断。
- 执行 `lark-cli update --check --json`，保存版本和 `skills_status`；备份本次会变化的包元数据和 Skill 文件，但不得保存凭据、token 或浏览器状态。

### 3. 优雅停止生产事件服务

- 使用 `manage_event_service.ps1 -Action stop`，由父进程关闭事件消费者；禁止强杀或无条件 `event stop --force`。
- 确认本服务状态为 `stopped` 且旧消费者已退出，并保留停止日志。共享总线可能还有其他已登记服务；替换同一 CLI 前应按各自机制优雅停止相关消费者，确认无活动消费者后再停止总线。停止失败或出现孤儿消费者时先排查，不得强停或边运行边替换 CLI。

### 4. 统一升级 CLI 与官方 Skills

- 按 `lark-shared` 使用官方 `lark-cli update`；同时存在本地和全局安装时，二者必须升级到同一精确版本。
- 核对本地/全局 `package.json`、锁文件、`--version` 和原生 exe SHA-256；任一处仍指向旧版本都属于版本漂移。
- 核验 `skills_status.in_sync=true`，同步官方 `lark-*` 文件时保留 `agents/openai.yaml`；不得借升级修改业务注册表、运行配置或生产权限。

### 5. 执行离线兼容性和 Windows 元字符回归

- 执行两个生产脚本的 `py_compile` 和 Skill 全部 `unittest`；任何失败都阻断启动。
- `resolve_lark_cli()` 必须返回原生 `...\node_modules\@larksuite\cli\bin\lark-cli.exe`，且执行层必须拒绝 `.cmd` / `.bat`。
- 回复回归正文必须至少包含三行文本及 `<target> | failed & retry > audit`、`%PATH% ^ (test)`；要求这些字符逐字保留、换行只作为 JSON 转义、不得被 shell 展开或执行。
- 核对 `--as bot` 和 50 字符以内的 `--idempotency-key` 位于 `--content` 之前，`--content` 是可重新解析的 JSON；同时验证 `{ok,data,error}` 信封。
- 通过当前原生 exe 执行无写入 `--dry-run`，并核验 `im +messages-mget`、`im +messages-reply`、事件 NDJSON 和 `[event] ready` 契约。仅普通文本成功不足以通过此门禁。

### 6. 只用 shadow 验证新版本启动

- 使用独立 shadow 配置启动，确认实际 CLI 路径和版本正是本次目标版本；不得先用实时生产配置试启动。
- 核验 `status=running`、`event_ready=true`、该 shadow 实例恰有一个消费者且 `dropped=0`，并确认本地 Apply 和生产 Upload 均为 `false`。共享总线上的其他已登记消费者按父进程分别核验，不以总消费者数为 1 作为条件。
- 检查 bot 身份、最小 scope 和启动日志；升级验证不得创建业务写入回执。

### 7. 在登记群执行帮助/状态端到端回复测试

- 经明确授权后，以用户身份在一个登记群分别发送带真实 mention 的 `@管家 帮助` 和 `@管家 状态`；这两条指令不得创建 Plan、Apply 或 Upload。
- 必须观察到事件消费者各新增一次接收，日志结果分别为 `help`、`status`，SQLite 出站账本新增两条 `sent` 且没有新增 `failed`。
- 以 bot 身份回读群消息，确认两条回复的 `reply_to`、发送者和完整正文。帮助回复覆盖 `< >`，状态回复覆盖 `|`，因此两者都是升级后的强制真实回归，而不是可选冒烟测试。
- 若还执行幂等测试，同一目标消息和同一幂等键调用两次必须只出现一条回复；机器人自发消息不得递归生成任务。

### 8. 恢复原配置并重启生产服务

- 优雅停止 shadow 实例，重新读取实时配置并与第 1 步 SHA-256 比较；配置漂移时阻断恢复。
- 用逐字节一致的原生产配置启动，回读 `mode`、所有回复开关和两道写入门禁，要求与升级前一致。
- 最终核验 `status=running`、`event_ready=true`、临时表服务恰有一个消费者且 `dropped=0`、原生 exe 精确路径/版本、日志无启动错误，并保存升级回执。共享总线上的其他已登记消费者也须各自恢复并核验。任一条件失败都保持生产停止或退回 shadow，不得宣称升级完成。
