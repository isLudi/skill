# 飞书多群临时表事件服务

`governed_temp_table_event_service.py` 是统一 Skill 的事件入口。它监听一个飞书应用机器人，但按注册表把两个精确群隔离成两个领域适配器。

## 路由和隔离

| 群 | 可识别文件族 |
|---|---|
| 青橙数据对接 | 6 个 `qingcheng` 文件族 |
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

附件回复消息读取、群消息搜索与分页、附件下载遇到 TLS 握手超时或只读子进程超时，可分别等待 1、2、4 秒后重试，最多执行四次。权限错误、非超时错误及已产生部分文件的下载不重试；部分文件保留在任务运行目录供排查。群消息发送、本地写入和平台上传不使用该重试机制，避免重复副作用；所有来源身份、质量和哈希门禁仍然有效。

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

群回复只显示任务 ID、阶段、范围和公开错误编号 `TT-XXXXXXXXXX`。本地路径、哈希和原始错误不发到群里。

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

### 事故基线：Windows 批处理启动器不可进入生产

2026-08-01 升级到 `lark-cli 1.0.81` 后，本地和全局版本号及原生二进制 SHA-256 均一致，但 Python 解析器仍优先命中了工作区根目录的 `lark-cli.cmd`。服务随后通过 `cmd.exe /c` 传递 `--content`：帮助正文中的 `<表名或别名>` 被解释为输入重定向，状态正文中的 `|` 被解释为管道，导致事件和指令均已成功处理、出站回复却分别以 1/255 退出。

因此，版本一致只证明包版本没有漂移，不能证明生产回复链路安全。Windows 上必须直接执行 npm 包内的 `node_modules\@larksuite\cli\bin\lark-cli.exe`；`.cmd` / `.bat` 解析结果属于阻断项。回复 dry-run 必须同时覆盖换行和 shell 元字符，不能只测普通三行文本。

### 2026-08-16：1.0.87 升级加固

- 本地 `.codex` 与全局 npm 包必须同时为 `1.0.87`，并核对两份原生 `lark-cli.exe` 的版本与 SHA-256。
- Windows 解析器发现多个原生包且 `package.json` 版本不一致时必须直接阻断，禁止按当前目录或 PATH 顺序静默选择旧包。
- 生产恢复前必须看到解析路径为包内原生 `lark-cli.exe`、`event_ready=true`、单一消费者；版本漂移、批处理 shim 或回复回归失败均保持停止。

### 2026-08-20：1.0.88 升级记录

- 全局包先升级到 `1.0.88` 后，本地 `.codex` 仍为 `1.0.87` 时，解析器正确阻断并保持生产停止；不得在版本漂移状态下试启动实时服务。
- 对齐本地/全局 `package.json`、锁文件、原生 `lark-cli.exe` 版本与 SHA-256 后，`update --check --json` 必须返回 `already_up_to_date` 且 `skills_status.in_sync=true`。
- 本次 `1.0.88` 通过 63 项 Skill 单测、Windows 多行/元字符回复 dry-run、`im +messages-mget` dry-run、事件消费 dry-run，以及独立 shadow `event_ready=true` 回归；shadow 停止后才恢复生产。

### 2026-09-12：1.0.95 当前绑定记录

- 官方 `lark-cli update --check --json` 返回 `already_up_to_date`；当前 npm 包与包内原生 exe 均为 `1.0.95`，原生 exe SHA-256 为 `403b56ab849b28b4072b46799bd898959dc55382c18d7f4e83cd65f49f570b3f`。
- 临时表同步解析器和 `data-push` 运行时均回读到同一包内原生 `bin\lark-cli.exe`；Windows `.cmd` / `.bat` shim 仍被拒绝。
- `im +messages-mget --dry-run`、`im +messages-reply --dry-run`（含多行与 `<target> | failed & retry > audit`、`%PATH% ^ (test)`）及 `event consume im.message.receive_v1 --dry-run` 已通过，未创建消息、Plan、Apply 或 Upload。
- 本次升级前事件服务为 `shadow/not_started`，实时配置保持逐字节备份且未改变；六个 `data-push` Windows 任务保持 Disabled。生产恢复仍需完成本节固定八步及用户明确启用授权。
- 按原 `shadow` 配置执行管理脚本重启时，新 CLI 的就绪门禁返回 `online_instance_cnt=1` / `failed_precondition`：平台检测到另一个远端事件连接。本机 `event status` 无运行 bus，重启后无残留服务进程；未强行启动第二个消费者，服务保持停止。

### 2026-09-25：1.0.96 当前绑定记录

- 官方 `lark-cli update --check --json` 返回 `already_up_to_date`；当前 npm 包与包内原生 exe 均为 `1.0.96`，原生 exe SHA-256 为 `f71aeff4a094fe3b401dcfc23d28bb9c1d7fe4923d144d15e01d1e917ba37ea`，`skills_status.in_sync=true`。
- `sync-qingcheng-market-temp-tables` 与 `data-push` 运行时均回读到同一包内原生 `bin\\lark-cli.exe`；消息/事件 dry-run、原生 unittest 回归通过，`.cmd` / `.bat` shim 仍被拒绝。
- 升级前生产配置 SHA-256 与重启后保持一致；`Codex-Governed-TempTables-LarkEvent` 由 Task Scheduler 的隐藏 `run-foreground` 动作恢复，当前 `status=running`、`event_ready=true`、单一消费者、`dropped=0`，两道生产写入门禁保持原值。

### 2026-10-08：1.0.97 当前绑定记录

