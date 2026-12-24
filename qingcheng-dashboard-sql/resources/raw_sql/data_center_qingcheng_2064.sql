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

-- 潜客链路仅用于识别原口径需要排除的转后线索，不输出潜客过程数据。
dwd_prelead as (
    select distinct
        cast(crm_leads_id as bigint) as prelead_id,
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
        p.prelead_purchase_intention_name,
        cast(l.crm_leads_id as bigint) as transfer_lead_id
    from dwd_prelead p
    join data_lake_fuwu.dwd_crm_leads_rt l
      on cast(l.previous_model_id as bigint) = p.prelead_id
    where l.model_type = 0
      and l.previous_model_id > 0
),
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

-- 青橙普通线索过程数据。
-- 对本地化规则，源表 valid_lead_count 归零但 merge_valid_lead_count=1 时，
-- 通过稳定 merge_root_lead_id 回补一次有效量；其他渠道保持原口径。

-- 本地化 merge 回补按本次分配核验；抖音私信等其他渠道保持原口径。
assignment_rules AS (
SELECT r.lead_id, r.account_domain, r.rule_name, r.create_time, r.update_time
FROM service_dw.dim_crm_assign_rule_lead_detail_hf AS r
WHERE r.dt = FORMAT_DATETIME(CURRENT_TIMESTAMP - INTERVAL '4' HOUR, 'YYYYMMdd')
  AND r.hour = FORMAT_DATETIME(CURRENT_TIMESTAMP - INTERVAL '4' HOUR, 'HH')
  AND r.state IN (1, 3)
  AND r.fail_reason = 0
),
-- 普通线索公共扫描。保留原始类型、重复行与完整匹配键。
normal_lead_source as (
    select f.group_period_year, f.group_period_term, f.lead_id, f.employee_email_prefix,
           f.section_assign_time, f.user_id, f.rule_name, f.lead_purchase_intention_level2_category_name,
           f.employee_email_name, f.valid_lead_count, f.merge_valid_lead_count, f.friend_lead_count,
           f.first_call_time, f.section_assign_first_call_connected_time
    from bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df f
    where f.dt = format_datetime(current_timestamp - interval '4' hour, 'YYYYMMdd')
      and f.hour = format_datetime(current_timestamp - interval '4' hour, 'HH')
      and f.lead_model_type = 0
      and f.section_assign_employee_first_level_department_name = 'H业务线'
      and f.section_assign_employee_second_level_department_name = '青橙项目部'
      and f.period_mapping_first_level_department_name = 'H业务线'
      and f.period_mapping_second_level_department_name in ('精品班学部', '菁英班学部', '市场部', '青橙项目部')
      and f.virtual_second_department_name = '青橙项目部'
      and (coalesce(try_cast(f.valid_lead_count as bigint), 0) > 0
           or coalesce(try_cast(f.merge_valid_lead_count as bigint), 0) > 0)
),
-- 同一分区的 merge-only 键只聚合一次，按键保留两套来源资格。
merge_allocation_keys as (
    select
        f.group_period_year as source_period_year,
        f.group_period_term as source_period_term,
        f.lead_id,
        f.employee_email_prefix,
        f.section_assign_time,
        max(case when
            replace(coalesce(f.rule_name, ''), ' ', '') like '%青橙本地化%'
            or lower(replace(coalesce(f.rule_name, ''), ' ', '')) like '%青橙app-%'
            or replace(coalesce(f.rule_name, ''), ' ', '') like '%河南本地化%'
            or replace(coalesce(f.rule_name, ''), ' ', '') like '%私域本地化%'
            then 1 else 0 end) as has_local_key,
        max(1) as has_jiangsu_key
    from normal_lead_source f
    where coalesce(try_cast(f.valid_lead_count as bigint), 0) = 0
      and coalesce(try_cast(f.merge_valid_lead_count as bigint), 0) > 0
    group by 1, 2, 3, 4, 5
),
-- 本地化按创建时间匹配；江苏另有同一期规则及更新时间保护条件。
-- 左连接使用两套条件的时间范围并集；条件聚合分别统计原始命中多重集。
merge_allocation_events as (
    select
        k.*,
        r.lead_id as matched_lead_id,
        r.rule_name as matched_rule,
        case when k.has_local_key = 1
            and r.create_time between try_cast(k.section_assign_time as timestamp) - interval '1' second
                                  and try_cast(k.section_assign_time as timestamp) + interval '1' second
            then 1 else 0 end as local_match,
        case when k.has_jiangsu_key = 1
            and replace(coalesce(r.rule_name, ''), ' ', '') like '%青橙付费-江苏直播间-%'
            and regexp_extract(replace(coalesce(r.rule_name, ''), ' ', ''), '^([0-9]{4})?([0-9]{4}期)', 2)
                = regexp_extract(k.source_period_term, '([0-9]{4}期)', 1)
            and (
                r.create_time between try_cast(k.section_assign_time as timestamp) - interval '1' second
                                      and try_cast(k.section_assign_time as timestamp) + interval '1' second
                or (r.update_time between try_cast(k.section_assign_time as timestamp) - interval '1' second
                                         and try_cast(k.section_assign_time as timestamp) + interval '1' second
                    and r.create_time <= try_cast(k.section_assign_time as timestamp) + interval '1' second)
            ) then 1 else 0 end as jiangsu_match
    from merge_allocation_keys k
    left join assignment_rules r
      on r.lead_id = k.lead_id
     and r.account_domain = k.employee_email_prefix
     and (
         r.create_time between try_cast(k.section_assign_time as timestamp) - interval '1' second
                               and try_cast(k.section_assign_time as timestamp) + interval '1' second
         or (r.update_time between try_cast(k.section_assign_time as timestamp) - interval '1' second
                                  and try_cast(k.section_assign_time as timestamp) + interval '1' second
             and r.create_time <= try_cast(k.section_assign_time as timestamp) + interval '1' second)
     )
    where k.has_local_key = 1 or k.has_jiangsu_key = 1
),
merge_allocation_matches as (
    select source_period_year, source_period_term, lead_id, employee_email_prefix, section_assign_time,
        case when max(has_local_key) = 1 then count(case when local_match = 1 then matched_lead_id end) end as local_match_count,
        max(case when local_match = 1 then matched_rule end) as local_actual_rule,
        case when max(has_jiangsu_key) = 1 then count(case when jiangsu_match = 1 then matched_lead_id end) end as jiangsu_match_count,
        max(case when jiangsu_match = 1 then matched_rule end) as jiangsu_matched_rule
    from merge_allocation_events
    group by source_period_year, source_period_term, lead_id, employee_email_prefix, section_assign_time
),
merge_allocation_resolved as (
    select source_period_year, source_period_term, lead_id, employee_email_prefix, section_assign_time,
        local_match_count, local_actual_rule, jiangsu_match_count,
        case when jiangsu_match_count = 1 then jiangsu_matched_rule
             when jiangsu_match_count > 1 then cast(cast('AMBIGUOUS_JIANGSU_MERGE_ALLOCATION' as bigint) as varchar)
             else cast(null as varchar) end as jiangsu_actual_rule
    from merge_allocation_matches
),
normal_data_raw as (
SELECT DISTINCT
  'normal_lead' AS record_source,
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
  COALESCE(alloc.jiangsu_actual_rule, f.rule_name) AS rule_name,
  SUBSTR(f.section_assign_time, 1, 10) AS assign_day,
  CAST(f.section_assign_time AS TIMESTAMP) AS section_assign_timestamp,
  CASE
    WHEN COALESCE(alloc.jiangsu_actual_rule, f.rule_name) LIKE '%高一%'
    THEN '高一'
    WHEN COALESCE(alloc.jiangsu_actual_rule, f.rule_name) LIKE '%高二%'
    THEN '高二'
    WHEN COALESCE(alloc.jiangsu_actual_rule, f.rule_name) LIKE '%高三%'
    THEN '高三'
    WHEN COALESCE(alloc.jiangsu_actual_rule, f.rule_name) LIKE '%初二%'
    THEN '初二'
    WHEN COALESCE(alloc.jiangsu_actual_rule, f.rule_name) LIKE '%初三%'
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
  CASE WHEN alloc.jiangsu_match_count = 1 THEN 1 ELSE alloc.local_match_count END AS local_merge_assignment_match_count,
  COALESCE(alloc.jiangsu_actual_rule, alloc.local_actual_rule) AS local_merge_actual_assignment_rule
FROM normal_lead_source AS f
LEFT JOIN normal_first_connected AS jt
  ON CAST(f.lead_id AS BIGINT) = jt.lead_id
LEFT JOIN biz_qici_calendar AS cal
  ON CAST(TRY(
    DATE_PARSE(REPLACE(CONCAT(f.group_period_year, f.group_period_term), '期', ''), '%Y%m%d')
  ) AS DATE) BETWEEN cal.start_date AND cal.end_date
LEFT JOIN tmk_output_transfer_ids AS tmk_dup
  ON CAST(f.lead_id AS BIGINT) = tmk_dup.transfer_lead_id
LEFT JOIN merge_allocation_resolved AS alloc
  ON alloc.source_period_year = f.group_period_year
  AND alloc.source_period_term = f.group_period_term
  AND alloc.lead_id = f.lead_id
  AND alloc.employee_email_prefix = f.employee_email_prefix
  AND alloc.section_assign_time = f.section_assign_time
WHERE
  (
    COALESCE(TRY_CAST(f.valid_lead_count AS BIGINT), 0) > 0
    OR (
      COALESCE(TRY_CAST(f.merge_valid_lead_count AS BIGINT), 0) > 0
      AND NOT jt.merge_root_lead_id IS NULL
      AND (
        (REPLACE(COALESCE(COALESCE(alloc.jiangsu_actual_rule, f.rule_name), ''), ' ', '') LIKE '%青橙本地化%' OR LOWER(REPLACE(COALESCE(COALESCE(alloc.jiangsu_actual_rule, f.rule_name), ''), ' ', '')) LIKE '%青橙app-%')
        OR REPLACE(COALESCE(COALESCE(alloc.jiangsu_actual_rule, f.rule_name), ''), ' ', '') LIKE '%河南本地化%'
        OR REPLACE(COALESCE(COALESCE(alloc.jiangsu_actual_rule, f.rule_name), ''), ' ', '') LIKE '%私域本地化%'
        OR COALESCE(alloc.jiangsu_match_count, 0) = 1
      )
    )
  )
  AND (
    tmk_dup.transfer_lead_id IS NULL
    OR (LOWER(REPLACE(COALESCE(COALESCE(alloc.jiangsu_actual_rule, f.rule_name), ''), ' ', '')) LIKE '%青橙sec后转-%' OR LOWER(REPLACE(COALESCE(COALESCE(alloc.jiangsu_actual_rule, f.rule_name), ''), ' ', '')) LIKE '%青橙sec-sec后转-%')
  )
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
          OR REPLACE(COALESCE(local_merge_actual_assignment_rule, ''), ' ', '') LIKE '%青橙付费-江苏直播间-%'
        )
        THEN '1'
        ELSE '0'
      END
      ELSE 'UNRESOLVED_LOCAL_MERGE_ALLOCATION'
    END AS INTEGER)
    ELSE 0
  END = 1
),

