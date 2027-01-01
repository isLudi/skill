# 市场顾问部推送边界

业务语义入口：[market-consultant-dashboard-sql](../../../market-consultant-dashboard-sql/SKILL.md)。`data-push` 只把已确认的市场顾问部口径实现为本地或妙搭推送，不把这些规则提升为跨部门默认值。

## 当前资源

- 本地渠道以 `config/channels.json` 中 `market_consultant/*` 为准。11 项常规渠道按两个 Windows 批次组织。[抖音私信退后单效](market_consultant/douyin_after_refund.md)另用独立的看板 OCR 任务和本地台账，单独迁移。
- 妙搭唯一登记部署为 `market_consultant/miaoda/cloud_data_push`，其中 `supervisor_koc_douyin_sync` workflow 保留原主管播报原型；同名本地任务已退役，不再登记本地对照引用。源码仍在 `C:\Users\Ludim\.codex\runtime\cloud-data-push-miaoda`，app 身份由该工程 `.spark/meta.json` 读回。
- 该妙搭工程目前是市场顾问部主管 KOC/抖音推送原型，不是通用跨部门宿主，也未因存在本地代码或 app 资产而自动接管 Windows 任务。

## 本部门所有的个性化规则

市场顾问部自行持有字段投影、自然周五期次、高中/年级范围、负责人和主管粒度、最小退后线索门槛、加权指标、提醒对象、图片列、排序、颜色阈值和文案。当前本地实现位于 `scripts/lark_delivery/domains/market_consultant/`；妙搭原型仍把对应实现放在自己的 `server/modules/cloud-push-demo/` 内。

两种执行面可以进行结果等价比较，但不能共享可变运行资源：本地 Windows 任务、SQLite/文件状态与妙搭自动化、PostgreSQL 台账、Secret、release、测试群各自独立。同一市场 app 内的不同 workflow 也必须有独立 module、automation namespace、ledger namespace 和业务合同。迁移或切换必须逐阶段验证，不能因为妙搭 dry-run 成功就暂停本地任务。

具体渠道的范围、指标、配色和提醒规则继续以 `references/departments/market_consultant/` 下对应文件为准。

### 现行本地推送设置（2026-10-29）

2026-12-16 的 5A 方案覆盖 11 项渠道。宿主切换后，`Codex-Lark-Market-KOC-Volume` 在 13:20 运行两个高阳团队，17:20 运行两团队进量并追加 APP 和人工外呼。其余七项由 `Codex-Lark-Market-ChannelReports` 运行；自 12 月 19 日起，朱汉祺 IP 周一至周五为 14:00、19:00，周六、周日为 14:00、18:00、22:00，其余六项每日 14:00、19:00。上周同期对比继续退役。

日常 Base-First，复用线索及进量快照，过程和转化按各自业务日历取期次，进量按渠道最新可用期次取数。天宫实时请求为 0，发布审计由独立工具完成。4B 有限等待和原截止窗同时生效。单渠道失败不阻断后续渠道，沿用各自的 `deliveries.sqlite3`、原始整点槽位和发送键。

| 配置键（market_consultant/） | 接收范围 | 北京时间 | 规则 |
|---|---|---|---|
| self_incubated_koc_5 | 自营KOC高阳团队 | 13:20、17:20 | 保留原负责人/进量播报 |
| business_koc_math | 商务KOC高阳团队 | 13:20、17:20 | 保留原双渠道负责人/进量播报 |
| grade9_supervisor_bundle | 初三主管群 | 14:00、19:00 | 初三一图，图内分江苏、安徽、广东、山东、两KOC渠道 |
| localization_advisor_bundle | 本地化渠道顾问群 | 14:00、19:00 | 初三一图，图内分江苏、安徽、广东、山东 |
| high_school_supervisor_bundle | KOC保留高中主管群；APP、人工外呼分发各自高阳对接群 | 14:00、19:00 | APP→APP高阳市场业务群；人工外呼→自营TMK高阳群；原文字提醒及@保留，KOC规则与周末下期过程保持原样 |
| douyin_advisor_bundle | 抖音私信内部群 | 14:00、19:00 | 全部年级按负责人、主管合并，退后线索≥3；过程含2h、6h外呼和截面单效，转化含联报率，5min＜40.00%标红并说明标准，无人员@提醒 |
| supervisor_chenruichun | 朱博士IP对接群（标准名朱汉祺IP） | 周一至周五14:00、19:00；周六、周日14:00、18:00、22:00 | 名称包含朱博士或朱汉祺的来源合并；高中顾问退后线索≥5，过程16列、转化12列，年级总计；过程最低值并列提醒，转化无文字提醒 |
| bstation_grade9_supervisor | 初三主管群 | 14:00、19:00 | B站信息流-亚飞初三主管。每天仅发本期过程图，含当期单效、截面单效，无人员提醒。 |
| bstation_grade9_advisor | 【B站-初中】沟通群 | 14:00、19:00 | B站信息流-亚飞初三顾问。周一至周四过程，周三至周日转化。 |
| app_volume | APP高阳市场业务对接群 | 17:20 | APP精确匹配并忽略大小写，按年级播报进量及总计，提示完成度最低的一个年级 |
| outbound_volume | 自营 TMK 高阳群 | 17:20 | [人工外呼进量](market_consultant/outbound_volume.md)，合并人工外呼与唐山 TMK |

