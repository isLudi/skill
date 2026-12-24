# 外呼过程数据看板指标

## 1. 中文名称

外呼过程数据看板指标集合

## 2. 指标定义

### 2054 外呼服务阶段累计漏斗

2026-12-19 核对了[数据集 2054](../../resources/raw_sql/data_center_market_2054.sql)与[外呼过程数据看板](https://udata.baijia.com/taitan/preview.html?isPreview=0&dashboardId=dashboard_3730722176629411841)的总体、主管、个人三张表。[飞书口径说明](https://gaotuedu.feishu.cn/wiki/SrwRwdncuieawjkt1IMckqcfnpd)使用相同定义。

五项比例均以退后线索数（有效线索数）为分母。分子按去重后的线索记录逐行计算，每条记录在每一层最多计一次。按所选维度分别汇总分子和分母后相除，跨组汇总时重新计算比例。

| 看板指标 | 计入分子的服务阶段码 | 看板公式 |
|---|---|---|
| 深沟率 | 450、470、690、700、850、950、1050 | `sum(${is_shengou})/sum(${valid_lead_count})` |
| 双沟率 | 470、690、700、850、950、1050 | `sum(${is_shuanggou})/sum(${valid_lead_count})` |
| 到课率 | 690、700、850、950、1050 | `sum(${is_stage_daoke})/sum(${valid_lead_count})` |
| 铺课率 | 850、950、1050 | `sum(${is_stage_puke})/sum(${valid_lead_count})` |
| 关单率 | 950、1050 | `sum(${is_stage_guandan})/sum(${valid_lead_count})` |

450 为深沟，470 为已双沟，690 到课和 700 已到课均计入前三层。850 铺课计入前四层，950 关单和 1050 成单计入全部五层。955 追单、空值及其余未列出的状态均不计入五项分子。按枚举匹配，不能使用数值大小推断阶段。

- **取最新阶段时**，`service_dw.dwd_crm_assign_private_detail_hf` 取当前时间前 2 小时的日期和小时分区，限定 H业务线、市场部、市场顾问部。按 `user_number` 分组，`private_sea_update_time` 降序取一行，再以 `f.user_id = t.user_number` 左连接。最近更新时间并列时 SQL 没有第二排序键。按本次选中的最新阶段累计，不累加历史跟进次数。
- **计算分子时**，`data` 直接比较 `cast(t.sale_flow_stage_sequence as varchar)`，经 `prc` 去重再求和。旧的阶段名称映射没有列出 690，不能依赖名称判断。`yi_shuanggou` 记录沟通方式，`daoke1` 和 `v_daoke1` 统计首节行课，三者均不用于这五个分子。
- **主表** `bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df` 的日期取当前时间前 2 小时，小时取前 3 小时。截面分配归属 H业务线、市场部、市场顾问部。期次映射一级为 H业务线，二级含精品班学部、市场部、菁英班学部、本地化大班学部和一对一学部。主表期次日期从 2026-09-21 起，归并后的 `qici` 从 `20260925期` 起。保留原有在职架构关联及部门非空条件。
- **模型 2054** 按 `qici`、`rule_name`、`channel_map_1`、`grade_1`、`department`、`jingli`、`xiaozu`、`employee_email_name`、`datt` 分组。筛选条件相同且有效线索数大于零时，深沟率 ≥ 双沟率 ≥ 到课率 ≥ 铺课率 ≥ 关单率。分母为零时不比较比例。
- **适用范围限于模型 2054**。其他看板的到课率需单独核对。下文第 6、7 节保留历史 SQL 的时间及范围，用于追溯。

### 其他指标与历史来源

其他指标保留 `resources/raw_sql/outbound_call_process_dashboard.sql` 的历史说明。2026-05-22 起，`is_f_call` 首 call 任务指标强制改用 `gaotu_crm_offline_statistics.app_mcrm_first_call_task_hf` 加员工维表桥接，不能再从旧过程表 `service_dw.app_h_crm_lead_task_process_info_detail_hf.call_answer_lead_count` 取数。

## 3. SQL 表达式

| 指标名 | SQL 表达式 | 说明 |
|---|---|---|
| `lead_count` | `sum(lead_count)` | 线索数 |
| `valid_lead_count` | `sum(valid_lead_count)` | 有效线索数 |
| `first_call_time_diff_hour` | `sum(first_call_time_diff_hour)` | 首呼时差小时数求和 |
| `first_call_in_6h` | `sum(case when first_call_time_diff_hour <= 6 and valid_lead_count > 0 then 1 else 0 end)` | 6 小时内首呼有效线索数 |
| `first_call_in_12h` | `sum(case when first_call_time_diff_hour <= 12 and valid_lead_count > 0 then 1 else 0 end)` | 12 小时内首呼有效线索数 |
| `first_call_in_24h` | `sum(case when first_call_time_diff_hour <= 24 and valid_lead_count > 0 then 1 else 0 end)` | 24 小时内首呼有效线索数 |
| `first_call_in_48h` | `sum(case when first_call_time_diff_hour <= 48 and valid_lead_count > 0 then 1 else 0 end)` | 48 小时内首呼有效线索数 |
| `first_call_cnt` | `sum(case when first_call_time_diff_hour <= 168 and valid_lead_count > 0 then 1 else 0 end)` | 168 小时内首呼有效线索数 |
| `first_call_connected_in_24h` | `sum(case when first_call_connected_time_diff_hour_1 <= 24 and valid_lead_count > 0 then 1 else 0 end)` | 24 小时内首呼接通有效线索数 |
| `first_call_connected_in_48h` | `sum(case when first_call_connected_time_diff_hour_1 <= 48 and valid_lead_count > 0 then 1 else 0 end)` | 48 小时内首呼接通有效线索数 |
| `first_call_connected_cnt` | `sum(case when first_call_connected_time_diff_hour_1 <= 168 and valid_lead_count > 0 then 1 else 0 end)` | 168 小时内首呼接通有效线索数 |
| `call_duration` | `sum(round(coalesce(call_duration_1, 0) / 60.00, 2))` | 通话时长，秒转分钟后聚合 |
| `zong_call_ci` | 底层 `sum(case when call_status in ('1','0') then 1 else 0 end)`，最终 `sum(zong_call_ci)` | 总外呼次数，底层按线索、用户、顾问聚合后再汇总 |
| `call_status` | 底层 `sum(case when call_status = '1' then 1 else 0 end)`，最终 `sum(call_status)` | 外呼接通次数 |
| `is_long_call` | `sum(case when valid_lead_count > 0 then max(case when call_duration > 300 then 1 else 0 end) else 0 end)` | 有效线索中存在 300 秒以上通话的标记求和 |
| `is_friend_lead` | `sum(case when valid_lead_count = '1' then friend_lead_count else 0 end)` | 有效线索加好友数 |
| `is_app_denglu` | `sum(case when is_app_denglu_d = 1 or is_app_denglu_h = 1 then 1 else 0 end)` | APP/PC 登录标记求和 |
| `is_shengou` | `sum(is_shengou)` | 深沟率分子，阶段码 450、470、690、700、850、950、1050 |
| `is_shuanggou` | `sum(is_shuanggou)` | 双沟率分子，阶段码 470、690、700、850、950、1050 |
| `is_stage_daoke` | `sum(is_stage_daoke)` | 到课率分子，阶段码 690、700、850、950、1050 |
| `is_stage_puke` | `sum(is_stage_puke)` | 铺课率分子，阶段码 850、950、1050 |
| `is_stage_guandan` | `sum(is_stage_guandan)` | 关单率分子，阶段码 950、1050 |
| `yi_shuanggou` | `sum(case when deep_communicate_method is not null and deep_communicate_method != '' and valid_lead_count = '1' then 1 else 0 end)` | 有效线索中深度沟通方式非空的已双沟方式标记 |
| `is_yichang` | `sum(case when abnormal_traffic is not null and abnormal_traffic != '' and sale_flow_stage_name_1 in ('新线索','已建联','未成交') then 1 else 0 end)` | 指定阶段中存在异常流量标签的线索数 |
| `yi_huishou` | `sum(case when send_double_table = '是' and valid_lead_count = '1' then 1 else 0 end)` | 有效线索中双表发送/回收标记 |
| `is_f_call` | `sum(case when valid_lead_count = 1 then completed_first_call_flag else 0 end)` | CRM 首 call 任务数；`completed_first_call_flag` 来自首 call 任务表按 `user_id + employee_email_name` 聚合后的已完成任务标记 |
| `daoke1` | `count(distinct case when duf.has_daoke = 1 then prc.user_id end)` | 首节到课人数；曹忆IP99元按第 3 节，其余按第 1 节 |
| `v_daoke1` | `count(distinct case when duf.has_v_daoke = 1 then prc.user_id end)` | 首节有效到课人数；曹忆IP99元按第 3 节，其余按第 1 节 |
| `is_40m_call` | `sum(is_40m_call)` | 40min 档位线索数；当前外呼过程 SQL 和 `D:\Feishu\task_1370400195_1779954508285.xlsx` 未输出，需从转化数据侧补充 |
| `call_40m_z` | `sum(call_40m_z)` | 40min 档位转化数；当前外呼过程 SQL 和 `D:\Feishu\task_1370400195_1779954508285.xlsx` 未输出，需从转化数据侧补充 |

## 4. 适用表

- `bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df`
- `service_dw.app_h_crm_lead_employee_workload_detail_hf`
- `gaotu_crm_offline_statistics.app_mcrm_first_call_task_hf`
- `finance_dw.dim_finance_employee_df`
- `service_dw.app_h_crm_lead_task_process_info_detail_hf`，仅用于双表发送/回收、任务过程等非首 call 任务指标；禁止用于 `is_f_call`
- `service_dw.dm_crm_lead_stats_detail_hf`
- `service_dw.dwd_crm_assign_private_detail_hf`
- `service_dw.dws_service_user_learn_detail_hf`
- `dw.dim_cstm_active_user_c_appliction_mb_df`
- `dw.dws_user_active_user_c_appliction_hf`
- `service_dw.app_user_attribute_label_gaia_wide_df`
- `temp_table.lvshuai01_jiagou_db`
- `temp_table.lvshuai01_daoke_1_6_t`

## 5. 分母/分子口径

- 首呼及时率可用 `first_call_in_6h`、`first_call_in_12h`、`first_call_in_24h`、`first_call_in_48h` 或 `first_call_cnt` 作为分子，`valid_lead_count` 作为分母。
- 首呼接通及时率可用 `first_call_connected_in_24h`、`first_call_connected_in_48h` 或 `first_call_connected_cnt` 作为分子，`valid_lead_count` 作为分母。
- 首 call 任务率使用 `sum(is_f_call) / sum(valid_lead_count)`；`is_f_call` 必须来自 `gaotu_crm_offline_statistics.app_mcrm_first_call_task_hf` 的 `first_call_status = 3` 完成任务标记，先通过 `account_id` 关联 `finance_dw.dim_finance_employee_df` 得到 `employee_email_name`，再用 `employee_email_name + user_id` 关联主线索数据。
- 外呼接通率可用 `call_status / zong_call_ci`。
- 长通话率可用 `is_long_call / valid_lead_count`。
- 加好友率可用 `is_friend_lead / valid_lead_count`。
- APP 登录率可用 `is_app_denglu / valid_lead_count` 或按业务指定线索分母计算。
- 2054 的五项服务阶段指标统一使用 `sum(valid_lead_count)`，按第 2 节计算。
- 已双沟方式率、双表回收率、异常率、首节到课率、有效到课率的分母未在 SQL 中显式输出，复用时需按看板展示口径选择 `lead_count` 或 `valid_lead_count`。
- 40min占比/40min转化率不是当前外呼过程 SQL 直接产出字段，需从转化数据侧补充 `is_40m_call`、`call_40m_z` 后再计算。

### 5.1 前端展示派生公式

服务阶段漏斗的公式见第 2 节。以下公式为 2026-05-28 根据看板截图和 `D:\Feishu\task_1370400195_1779954508285.xlsx` 数据集校验后维护的展示口径；生成 SQL 或配置看板指标时应使用聚合后的 `sum(...)` 口径。

| 展示指标 | 公式 | 说明 |
|---|---|---|
| 6h外呼率 | `ifnull(sum(${first_call_in_6h}) / sum(${valid_lead_count}), 0)` | 6小时内首呼有效线索数 / 有效线索数 |
| 12h外呼率 | `ifnull(sum(${first_call_in_12h}) / sum(${valid_lead_count}), 0)` | 12小时内首呼有效线索数 / 有效线索数 |
| 24h外呼率 | `ifnull(sum(${first_call_in_24h}) / sum(${valid_lead_count}), 0)` | 24小时内首呼有效线索数 / 有效线索数 |
| 外呼频次 | `ifnull(sum(${zong_call_ci}) / sum(${valid_lead_count}), 0)` | 总外呼次数 / 有效线索数 |
| 首call率 | `ifnull(sum(${is_f_call}) / sum(${valid_lead_count}), 0)` | CRM 首call任务数 / 有效线索数 |
| 5min比例 | `ifnull(sum(${is_long_call}) / sum(${valid_lead_count}), 0)` | 300秒以上长通话线索数 / 有效线索数；不要使用 `first_call_in_5min` |
| 好友率 | `ifnull(sum(${is_friend_lead}) / sum(${valid_lead_count}), 0)` | 加好友线索数 / 有效线索数 |
| 40min占比 | `ifnull(sum(${is_40m_call}) / sum(${can_renew_ds_count_a}), 0)` | 40min 档位线索数 / 退后线索；字段需从转化数据侧补充 |
| 40min转化率 | `ifnull(sum(${call_40m_z}) / sum(${is_40m_call}), 0)` | 40min 档位转化数 / 40min 档位线索数；字段需从转化数据侧补充 |

## 6. 历史 SQL 时间口径

主要分区：

```sql
f.dt = format_datetime(now() - interval '2' hour, 'YYYYMMdd')
and f.hour = format_datetime(now() - interval '3' hour, 'HH')
```

小时表分区多使用：

```sql
dt = format_datetime(now() - interval '2' hour, 'YYYYMMdd')
and hour = format_datetime(now() - interval '2' hour, 'HH')
```

日表分区多使用：

```sql
dt = format_datetime(now() - interval '24' hour, 'YYYYMMdd')
```

最终期次过滤：

```sql
data.qici > '20260403期'
```

## 7. 历史 SQL 范围限定

主线索范围：

```sql
section_assign_employee_first_level_department_name = 'H业务线'
and section_assign_employee_second_level_department_name = '市场部'
and virtual_third_department_name = '市场顾问部'
and period_mapping_first_level_department_name = 'H业务线'
and period_mapping_second_level_department_name in ('市场部', '精品班学部')
```

补充口径：市场顾问外呼看板允许主线索 `period_mapping_second_level_department_name = '精品班学部'`；不要仅因期次映射二级部门不是 `市场部` 排除截面分配在市场顾问部的线索。

私海阶段范围：

```sql
assign_employee_first_level_department_name = 'H业务线'
and assign_employee_second_level_department_name = '市场部'
and assign_employee_third_level_department_name = '市场顾问部'
```

线索统计范围：

```sql
mapping_first_level_department_name = 'H业务线'
and mapping_second_level_department_name in ('精品班学部', '菁英班学部', '市场部', '本地化大班学部')
```

双表发送任务范围：

```sql
virtual_department_name_2 = 'H业务线'
and virtual_department_name_3 = '市场部'
```

## 8. 历史 SQL 待确认事项

是。需要确认主表 `dt/hour` 偏移是否为平台延迟口径、数值/字符串比较是否符合字段类型、首呼时差求和是否有展示意义、首 call 员工维表范围是否与主查询部门范围一致、`sbb` 最新任务是否会跨期影响 `yi_huishou`、架构临时表 join key 是否唯一，以及渠道映射 CASE 是否仍为最新规则。