-- 过程指标只从去重后的普通线索计算。
data as (
    select
        r.*,
        case
    WHEN r.record_source = 'normal_lead' AND (LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙sec后转-%' OR LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙sec-sec后转-%') THEN 'SEC后转'
    WHEN r.record_source = 'normal_lead' AND (LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙私域-表单本地化-%' OR LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙私域-表单本地化') THEN '私域'
    WHEN LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙私域-一元表单-%' THEN '私域'
    WHEN LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙公域-单词带背-%' THEN '公域'
    WHEN LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙付费-江苏直播间-%' THEN '付费'
    WHEN LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%app%' THEN 'APP'
    WHEN LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙付费-山东直播间-%' THEN '付费'
    WHEN (r.rule_name LIKE '%SEC内部未加好友%' OR r.rule_name LIKE '%SEC内部复用%') THEN '公海'
    WHEN LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙公海-0元信息流-%' THEN '公海'
    WHEN LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙公海-顾问未加好友-%' THEN '公海'
    WHEN LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙本地化-河南未加好友-%' THEN 'APP'
    WHEN LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙本地化-河南私域-%' THEN 'APP'
    WHEN r.rule_name LIKE '%青橙私域-表单浙江-%' OR r.rule_name = '表单浙江' THEN '私域'
    WHEN r.rule_name LIKE '%青橙私域-表单江苏-%' OR r.rule_name = '表单江苏' THEN '私域'
    when r.rule_name like '%私域裂变%' then '私域'
    when r.rule_name like '%公域自然流%' then '公域'
    when r.rule_name like '%公域-自然流%' then '公域'
    when r.rule_name like '%内部图书%' then '图书'
            when r.record_source = 'normal_lead'
              and (
                  replace(coalesce(r.rule_name, ''), ' ', '') like '%青橙IP-招生退费-春春%'
                  or replace(coalesce(r.rule_name, ''), ' ', '') like '%青橙IP-招生退费-朱博士%'
                  or replace(coalesce(r.rule_name, ''), ' ', '') like '%青橙IP-招生退费-郭艺%'
              ) then 'IP退费'
            when r.rule_name like '%抖音正价退费%' then '抖音复用'
            when r.rule_name like '%赠失-星义%'
              or r.rule_name like '%赠失-朱博士%'
              or r.rule_name like '%赠失-春春%'
              or r.rule_name like '%赠失-郭艺%'
              or r.rule_name like '%赠失-亚飞%'
              or r.rule_name like '%青橙IP%' then concat('IP', chr(36192), chr(35838), chr(22833), chr(36133))
            when r.rule_name like '%私域本地化%'
              or r.rule_name like '%河南本地化%'
              or r.rule_name like '%青橙本地化%' then 'APP'
            when r.rule_name like '%私域会话%'
              or r.rule_name like '%私域表单%'
              or r.rule_name like '%私域品效%'
              or r.rule_name like '%私域图书%' then '私域'
            when r.rule_name like '%公域学霸%'
              or r.rule_name like '%青橙公域%' then '公域'
            when r.rule_name like '%武汉图书%'
              or r.rule_name like '%西安图书%' then '图书'
            when r.rule_name like '%亚飞IP%' then '主讲IP'
            when r.rule_name like '%SEC未加好友%'
              or r.rule_name like '%SEC首期掉海%'
              or r.rule_name like '%SEC招生退费%'
              or r.rule_name like '%招生退费%' then '公海'
            when r.rule_name like '%顾问未加好友%'
              or r.rule_name like '%青橙公海%' then '公海'
            when r.rule_name like '%抖音私信%' then '抖音私信'
            when r.rule_name like '%进校9元%'
              or r.rule_name like '%进校%' then '进校9元'
        end as channel_map_1,
        case
    WHEN r.record_source = 'normal_lead' AND (LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙sec后转-%' OR LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙sec-sec后转-%') THEN 'SEC后转'
    WHEN r.record_source = 'normal_lead' AND (LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙私域-表单本地化-%' OR LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙私域-表单本地化') THEN '表单本地化'
    WHEN LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙私域-一元表单-%' THEN '一元表单'
    WHEN LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙公域-单词带背-%' THEN '单词带背'
    WHEN LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙付费-江苏直播间-%' THEN '江苏直播间'
    WHEN LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙公海-sec一对一复用-%' THEN 'SEC一对一复用'
    WHEN LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙公海-secai提效复用-%' THEN 'SECAI提效复用'
    WHEN LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙公海-sec进校复用-%' THEN 'SEC进校复用'
    WHEN (LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙app-河南-%' OR LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%河南app%') THEN '河南'
    WHEN (LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙app-安徽-%' OR LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%安徽app%') THEN '安徽'
    WHEN LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%app%' THEN 'APP'
    WHEN LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙付费-山东直播间-%' THEN '山东直播间'
    WHEN (r.rule_name LIKE '%SEC内部未加好友%' OR r.rule_name LIKE '%SEC内部复用%') THEN 'SEC内部复用'
    WHEN LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙公海-0元信息流-%' THEN '0元信息流'
    WHEN LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙公海-顾问未加好友-%' THEN '顾问未加好友'
    WHEN LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙本地化-河南未加好友-%' THEN '河南未加好友'
    WHEN LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%青橙本地化-河南私域-%' THEN '河南私域'
    WHEN r.rule_name LIKE '%青橙私域-表单浙江-%' OR r.rule_name = '表单浙江' THEN '表单浙江'
    WHEN r.rule_name LIKE '%青橙私域-表单江苏-%' OR r.rule_name = '表单江苏' THEN '表单江苏'
    when r.rule_name like '%私域裂变%' then '私域裂变'
    when r.rule_name like '%公域自然流%' then '公域自然流'
    when r.rule_name like '%公域-自然流%' then '公域自然流'
    when r.rule_name like '%内部图书%' then '内部图书'
            when r.record_source = 'normal_lead'
              and replace(coalesce(r.rule_name, ''), ' ', '') like '%青橙IP-招生退费-春春%' then '春春'
            when r.record_source = 'normal_lead'
              and replace(coalesce(r.rule_name, ''), ' ', '') like '%青橙IP-招生退费-朱博士%' then '朱博士'
            when r.record_source = 'normal_lead'
              and replace(coalesce(r.rule_name, ''), ' ', '') like '%青橙IP-招生退费-郭艺%' then '郭艺'
            when r.rule_name like '%抖音正价退费%' then '抖音正价退费'
            when r.rule_name like '%赠失-星义%' then '星义IP'
            when r.rule_name like '%赠失-朱博士%' then '朱博士IP'
            when r.rule_name like '%赠失-春春%' then '春春IP'
            when r.rule_name like '%赠失-郭艺%' then '郭艺IP'
            when r.rule_name like '%赠失-亚飞%' then '亚飞IP'
            when r.rule_name like '%青橙IP%' then '亚飞IP'
            when r.rule_name like '%私域会话%' then '私域会话'
            when r.rule_name like '%私域表单%' then '私域表单'
            when r.rule_name like '%私域图书%' then '私域图书'
            when r.rule_name like '%私域品效%' then '私域品效'
            when r.rule_name like '%私域本地化%' then '河南私域'
            WHEN LOWER(REPLACE(COALESCE(r.rule_name, ''), ' ', '')) LIKE '%河南本地化%' THEN '河南'
            when r.rule_name like '%青橙本地化%' then 'APP'
            when r.rule_name like '%亚飞IP%' then '亚飞IP'
            when r.rule_name like '%SEC未加好友%' then 'SEC未加好友'
            when r.rule_name like '%SEC首期掉海%' then 'SEC首期掉海'
            when r.rule_name like '%SEC招生退费%'
              or r.rule_name like '%招生退费%' then 'SEC招生退费'
            when r.rule_name like '%顾问未加好友%'
              or r.rule_name like '%青橙公海%' then '顾问未加好友'
            when r.rule_name like '%武汉图书%' then '武汉图书'
            when r.rule_name like '%西安图书%' then '西安图书'
            when r.rule_name like '%公域学霸%'
              or r.rule_name like '%青橙公域%' then '公域学霸'
            when r.rule_name like '%抖音私信%' then '抖音私信'
            when r.rule_name like '%进校9元%'
              or r.rule_name like '%进校%' then '进校9元'
        end as channel_map_2
    from normal_data r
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
      and data.record_source = 'normal_lead'
      and data.channel_map_1 is not null
      and data.channel_map_2 is not null
    -- Preserve the original DISTINCT grain so the new flag cannot split old rows.
    group by 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35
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
        employee_email_name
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
                    final_base.grade_1
            ) as daiban_rn
        from final_base
    ) marked
)
select
    qici,
    rule_name,
    channel_map_1,
    grade_1,
    department,
    xiaozu,
    employee_email_name,
    channel_map_2,
    dept_2,
    assign_day,
    daiban_guwen_name,
    daiban_guwen_key,
    merge_root_lead_ids,
    first_call_time_diff_hour,
    first_call_in_24h,
    first_call_in_48h,
    first_call_cnt,
    first_call_connected_in_24h,
    first_call_connected_in_48h,
    first_call_connected_cnt,
    call_duration,
    zong_call_ci,
    call_status,
    is_app_denglu,
    valid_daoke_1,
    is_friend_lead,
    is_long_call,
    v_lead,
    daoke1,
    daiban_guwen_cnt,
    first_call_cnt_14d,
    first_call_connected_cnt_14d,
    v_lead_14d_denominator,
    is_long_call_14d,
    call_duration_14d,
    zong_call_ci_14d,
    merge_valid_lead_count,
    merge_root_lead_count,
    is_long_call_15min,
    v_lead AS v_lead_15min_denominator,
    CAST(is_long_call_15min AS DOUBLE) / NULLIF(v_lead, 0) AS long_call_15min_rate,
    first_call_in_1h,
    first_call_in_4h,
    first_call_in_12h
from final_with_daiban
