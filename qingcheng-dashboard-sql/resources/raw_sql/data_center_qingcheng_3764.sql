with
-- 青橙暑期运营日历。日期范围由业务确认，避免用期次日期前后固定天数近似运营周期。
biz_qici_calendar as (
    select *
    from (
        values
            ('20260710期', date '2026-07-06', date '2026-07-12'),
            ('20260716期', date '2026-07-13', date '2026-07-19'),
            ('20260722期', date '2026-07-20', date '2026-07-26'),
            ('20260728期', date '2026-07-27', date '2026-08-02'),
            ('20260803期', date '2026-08-03', date '2026-08-09'),
            ('20260808期', date '2026-08-10', date '2026-08-16'),
            ('20260815期', date '2026-08-17', date '2026-08-23'),
            ('20260821期', date '2026-08-24', date '2026-08-30')
    ) as t(qici, start_date, end_date)
),

d_ap as (
    select distinct
        user_latest.user_number,
        case
            when user_latest.event_timestamp >= current_timestamp - interval '7' day
             and user_latest.appliction_name in ('PC客户端', 'APP', 'PC')
            then 1 else 0
        end as is_app_denglu_d
    from (
        select
            ul.user_number,
            ul.appliction_name,
            try(date_parse(ul.last_event_time, '%Y-%m-%d %H:%i:%s:%f')) as event_timestamp
        from (
            select
                user_number,
                appliction_name,
                last_event_time,
                row_number() over (
                    partition by user_number
                    order by try(date_parse(last_event_time, '%Y-%m-%d %H:%i:%s:%f')) desc
                ) as login_rn
            from dw.dim_cstm_active_user_c_appliction_mb_df
            where dt = format_datetime(current_timestamp - interval '24' hour, 'YYYYMMdd')
              and product_name in ('高途', '规划精品')
        ) ul
        where login_rn = 1
    ) user_latest
),

h_ap as (
    select
        user_number,
        max(case when application_name in ('PC客户端', 'APP', 'PC') then 1 else 0 end) as is_app_denglu_h
    from dw.dws_user_active_user_c_appliction_hf
    where dt = format_datetime(current_timestamp - interval '3' hour, 'YYYYMMdd')
      and hour = format_datetime(current_timestamp - interval '3' hour, 'HH')
      and product_name in ('高途', '规划精品')
    group by user_number
),

denglu_app as (
    select
        coalesce(d.user_number, h.user_number) as user_number,
        case
            when coalesce(h.is_app_denglu_h, 0) = 1
              or coalesce(d.is_app_denglu_d, 0) = 1
            then 1 else 0
        end as is_app_denglu
    from d_ap d
    full outer join h_ap h on d.user_number = h.user_number
),

-- TMK / 规划系统潜客 -> 正常线索。潜客只计一次，转移后的线索 ID 保留作链路证明。
dwd_prelead as (
    select distinct
        cast(crm_leads_id as bigint) as prelead_id,
        cast(user_id as bigint) as prelead_user_id,
        purchase_intention_name as prelead_purchase_intention_name
    from data_lake_fuwu.dwd_crm_leads_rt
    where model_type = 1
      and purchase_intention_name in (
          '高中预科青橙TMK',
          '高一青橙TMK',
          '高二青橙TMK',
          '高三青橙TMK',
          '规划系统高一',
          '规划系统高二',
          '规划系统高三'
      )
),

dwd_transfer_raw as (
    select
        p.prelead_id,
        p.prelead_user_id,
        p.prelead_purchase_intention_name,
        cast(l.crm_leads_id as bigint) as transfer_lead_id,
        row_number() over (
            partition by p.prelead_id
            order by cast(l.crm_leads_id as bigint) desc
        ) as transfer_rn
    from dwd_prelead p
    join data_lake_fuwu.dwd_crm_leads_rt l
      on cast(l.previous_model_id as bigint) = p.prelead_id
    where l.model_type = 0
      and l.previous_model_id > 0
),

-- 只排除确实会进入 TMK 输出的转后正常线索，避免正常线索与潜客行跨来源重复。
tmk_output_transfer_ids as (
    select distinct
        tr.transfer_lead_id
    from dwd_transfer_raw tr
    join bdg_ba.app_crm_prelead_cost_gmv_full_link_data_hf f
      on cast(f.lead_id as bigint) = tr.prelead_id
    where f.dt = format_datetime(current_timestamp - interval '3' hour, 'YYYYMMdd')
      and f.hour = format_datetime(current_timestamp - interval '3' hour, 'HH')
      and f.lead_model_type = 1
      and f.section_assign_employee_first_level_department_name = 'H业务线'
      and f.virtual_third_department_name is not null
      and f.virtual_fourth_department_name is not null
      and coalesce(try_cast(f.valid_lead_count as bigint), 0) > 0
      and f.employee_email_name is not null
      -- “规划系统高一/高二/高三”为跨部门共用意向；只允许青橙 SEC 来源进入排重链路。
      and (
          tr.prelead_purchase_intention_name not in (
              '规划系统高一',
              '规划系统高二',
              '规划系统高三'
          )
          or (
              f.virtual_third_department_name = '学习顾问部'
              and f.virtual_fourth_department_name = 'SEC创新部'
          )
      )
),

