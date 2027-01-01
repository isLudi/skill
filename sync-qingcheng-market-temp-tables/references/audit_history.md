# 历史审计、例外评审与升级记录

本页归档历史盘点快照、一次性来源消息级例外评审、已退役表变换契约以及历次 `lark-cli` 升级绑定记录。本页仅用于审计溯源，不得替代运行时群消息发现、新鲜度检查、现行质量门禁或新的生产授权。

## 初始盘点与基线证据（2026-07 与 2026-11）

### 青橙六类表初始证据（2026-07）

- 个人期度目标 445 行、团队期度目标 88 行、团队月度目标 22 行、全员结果架构 461 行、青橙带班架构 140 行、行课表 90 行。
- 青橙行课表历史验证消息 `om_x100b69478c6c80a0df62926437bfc84`（原 `docs.baijia.com` 在线文档链接形态）已于 2026-10-01 随链接取件方式整体下线，原维护人李怡青已离职移除。

### 市场顾问部历史私聊盘点与离线回放（2026-07-29）

2026-07-29 对张君言历史私聊完成 240 条消息盘点（其中 94 条为文件消息），按文件族样本数分别为：架构 24、到课 7、成本 14、评优 14、进量目标 13、计划 ID 14。历史消息存在“年级错了”“渠道改了”“ID 错了”等同文件修订，因此确立了按消息时间和位置取最新版的规则。

使用每类最近 6 个版本建立初始阈值，并用各类最新附件对当时本地累计工作簿完成离线回放：

| 文件族 | 历史总行数范围 | 相邻版本最大总行数变化 | 最新附件回放 |
|---|---:|---:|---|
| 市场带班架构 | 7750–8602 | 5.06% | 最新三个期次与目标市场作用域一致 |
| 市场到课 | 6419–6899 | 2.13% | 只允许变更源切片；保留历史人工 `channel` 修订 |
| 市场成本 | 29–80 | 47.3% | 最新切片与目标一致 |
| 市场评优（已退役） | 5252–5921 | 8.03% | 登记变换后 5920 行与目标逐行多重集一致 |
| 市场进量目标 | 11–19 | 36.4% | 最新切片与目标一致 |
| 市场计划 ID | 83–96 | 4.82% | 源与目标仅 0529/0605 两期共 6 条前缀不同 |

历史最新样本日期与行数：`cost.xlsx`（2026-07-26，29 行）、`daoke_1_6_t.xlsx`（2026-07-27，6881 行）、`leads_goal.xlsx`（2026-07-28，19 行）、`plan_id.xlsx`（2026-07-28，96 行）。

### 平台目标核验记录

- 2026-07-29：旧名称零行探针查询 ID `1506786567`，仅作历史证据。
- 2026-11-14：市场 8 个本地工作簿对应的 `lvshuai01_*` 新目标均通过 `lvshuai01` 账号导入历史成功记录及新旧字段类型对比核验；同日正式将 `pingyou_jg` 移出群内预检与上传流程。

## 来源消息级有限例外评审记录

以下记录均为精确绑定来源消息、文件哈希与切片的有限范围评审，不构成无条件放行，也不包含逐任务本地写入或生产上传批准。

### 2026-09-17：市场有限评审

- `market_plan_id`：对登记群消息 `om_x100b658c66fb2ca0b30a48c42182520`、文件 SHA-256 `395492d0553ea49b3575fd4c978677571ac3c5430f17e80349b7298f57781dd8` 的 `0925期` 启用精确行数例外（新增至 5 组，上一目标 `0918期` 为 3 组，66.7% 超过常规 50% 门禁）。仅当消息、文件哈希、期次及 5/3 行基线全部一致时放行；其余门禁不变。
- `market_period_architecture`：对登记群消息 `om_x100b658c69bb9934b16b8cfee72221b`、文件 SHA-256 `61092c706aba9d2ad712316373b2ff7abe7f8e94ecd8f3b2f4d76ebb84691ecc` 的 `daiban_jg_db.xlsx` 仅允许合并新 `20260925期`（市场作用域 204 行，目标原无此期）。历史来源与目标差异未获同步授权；上传成功后保留旧来源切片基线，避免把未同步历史差异误记为已接受。

