# 青橙 TMK 转移与订单追踪字段

## 1. 适用 SQL 与看板

- 当前生产数据中心 SQL：`resources/raw_sql/data_center_qingcheng_3180.sql`
- 历史追溯 SQL：`resources/raw_sql/qingcheng_tmk_transfer_order_trace_20260718.sql`
- 数据集：`TMK线索转移明细` / model `3180`（`menu_set_4006225706505322496`）
- 对应看板：`SEC线索析出及转化结果`（`dashboard_4007415299481022465`）
- 配套飞书业务说明 Wiki：`https://gaotuedu.feishu.cn/wiki/Y3vIwQKUtiiQN2kCeNacFBwkn3e`

## 2. 计算与输出粒度（2026-12-10 双事件独立归口 + 30 天滑动复计版）

```text
calculation_grain = 双事件流 UNION ALL：
                    1) 分配事件（lead_assign_events）：按 prelead_id（全量 SEC 有效潜客）1 行，按 TMK 分配时间归属（qici = lead_qici，assign_day = cast(tmk_assign_time as date)，qici_basis = 'tmk_assign_time'），计 v_lead=1 与外呼指标，析出与成交为 0；
                    2) 析出事件（lead_transfer_events）：按单条潜客（prelead_id）30 天滑动间隔去重后的每次有效析出事件（transfer_event_id = next_private_sea_id）1 行，按线索析出时间归属（qici = transfer_qici，assign_day = cast(first_receiver_time as date)，qici_basis = 'transfer_time'），计 transfer_lead_count=1 及归属到本次析出的成交/营收/退费/净产出，v_lead 与外呼为 0。
output_grain      = qici_assign_day_consultant_channel_grade_receiver
                    （qici × assign_day × tmk_consultant_name × xiaozu × lead_grade × channel_map_1 × channel_map_2 × first_receiver_name × qici_basis）
```

- 期次范围：分配事件 `where a.lead_qici >= '20260925期'`，析出事件 `where t.transfer_qici >= '20260925期'`（包含 `20260925期` 及之后）。
- 归属规则：
  - **当期线索量（`v_lead`）与外呼**按 **TMK 分配时间**归属，保证每期线索量严格固定，不被跨天/跨期析出搬走，也不因后续重复流转翻倍。
  - **析出数（`transfer_lead_count`）与后端成交/金额**按 **线索析出时间（`first_receiver_time`）**归属，天级/期次级严格按实际析出日展示，不回流原分配批次。
- 30 天重复流转规则：仅按同一条潜客/线索（`prelead_id`）判定；去掉原 `next_private_is_active = 1` 限制以保留完整历史转手链，按析出时间升序、以上一次有效计入析出时间为基准：**30 天内（`<= 30 天`）再次流转不计算，超过 30 天（`> 30 天`）重新转手则再次计为 1 次有效析出**（最多支持 6 轮波次，覆盖 150+ 天连续复转）。配套模板 `9700`（`H业务线_青橙项目部_TMK线索转移明细`）已按同口径对齐，参数 `${day:1}`~`${day:2}` 为析出日期区间。

## 3. 关键字段