-- 合并链路主键来自线索统计明细的 lead_core_id。
-- 它是跨小时稳定的线索唯一标识；lead_derivative_dependence_leads_id
-- 仅作为衍生依赖字段保留，不把它猜测为 merged_to_lead_id。
normal_first_connected_raw as (
    select
        cast(lead_id as bigint) as lead_id,
        nullif(try_cast(lead_core_id as bigint), 0) as merge_root_lead_id,
        row_number() over (
            partition by cast(lead_id as bigint)
            order by
                coalesce(try_cast(trace_update_time as timestamp), timestamp '1970-01-01 00:00:00') desc,
                coalesce(try_cast(latest_trace_id as bigint), 0) desc,
                coalesce(try_cast(lead_core_id as bigint), 0) desc
        ) as stats_rn
    from bdg_ba.dim_crm_lead_info_hf
    where dt = format_datetime(current_timestamp - interval '3' hour, 'YYYYMMdd')
      and hour = format_datetime(current_timestamp - interval '3' hour, 'HH')
      and mapping_first_level_department_name = 'H业务线'
      and mapping_second_level_department_name in (
          '精品班学部',
          '菁英班学部',
          '市场部',
          '本地化大班学部',
          '青橙项目部'
      )
),

normal_first_connected as (
    select
        lead_id,
        merge_root_lead_id
    from normal_first_connected_raw
    where stats_rn = 1
),

-- 原青橙正常线索路径，输出到共享过程行接口。
-- 对本地化规则，源表 valid_lead_count 归零但 merge_valid_lead_count=1 时，
-- 通过稳定 merge_root_lead_id 回补一次有效量；其他渠道保持原口径。