- 官方 `lark-cli update --check --json` 返回 `already_up_to_date`；当前 npm 包与包内原生 exe 均为 `1.0.97`，原生 exe SHA-256 为 `69114a4f2ab03e127a6f0bd226a67d934e041023efdfbb62d83b859ace457e7c`，`skills_status.in_sync=true`。
- `sync-qingcheng-market-temp-tables`、`data-push` 运行时和 `data-push/templates/refresh.py` 均回读到同一包内原生 `bin\\lark-cli.exe`；CLI dry-run 与受影响脚本回归通过，`.cmd` / `.bat` shim 仍被拒绝。
- 本次升级与重启过程中未修改生产配置；任务计划程序 `Codex-Governed-TempTables-LarkEvent` 重新启动后为 `Running`，服务为 `production/event_ready=true`，单一 `im.message.receive_v1` 消费者、`dropped=0`，`online_instance_cnt=0`，两道生产写入门禁与回复开关保持原值。

### 2026-10-22：1.0.98 更新与 shadow 端到端记录（生产恢复门禁未完成）

- 官方更新将 `lark-cli` 从 `1.0.97` 升至 `1.0.98`；`update --check --json` 回读 `already_up_to_date`、`skills_status.in_sync=true`（官方 28 项）。包内原生 exe SHA-256：`0db306d22517dd843b598200057646942cec32b17f3b767ede984b6f167ea429`。
- 临时表同步、`data-push` 通用运行时及模板刷新解析器均解析到同一包内原生 `bin\\lark-cli.exe`；CLI dry-run、两个生产脚本 `py_compile`、临时表 Skill 77 项单测通过。跨群离线帮助/状态回放未发送消息、未执行 Apply 或 Upload。
- 独立市场群 shadow 使用筛选后的市场登记副本，仅监听市场顾问部临时表群；`event_ready=true`、一个消费者、`dropped=0`、`online_instance_cnt=0`，Apply、Upload、附件计划均关闭。用户授权的帮助/状态各一条均被消费并由 bot 回帖；回读确认 sender、`reply_to` 与帮助正文，账本为 2 条 `sent`、无任务、无待处理附件。状态回帖因空账本为“当前没有任务记录。”，未覆盖 `|` 字符，故第 7 步的强回归未通过；没有向青橙数据对接群发送消息。
- shadow 已优雅停止，CLI event bus 随后无活动消费者并回读 `not_running`。正式配置 SHA-256 仍为 `2153c7ff34dbad8c318a89ea764aca13fdd6447fb8ead993e2b9f421167625b7`，未修改；截至该阶段计划任务为 Enabled/Ready，生产监听器尚未重启。六表离线回放及状态 `|` 覆盖当时仍未完成，因此当时保持生产停止。

### 2026-10-22：1.0.98 正式恢复与双群预检验收

- 当时用户确认市场顾问部没有评优架构来源，仍保留该文件族登记。此历史决定已由 2026-11-14 的移除决定取代。
- 双群 shadow 使用隔离 runtime，`event_ready=true`、单一消费者、`received=4`、`dropped=0`；Apply、Upload 和附件自动计划关闭。青橙 `result_architecture` 与市场 `market_period_architecture` 各生成一条 `planned`；青橙帮助/状态回帖读回成功，分别覆盖 `< >` 与 `|`。shadow 随后优雅停止，CLI event bus 回读 `not_running`。
- 生产配置未修改，SHA-256 为 `2153c7ff34dbad8c318a89ea764aca13fdd6447fb8ead993e2b9f421167625b7`。通过 Task Scheduler 启动 `Codex-Governed-TempTables-LarkEvent` 后，任务为 `Running/Enabled`，服务为 `production/event_ready=true`，CLI 为包内原生 `1.0.98`，`online_instance_cnt=0`，单一 `im.message.receive_v1` 消费者、`dropped=0`。
- 正式监听器分别接收青橙和市场的一条只读预检指令；任务 `tt_20261022202321_714e3919`（`result_architecture`）与 `tt_20261022202324_4eafe950`（`market_period_architecture`）均完成并为 `planned`，机器人回复已读回。未执行 `apply-local` 或生产 Upload；18 个 `Codex-Lark-*Push` 计划任务保持 `Ready/Enabled`，本次未手动触发推送。
- 本次按用户明确指定的验收目标完成服务重启与双群单表预检；这条记录不替代之后对实际存在来源表的质量门禁，也不代表已上传平台。

### 2026-11-14：1.0.100 更新与共享总线恢复

- 官方更新从 `1.0.98` 升至 `1.0.100`，`update --check --json` 为 `already_up_to_date`、28 项官方 Skill `in_sync=true`；包内原生 exe SHA-256 为 `935f51e02dab23e3266f3fc419f6d140c7c85ae5923712514adb06b7e2548b52`。临时表、`data-push`、模板刷新和 OES 本地解析器均回读该原生路径与版本。
- 升级时按各自机制优雅停止临时表消费者及 Hermes 私聊网关，确认共享总线无活动消费者后停止总线。恢复后 `Codex-Governed-TempTables-LarkEvent` 为 `Running/Enabled`、`production/event_ready=true`，Hermes 私聊网关为 `connected`，watchdog 与恢复任务均已恢复；共享总线各有一个消费者，均 `dropped=0`。两项任务定义和临时表生产配置哈希与升级前一致。
- 临时表 Skill 86 项单测、推送传输相关 11 项测试及 CLI 多行元字符 dry-run 通过。隔离 shadow 的青橙预检、帮助和状态回复均已回读；正式服务的青橙 `result_architecture` 预检任务 `tt_20261114133456_51a1ee05` 为 `planned` 且回复已回读，市场 `market_lead_goal` 在隔离 runtime 的预检为 `ready`。本次未执行 `apply-local` 或生产 Upload，也未手动触发定时群推送。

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