### 进量期次选择（2026-12-18）

自营 KOC、商务 KOC、APP、人工外呼四路 17:20 进量共同使用 `volume_report.period_rule=latest_available`。12 月 16 日 Base-First 改造中共用取数入口误用自然周周五，导致 12 月 18 日四条进量消息仍使用 20261218 期。已恢复按各自渠道匹配条件和适用年级，从完整进量表中选择有数据的最大期次；渠道在最新期无数据时，可使用该渠道实际存在的较早期次。两个高阳 KOC 的 13:20 负责人过程或转化继续按业务日历取数。

进量取数共享同一完整 Base 快照，逐期核对 READY 标记、行数、写入批次和版本；标记 WRITING 或完整性未成立时进入原有限等待，FAILED 拦截该来源。各渠道独立筛选、制图、发送及回读。KOC 异常流量占比使用选中期次且同分区的线索明细；APP 和人工外呼保持六列图片及总计。人工外呼仍合并 tmk3元、唐山tmk，并仅使用高一年级至高三年级。

2026-12-18 的 17:00 上游批次进量表 rev=1264，共 61 行，20261225 期 27 行，分区 20261218/15。四群已根据独立授权的单次修正请求补发 20261225 期并回读验证，定时仍由 `Codex-Lark-Market-KOC-Volume` 批次按原时段运行。

4项bundle周一至周四本期过程、周五至周日本期转化；常规组件退后线索≥5，抖音私信主管≥3。2026-11-01部署紧凑布局，保留原始配色，不显示右上角人数，每个年级×渠道模块增加可见人员总计行；比率、频次、单效按这些人员的分子分母重算。渠道内过程5min率降序，转化截面单效降序；总计不参与排序和提醒。初三及高中主管提醒最低值；本地化顾问提醒底部10%且临界并列全部保留。各渠道数据、列宽测量、制图失败单独隔离；不同群使用独立锁、状态目录与幂等台账。

2026-11-20外部KOC和自孵化KOC进一步合并为“KOC渠道”，使用[每日标准规则](market_consultant/high_school_koc_daily.md)：周一至周三5min降序、周四双沟率降序，按已设的分年级标准提醒；仅周六、周日增加下期好友率过程图，周五只播本期转化。三种原始来源先合并再计算比率、单效和主管门槛，任一来源有数据即可。未设标准不额外说明，提醒只列姓名或原生@、不附个人数值。KOC与APP、人工外呼分别准备、发送和记回执。

2026-11-22 APP主管过程图增加当期单效、截面单效，仍按5min降序并保留原提醒；[计算、日历与配置记录](market_consultant/app_supervisor_process.md)独立登记，周一至周四过程、周五至周日转化及14:00/19:00保持原规则。

2026-11-23初三主管群启用[分渠道每日标准](market_consultant/grade9_daily_standards.md)：周一、周二只有图片；周三按5min、周四按双沟率比较各渠道标准；周五至周日另发下一期好友过程图，本期与下期独立记账和重试。两路KOC分别展示，广东、山东暂不设标准，人员异常继续使用姓名兜底。

2026-11-06起，当时的 7 项本地群推送均删除整张图片外层的期次、报表类型和群名抬头，图片直接从既有渠道、年级模块或表头开始。覆盖过程、转化、负责人、主管、顾问及进量模板。渠道和年级模块名称、表格字段、原始配色与汇总行继续按各任务配置呈现。抖音私信不限实际年级及学习分享订单的处理见[抖音私信规则与异常](market_consultant/douyin_advisor_bundle.md)。