| 字段 | 看板显示名 | 定义 | 聚合规则 |
|---|---|---|---|
| `v_lead` | 线索量 | 进入 SEC 团队外呼池的有效潜客数（每个去重 `prelead_id` 计 1） | `sum` |
| `transfer_lead_count` / `lead_count` | 析出数 | 成功转化为正常线索并有效流转给后端承接的线索数（`lead_count` 为 `transfer_lead_count` 别名） | `sum` |
| `is_connected_lead` | 已接通线索数 | 至少接通过 1 次电话的潜客线索数（按线索维度 0/1 标记） | `sum` |
| `call_duration` | 通时(min) | TMK 顾问对对应线索累计产生的有效通话总分钟数（秒÷60，明细优先、潜客表兜底） | `sum` |
| `zong_call_ci` | 通次 | TMK 顾问对对应线索累计发起的外呼总次数（含接通与未接通） | `sum` |
| `deal_lead_count` | 成交人头数 | 已析出线索中归因命中支付成功订单的人数（`has_deal=1` 计 1，同线索买多单只计 1） | `sum` |
| `deal_order_count` | 成交订单数 | 已析出线索归因命中的支付成功订单笔数（`is_deal_order=1` 去重订单数） | `sum` |
| `matched_order_count` | 匹配订单数 | 归因命中的全部订单条数（诊断字段，不可替代成交人头数或成交订单数） | `sum` |
| `deal_amount` | 营收 | 归因成交订单实收金额，分转元后汇总 | `sum` |
| `refund_amount` | 退费 | 归因成交订单退费金额，全额退费订单按整单实收计退 | `sum` |
| `net_amount` | 净产出 | `deal_amount - refund_amount` | `sum` |
| `tmk_consultant_name` | TMK顾问 | 前端 SEC 外呼顾问姓名（表 1、表 2 行维度与筛选字段） | 维度 |
| `xiaozu` | 小组 | TMK 顾问在 `temp_table.lvshuai01_jiagou_db`（`dept_2='SEC'`）对应小组 | 维度 |
| `first_receiver_name` | 承接顾问 | 线索析出流转后的首位有效后端承接顾问（用于判定析出与首次承接时间） | 维度 |
| `channel_map_1` / `channel_map_2` | 一级渠道 / 二级渠道 | 与 current model `2064` 过程渠道归因规则对齐 | 维度 |

## 4. 看板派生指标（全部 7 项自定义公式）

| 指标 | 公式 | 聚合规则 |
|---|---|---|
| 线索析出率（析出率） | `ifnull(sum(${transfer_lead_count}) / sum(${v_lead}), 0)` | 分子分母分别求和后相除 |
| 接通率 | `ifnull(sum(${is_connected_lead}) / sum(${v_lead}), 0)` | 按线索口径分子分母分别求和后相除 |
| 外呼频次 | `sum(${zong_call_ci}) / nullif(sum(${v_lead}), 0)` | 总通次除以全量线索量 |
| 成交人头率 | `ifnull(sum(${deal_lead_count}) / sum(${v_lead}), 0)` | 分母为全量线索量 `v_lead`，非析出数 |
| 订单转化率 | `ifnull(sum(${deal_order_count}) / sum(${v_lead}), 0)` | 分母为全量线索量 `v_lead`，非析出数 |
| 后转单效 | `ifnull(sum(${net_amount}) / sum(${transfer_lead_count}), 0)` | 净产出除以析出数 |
| 全量单效 | `sum(${net_amount}) / nullif(sum(${v_lead}), 0)` | 净产出除以全量线索量（联动：`全量单效 = 析出率 × 后转单效`） |

所有比率和单效指标必须在看板当前筛选与分组粒度重算，禁止汇总或平均行级比率。

## 5. Join 契约与归因边界

- `previous_model_id -> crm_leads_id`：`qingcheng:join:transferred_lead_to_prelead`。
- `transfer_lead_id -> private_assignment.lead_id`：`qingcheng:join:transferred_lead_to_private_assignment_history`，按 `assign_time + private_sea_id` 排序提取全部 `close_reason=2` 且 `is_del=0`、承接人非空的有效流转记录（已移除 `next_private_is_active=1`），并在 `prelead_id` 维度按距上次有效计入析出时间 `> 30 天` 的滑动间隔规则保留多次有效析出事件（`transfer_event_id = next_private_sea_id`）。
- 订单归因：按四级优先级（直连 `transfer_lead_id` → 直连 `prelead_id` → 同 `user_id` 析出时间后 90 天内 → 析出时间前 30 天内）+ 全局按 `(finance_lead_id, order_number, performance_consultant_name)` 唯一 `row_number()` 归属至最匹配的单次 `transfer_event_id`，再左连回 `transfer_enriched`，防止多次析出重复计营收或落选事件丢失。
- 数据快照时效：潜客/外呼/私海表取当前时间减 2 小时，业财订单表取当前时间减 3 小时；数据中心每日 10:00–次日 02:00 整点同步。

## 6. 状态

- 2026-12-10 已同步线上最新 `data_center_qingcheng_3180.sql` 及 `dashboard_4007415299481022465`（前两张透视表维度已切换为 `TMK顾问`）。完整模型为多表人工 SQL，`automatic_compile=false`。
- 现行维护临时表：`temp_table.lvshuai01_jiagou_db`（原 `temp_table.dingxi01_jiagou_db` 已于 2026-11-28 迁移）。