-- 本地化 merge 回补按本次分配核验；抖音私信等其他渠道保持原口径。
local_merge_allocation_keys AS (
SELECT DISTINCT
  f.group_period_year AS source_period_year,
  f.group_period_term AS source_period_term,
  f.lead_id,
  f.employee_email_prefix,
  f.section_assign_time
FROM bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df AS f
WHERE
  f.dt = FORMAT_DATETIME(CURRENT_TIMESTAMP - INTERVAL '3' HOUR, 'YYYYMMdd')
  AND f.hour = FORMAT_DATETIME(CURRENT_TIMESTAMP - INTERVAL '4' HOUR, 'HH')
  AND f.section_assign_employee_first_level_department_name = 'H业务线'
  AND f.section_assign_employee_second_level_department_name = '青橙项目部'
  AND f.period_mapping_first_level_department_name = 'H业务线'
  AND f.period_mapping_second_level_department_name IN ('精品班学部', '菁英班学部', '市场部', '青橙项目部')
  AND f.virtual_second_department_name = '青橙项目部'
  AND (
    COALESCE(TRY_CAST(f.valid_lead_count AS BIGINT), 0) = 0
    AND COALESCE(TRY_CAST(f.merge_valid_lead_count AS BIGINT), 0) > 0
    AND (
      (REPLACE(COALESCE(f.rule_name, ''), ' ', '') LIKE '%青橙本地化%' OR LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙app-%')
      OR REPLACE(COALESCE(f.rule_name, ''), ' ', '') LIKE '%河南本地化%'
      OR REPLACE(COALESCE(f.rule_name, ''), ' ', '') LIKE '%私域本地化%'
    )
  )
),

local_merge_allocation_resolved AS (
SELECT
  k.source_period_year,
  k.source_period_term,
  k.lead_id,
  k.employee_email_prefix,
  k.section_assign_time,
  COUNT(r.lead_id) AS assignment_match_count,
  MAX(r.rule_name) AS actual_assignment_rule
FROM local_merge_allocation_keys AS k
LEFT JOIN (
  SELECT lead_id, account_domain, create_time, rule_name
  FROM service_dw.dim_crm_assign_rule_lead_detail_hf
  WHERE dt = FORMAT_DATETIME(CURRENT_TIMESTAMP - INTERVAL '3' HOUR, 'YYYYMMdd')
    AND hour = FORMAT_DATETIME(CURRENT_TIMESTAMP - INTERVAL '4' HOUR, 'HH')
    AND state IN (1, 3)
    AND fail_reason = 0
) AS r
  ON r.lead_id = k.lead_id
  AND r.account_domain = k.employee_email_prefix
  AND r.create_time BETWEEN TRY_CAST(k.section_assign_time AS TIMESTAMP) - INTERVAL '1' SECOND AND TRY_CAST(k.section_assign_time AS TIMESTAMP) + INTERVAL '1' SECOND
GROUP BY
  k.source_period_year,
  k.source_period_term,
  k.lead_id,
  k.employee_email_prefix,
  k.section_assign_time
),

normal_data_raw as (
SELECT DISTINCT
  'normal_lead' AS record_source,
  CAST(NULL AS BIGINT) AS prelead_id,
  CAST(f.lead_id AS BIGINT) AS transfer_lead_id,
  CAST(f.lead_id AS BIGINT) AS process_lead_id,
  CAST(f.user_id AS BIGINT) AS user_id,
  COALESCE(
    cal.qici,
    CONCAT(
      DATE_FORMAT(
        DATE_TRUNC(
          'WEEK',
          DATE_PARSE(REPLACE(CONCAT(f.group_period_year, f.group_period_term), '期', ''), '%Y%m%d')
        ) + INTERVAL '4' DAY,
        '%Y%m%d'
      ),
      '期'
    )
  ) AS qici,
  f.rule_name,
  SUBSTR(f.section_assign_time, 1, 10) AS assign_day,
  CAST(f.section_assign_time AS TIMESTAMP) AS section_assign_timestamp,
  CASE
    WHEN f.rule_name LIKE '%高一%'
    THEN '高一'
    WHEN f.rule_name LIKE '%高二%'
    THEN '高二'
    WHEN f.rule_name LIKE '%高三%'
    THEN '高三'
    WHEN f.rule_name LIKE '%初二%'
    THEN '初二'
    WHEN f.rule_name LIKE '%初三%'
    THEN '初三'
    ELSE f.lead_purchase_intention_level2_category_name
  END AS grade_1,
  f.employee_email_name,
  f.employee_email_prefix,
  CAST(NULL AS VARCHAR) AS fallback_department,
  CAST(NULL AS VARCHAR) AS fallback_dept_2,
  CAST(NULL AS VARCHAR) AS fallback_xiaozu,
  COALESCE(TRY_CAST(f.valid_lead_count AS BIGINT), 0) AS source_valid_lead_count,
  COALESCE(TRY_CAST(f.merge_valid_lead_count AS BIGINT), 0) AS source_merge_valid_lead_count,
  jt.merge_root_lead_id,
  COALESCE(TRY_CAST(f.friend_lead_count AS BIGINT), 0) AS source_friend_lead_count,
  DATE_DIFF(
    'HOUR',
    CAST(f.section_assign_time AS TIMESTAMP),
    CAST(f.first_call_time AS TIMESTAMP)
  ) AS first_call_time_diff_hour,
        CAST(f.first_call_time AS TIMESTAMP) AS first_call_timestamp,
  date_diff('hour', cast(f.section_assign_time as timestamp), cast(f.section_assign_first_call_connected_time as timestamp)) AS first_call_connected_time_diff_hour_1,
  CAST(NULL AS BIGINT) AS source_call_duration_seconds,
  CAST(NULL AS BIGINT) AS source_call_connected_count,
  CAST(NULL AS BIGINT) AS source_call_missed_count,
  ma.assignment_match_count AS local_merge_assignment_match_count,
  ma.actual_assignment_rule AS local_merge_actual_assignment_rule
FROM bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df AS f
LEFT JOIN normal_first_connected AS jt
  ON CAST(f.lead_id AS BIGINT) = jt.lead_id
LEFT JOIN biz_qici_calendar AS cal
  ON CAST(TRY(
    DATE_PARSE(REPLACE(CONCAT(f.group_period_year, f.group_period_term), '期', ''), '%Y%m%d')
  ) AS DATE) BETWEEN cal.start_date AND cal.end_date
LEFT JOIN tmk_output_transfer_ids AS tmk_dup
  ON CAST(f.lead_id AS BIGINT) = tmk_dup.transfer_lead_id
LEFT JOIN local_merge_allocation_resolved AS ma
  ON ma.source_period_year = f.group_period_year
  AND ma.source_period_term = f.group_period_term
  AND ma.lead_id = f.lead_id
  AND ma.employee_email_prefix = f.employee_email_prefix
  AND ma.section_assign_time = f.section_assign_time
WHERE
  f.dt = FORMAT_DATETIME(CURRENT_TIMESTAMP - INTERVAL '3' HOUR, 'YYYYMMdd')
  AND f.hour = FORMAT_DATETIME(CURRENT_TIMESTAMP - INTERVAL '4' HOUR, 'HH')
  AND f.section_assign_employee_first_level_department_name = 'H业务线'
  AND f.section_assign_employee_second_level_department_name = '青橙项目部'
  AND f.period_mapping_first_level_department_name = 'H业务线'
  AND f.period_mapping_second_level_department_name IN ('精品班学部', '菁英班学部', '市场部', '青橙项目部')
  AND (
    COALESCE(TRY_CAST(f.valid_lead_count AS BIGINT), 0) > 0
    OR (
      COALESCE(TRY_CAST(f.merge_valid_lead_count AS BIGINT), 0) > 0
      AND NOT jt.merge_root_lead_id IS NULL
      AND (
        (REPLACE(COALESCE(f.rule_name, ''), ' ', '') LIKE '%青橙本地化%' OR LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙app-%')
        OR REPLACE(COALESCE(f.rule_name, ''), ' ', '') LIKE '%河南本地化%'
        OR REPLACE(COALESCE(f.rule_name, ''), ' ', '') LIKE '%私域本地化%'
      )
    )
  )
  AND f.virtual_second_department_name = '青橙项目部'
  AND tmk_dup.transfer_lead_id IS NULL
),

-- 正常线索宽表的有效标志会随合并状态在普通字段和 merge 字段之间迁移，
-- 且同一快照可能同时保留两种状态行。按期次、顾问和 lead_id 折叠为一次贡献：
-- 普通字段或 merge 字段任一有效即计 1，两者同时有效仍只计 1。
normal_data_ranked as (
    select
        normal_data_raw.*,
        max(source_valid_lead_count) over (
            partition by qici, employee_email_name, process_lead_id
        ) as canonical_source_valid_lead_count,
        max(source_merge_valid_lead_count) over (
            partition by qici, employee_email_name, process_lead_id
        ) as canonical_merge_valid_lead_count,
        row_number() over (
            partition by qici, employee_email_name, process_lead_id
            order by
                case when source_valid_lead_count > 0 then 0 else 1 end,
                source_valid_lead_count desc,
                source_merge_valid_lead_count desc,
                section_assign_timestamp desc,
                rule_name,
                transfer_lead_id desc
        ) as normal_lead_rn
    from normal_data_raw
),

normal_data as (
SELECT
  record_source,
  prelead_id,
  transfer_lead_id,
  process_lead_id,
  user_id,
  qici,
  rule_name,
  assign_day,
  section_assign_timestamp,
  grade_1,
  employee_email_name,
  employee_email_prefix,
  fallback_department,
  fallback_dept_2,
  fallback_xiaozu,
  CASE
    WHEN canonical_source_valid_lead_count > 0
    THEN canonical_source_valid_lead_count
    WHEN canonical_merge_valid_lead_count > 0 AND NOT merge_root_lead_id IS NULL
    THEN canonical_merge_valid_lead_count
    ELSE 0
  END AS valid_lead_count,
  CASE
    WHEN canonical_source_valid_lead_count > 0
    OR (
      canonical_merge_valid_lead_count > 0 AND NOT merge_root_lead_id IS NULL
    )
    THEN 1
    ELSE 0
  END AS v_lead,
  CASE
    WHEN canonical_source_valid_lead_count > 0
    OR (
      canonical_merge_valid_lead_count > 0 AND NOT merge_root_lead_id IS NULL
    )
    THEN source_friend_lead_count
    ELSE 0
  END AS is_friend_lead,
  first_call_time_diff_hour,
        first_call_timestamp,
  first_call_connected_time_diff_hour_1,
  source_call_duration_seconds,
  source_call_connected_count,
  source_call_missed_count,
  merge_root_lead_id,
  CASE
    WHEN canonical_source_valid_lead_count > 0
    THEN 0
    WHEN canonical_merge_valid_lead_count > 0 AND NOT merge_root_lead_id IS NULL
    THEN canonical_merge_valid_lead_count
    ELSE 0
  END AS merge_valid_lead_count
FROM normal_data_ranked
WHERE
  normal_lead_rn = 1
  AND CASE
    WHEN canonical_source_valid_lead_count > 0
    THEN 1
    WHEN canonical_merge_valid_lead_count > 0 AND NOT merge_root_lead_id IS NULL
    THEN CAST(CASE
      WHEN COALESCE(local_merge_assignment_match_count, 0) = 1
      THEN CASE
        WHEN (
          (REPLACE(COALESCE(local_merge_actual_assignment_rule, ''), ' ', '') LIKE '%青橙本地化%' OR LOWER(REPLACE(COALESCE(local_merge_actual_assignment_rule, ''), ' ', '')) LIKE '%青橙app-%')
          OR REPLACE(COALESCE(local_merge_actual_assignment_rule, ''), ' ', '') LIKE '%河南本地化%'
          OR REPLACE(COALESCE(local_merge_actual_assignment_rule, ''), ' ', '') LIKE '%私域本地化%'
        )
        THEN '1'
        ELSE '0'
      END
      ELSE 'UNRESOLVED_LOCAL_MERGE_ALLOCATION'
    END AS INTEGER)
    ELSE 0
  END = 1
),

-- 独立来源接口；3760 联合表保留作对照。
raw_data as (
    select * from normal_data
),

h_latest_dt as (
    select max(dt) as h_dt
    from gaotu_hl.dwd_mkt_h_lead_detail_df
    where dt >= format_datetime(current_timestamp - interval '5' day, 'YYYYMMdd')
),

h_by_context as (
    select
        h.lead_id,
        h.employee_email_name,
        h.stat_period_name,
        count(
            distinct concat(
                case when h.channel_group is null then 'N' else concat('V:', cast(length(h.channel_group) as varchar), ':', h.channel_group) end,
                '|',
                case when h.channel_map is null then 'N' else concat('V:', cast(length(h.channel_map) as varchar), ':', h.channel_map) end
            )
        ) as h_pair_count,
        case
            when count(
                distinct concat(
                    case when h.channel_group is null then 'N' else concat('V:', cast(length(h.channel_group) as varchar), ':', h.channel_group) end,
                    '|',
                    case when h.channel_map is null then 'N' else concat('V:', cast(length(h.channel_map) as varchar), ':', h.channel_map) end
                )
            ) = 1
            then max(h.channel_group)
        end as h_channel_group,
        case
            when count(
                distinct concat(
                    case when h.channel_group is null then 'N' else concat('V:', cast(length(h.channel_group) as varchar), ':', h.channel_group) end,
                    '|',
                    case when h.channel_map is null then 'N' else concat('V:', cast(length(h.channel_map) as varchar), ':', h.channel_map) end
                )
            ) = 1
            then max(h.channel_map)
        end as h_channel_map
    from gaotu_hl.dwd_mkt_h_lead_detail_df h
    inner join h_latest_dt hd
      on h.dt = hd.h_dt
    where h.stat_period_name >= '20260925期'
    group by
        h.lead_id,
        h.employee_email_name,
        h.stat_period_name
),

data_h_joined as (
    select
        d.*,
        h.h_channel_group,
        h.h_channel_map,
        case
            when d.transfer_lead_id is null then 'NO_NORMAL_ID'
            when h.lead_id is null then 'H_UNMATCHED'
            when h.h_pair_count <> 1 then 'H_CONFLICT'
            when nullif(trim(h.h_channel_group), '') is null
              or nullif(trim(h.h_channel_map), '') is null
              or trim(h.h_channel_group) in ('未知', '其他未知流量', '未匹配', 'H未匹配')
              or trim(h.h_channel_map) in ('未知', '其他未知流量', '未匹配', 'H未匹配')
            then 'H_UNKNOWN'
            else 'H_KNOWN'
        end as h_match_state
    from raw_data d
    left join h_by_context h
      on cast(d.transfer_lead_id as varchar) = h.lead_id
     and d.employee_email_name = h.employee_email_name
     and d.qici = h.stat_period_name
),

-- 长映射 CASE WHEN 扩展插槽：将来若 H 表 T-1 时效不足，
-- 在本归因 CTE 内单独审阅并接入回补优先级；当前只执行 H_KNOWN -> H_TABLE。
-- 不在上游资格、防重、merge 或过程指标层混入渠道兜底。
data_h_resolved as (
    select
        j.*,
        case
            when j.h_match_state = 'H_KNOWN' then 'H_TABLE'
            else 'UNKNOWN'
        end as attribution_source
    from data_h_joined j
),

data as (
    select
        r.*,
        case r.attribution_source
            when 'H_TABLE' then r.h_channel_group
            else '未知'
        end as channel_map_1,
        case r.attribution_source
            when 'H_TABLE' then r.h_channel_map
            else '未知'
        end as channel_map_2
    from data_h_resolved r
),

call_detail as (
    select distinct
        wf.user_number,
        cast(wf.lead_id as bigint) as lead_id,
        wf.section_assign_employee_email_prefix,
        wf.call_duration,
        wf.call_status,
        wf.call_time,
        wf.call_type_name,
        wf.data_source,
        wf.msg_type_name
    from service_dw.app_h_crm_lead_employee_workload_detail_hf wf
    where wf.dt = format_datetime(current_timestamp - interval '3' hour, 'YYYYMMdd')
      and wf.hour = format_datetime(current_timestamp - interval '3' hour, 'HH')
),

call_c as (
    select
        user_number,
        lead_id,
        section_assign_employee_email_prefix,
        max(case when call_duration > 480 then 1 else 0 end) as is_long_call,
        max(case when call_duration > 900 then 1 else 0 end) as is_long_call_15min,
        sum(call_duration) as call_duration_seconds,
        sum(case when call_status in ('1', '0') then 1 else 0 end) as total_call_count,
        sum(case when call_status = '1' then 1 else 0 end) as connected_call_count
    from call_detail
    group by user_number, lead_id, section_assign_employee_email_prefix
),

-- 14 天外呼过程按精确线索键聚合，只统计分配后 0-336 小时内的事件。
-- 不复用正常线索历史指标的用户级宽关联，避免同一用户/顾问下多条线索串数。
data_call_keys as (
    select distinct
        record_source,
        process_lead_id,
        user_id,
        employee_email_prefix,
        section_assign_timestamp
    from data
),

call_14d as (
    select
        d.record_source,
        d.process_lead_id,
        d.user_id,
        d.employee_email_prefix,
        max(
            case
                when date_diff(
                    'hour',
                    d.section_assign_timestamp,
                    try_cast(cd.call_time as timestamp)
                ) between 0 and 336
                 and try_cast(cd.call_duration as bigint) > 480
                then 1 else 0
            end
        ) as is_long_call_14d,
        sum(
            case
                when date_diff(
                    'hour',
                    d.section_assign_timestamp,
                    try_cast(cd.call_time as timestamp)
                ) between 0 and 336
                then coalesce(try_cast(cd.call_duration as bigint), 0)
                else 0
            end
        ) as call_duration_seconds_14d,
        sum(
            case
                when date_diff(
                    'hour',
                    d.section_assign_timestamp,
                    try_cast(cd.call_time as timestamp)
                ) between 0 and 336
                 and cd.call_status in ('1', '0')
                then 1 else 0
            end
        ) as total_call_count_14d
    from data_call_keys d
    join call_detail cd
      on cd.user_number = d.user_id
     and cd.lead_id = d.process_lead_id
     and cd.section_assign_employee_email_prefix = d.employee_email_prefix
    group by
        d.record_source,
        d.process_lead_id,
        d.user_id,
        d.employee_email_prefix
),

daoke as (
    select
        dk.qici,
        dk.employee_email_prefix,
        dk.lead_id,
        dk.user_id,
        dk.channel_map_1,
        dk.channel_map_2,
        dk.grade_1,
        dk.begin_time,
        dk.live_learn_duration,
        dk.is_valid_live_learn,
        ke.ke_1
    from (
        select distinct
            t1.qici,
            t1.employee_email_prefix,
            t1.lead_id,
            t1.user_id,
            t1.channel_map_1,
            t1.channel_map_2,
            t1.grade_1,
            t2.live_learn_duration,
            t2.is_valid_live_learn,
            t2.begin_time
        from (
            select
                process_lead_id as lead_id,
                user_id,
                employee_email_prefix,
                qici,
                channel_map_1,
                channel_map_2,
                grade_1
            from data
            group by
                process_lead_id,
                user_id,
                employee_email_prefix,
                qici,
                channel_map_1,
                channel_map_2,
                grade_1
        ) t1
        left join (
            select
                l.user_number,
                l.begin_time,
                coalesce(
                    cal.qici,
                    concat(date_format(date_trunc('week', cast(l.begin_time as timestamp)) + interval '4' day, '%Y%m%d'), '期')
                ) as qici,
                l.live_learn_duration,
                l.is_valid_live_learn
            from service_dw.dws_service_user_learn_detail_hf l
            left join biz_qici_calendar cal
              on cast(l.begin_time as date) between cal.start_date and cal.end_date
            where l.dt = format_datetime(current_timestamp - interval '3' hour, 'YYYYMMdd')
              and l.hour = format_datetime(current_timestamp - interval '3' hour, 'HH')
              and l.course_first_level_department_name = 'H业务线'
              and l.course_second_level_department_name in ('精品班学部', '市场部', '青橙项目部')
              and l.is_need_attend = 1
        ) t2
          on t1.qici = t2.qici
         and t1.user_id = t2.user_number
    ) dk
    left join temp_table.lvshuai01_qing_daoke ke
     on dk.qici = ke.qici
     and CASE WHEN dk.channel_map_2 IN ('河南', '安徽') THEN 'APP' ELSE dk.channel_map_2 END = CASE
    WHEN LOWER(REPLACE(COALESCE(ke.qudao, ''), ' ', '')) IN ('河南', '安徽') THEN 'APP' WHEN LOWER(REPLACE(COALESCE(ke.qudao, ''), ' ', '')) LIKE '%app%' THEN 'APP' WHEN LOWER(REPLACE(COALESCE(ke.qudao, ''), ' ', '')) IN ('河南app','河南本地化') THEN 'APP' WHEN LOWER(REPLACE(COALESCE(ke.qudao, ''), ' ', '')) IN ('河南私域','私域本地化') THEN '河南私域' ELSE ke.qudao END
     and dk.grade_1 = ke.grade
     and dk.begin_time = ke.begin_time
),

daoke_flags as (
    select
        qici,
        employee_email_prefix,
        lead_id,
        max(
            case
                when ke_1 = '1' and live_learn_duration > 0 then 1 else 0
            end
        ) as daoke1,
        max(
            case
                when ke_1 = '1' and try_cast(is_valid_live_learn as bigint) = 1 then 1 else 0
            end
        ) as valid_daoke_1
    from daoke
    group by qici, employee_email_prefix, lead_id
),

jg_source as (
    select qici, employee_email_name, employee_email_prefix, department, dept_2, xiaozu
    from temp_table.lvshuai01_jiagou_db
    where qici >= '20260925期'
      and dept_1 = '青橙项目部'
      and qici is not null and employee_email_name is not null
      and department is not null and dept_2 is not null and xiaozu is not null
),

jg_quality as (
    select cast(case when count(*) = 0 then '1' else 'DUPLICATE_QING_JIAGOU_KEY' end as integer) as valid_key
    from (
        select qici, employee_email_name
        from jg_source
        group by qici, employee_email_name having count(*) > 1
    ) duplicates
),

jg_base as (
    select jg.qici, jg.employee_email_name, jg.employee_email_prefix,
           jg.department, jg.dept_2, jg.xiaozu
    from jg_source jg
    cross join jg_quality quality
    where quality.valid_key = 1
),

prc as (
    select
        data.qici,
        data.rule_name,
        data.assign_day,
        data.channel_map_1,
        data.channel_map_2,
        data.grade_1,
        jg.department as department,
        jg.dept_2 as dept_2,
        jg.xiaozu as xiaozu,
        data.employee_email_name,
        data.user_id,
        data.merge_root_lead_id,
        coalesce(data.merge_valid_lead_count, 0) as merge_valid_lead_count,
        data.v_lead,
        coalesce(data.is_friend_lead, 0) as is_friend_lead,
        coalesce(data.first_call_time_diff_hour, 0) as first_call_time_diff_hour,
        case
            when data.first_call_time_diff_hour between 0 and 24
             and data.valid_lead_count > 0
            then 1 else 0
        end as first_call_in_24h,
        case
            when data.first_call_time_diff_hour between 0 and 48
             and data.valid_lead_count > 0
            then 1 else 0
        end as first_call_in_48h,
        case
            when data.first_call_time_diff_hour between 0 and 168
             and data.valid_lead_count > 0
            then 1 else 0
        end as first_call_cnt,
        case
            when data.first_call_time_diff_hour between 0 and 336
             and data.valid_lead_count > 0
            then 1 else 0
        end as first_call_cnt_14d,
        case
            when data.first_call_connected_time_diff_hour_1 between 0 and 24
             and data.valid_lead_count > 0
            then 1 else 0
        end as first_call_connected_in_24h,
        case
            when data.first_call_connected_time_diff_hour_1 between 0 and 48
             and data.valid_lead_count > 0
            then 1 else 0
        end as first_call_connected_in_48h,
        case
            when data.first_call_connected_time_diff_hour_1 between 0 and 168
             and data.valid_lead_count > 0
            then 1 else 0
        end as first_call_connected_cnt,
        case
            when data.first_call_connected_time_diff_hour_1 between 0 and 336
             and data.valid_lead_count > 0
            then 1 else 0
        end as first_call_connected_cnt_14d,
        data.v_lead as v_lead_14d_denominator,
        coalesce(call_14d.is_long_call_14d, 0) as is_long_call_14d,
        coalesce(call_14d.call_duration_seconds_14d, 0) / 60.00 as call_duration_14d,
        coalesce(call_14d.total_call_count_14d, 0) as zong_call_ci_14d,
        coalesce(
            call_c.call_duration_seconds,
            data.source_call_duration_seconds,
            0
        ) / 60.00 as call_duration,
        coalesce(call_c.is_long_call, 0) as is_long_call,
        coalesce(
            call_c.total_call_count,
            data.source_call_connected_count + data.source_call_missed_count,
            0
        ) as zong_call_ci,
        coalesce(
            call_c.connected_call_count,
            data.source_call_connected_count,
            0
        ) as call_status,
        coalesce(denglu_app.is_app_denglu, 0) as is_app_denglu,
        coalesce(daoke_flags.daoke1, 0) as daoke1,
        coalesce(daoke_flags.valid_daoke_1, 0) as valid_daoke_1,
        coalesce(data.h_channel_group, 'H未匹配') as h_channel_group,
        coalesce(data.h_channel_map, 'H未匹配') as h_channel_map,
        data.attribution_source,
        max(coalesce(call_c.is_long_call_15min, 0)) as is_long_call_15min,
        max(
            case when data.valid_lead_count > 0
                 and data.first_call_timestamp >= data.section_assign_timestamp
                 and data.first_call_timestamp <= data.section_assign_timestamp + interval '1' hour
                then 1 else 0 end
        ) as first_call_in_1h,
        max(
            case when data.valid_lead_count > 0
                 and data.first_call_timestamp >= data.section_assign_timestamp
                 and data.first_call_timestamp <= data.section_assign_timestamp + interval '4' hour
                then 1 else 0 end
        ) as first_call_in_4h,
        max(
            case when data.valid_lead_count > 0
                 and data.first_call_timestamp >= data.section_assign_timestamp
                 and data.first_call_timestamp <= data.section_assign_timestamp + interval '12' hour
                then 1 else 0 end
        ) as first_call_in_12h
    from data
    left join jg_base jg
      on data.employee_email_name = jg.employee_email_name
     and data.qici = jg.qici
    left join daoke_flags
      on data.employee_email_prefix = daoke_flags.employee_email_prefix
     and data.qici = daoke_flags.qici
     and data.process_lead_id = daoke_flags.lead_id
    left join call_c
      on call_c.user_number = data.user_id
     and call_c.section_assign_employee_email_prefix = data.employee_email_prefix
     and (
          data.record_source = 'normal_lead'
          or call_c.lead_id = data.process_lead_id
     )
    left join call_14d
      on call_14d.record_source = data.record_source
     and call_14d.process_lead_id = data.process_lead_id
     and call_14d.user_id = data.user_id
     and call_14d.employee_email_prefix = data.employee_email_prefix
    left join denglu_app
      on denglu_app.user_number = data.user_id
    where data.qici >= '20260925期'
      and jg.department is not null
      and jg.dept_2 is not null
      and jg.xiaozu is not null
      and (
          data.record_source <> 'tmk_prelead'
          or jg.dept_2 = 'SEC'
      )
      and data.channel_map_1 is not null
      and data.channel_map_2 is not null
    -- Preserve the original DISTINCT grain so the new flag cannot split old rows.
    group by 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38
),

final_base as (
    select
        qici,
        rule_name,
        assign_day,
        channel_map_1,
        channel_map_2,
        grade_1,
        department,
        dept_2,
        xiaozu,
        employee_email_name,
        h_channel_group,
        h_channel_map,
        attribution_source,
        sum(v_lead) as v_lead,
        sum(is_friend_lead) as is_friend_lead,
        sum(first_call_time_diff_hour) as first_call_time_diff_hour,
        sum(first_call_in_24h) as first_call_in_24h,
        sum(first_call_in_48h) as first_call_in_48h,
        sum(first_call_cnt) as first_call_cnt,
        sum(first_call_cnt_14d) as first_call_cnt_14d,
        sum(first_call_connected_in_24h) as first_call_connected_in_24h,
        sum(first_call_connected_in_48h) as first_call_connected_in_48h,
        sum(first_call_connected_cnt) as first_call_connected_cnt,
        sum(first_call_connected_cnt_14d) as first_call_connected_cnt_14d,
        sum(v_lead_14d_denominator) as v_lead_14d_denominator,
        sum(is_long_call_14d) as is_long_call_14d,
        sum(call_duration_14d) as call_duration_14d,
        sum(zong_call_ci_14d) as zong_call_ci_14d,
        sum(call_duration) as call_duration,
        sum(is_long_call) as is_long_call,
        sum(is_long_call_15min) as is_long_call_15min,
        sum(zong_call_ci) as zong_call_ci,
        sum(call_status) as call_status,
        sum(is_app_denglu) as is_app_denglu,
        sum(daoke1) as daoke1,
        sum(valid_daoke_1) as valid_daoke_1,
        sum(merge_valid_lead_count) as merge_valid_lead_count,
        count(distinct merge_root_lead_id) as merge_root_lead_count,
        array_join(
            array_sort(array_agg(distinct cast(merge_root_lead_id as varchar))),
            ','
        ) as merge_root_lead_ids,
        sum(first_call_in_1h) as first_call_in_1h,
        sum(first_call_in_4h) as first_call_in_4h,
        sum(first_call_in_12h) as first_call_in_12h
    from prc
    group by
        qici,
        rule_name,
        assign_day,
        channel_map_1,
        channel_map_2,
        grade_1,
        department,
        dept_2,
        xiaozu,
        employee_email_name,
        h_channel_group,
        h_channel_map,
        attribution_source
),

final_with_daiban as (
    select
        marked.*,
        marked.employee_email_name as daiban_guwen_name,
        concat(
            marked.qici,
            '|', marked.department,
            '|', marked.dept_2,
            '|', marked.xiaozu,
            '|', marked.employee_email_name
        ) as daiban_guwen_key,
        case when marked.daiban_rn = 1 then 1 else 0 end as daiban_guwen_cnt
    from (
        select
            final_base.*,
            row_number() over (
                partition by
                    final_base.qici,
                    final_base.department,
                    final_base.dept_2,
                    final_base.xiaozu,
                    final_base.employee_email_name
                order by
                    final_base.v_lead desc,
                    final_base.assign_day,
                    final_base.rule_name,
                    final_base.channel_map_1,
                    final_base.channel_map_2,
                    final_base.grade_1,
                    final_base.attribution_source,
                    final_base.h_channel_group,
                    final_base.h_channel_map
            ) as daiban_rn
        from final_base
    ) marked
)
select
    qici,
    rule_name,
    assign_day,
    channel_map_1,
    channel_map_2,
    grade_1,
    department,
    dept_2,
    xiaozu,
    employee_email_name,
    daiban_guwen_name,
    daiban_guwen_key,
    daiban_guwen_cnt,
    v_lead,
    is_friend_lead,
    first_call_time_diff_hour,
    first_call_in_24h,
    first_call_in_48h,
    first_call_cnt,
    first_call_cnt_14d,
    first_call_connected_in_24h,
    first_call_connected_in_48h,
    first_call_connected_cnt,
    first_call_connected_cnt_14d,
    v_lead_14d_denominator,
    is_long_call_14d,
    call_duration_14d,
    zong_call_ci_14d,
    call_duration,
    is_long_call,
    zong_call_ci,
    call_status,
    is_app_denglu,
    daoke1,
    valid_daoke_1,
    merge_valid_lead_count,
    merge_root_lead_count,
    merge_root_lead_ids,
    is_long_call_15min,
    v_lead as v_lead_15min_denominator,
    cast(is_long_call_15min as double) / nullif(v_lead, 0) as long_call_15min_rate,
    first_call_in_1h,
    first_call_in_4h,
    first_call_in_12h,
    h_channel_group,
    h_channel_map,
    attribution_source
from final_with_daiban