### 2026-09-24：张君言来源精确复核

- `market_period_architecture`：重新绑定消息 `om_x100b6478f2c4f8a8b22fb3e79497104`、文件 SHA-256 `2bf1dfbcc6befc47b3d2d3cd2ee88b0493f17f5d02f89d6849a6ac1b9b730a54`，仅评审合并新增 `20261002期`（199 行），历史期次保留目标基线。
- `market_attendance_schedule`：绑定消息 `om_x100b6478f24aa8a4b2e1a8a471f1098`，经固定键回填 881 个唯一 `channel` 后为 8087 行，将当时绝对行数上限调整为 9000，其余门禁保留。
- `market_lead_goal`：绑定消息 `om_x100b64788bc408bcb4b5db2268a99dd`，仅开放本次已预检的新增 `1002期` 20 行。

### 2026-10-22：市场到课表累计上限调整

- 对张君言消息 `om_x100b62afcda708a0b4a671644ee5042` 复核：固定键回填 881 个唯一 `channel` 后为 9167 行，所有切片、必要列、键和值域校验通过，累计来源上限曾调整至 10000（2026-11-12 起已改为按已接受来源切片基线动态计算上界，见 [registered_sources.md](registered_sources.md)）。

### 2026-10-29：青橙行课表累计模式调整

- 对青橙行课消息 `om_x100b61147f4cb0a0dfb6d0ce679ce20` 复核确认：有效数据 4932 行、34 个 `qici` 切片、必要列与键校验通过；原失败原因是残留的 `single_slice` 规则与 500 行上限不适配累计来源，已调整为历史累计按 `qici` 切片追加、上限 10000。

## 已退役表：`market_evaluation_architecture`（`pingyou_jg`）

2026-11-14 起，`pingyou_jg` 由张君言直接维护 `temp_table.zhangjunyan01_pingyou_jg`，已彻底退出群内预检与上传工作流，默认批次、点名指令和附件识别均不提供入口，本地旧工作簿也不自动映射到该表（取代 2026-10-22 暂留登记的旧决定）。

原登记的 5 步变换规则归档如下（仅供审计参考）：

1. 删除完全相同的重复行（历史最新源固定移除 1 行）。
2. `xiaozu_z`、`employee_email_prefix` 转小写。
3. 空 `grade` 先按同顾问、同 `channel` 的最近期次取已知值；无证据时按同 `qici+department+channel` 的唯一众数填补，仍无法解析则阻断（历史最新源固定填补 6 行）。
4. 按顾问和期次重排 `x_qi_count`：原值 9 保持 9，其余按期次顺序赋 1–4，超过 4 的赋 9（历史最新源固定修改 77 个单元格）。
5. 完整候选必须满足登记键、非空列、允许序列值与公式数规则（原评优表另有 2 个一对多映射基线警告），才允许完整替换；禁止从其他部门架构、姓名相似度或自由文本推断 `grade/channel`。

## lark-cli 升级与绑定历史记录

