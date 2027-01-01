# 抖音私信退后单效播报 · Windows 部署与交接

本页对应 `market_consultant/local/douyin_after_refund`。从一台电脑迁到另一台时，**只允许一台电脑承担正式投递**。拉取 Git 不会注册 Windows 任务，也不会停止旧电脑的任务。

## 播报规则

| 设置 | 内容 |
|---|---|
| 业务配置 | [douyin_after_refund.json](../../../config/departments/market_consultant/douyin_after_refund.json)，在 [channels.json](../../../config/channels.json) 注册 |
| 取数范围 | [运营侧数据看板](https://uanalysis.baijia.com/dashboard-market?id=dashboard_3759973841100165121&sourceType=1) 已发布版 → 同渠道转化数据对比 → 抖音私信，年级全选 |
| 期次 | 北京时间，自然周周五命名。周六、周日沿用本周五，有未来期时仍取本周五 |
| 指标 | 按表头名称定位“退后单效”。市场部、精品班学部、青橙项目部各一行，按此顺序保留一位小数。只用本次画面识别结果，与同次响应逐项核对 |
| 发送 | “管家”机器人向“数据需求对接”群发送纯文字。使用配置中的唯一群 ID，校验应用和机器人成员身份。无图片、无人员提醒 |
| 执行 | 每周四至周日，16:00–18:19、18:20–20:39、20:40–22:59 每段各随机到一分钟。按日保存，重启复用。窗口开始时启动等待，实际发送在随机时刻完成取数之后 |
| 故障 | 整轮共享至多 3 次重试，通常等待 15、30、60 秒，限流或 503 至少等 120 秒。时间窗口和数据有效期仍生效。已有消息 ID 只回读，未确认时先查群消息，仍需再发时沿用原键。失败记录不自动补发 |
| 宿主 | `Codex-Lark-Market-Douyin-AfterRefund`，以登录用户身份、普通权限、隐藏的 `pythonw.exe` 运行，Edge 无头。机器需保持开机、联网、用户已登录，避免休眠和错过触发 |
| 隔离 | 独立于抖音顾问群报表及常规 Windows 批次。此通道不使用 Base 作为数据源，也没有配置中心的生产者导出记录 |

示例只用于核对排版。正式消息使用运行时期次和数值。

```text
【抖音私信】20261218期
市场部　76.7
精品班学部　45.2
青橙项目部　87.0
```

## 仓库内的文件

- [运行入口](../../../scripts/channels/market_consultant/douyin_after_refund.py) 调用 [投递脚本](../../../scripts/lark_delivery/domains/market_consultant/douyin_after_refund.py)、[看板读取](../../../scripts/lark_delivery/domains/market_consultant/douyin_dashboard.py)、[OCR](../../../scripts/lark_delivery/domains/market_consultant/douyin_ocr.py)、[重试](../../../scripts/lark_delivery/domains/market_consultant/douyin_retry.py)、[时间段和台账](../../../scripts/lark_delivery/domains/market_consultant/douyin_slots.py)。
- [任务安装逻辑](../../../scripts/lark_delivery/domains/market_consultant/douyin_task.py) 在目标电脑上重新生成任务，使用该机的 Python 路径、工作目录和登录账号。无需复制旧机 XML。
- [交接工具](../../../scripts/douyin_after_refund_host.ps1) 使用 [迁移脚本](../../../scripts/lark_delivery/domains/market_consultant/douyin_handoff.py) 校验、导出和恢复历史。[依赖清单](../../../handoff/douyin_after_refund/requirements.txt) 适用于独立的 Windows x64 Python 3.10 环境。
- 推送历史快照为本机文件 `data-push/handoff/douyin_after_refund/history.json`，不纳入 Git。其 `payload.events` 为逐条运行日志，`days` 为每日随机计划，`deliveries` 为含成功、失败和结果不确定状态的防重台账。包含内部任务及消息标识，仅通过授权的私密渠道传输。

## 新电脑准备

1. 拉取完整的 `skills` 仓库，放到目标 Codex 主目录下的 `skills` 子目录。看板读取依赖同一仓库的 `usql-web-query-operator` 及已登记业务 Skill 的元数据。
2. 按[本机配置说明](../../../../codex-config/README.md)准备仓库外的 `machine.local.json`。保留本机已有设置。核对 `codex_home`、`skills_repo` 和 `executables.python`，同目录应有 `pythonw.exe`。设置 `paths.push_log_root` 为数据盘可写目录，例如 `D:\CodexLogs\data-push`，放在系统盘和 `D:\GAOTU` 之外。
3. 确保系统时区为北京时间、Microsoft Edge 已安装。为执行任务的 Windows 账号安装原生 `lark-cli.exe`，配置已有的“管家”应用。CLI 无法自动发现时通过用户环境变量 `LARK_CLI` 指向原生程序。设置用户环境变量 `USQL_ENV_FILE` 指向该机受保护的账号文件，其中需有 `USQL Web Query (Playwright) credentials` 区段。让任务用户的登录会话加载这些设置。账号须有看板权限，机器人须在目标群中。
4. 不要把 `machine.local.json`、账号文件、登录态、截图或 SQLite 文件复制进 Git。主目录标记 `{codex_home}` 由脚本解析。每台机器使用自己的运行目录和凭据。

下面命令从目标电脑的 **skills 仓库根目录**执行。先从旧机通过私密渠道取得已核验的快照，放到上述相同相对路径，核对两端 `VerifyHistory` 摘要。由 Python 解释器安装依赖，所有播报命令都由同环境下的 `pythonw.exe` 隐藏运行。已有可用环境先做检查，缺依赖时再安装。不要直接覆盖其他任务依赖的 Python 环境。

```powershell
$hostScript = '.\data-push\scripts\douyin_after_refund_host.ps1'
$machine = Get-Content -LiteralPath '..\machine.local.json' -Raw -Encoding UTF8 | ConvertFrom-Json
& $machine.executables.python -m pip install -r '.\data-push\handoff\douyin_after_refund\requirements.txt'
& $hostScript -Mode Check
& $hostScript -Mode TaskPlan
```

`Check` 校验快照、解释器、依赖、无头浏览器和 OCR 模型，检查本地配置。它不验证远程账号权限。生产机使用的 OpenCV 4.13 与 NumPy 1.26 存在包依赖声明冲突，因此新环境清单选用兼容 NumPy 1.26 的 OpenCV 4.11 系列。

## 交接顺序

**先在新电脑准备，保持任务禁用。** 只在目标电脑首次安装时登记。如果同名任务已存在，先用 `TaskPlan` 检查身份，工具不会覆盖它。`DryRun` 会读取实际看板、识别文字、验证机器人和群，并执行飞书预演，不发送消息。

```powershell
& $hostScript -Mode RegisterDisabled
& $hostScript -Mode DryRun
```

**再切换投递电脑。** 在两轮之间且无等待进程时切换，最好在当天最后一次投递完成之后。获得切换授权后，仅停用旧机上这一条任务，核实没有残留的等待进程或手动实例。停止触发不代表等待中的进程已经退出。不要同时启用两台电脑。

旧机若在本快照导出后又运行过，先在旧机的仓库根目录执行以下命令，通过私密渠道把最新的 `history.json` 传至新机后再导入。不要通过 Git 传输或强制添加快照。

```powershell
$hostScript = '.\data-push\scripts\douyin_after_refund_host.ps1'
& $hostScript -Mode ExportHistory
& $hostScript -Mode VerifyLocal
```

**最后在新机恢复台账。** `ImportHistory` 只允许未注册或已停用且未运行的目标任务。导入会补入缺失的日期与投递记录，已有相同记录会跳过，任一冲突整批回滚。已归档的日志仍在本地快照中，后续运行日志继续写到新机的日志目录。

```powershell
& $hostScript -Mode ImportHistory
& $hostScript -Mode VerifyLocal
```

只在旧机已停止、两机快照摘要相同、新机预演通过并已获正式启用授权后执行以下命令。

```powershell
& $hostScript -Mode Enable -ConfirmSourceStopped
& $hostScript -Mode TaskPlan
```

核对 `registered`、`enabled`、`channel_enabled`、`hidden` 和 `next_run`，并在首个自然窗口按消息 ID 核验群消息。禁止为验证而手动触发正式投递。回切时先停新机并核对最后一轮的投递状态，再同步最新台账。

## 本机路径与排查

- 运行目录为 `<codex-home>/runtime/channel-broadcast-push/market_consultant/douyin_after_refund/`。其中 `delivery.sqlite3` 保存日期计划和幂等记录，`immediate` 保存单次投递回执。
- 日志路径为 `<paths.push_log_root>/market_consultant/douyin_after_refund/YYYY-MM-DD/operations.jsonl`。原机未单配日志根目录时沿用 `D:/CodexLogs/data-push`。
- `VerifyHistory` 只核对文件和格式，`VerifyLocal` 逐行比对归档与本机台账。后者允许本机有更晚的记录。新旧电脑的台账独立，快照不能代替关闭另一台电脑的推送任务。
- 报表读取失败时查看 `dashboard_step`、`step_elapsed_s` 和 `steps_s`。已发未核验时优先查消息 ID，勿删除原记录或更换幂等键。