原同期对比4份报告及其2个目标群配置均已退役：本地专用发送代码、入口、配置和Windows计划任务已删除；Base对应2条运营记录、2条正式技术记录及2条自动建单关联记录已清理。历史消息与回执保留，上游天宫任务和原始数据表不属于本地推送清理范围。

通过 `scripts/show_market_push_settings.py` 读取当前注册配置及启用状态；通过 `scripts/export_channel_registry_records.py --mode operator/technical` 生成对应Base候选。[统一安装脚本](../operations.md#五个批次与宿主切换)负责新的定时任务。旧单渠道注册脚本和隐藏启动包装链只留作历史维护，不再并行注册。

2026-10-29曾退役9项旧主管/顾问任务，其中陈瑞春IP于次日按新14/19点日程恢复，并于2026-12-03由用户授权替换为[朱汉祺IP（朱博士IP群）](market_consultant/zhu_doctor_ip.md)；其余8项及同期对比继续退役。历史SQLite和执行日志保留。新群设置见[年级多渠道协议](market_consultant/grade_channel_bundle.md)。

### 本地提醒姓名兜底（2026-10-11）

本地常规负责人、主管、顾问播报及周末双期消息统一保留完整业务提醒名单。唯一解析且已核验在群的人员正常使用原生 @；未入群、账号无法解析、候选有歧义、联系人查询或成员查询失败的人员使用姓名文字。发送前人员离群或成员核验失败也降级为姓名文字，不自动拉人入群，不以人员解析失败阻断数据消息。

消息验收核对“原生 @ 人员＋文字兜底人员”完整覆盖提醒名单，并核对正文原生 @ ID 只来自已核验人员。周末两期分别保留名单及原因，投递日志记录 `reminder_text_fallback` 和姓名兜底原因。期次、渠道、快照、源数据、发送机器人、目标群、时间窗口及幂等门禁继续按既有合同执行。

| 渠道或工作流 | 专项规则 |
|---|---|
| 自孵化 KOC 5 元纯课 | [分年级精简与进量播报](market_consultant/self_incubated_koc_5.md) |
| 商务 KOC 数学 | [双渠道与进量播报](market_consultant/business_koc_math.md) |
| 初三主管、本地化顾问、高中主管、抖音私信主管 | [年级优先的多渠道播报](market_consultant/grade_channel_bundle.md) |
| 山东本地化主管、顾问 | [原群内分渠道播报](market_consultant/shandong_localization.md) |
| APP渠道进量 | [每天17:20的年级进量播报](market_consultant/app_volume.md) |
| 朱汉祺IP（原陈瑞春IP任务） | [双关键词合并、≥5、周末三次转化](market_consultant/zhu_doctor_ip.md) |
| B站初三主管、顾问 | [两群独立调度与5min、6h外呼](market_consultant/bstation_grade9.md) |

以下历史故障中的天宫门禁、逐条版本探测及旧重试节奏仅供复盘，日常运行以[当前策略](../operations.md#五个批次与宿主切换)为准。

## 2026-09-13 跨渠道指标归属故障

### 故障原因

- 数据中心数据集 2253 先对事实表原始行做 `DISTINCT`，再按期次、渠道、规则、年级、组织和顾问等分配粒度汇总。只有来源经理为韩正卿的抖音私信线索分母改取 `merge_assign_lead_count` / `merge_valid_lead_count`；收款、退费、到课、沟通等事实仍按原始行相加。
- `market2lark` V10 在上述分配维度形成之后，又用 `ROW_NUMBER() OVER (PARTITION BY period_name, lead_id)` 全局只保留一个维度行。同一 lead 横跨渠道、顾问或组织时，事实会被任意归到其中一行，导致渠道图片中的收款、退费及截面单效失真。
- V11 用“期次 + lead”窗口求和后再保留一行，虽然试图保住全局金额，却仍把求和结果归到单一渠道/顾问，不能满足渠道级守恒，因此不是完整修复。
- 事故排查时，数据中心截图为“渠道：全选”，而群播报是单渠道；截图与播报还可能来自不同小时快照。未对齐期次、渠道、年级、组织和 `dt/hour` 时，二者不能直接比较。

### 修复与生产验收

- `market2lark` V13（版本 `205491`、执行文件 `818418`）删除全局 lead 选行，保留 2253 的 `DISTINCT 原始行 -> 分配粒度聚合` 合同；记录键改为 `期次|渠道|lead_id|user_id|顾问账号`，Python 唯一性校验同步到该键。45 个下游字段、渠道映射和两阶段 Bitable 替换协议保持不变。
- 发布后源码 SHA-256 为 `757b68e2df3376278496551a440d10c0fd04bb5421e3baa882edf0b9056310b3`，查询 SHA-256 为 `37b7d508ecae42b3e686cfbf3ddfd1272aab87a58607dd867c85cda94e207ffa`。
- 生产执行 `170476273` 成功：查询与回读均为 18,870 行，覆盖 20260911期和 20260918期、47 个渠道、未识别渠道 0；先创建并回读新记录，再删除旧 18,841 条记录。六个群配置随后锁定到该版本。
- 六个群共 11 个实际报表面使用同一 Bitable 修订 `5900` 和快照 `20260913-13` 完成只读预览；903 项比率/单效复算无误，全部 `message_sent=false`。

### 防回归门禁

- 任何源查询去重、窗口或记录键变更，都必须按“期次 + 渠道 + 年级 + 经理 + 主管”比较变更前后数据，并检查图片门槛以下的隐藏行；只验证全局总额不足以证明渠道归属正确。
- 对每个已配置渠道分别证明退前/退后线索、收款、退费、当期收款、到课和沟通指标的加法守恒；抖音 merge 字段只允许替换线索分母，不能替换财务事实。
- 生产写入必须保留“创建新记录 -> 完整回读 -> 删除旧记录 -> 最终回读”顺序，并核对期次、渠道数、字段数、行数和快照清单。
- 数据中心与群播报对账前，必须显式对齐期次、渠道筛选、年级/组织粒度和 `dt/hour`。低于图片最小退后线索门槛的财务行仍属于底层渠道总额，不得因未显示在图片中而判定为丢失。
- 手工 Tiangong2 执行只能用于受控验收；Windows `preflight-now` 必须继续只接受当前计划批次的已验证执行文件，不得用手工成功放宽定时门禁。

## 2026-09-28 四群静默与逐渠道隔离

### 故障原因

- 当日是业务期次切到 `20261002期` 后的第一个过程日。四个群没有推送，原因互不相同，其中只有一个是"当期确实没有合格数据"。
- **朱博士群**（`supervisor_zhu_doctor_video49`）：`20261002期` 的 `朱博士` 渠道在 Base 里只有 1 条线索（高三、退前 0、退后 0），低于 `minimum_post_leads=1`；顾问粒度聚合后没有任何可见行，命中"零合格行静默跳过"。任务退出码 0，既不建预览目录也不写台账，事后完全无声。上游 `stage_*_market2lark.log` 的渠道分布证明 `朱博士-视频号49` 合计 130 = 20260925期 129 + 20261002期 1，数据形态本身正常，不是上游断数。
- **KOC 与抖音私信群 / 商务 KOC 群**：`20261002期` 的 `KOC-周帅数学` 出现同一 `lead_id=334814970` 的两行（顾问账号不同，退前 0/0 与 1/0）。上游记录键含 `顾问账号`，而 Python 的 `validate_scope` 只按 `(期次, lead_id)` 判重，比受治理的记录键更严，于是抛"期次+lead_id重复，停止汇总"。同群其他渠道本身可发，但 `run_slot` 当时把整轮准备放在同一个 try 里，任一渠道异常就作废整轮并从头重试，导致 13:21/17:21/21:21 三次都跑满窗口后 `deadline_skipped`。
- **商务 KOC 群 / 自营 KOC 群的 17 点进量报告**：`20261002期` 线索表有 1001 行 `规则=未识别规则`，其中 998 行同时 `渠道=KOC-退款订单复用`、`年级=未识别年级`。`assignment_rule_channel` 要求 `规则` 按 `-` 切分至少 3 段且第 3 段非空，这些行不满足即抛错；`aggregate_abnormal` 在渠道/年级过滤之前按整期逐行调用它，因此一行坏行同时阻断该批次所有进量渠道。该兜底模式长期存在（20260925期已有 124 行），不是本期新发生。
- **自营 KOC 群 13 点**：常规报告的准备与发送都成功，但发送响应没有取到 `message_id`，按既有约定落为 `uncertain`。该消息可能已进群，需人工核对，不能按"未发送"直接补发。

### 修复与生产验收

- **逐渠道隔离**：`run_slot` 的逐渠道准备、快照复验、Base 版本一致性和投递四处改为按渠道独立 `try/except`。单渠道失败只记 `blocked_prepare` / `blocked_snapshot` / `blocked_revision` / `blocked_delivery` 并只重试该渠道，同群其他渠道照常生成与发送；退出码仍为 1，以便任务历史暴露异常。共享门禁保持全局：bot 身份、上游 release 钉、以及"同群各渠道必须同一 Base 版本"仍一次性校验，后者由 `rev_consensus` 保留多数版本、只隔离离群渠道。该行为与各渠道文档既有的"某个渠道没有当期数据或账号核验失败时停止该渠道"一致，此前代码并未实现。
- **重复线索口径（已评审）**：`workflow.merge_duplicate_lead_ids` 在 `validate_scope` 之前按 `(期次, lead_id)` 合并，保留 `退前线索`/`退后线索` 非零的那一行，并列时取先读到的一行；被丢弃行写入 `raw_read_audit.duplicate_lead_id_merged` 并随投递 detail 落台账。`validate_scope` 的唯一性断言保留在合并之后，因此仍然失败关闭。以 `20261002期` 真实数据复算：保留张宏胜（退前 1）、丢弃左颖雪（0/0），既不虚增也不丢真实线索，分年级报表数字不变。
- **不可解析规则口径（已评审）**：`aggregate_abnormal` 跳过不可解析行并按规则值计数，计数写入 `dimension_matching.unparseable_rule_rows`，经 `delivery_detail` 落台账。`assignment_rule_channel` 本身保持严格，评审策略只放在调用点。以 `20261002期` 真实全量复算：跳过 1001 行后两个进量渠道的维度全部匹配（商务 KOC 11/11、自营 KOC 7/7），四个进量渠道的数字与剔除坏行前一致。
- **可观测性**：`emit` 的事件流按运行追加到机器本地 `paths.push_log_root`（`D:\CodexLogs\data-push\<渠道>\<日期>\`），同时写 `<HHMMSS>-<任务>.result.json` 结论与 `_index/runs.jsonl` 汇总；`run_*.ps1` 另把进程 stdout/stderr 落 `-process.log`，覆盖 `emit` 之外的崩溃与 argparse 报错。日志写入失败只降级为告警，不阻断投递。零合格行跳过现在写入台账 `channel_events`（`skipped_no_eligible_rows`），不再无声。
- 离线验收：`tests` 304 项通过，3 项失败为既有的 Miaoda 部署与渠道导出问题，与本次改动无关；`validate_layout.py` 除同一条既有 Miaoda 报错外通过；9 个渠道 `--show-config` 与 9 个 `run_*.ps1` 语法校验通过；`runtime/channel-broadcast-push/investigation-20261002/verify-reviewed-narrowing.py` 在真实坏行上复现了两处故障并验证了两条评审口径。日志落盘以一次真实 `-Preflight` 运行端到端验证，未向任何群发送消息。

### 未确认送达的重发与只回读重验（2026-09-29 起）

`deliveries` 的 `key`（`delivery_key`）是**确定的**——只由 `chat_id|slot|channel|report_kind|bot`（配置了 `channel_key` 时再加前缀）决定，同槽位同渠道每一轮算出的键相同——而且它已经作为 `--idempotency-key` 传给飞书。因此判据收窄为一条（共享模块 `lark_delivery/common/resend.py` 的 `decide(status, message_id)`）：

> **有 message_id → 只补回读，绝不重发；没有 message_id → 用原键重发。**

`_deliver_verified` 原先是"任何 prior 行一律 `duplicate_suppressed` 并返回 `prior[0] == "sent_verified"`"，于是 `sending` / `uncertain` / `sent` / `sent_unverified` 全部永久挡死：一次令牌端点的传输重置就足以让该渠道烧完整个 `:20`–`:50` 窗口而从不重试。现在：

- `sent_verified` → 原样返回 `True`，仍记 `duplicate_suppressed`。
- **有 message_id**（`sent_unverified`，以及进程死在提交回执与回读之间的 `sent`）→ 走 `reverify_unverified_delivery`：它自带 `WHERE ... AND status=?` 乐观锁且**没有发送能力**，所以不可能把已在群内的消息补成两条。该函数此前已存在却无人调用；本次把它的资格判据从 `sent_unverified` 放宽到 `resend.DISPATCHED_STATUSES`，并接上调用点。持续回读失败记 `readback_failed`（不属于 `CLEAN_STATUSES`，交人工）。
- **没有 message_id**（`sending` / `uncertain`）→ 落到发送路径并记 `resending_after_uncertain`；**不重新 `claim`**——`claim` 是 `INSERT OR IGNORE`，行已存在会返回 `False` 从而又挡死自己，所以只在无 prior 行时 claim。
- `immediate.py`（`send-now` / `send-backfill` 一次性路径）的两处 prior 判断同样改为按判据分流：全部已结算才短路，其余落到逐渠道循环里重发或回读。
- 重发安全的依据同上：平台按同键去重并**返回原 message_id**，于是"响应丢失"这种真正模糊的情况也能收敛，而不是停在 `uncertain`。

### 防回归门禁

- 新增或修改渠道时，单渠道异常必须只影响该渠道：不得再把逐渠道准备放回同一个 try，也不得让已就绪渠道随整轮作废被丢弃。
- 上游记录键、Python 判重键和下游聚合粒度三者必须一致。当前上游键含 `顾问账号`，判重按 `(期次, lead_id)` 合并为一行；再改任一层都要同步本文与渠道文档，以及 `workflow.merge_duplicate_lead_ids`。
- 进量报告的坏行只允许"跳过并计数"，不允许静默丢弃；`unparseable_rule_count` 必须出现在投递回执里。
- 任何 `return True` 的跳过路径都必须留下 `channel_events` 行或运行日志；只存在于 stdout 的结论视为不可观测。
- 排查群静默时先读 `paths.push_log_root` 下的 `result.json` 与 `_index/runs.jsonl`，再用 `view_live_push_status.ps1` 汇总；不要依赖 `live-status.json`，它在每次运行结束时按设计删除。
- 收据/台账判据不得回到"非 `sent_verified` 一律不重发"。任何新增状态都必须先过 `resend.decide`；**记录里有 message_id 就绝不能重发**，没有才可以同键重发。靠错误类型判断（例如"取令牌失败就一定没发出去"）是错的——令牌可能被缓存，刷新失败时发送仍可能已经出门。
- **发送前探测的传输失败必须轮内重试。** `reporting.assert_current_revision` 是"此刻发送是否仍然安全"的一次读；它**返回**不同版本号才是结论（fail-closed、绝不重试），它**抛传输错误**只说明没能验证。该调用已包在 `common/retry.py` 的 `retry_transport` 里（3 次、间隔 2 秒），不要把它退回成"一次失败即整轮失败" —— 那会白丢一个 2 分钟槽位。新增任何"发送前的只读校验"都应同样包一层，并保持这个方向：**漂移是返回值，只重试异常**。
- **内容不可回读的群不得判为投递失败，也不得换新键重发。** 目标群开启保密模式时（`restricted_mode_setting.status=true` / `message_has_permission_setting="not_anyone"`）发送仍被允许但消息内容读不到，"message_id 取不到"成为结构性必然。这种群的回读失败记 `sent_unverifiable`（干净终态，见 `resend.UNVERIFIABLE`）；换新键会每轮补发一条。判定见 `lark_delivery/common/readback.py`，配置声明优先、探测失败一律判为可回读。

## @ 解析降级链与核验身份（2026-10-04，现行）

- 群成员核验身份统一为发送 bot 管家（`verification_identity="bot"`），与个人用户身份解耦；历史 `verification_identity="user"` 的 5 条渠道（陈瑞春、自孵化KOC5-9年级、亚飞9年级、亚飞9年级顾问、朱博士视频49）已改。2026-10-04 陈瑞春/自孵化/亚飞三渠道曾因个人身份被移出群而 blocked_prepare（232011 operator is not in the chat），当日已补发完成（陈瑞春 om_x100b6316c7a634a0c2ae3a54cfcdef0、自孵化 om_x100b6316fb3af0a0c39b05ea6ae5a85、亚飞 om_x100b6316fba35ca0dd8bb412a9d837a、亚飞顾问 ×2 om_x100b6316f7d39ca0c45b029cef41fde/om_x100b6316f2fae8a4c2b917969f7cda5，均 sent_verified）。
- @ 降级链于 2026-10-11 全局更新：唯一身份与群成员资格均已核验者使用原生 @；无法解析、不在群、通讯录或成员读取失败者直接保留姓名文字，不自动邀请入群。准备、发送前复核及回执均按「已核验 @＋姓名文字」完整覆盖提醒名单，人员问题不再阻断消息；`strict_mentions` 不改变此规则。
- 既存测试漂移备忘（与本改动无关，待业务确认后修）：`tests/core/test_channel_registry_export.py` 期望陈瑞春门槛值 1，而生产配置 minimum_post_leads=6。