现行升级门禁与固定八步流程见 [event_service.md](event_service.md#lark-cli-常态升级与生产重启固定八步)。以下为历次事故与升级回执归档：

### 2026-08-01：1.0.81 事故基线（Windows `.cmd` 批处理启动器）

升级到 `lark-cli 1.0.81` 后，本地和全局版本号及原生二进制 SHA-256 均一致，但 Python 解析器仍优先命中了工作区根目录的 `lark-cli.cmd`。服务随后通过 `cmd.exe /c` 传递 `--content`：帮助正文中的 `<表名或别名>` 被解释为输入重定向，状态正文中的 `|` 被解释为管道，导致事件和指令均已成功处理、出站回复却分别以 1/255 退出。由此确立了“拒绝 `.cmd`/`.bat`、强制直接调用 npm 包内原生 `bin\lark-cli.exe`、回复 dry-run 必须覆盖换行和 `< > | &` 元字符”的永久门禁。

### 2026-08-16：1.0.87 升级加固

- 本地 `.codex` 与全局 npm 包统一对齐为 `1.0.87`，核对两份原生 `lark-cli.exe` 的版本与 SHA-256。
- 加固 Windows 解析器：发现多个原生包且 `package.json` 版本不一致时直接阻断，禁止按当前目录或 PATH 顺序静默选择旧包。

### 2026-08-20：1.0.88 升级记录

- 全局包先升至 `1.0.88` 而本地 `.codex` 仍为 `1.0.87` 时，解析器正确阻断并保持生产停止。
- 对齐本地/全局 `package.json`、锁文件、原生 `lark-cli.exe` 版本与 SHA-256 后，`update --check --json` 返回 `already_up_to_date` 且 `skills_status.in_sync=true`。
- 通过 63 项 Skill 单测、Windows 多行/元字符回复 dry-run、`im +messages-mget` dry-run、事件消费 dry-run，以及独立 shadow `event_ready=true` 回归；shadow 停止后恢复生产。

### 2026-09-12：1.0.95 绑定记录

- 官方 `lark-cli update --check --json` 返回 `already_up_to_date`；npm 包与包内原生 exe 均为 `1.0.95`，原生 exe SHA-256 为 `403b56ab849b28b4072b46799bd898959dc55382c18d7f4e83cd65f49f570b3f`。
- 临时表同步解析器和 `data-push` 运行时均回读到同一包内原生 `bin\lark-cli.exe`，`.cmd` / `.bat` shim 仍被拒绝。
- `im +messages-mget --dry-run`、`im +messages-reply --dry-run`（含多行与 `<target> | failed & retry > audit`、`%PATH% ^ (test)`）及 `event consume im.message.receive_v1 --dry-run` 通过。
- 升级前事件服务为 `shadow/not_started`，实时配置未变，六个 `data-push` 任务保持 Disabled；按原 `shadow` 配置试启动时平台返回 `online_instance_cnt=1` / `failed_precondition`（远端另有事件连接），未强行启动第二个消费者，服务保持停止。

### 2026-09-25：1.0.96 绑定记录

- `update --check --json` 返回 `already_up_to_date`、`skills_status.in_sync=true`；原生 exe 版本 `1.0.96`，SHA-256 为 `f71aeff4a094fe3b401dcfc23d28bb9c1d7fe4923d144d15e01d1e917ba37ea`。
- `sync-qingcheng-market-temp-tables` 与 `data-push` 均回读到同一原生 `bin\lark-cli.exe`；消息/事件 dry-run 与单测通过。
- 生产配置 SHA-256 升级前后一致；`Codex-Governed-TempTables-LarkEvent` 经 Task Scheduler 恢复，回读 `status=running`、`event_ready=true`、单一消费者、`dropped=0`。

### 2026-10-08：1.0.97 绑定记录

- `update --check --json` 返回 `already_up_to_date`、`skills_status.in_sync=true`；原生 exe 版本 `1.0.97`，SHA-256 为 `69114a4f2ab03e127a6f0bd226a67d934e041023efdfbb62d83b859ace457e7c`。
- `sync-qingcheng-market-temp-tables`、`data-push` 运行时和 `data-push/templates/refresh.py` 均回读到同一原生 `bin\lark-cli.exe`。
- 未修改生产配置；`Codex-Governed-TempTables-LarkEvent` 重启后为 `Running`，服务为 `production/event_ready=true`，单一消费者、`dropped=0`、`online_instance_cnt=0`。

### 2026-10-22：1.0.98 更新与双群预检验收

- 从 `1.0.97` 升至 `1.0.98`，`update --check --json` 为 `already_up_to_date`、`skills_status.in_sync=true`（官方 28 项）；原生 exe SHA-256 为 `0db306d22517dd843b598200057646942cec32b17f3b767ede984b6f167ea429`。
- 77 项 Skill 单测、多行元字符 dry-run 通过；首轮独立市场群 shadow 中状态回帖因空账本未覆盖 `|` 而先保持生产停止。
- 随后完成双群隔离 shadow（`event_ready=true`、`received=4`、`dropped=0`，青橙 `result_architecture` 与市场 `market_period_architecture` 各生成 `planned`，青橙帮助/状态回帖分别覆盖 `< >` 与 `|`）并优雅停止 shadow。
- 生产配置 SHA-256 未变（`2153c7ff34dbad8c318a89ea764aca13fdd6447fb8ead993e2b9f421167625b7`）；经 Task Scheduler 恢复 `Codex-Governed-TempTables-LarkEvent` 后，完成正式服务双群单表只读预检（`tt_20261022202321_714e3919`、`tt_20261022202324_4eafe950` 均为 `planned` 且回复已回读），未执行 `apply-local` 或 Upload。

### 2026-11-14：1.0.100 更新与共享总线恢复

- 从 `1.0.98` 升至 `1.0.100`，`update --check --json` 为 `already_up_to_date`、28 项官方 Skill `in_sync=true`；原生 exe SHA-256 为 `935f51e02dab23e3266f3fc419f6d140c7c85ae5923712514adb06b7e2548b52`。临时表、`data-push`、模板刷新和 OES 本地解析器均回读该原生路径与版本。
- 升级时按各自机制优雅停止临时表消费者及 Hermes 私聊网关，确认共享总线无活动消费者后停止总线；恢复后 `Codex-Governed-TempTables-LarkEvent` 为 `Running/Enabled`、`production/event_ready=true`，Hermes 私聊网关为 `connected`，watchdog 与恢复任务已恢复，共享总线各有一个消费者、均 `dropped=0`，任务定义与生产配置哈希未变。
- 通过 86 项 Skill 单测、11 项推送传输测试与多行元字符 dry-run；隔离 shadow 青橙预检/帮助/状态回读通过；正式服务青橙 `result_architecture` 预检任务 `tt_20261114133456_51a1ee05` 为 `planned` 且回复已回读，市场 `market_lead_goal` 隔离预检为 `ready`，未执行 `apply-local`、Upload 或定时群推送。

### 2026-12-25：1.0.102 更新与共享总线恢复

- 从 `1.0.100` 升至 `1.0.102`，`update --check --json` 返回 `already_up_to_date`、25 项官方 Skill `in_sync=true`；原生 exe SHA-256 为 `3bb5daa8a0a0da937ce03640ccb46150124f6eb01657df43c83c112d07a0766a`。临时表、`data-push` 运行时、模板刷新和 OES 解析器均回读同一原生路径与版本。
- 通过临时表 Skill 152 项单测、推送传输 11 项测试，以及多行元字符回复、消息读取和事件消费 dry-run。青橙隔离 shadow 的预检、帮助和状态回复均已回读；正式服务重新接收停机窗口内两份期度目标表，两个计划均为 `ready`，对应群回复已回读。重启后新到的一份团队月目标表也由正式监听生成 `ready` 计划；升级验收阶段未执行 `apply-local` 或 Upload。
- 随后经用户明确授权，两份期度目标表按各自计划完成本地合并和平台上传：团队表 `lvshuai01_qing_team_g_qi` 于 21:36:34 导入成功（682 行），个人表 `lvshuai01_qing_goal` 于 21:37:17 导入成功（3672 行）；两份本地及上传回执哈希校验通过，群内成功回复已回读。
- `Codex-Governed-TempTables-LarkEvent` 恢复为 `Running/Enabled`、`production/event_ready=true`。Hermes 私聊网关修复缺失的飞书消息规范化依赖并恢复 `connected`，watchdog 已恢复；共享事件总线的临时表和 Hermes 消费者均在线且 `dropped=0`。本次未进行手机私聊任务的端到端验证。
