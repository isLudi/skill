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

-- 青橙 SEC 过程数据仅保留 TMK 和规划系统潜客。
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

-- 潜客宽表可能一潜客多行；优先保留有效、规则/顾问完整且分配时间最新的一行。
tmk_prelead_raw as (
    select
        p.prelead_id,
        coalesce(cast(f.user_id as bigint), p.prelead_user_id) as user_id,
        p.prelead_purchase_intention_name,
        f.rule_name as raw_rule_name,
        coalesce(f.rule_name, concat('TMK-', p.prelead_purchase_intention_name)) as rule_name,
        coalesce(
            cal.qici,
            concat(
                date_format(
                    date_trunc('week',
                        date_parse(
                            replace(concat(f.group_period_year, f.group_period_term), '期', ''),
                            '%Y%m%d'
                        )) + interval '4' day,
                    '%Y%m%d'
                ),
                '期'
            )
        ) as qici,
        f.stats_grade_name,
        f.lead_purchase_intention_level2_category_name,
        f.employee_email_name,
        f.employee_email_prefix,
        f.section_assign_time,
        f.first_call_time,
        f.section_assign_first_call_connected_time,
        coalesce(try_cast(f.valid_lead_count as bigint), 0) as valid_lead_count,
        coalesce(try_cast(f.friend_lead_count as bigint), 0) as friend_lead_count,
        coalesce(try_cast(f.section_assign_call_connected_count as bigint), 0) as source_call_connected_count,
        coalesce(try_cast(f.section_assign_call_missed_count as bigint), 0) as source_call_missed_count,
        coalesce(try_cast(f.section_assign_all_call_duration as bigint), 0) as source_call_duration_seconds,
        row_number() over (
            partition by p.prelead_id
            order by
                coalesce(try_cast(f.valid_lead_count as bigint), 0) desc,
                case when f.rule_name is not null then 0 else 1 end,
                case when f.employee_email_name is not null then 0 else 1 end,
                f.section_assign_time desc,
                f.employee_email_prefix
        ) as prelead_rn
    from bdg_ba.app_crm_prelead_cost_gmv_full_link_data_hf f
    join dwd_prelead p
      on cast(f.lead_id as bigint) = p.prelead_id
    left join biz_qici_calendar cal
      on cast(
          try(date_parse(replace(concat(f.group_period_year, f.group_period_term), '期', ''), '%Y%m%d'))
          as date
      ) between cal.start_date and cal.end_date
    where f.dt = format_datetime(current_timestamp - interval '3' hour, 'YYYYMMdd')
      and f.hour = format_datetime(current_timestamp - interval '3' hour, 'HH')
      and f.lead_model_type = 1
      and f.section_assign_employee_first_level_department_name = 'H业务线'
      and f.virtual_third_department_name is not null
      and f.virtual_fourth_department_name is not null
      -- 来源限域：共用的规划系统意向仅接收学习顾问部 / SEC创新部。
      -- 输出阶段仍需命中同一期次组织架构 dept_2='SEC'，形成双重限域。
      and (
          p.prelead_purchase_intention_name not in (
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
tmk_data as (
    select
        'tmk_prelead' as record_source,
        prelead_id as process_lead_id,
        user_id,
        qici,
        rule_name,
        substr(section_assign_time, 1, 10) as assign_day,
        cast(section_assign_time as timestamp) as section_assign_timestamp,
        raw_rule_name,
        coalesce(
            stats_grade_name,
            lead_purchase_intention_level2_category_name,
            case
                when prelead_purchase_intention_name like '%高一%' then '高一'
                when prelead_purchase_intention_name like '%高二%' then '高二'
                when prelead_purchase_intention_name like '%高三%' then '高三'
                when prelead_purchase_intention_name like '%高中预科%' then '高中预科'
            end
        ) as grade_1,
        employee_email_name,
        employee_email_prefix,
        valid_lead_count,
        case when valid_lead_count > 0 then 1 else 0 end as v_lead,
        case when valid_lead_count > 0 then friend_lead_count else 0 end as is_friend_lead,
        date_diff(
            'hour',
            cast(section_assign_time as timestamp),
            cast(first_call_time as timestamp)
        ) as first_call_time_diff_hour,
        cast(first_call_time as timestamp) as first_call_timestamp,
        date_diff(
            'hour',
            cast(section_assign_time as timestamp),
            cast(section_assign_first_call_connected_time as timestamp)
        ) as first_call_connected_time_diff_hour_1,
        source_call_duration_seconds,
        source_call_connected_count,
        source_call_missed_count,
        cast(null as bigint) as merge_root_lead_id,
        cast(null as bigint) as merge_valid_lead_count
    from tmk_prelead_raw
    where prelead_rn = 1
      and qici >= '20260925期'
      and valid_lead_count > 0
      and employee_email_name is not null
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

-- 按原始规则的 trim 值匹配，保留单一非空且非未知的渠道对。
qing_rule_source as (
    select trim(rule_name) as lookup_rule_name, trim(channel_map) as lookup_channel_1,
           trim(channel) as lookup_channel_2
    from temp_table.lvshuai01_qing_channel
),
qing_rule_mapping as (
    select lookup_rule_name, min(lookup_channel_1) as lookup_channel_1,
           min(lookup_channel_2) as lookup_channel_2
    from qing_rule_source
    where nullif(lookup_rule_name, '') is not null
      and nullif(lookup_channel_1, '') is not null
      and nullif(lookup_channel_2, '') is not null
      and lookup_channel_1 <> '未知' and lookup_channel_2 <> '未知'
    group by lookup_rule_name
    having min(lookup_channel_1) = max(lookup_channel_1)
       and min(lookup_channel_2) = max(lookup_channel_2)
),
-- 排名后按完整原架构质量门禁限域，每个潜客仍至多一条数据。
data as (
    select b.*, jg.department, jg.dept_2, jg.xiaozu,
           coalesce(m.lookup_channel_1, '未知') as channel_map_1,
           coalesce(m.lookup_channel_2, '未知') as channel_map_2
    from tmk_data b
    join jg_base jg on b.employee_email_name = jg.employee_email_name and b.qici = jg.qici
                   and jg.dept_2 = 'SEC'
    left join qing_rule_mapping m on trim(b.raw_rule_name) = m.lookup_rule_name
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
-- call_detail 的原九列 DISTINCT 保持，避免压缩事件身份造成计数减少。
call_joined as (
    select d.record_source, d.process_lead_id, d.user_id, d.employee_email_prefix,
           cd.call_duration, cd.call_status,
           date_diff('hour', d.section_assign_timestamp, try_cast(cd.call_time as timestamp)) as call_age_hours
    from data d
    join call_detail cd
      on cd.user_number = d.user_id
     and cd.lead_id = d.process_lead_id
     and cd.section_assign_employee_email_prefix = d.employee_email_prefix
),
-- SEC 潜客已按 prelead_id 唯一化，两套外呼指标使用相同的匹配键。
call_metrics as (
    select record_source, process_lead_id, user_id, employee_email_prefix,
        max(case when call_duration > 480 then 1 else 0 end) as is_long_call,
        max(case when call_duration > 900 then 1 else 0 end) as is_long_call_15min,
        sum(call_duration) as call_duration_seconds,
        sum(case when call_status in ('1', '0') then 1 else 0 end) as total_call_count,
        sum(case when call_status = '1' then 1 else 0 end) as connected_call_count,
        max(case when call_age_hours between 0 and 336 and try_cast(call_duration as bigint) > 480 then 1 else 0 end) as is_long_call_14d,
        sum(case when call_age_hours between 0 and 336 then coalesce(try_cast(call_duration as bigint), 0) else 0 end) as call_duration_seconds_14d,
        sum(case when call_age_hours between 0 and 336 and call_status in ('1', '0') then 1 else 0 end) as total_call_count_14d
    from call_joined
    group by record_source, process_lead_id, user_id, employee_email_prefix
),
-- 到课标记只取 ke_1='1' 的事件。原 MAX(0/1) 对重复明细不敏感。
daoke_rule_source as (
    select qici, grade, begin_time, qudao, lower(replace(coalesce(qudao, ''), ' ', '')) as normalized_qudao
    from temp_table.lvshuai01_qing_daoke
    where qici >= '20260925期' and ke_1 = '1'
),
daoke_rule_keys as (
    select distinct qici, grade, begin_time,
        case when normalized_qudao in ('河南', '安徽') then 'APP'
             when normalized_qudao like '%app%' then 'APP'
             when normalized_qudao = '河南本地化' then 'APP'
             when normalized_qudao in ('河南私域', '私域本地化') then '河南私域'
             else qudao end as channel_key
    from daoke_rule_source
),
learn_detail as (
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

),
daoke_flags as (
    select l.qici, l.user_number, ke.grade, ke.channel_key,
        max(case when l.live_learn_duration > 0 then 1 else 0 end) as daoke1,
        max(case when try_cast(l.is_valid_live_learn as bigint) = 1 then 1 else 0 end) as valid_daoke_1
    from learn_detail l
    join daoke_rule_keys ke on l.qici = ke.qici and l.begin_time = ke.begin_time
    where l.qici >= '20260925期'
    group by l.qici, l.user_number, ke.grade, ke.channel_key
),
prc as (
    select
        data.qici,
        data.rule_name,
        data.assign_day,
        data.channel_map_1,
        data.channel_map_2,
        data.grade_1,
        data.department as department,
        data.dept_2 as dept_2,
        data.xiaozu as xiaozu,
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
        coalesce(call_metrics.is_long_call_14d, 0) as is_long_call_14d,
        coalesce(call_metrics.call_duration_seconds_14d, 0) / 60.00 as call_duration_14d,
        coalesce(call_metrics.total_call_count_14d, 0) as zong_call_ci_14d,
        coalesce(
            call_metrics.call_duration_seconds,
            data.source_call_duration_seconds,
            0
        ) / 60.00 as call_duration,
        coalesce(call_metrics.is_long_call, 0) as is_long_call,
        coalesce(
            call_metrics.total_call_count,
            data.source_call_connected_count + data.source_call_missed_count,
            0
        ) as zong_call_ci,
        coalesce(
            call_metrics.connected_call_count,
            data.source_call_connected_count,
            0
        ) as call_status,
        coalesce(denglu_app.is_app_denglu, 0) as is_app_denglu,
        coalesce(daoke_flags.daoke1, 0) as daoke1,
        coalesce(daoke_flags.valid_daoke_1, 0) as valid_daoke_1,
        max(coalesce(call_metrics.is_long_call_15min, 0)) as is_long_call_15min,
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
    left join daoke_flags
      on data.qici = daoke_flags.qici
     and data.user_id = daoke_flags.user_number
     and data.grade_1 = daoke_flags.grade
     and case when data.channel_map_2 in ('河南', '安徽') then 'APP' else data.channel_map_2 end = daoke_flags.channel_key
     and data.employee_email_prefix is not null
     and data.process_lead_id is not null
    left join call_metrics
      on call_metrics.record_source = data.record_source
     and call_metrics.process_lead_id = data.process_lead_id
     and call_metrics.user_id = data.user_id
     and call_metrics.employee_email_prefix = data.employee_email_prefix
    left join denglu_app
      on denglu_app.user_number = data.user_id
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
    merge_root_lead_ids,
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
    is_long_call_15min,
    v_lead AS v_lead_15min_denominator,
    CAST(is_long_call_15min AS DOUBLE) / NULLIF(v_lead, 0) AS long_call_15min_rate,
    first_call_in_1h,
    first_call_in_4h,
    first_call_in_12h
from final_with_daiban
