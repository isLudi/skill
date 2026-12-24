with
runtime_parameters as (
    select
        format_datetime(current_timestamp - interval '2' hour, 'YYYYMMdd') as hourly_snapshot_dt,
        format_datetime(current_timestamp - interval '2' hour, 'HH') as hourly_snapshot_hour,
        format_datetime(current_timestamp - interval '1' day, 'YYYYMMdd') as employee_snapshot_dt,
        format_datetime(current_timestamp - interval '3' hour, 'YYYYMMdd') as finance_snapshot_dt,
        format_datetime(current_timestamp - interval '3' hour, 'HH') as finance_snapshot_hour
),
jiagou_db_ranked as (
    select
        qici,
        employee_email_name,
        nullif(trim(employee_email_prefix), '') as employee_email_prefix,
        department,
        dept_2,
        xiaozu,
        row_number() over (
            partition by qici, employee_email_name
            order by department, dept_2, xiaozu, employee_email_prefix
        ) as rn
    from (
        select distinct
            cast(qici as varchar) as qici,
            employee_email_name,
            employee_email_prefix,
            department,
            dept_2,
            xiaozu
        from temp_table.lvshuai01_jiagou_db
        where qici >= '20260501期'
          and dept_1 = '青橙项目部'
          and qici is not null
          and employee_email_name is not null
          and department is not null
          and dept_2 is not null
          and xiaozu is not null
    ) j
),
jiagou_db_org as (
    select
        qici,
        employee_email_name,
        employee_email_prefix,
        xiaozu,
        department,
        dept_2
    from jiagou_db_ranked
    where rn = 1
),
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
app_prelead_source as (
    select
        f.lead_id,
        f.user_id,
        f.employee_email_name,
        f.employee_email_prefix,
        f.section_assign_time,
        f.rule_name,
        f.lead_purchase_intention_name,
        f.stats_grade_name,
        f.lead_purchase_intention_level2_category_name,
        f.group_period_year,
        f.group_period_term,
        coalesce(
            cal.qici,
            concat(
                date_format(date_trunc('week', try(date_parse(replace(concat(f.group_period_year, f.group_period_term), '期', ''), '%Y%m%d'))) + interval '4' day, '%Y%m%d'),
                '期'
            )
        ) as lead_source_qici,
        case when try_cast(f.section_assign_time as timestamp) is not null then concat(
                date_format(
                    date_trunc(
                        'week',
                        try_cast(f.section_assign_time as timestamp)
                    ) + interval '4' day,
                    '%Y%m%d'
                ),
                '期'
            ) end as lead_qici,
        case
            when regexp_like(
                concat(coalesce(f.group_period_year, ''), coalesce(f.group_period_term, '')),
                '[0-9]{4}.*[0-9]{4}'
            ) then concat(
                regexp_extract(coalesce(f.group_period_year, ''), '([0-9]{4})', 1),
                regexp_extract(coalesce(f.group_period_term, ''), '([0-9]{4})', 1),
                '期'
            )
            when try_cast(f.section_assign_time as timestamp) is not null then concat(
                date_format(
                    date_trunc(
                        'week',
                        try_cast(f.section_assign_time as timestamp) + interval '2' day
                    ) + interval '4' day,
                    '%Y%m%d'
                ),
                '期'
            )
        end as architecture_qici,
        f.valid_lead_count,
        f.friend_lead_count,
        f.section_assign_all_call_duration,
        f.section_assign_call_connected_count,
        f.section_assign_call_missed_count
    from bdg_ba.app_crm_prelead_cost_gmv_full_link_data_hf f
    cross join runtime_parameters ap
    left join biz_qici_calendar cal
      on cast(try(date_parse(replace(concat(f.group_period_year, f.group_period_term), '期', ''), '%Y%m%d')) as date) between cal.start_date and cal.end_date
    where f.dt = ap.hourly_snapshot_dt
      and f.hour = ap.hourly_snapshot_hour
      and f.lead_model_type = 1
      and f.section_assign_employee_first_level_department_name = 'H业务线'
      and f.lead_purchase_intention_name in (
          '高中预科青橙TMK',
          '高一青橙TMK',
          '高二青橙TMK',
          '高三青橙TMK',
          '规划系统高一',
          '规划系统高二',
          '规划系统高三'
      )
      and f.section_assign_employee_second_level_department_name in (
          '精品班学部',
          '菁英班学部',
          '市场部',
          '本地化大班学部',
          '青橙项目部'
      )
      and coalesce(try_cast(f.valid_lead_count as bigint), 0) > 0
      and f.employee_email_name is not null
),
app_prelead_base as (
    select
        cast(f.lead_id as bigint) as prelead_id,
        try_cast(f.user_id as bigint) as app_user_id,
        f.employee_email_name as tmk_consultant_name,
        coalesce(j.employee_email_prefix, f.employee_email_prefix) as tmk_consultant_email_prefix,
        j.xiaozu,
        concat('青橙项目部-', j.department, '-', j.dept_2) as current_department_path,
        j.department as current_first_department,
        j.dept_2 as current_second_department,
        cast(null as varchar) as current_third_department,
        try_cast(f.section_assign_time as timestamp) as tmk_assign_time,
        f.rule_name as raw_rule_name,
        f.lead_purchase_intention_name as prelead_purchase_intention_name,
        coalesce(
            nullif(trim(f.stats_grade_name), ''),
            nullif(trim(f.lead_purchase_intention_level2_category_name), '')
        ) as app_lead_grade,
        f.lead_qici as lead_qici,
        f.lead_source_qici,
        coalesce(try_cast(f.friend_lead_count as bigint), 0) as source_friend_count,
        coalesce(try_cast(f.section_assign_all_call_duration as bigint), 0) as source_call_duration_seconds,
        coalesce(try_cast(f.section_assign_call_connected_count as bigint), 0) as source_call_connected_count,
        coalesce(try_cast(f.section_assign_call_missed_count as bigint), 0) as source_call_missed_count,
        concat(
            lpad(
                cast(
                    1000000000000
                    - coalesce(try_cast(f.valid_lead_count as bigint), 0)
                    as varchar
                ),
                13,
                '0'
            ),
            '|',
            cast(case when f.employee_email_name is not null then 0 else 1 end as varchar),
            '|',
            cast(case when f.rule_name is not null then 0 else 1 end as varchar),
            '|',
            lpad(
                cast(
                    10000000000000
                    - coalesce(
                        cast(to_unixtime(try_cast(f.section_assign_time as timestamp)) as bigint),
                        0
                    )
                    as varchar
                ),
                14,
                '0'
            ),
            '|',
            coalesce(f.employee_email_prefix, '~')
        ) as app_sort_key
    from app_prelead_source f
    inner join jiagou_db_org j
      on f.architecture_qici = j.qici
     and f.employee_email_name = j.employee_email_name
     and j.dept_2 = 'SEC'
),
app_prelead as (
    select
        prelead_id,
        try_cast(
            nullif(
                min_by(coalesce(cast(app_user_id as varchar), '__NULL__'), app_sort_key),
                '__NULL__'
            )
            as bigint
        ) as app_user_id,
        nullif(
            min_by(coalesce(tmk_consultant_name, '__NULL__'), app_sort_key),
            '__NULL__'
        ) as tmk_consultant_name,
        nullif(
            min_by(coalesce(xiaozu, '__NULL__'), app_sort_key),
            '__NULL__'
        ) as xiaozu,
        nullif(
            min_by(coalesce(current_department_path, '__NULL__'), app_sort_key),
            '__NULL__'
        ) as current_department_path,
        nullif(
            min_by(coalesce(current_first_department, '__NULL__'), app_sort_key),
            '__NULL__'
        ) as current_first_department,
        nullif(
            min_by(coalesce(current_second_department, '__NULL__'), app_sort_key),
            '__NULL__'
        ) as current_second_department,
        nullif(
            min_by(coalesce(current_third_department, '__NULL__'), app_sort_key),
            '__NULL__'
        ) as current_third_department,
        nullif(
            min_by(coalesce(tmk_consultant_email_prefix, '__NULL__'), app_sort_key),
            '__NULL__'
        ) as tmk_consultant_email_prefix,
        try_cast(
            nullif(
                min_by(coalesce(cast(tmk_assign_time as varchar), '__NULL__'), app_sort_key),
                '__NULL__'
            )
            as timestamp
        ) as tmk_assign_time,
        nullif(
            min_by(coalesce(raw_rule_name, '__NULL__'), app_sort_key),
            '__NULL__'
        ) as raw_rule_name,
        nullif(
            min_by(coalesce(prelead_purchase_intention_name, '__NULL__'), app_sort_key),
            '__NULL__'
        ) as prelead_purchase_intention_name,
        nullif(
            min_by(coalesce(app_lead_grade, '__NULL__'), app_sort_key),
            '__NULL__'
        ) as app_lead_grade,
        nullif(
            min_by(coalesce(lead_qici, '__NULL__'), app_sort_key),
            '__NULL__'
        ) as lead_qici,
        nullif(
            min_by(coalesce(lead_source_qici, '__NULL__'), app_sort_key),
            '__NULL__'
        ) as lead_source_qici,
        min_by(source_friend_count, app_sort_key) as source_friend_count,
        try_cast(
            nullif(
                min_by(
                    coalesce(cast(source_call_duration_seconds as varchar), '__NULL__'),
                    app_sort_key
                ),
                '__NULL__'
            )
            as bigint
        ) as source_call_duration_seconds,
        try_cast(
            nullif(
                min_by(
                    coalesce(cast(source_call_connected_count as varchar), '__NULL__'),
                    app_sort_key
                ),
                '__NULL__'
            )
            as bigint
        ) as source_call_connected_count,
        try_cast(
            nullif(
                min_by(
                    coalesce(cast(source_call_missed_count as varchar), '__NULL__'),
                    app_sort_key
                ),
                '__NULL__'
            )
            as bigint
        ) as source_call_missed_count
    from app_prelead_base
    group by prelead_id
),
crm_linked_rows as (
    select
        a.prelead_id,
        a.app_user_id,
        a.prelead_purchase_intention_name,
        a.lead_qici,
        a.lead_source_qici,
        a.tmk_assign_time,
        l.model_type,
        l.crm_leads_id as transfer_lead_id,
        l.user_id as transfer_user_id,
        l.purchase_intention_name as transfer_purchase_intention_name,
        max(case when l.model_type = 1 then 1 else 0 end) over (
            partition by a.prelead_id, l.traffic_id
        ) as has_origin
    from app_prelead a
    left join (
        select
            case when model_type = 1 then crm_leads_id else previous_model_id end as prelead_id,
            trim(leads_id) as traffic_id,
            model_type,
            crm_leads_id,
            user_id,
            purchase_intention_name
        from data_lake_fuwu.dwd_crm_leads_rt
        where model_type in (0, 1)
          and trim(leads_id) not in ('', '0')
    ) l on l.prelead_id = a.prelead_id
),
dwd_transfer as (
    select distinct
        prelead_id,
        app_user_id as prelead_user_id,
        prelead_purchase_intention_name,
        cast(transfer_lead_id as bigint) as transfer_lead_id,
        cast(transfer_user_id as bigint) as transfer_user_id,
        transfer_purchase_intention_name
    from crm_linked_rows
    where model_type = 0
      and has_origin = 1
      and prelead_id > 0
),
private_source as (
    select
        a.lead_id,
        a.model_type,
        a.stage,
        a.user_number,
        a.employee_email_name,
        a.employee_email_prefix,
        a.assign_time,
        a.private_sea_id,
        a.source,
        a.close_time,
        a.close_reason,
        a.is_del
    from service_dw.dwd_crm_assign_private_detail_hf a
    cross join runtime_parameters rp
    where a.dt = rp.hourly_snapshot_dt
      and a.hour = rp.hourly_snapshot_hour
      and a.assign_employee_first_level_department_name = 'H业务线'
      and a.assign_employee_second_level_department_name in (
          '精品班学部', '菁英班学部', '市场部', '本地化大班学部', '青橙项目部'
      )
      and (a.model_type = 0 or (a.model_type = 1 and a.stage = 6))
),
completed_preleads as (
    select distinct cast(a.lead_id as bigint) as prelead_id
    from private_source a
    where a.model_type = 1
      and a.stage = 6
      and cast(a.lead_id as bigint) in (
          select prelead_id
          from app_prelead
      )
),
private_history_base as (
    select
        cast(a.lead_id as bigint) as transfer_lead_id,
        try_cast(a.user_number as bigint) as private_user_id,
        a.employee_email_name as private_consultant_name,
        a.employee_email_prefix as private_consultant_email_prefix,
        try_cast(a.assign_time as timestamp) as private_assign_time,
        a.private_sea_id,
        a.source as private_assignment_source,
        try_cast(a.close_time as timestamp) as private_close_time,
        try_cast(a.close_reason as bigint) as private_close_reason,
        a.is_del,
        case
            when coalesce(a.is_del, 0) = 0
             and coalesce(
                     try_cast(a.close_time as timestamp),
                     timestamp '1970-01-01 08:00:00'
                 ) = timestamp '1970-01-01 08:00:00'
                then 1
            else 0
        end as is_active_private_record
    from private_source a
    where a.model_type = 0
      and cast(a.lead_id as bigint) in (
          select transfer_lead_id
          from dwd_transfer
      )
),
private_history_ordered as (
    select
        h.*,
        first_value(h.private_assignment_source) over (
            partition by h.transfer_lead_id
            order by
                case when h.private_sea_id is not null
                       and h.private_assign_time > timestamp '1970-01-01 08:00:00'
                     then 0 else 1 end,
                h.private_assign_time nulls last, h.private_sea_id nulls last
        ) as initial_private_assignment_source,
        lead(h.private_sea_id) over (
            partition by h.transfer_lead_id
            order by h.private_assign_time nulls last, h.private_sea_id nulls last
        ) as next_private_sea_id,
        lead(h.private_assign_time) over (
            partition by h.transfer_lead_id
            order by h.private_assign_time nulls last, h.private_sea_id nulls last
        ) as next_private_assign_time,
        lead(h.private_consultant_name) over (
            partition by h.transfer_lead_id
            order by h.private_assign_time nulls last, h.private_sea_id nulls last
        ) as next_private_consultant_name,
        lead(h.is_del) over (
            partition by h.transfer_lead_id
            order by h.private_assign_time nulls last, h.private_sea_id nulls last
        ) as next_private_is_del
    from private_history_base h
),
private_history_evidence as (
    select
        h.*,
        max(
            case when h.private_close_reason = 2
              and h.next_private_sea_id is not null
              and h.next_private_assign_time is not null
              and coalesce(h.next_private_is_del, 0) = 0
              and h.next_private_consultant_name is not null
            then 1 else 0 end
        ) over (partition by h.transfer_lead_id) as has_legacy_transfer,
        min(case
            when h.private_close_reason = 1
             and h.private_assign_time > timestamp '1970-01-01 08:00:00'
             and h.private_close_time >= h.private_assign_time
            then h.private_close_time
        end) over (
            partition by h.transfer_lead_id
            order by h.private_assign_time nulls last, h.private_sea_id nulls last
            rows between current row and unbounded following
        ) as next_actual_drop_time
    from private_history_ordered h
),
private_receipts_ranked as (
    select
        h.*,
        row_number() over (
            partition by h.transfer_lead_id
            order by h.private_assign_time nulls last, h.private_sea_id nulls last
        ) as first_receipt_rn
    from private_history_evidence h
    where h.initial_private_assignment_source = 30
      and h.private_sea_id is not null
      and h.private_assign_time > timestamp '1970-01-01 08:00:00'
      and nullif(trim(h.private_consultant_name), '') is not null
      and (
          h.is_active_private_record = 1
          or (
              h.private_close_reason in (1, 2, 3)
              and h.private_close_time >= h.private_assign_time
          )
      )
),
private_transfer_receipts as (
    select
        transfer_lead_id,
        private_sea_id as transfer_event_id,
        private_user_id,
        private_consultant_name as first_receiver_name,
        private_consultant_email_prefix as first_receiver_email_prefix,
        private_assign_time as first_receiver_time,
        has_legacy_transfer,
        next_actual_drop_time
    from private_receipts_ranked
    where first_receipt_rn = 1 or private_assignment_source = 30
),
qing_rule_mapping as (
    select trim(rule_name) as lookup_rule_name,
           min(trim(channel_map)) as lookup_channel_1,
           min(trim(channel)) as lookup_channel_2
    from temp_table.lvshuai01_qing_channel
    where nullif(trim(rule_name), '') is not null
      and nullif(trim(channel_map), '') is not null
      and nullif(trim(channel), '') is not null
      and trim(channel_map) <> '未知'
      and trim(channel) <> '未知'
    group by trim(rule_name)
    having count(distinct trim(channel_map)) = 1
       and count(distinct trim(channel)) = 1
),
prelead_enriched as (
    select
        a.*,
        coalesce(
            a.app_lead_grade,
            case
                when a.raw_rule_name like '%高一%' then '高一'
                when a.raw_rule_name like '%高二%' then '高二'
                when a.raw_rule_name like '%高三%' then '高三'
                when a.prelead_purchase_intention_name like '%高一%' then '高一'
                when a.prelead_purchase_intention_name like '%高二%' then '高二'
                when a.prelead_purchase_intention_name like '%高三%' then '高三'
                when a.prelead_purchase_intention_name like '%高中预科%' then '高中预科'
            end
        ) as lead_grade,
        coalesce(m.lookup_channel_1, '未知') as channel_map_1,
        coalesce(m.lookup_channel_2, '未知') as channel_map_2
    from app_prelead a
    left join qing_rule_mapping m
      on trim(a.raw_rule_name) = m.lookup_rule_name
),
transfer_enriched_candidates as (
    select
        t.prelead_id,
        p.transfer_event_id,
        coalesce(
            a.app_user_id,
            t.prelead_user_id,
            t.transfer_user_id,
            p.private_user_id
        ) as user_id,
        t.transfer_lead_id,
        concat(
            date_format(
                date_trunc('week', p.first_receiver_time)
                    + interval '4' day,
                '%Y%m%d'
            ),
            '期'
        ) as transfer_qici,
        a.tmk_consultant_name,
        a.xiaozu,
        a.current_department_path,
        a.current_first_department,
        a.current_second_department,
        a.current_third_department,
        a.lead_grade,
        a.channel_map_1,
        a.channel_map_2,
        p.first_receiver_name,
        p.first_receiver_email_prefix,
        p.first_receiver_time,
        p.next_actual_drop_time,
        row_number() over (
            partition by t.prelead_id
            order by p.first_receiver_time, t.transfer_lead_id, p.transfer_event_id
        ) as prelead_transfer_rn
    from dwd_transfer t
    inner join prelead_enriched a
      on a.prelead_id = t.prelead_id
    inner join private_transfer_receipts p
      on p.transfer_lead_id = t.transfer_lead_id
    left join completed_preleads s
      on s.prelead_id = t.prelead_id
    where (s.prelead_id is not null or p.has_legacy_transfer = 1)
),
receiver_qingcheng_intervals as (
    select distinct
        lower(trim(a.email_prefix)) as receiver_email_prefix,
        try_cast(a.begin_time as timestamp) as org_begin_time,
        try_cast(a.end_time as timestamp) as org_end_time
    from dw.dim_employee_chain a
    cross join runtime_parameters rp
    where a.dt = rp.employee_snapshot_dt
      and split_part(a.path_name, '-', 2) = 'H业务线'
      and split_part(a.path_name, '-', 3) = '青橙项目部'
      and nullif(trim(a.email_prefix), '') is not null
),
qingcheng_transfer_receipts as (
    select distinct t.*
    from transfer_enriched_candidates t
    inner join receiver_qingcheng_intervals q
      on lower(trim(t.first_receiver_email_prefix)) = q.receiver_email_prefix
     and t.first_receiver_time >= q.org_begin_time
     and t.first_receiver_time < q.org_end_time
),
receipts_with_first_extraction as (
    select
        r.*,
        max(case when prelead_transfer_rn = 1 then first_receiver_time end)
            over (partition by prelead_id) as first_extraction_time,
        max(case when prelead_transfer_rn = 1 then next_actual_drop_time end)
            over (partition by prelead_id) as first_extraction_drop_time
    from qingcheng_transfer_receipts r
),
transfer_events_ranked as (
    select
        r.*,
        row_number() over (
            partition by prelead_id
            order by first_receiver_time, transfer_lead_id, transfer_event_id
        ) as transfer_occurrence
    from receipts_with_first_extraction r
    where prelead_transfer_rn = 1
       or (
           first_extraction_drop_time between first_extraction_time
               and first_extraction_time + interval '30' day
           and first_receiver_time > first_extraction_time + interval '30' day
       )
),
transfer_event_candidates as (
    select *
    from transfer_events_ranked
    where transfer_occurrence <= 2
),
call_detail as (
    select distinct
        try_cast(w.user_number as bigint) as user_number,
        cast(w.lead_id as bigint) as lead_id,
        w.section_assign_employee_email_prefix,
        try_cast(w.call_duration as bigint) as call_duration,
        w.call_status
    from service_dw.app_h_crm_lead_employee_workload_detail_hf w
    inner join prelead_enriched a
      on cast(w.lead_id as bigint) = a.prelead_id
     and try_cast(w.user_number as bigint) = a.app_user_id
     and w.section_assign_employee_email_prefix = a.tmk_consultant_email_prefix
    cross join runtime_parameters p
    where w.dt = p.hourly_snapshot_dt
      and w.hour = p.hourly_snapshot_hour
),
call_c as (
    select
        user_number,
        lead_id,
        section_assign_employee_email_prefix,
        sum(coalesce(call_duration, 0)) as call_duration_seconds,
        sum(case when call_status in ('1', '0') then 1 else 0 end) as total_call_count,
        sum(case when call_status = '1' then 1 else 0 end) as connected_call_count
    from call_detail
    group by user_number, lead_id, section_assign_employee_email_prefix
),
transfer_match_keys as (
    select *
    from (
        select
            t.*,
            k.match_type,
            k.key_kind,
            case k.match_type
                when 'transfer_lead' then t.transfer_lead_id
                when 'prelead' then t.prelead_id
                else t.user_id
            end as key_id
        from transfer_event_candidates t
        cross join (
            select 'transfer_lead' as match_type, 1 as key_kind
            union all
            select 'prelead', 1
            union all
            select 'user', 2
        ) k
    ) t
    where t.key_id is not null
),
transfer_finance_scope as (
    select distinct key_kind, key_id
    from transfer_match_keys
),
finance_key_kinds as (
    select 1 as key_kind
    union all
    select 2
),
finance_source as (
    select
        o.dt,
        o.hour,
        o.lead_id,
        o.mapping_school_subject_name,
        o.transfer_in_amount,
        o.transfer_out_amount,
        o.original_order_user_number,
        o.order_number,
        o.performance_employee_email_name,
        o.performance_second_level_department_name,
        o.pay_success_timestamp,
        o.trade_timestamp,
        o.income_amount,
        o.refund_amount,
        o.is_pay_success_order,
        o.is_full_refund_order
    from service_dw.dws_crm_order_lead_attribute_income_refund_stats_detail_hf o
    cross join runtime_parameters rp
    where o.dt = rp.finance_snapshot_dt
      and o.hour = rp.finance_snapshot_hour
      and o.performance_second_level_department_name in (
          '精品班学部',
          '菁英班学部',
          '市场部',
          '本地化大班学部',
          '青橙项目部'
      )
      and o.course_first_level_department_name in ('H业务线','LL业务线','TUTU','TT','A业务线','EM业务线','TT业务线','创新中心')
      and o.course_second_level_department_name in ('V项目部','本地化部','私域营销组','青少成长学部','创新技术组','成长中心供应链组','APP运营组','英语产品部','职场服务部','用户平台部','微师产品部','上海中心综合部','CAL技术组','财务核算部','财经项目部','人才发展部','财务信息化部','图书项目部（关闭）','运营部','基础架构组','数学产品部','营销产品部','雅思学部','商品部','磨课组','升学规划部','升学规划中心','郑州中心','组织部','留学申请学部','质检部','架构平台部','师训组','投放商务组','系统班部','编程素养学部','市场运营组','项目运营组','KM技术组','二讲老师部','成都中心综合部','业务设计部','专题课部','微师职教产品部','高校学部','教学服务部','平台产品部','数字化学部','品牌运营组','校长办公室','运营中心财务','视效部','数据与商业分析中心','X项目','教学产品部','XA学部','语言学部','图书产品部','主播部','业务支持部','HL技术组','武汉中心综合部','成人供应链组','途途课堂','信息平台部','HL经营分析组','大数据部','直播运营组','市场部','金刚产品部','教学产品运营中心','平台电商组','企业效能部','品牌与内容部','产品研发部','小学部','技术质量部','财务报告部','税务部','用户产品部','直播二部','招聘部','HR共享中心','清北','增长策略部','督察部','商品运营部','资金管理部','美好家庭学部','设计支持中心','初中部','AIGC创新部','财务部','人力资源部','人才保障部一部','CAL经营分析组','基础技术部','综合素养学部','热线呼入部','品牌部','语文产品部','供应链部','题库','GZ学部','政府关系部','HRBP部','招生运营部','督检组','耀师项目部','产品运营部','营运部','多媒体技术部','跟谁学郑州中心(失效）','人工智能部','体验设计部','狮王项目部','资产服务部','专升本项目部','基础技术部(失效)','郑州中心综合部','考研学部','线上考研学部','内容营销组','公关部','公职学部','客服部','运营平台部','CS学部','财务FP&A部','商学院学部','行政部','直播三部','营销技术部','私域运营组','飞花产品部','星火产品部','客户端技术部','薪酬绩效部','图书项目部','NJ学部','直播一部','法务部','在线服务部','履约部','KML经营分析组','社会保障部','精品班部','教学教研部','医疗项目部','菁英班部','菁英班学部','精品班学部','一对一学部','北京学部','图书学部','河南学部','清北班学部','湖广学部','山西学部','K学部','M学部','大学生学习学部','合肥学校','太原学校','苏州学校','郑州学校','北京学校','上海学校','运营中心','广州学校','市场中心','南京学校','深圳学校','成都学校','财务中心','武汉学校','济南学校','天津学校','学校办公室','重庆学校','西安学校','长沙学校','市场二部','留学学部','国际考试学部','出国语培线下项目','广州学校（IE）','国际竞赛项目','剑桥英语项目','上海学校（IE）','心理学部','创新项目部','创新学部','素质成长学部','国际考试在线学部','毛豆学部','青少学部','市场三部','市场四部','青橙项目部','文旅学部','本地化大班学部','市场营销部','直播市场部','创新增长部','学习规划中心','素养初中学部','素养青藤学部','素养小学学部','用户运营部','经营策略部','校园招聘','直播创新部','战略创新部','产研部','业务研发部','教学质量部','Theta项目部','AI素养学部','文旅项目','Theta智学项目部','Theta产研部','V学部','TT初中学部','TT小学学部','产研部','T学部','专题课部（失效）','初中组','文旅项目（失效）', '语言一对一学部')
),
finance_order_grouped as (
    select
        try_cast(o.original_order_user_number as bigint) as finance_user_id,
        cast(o.lead_id as bigint) as finance_lead_id,
        cast(o.order_number as varchar) as order_number,
        o.performance_employee_email_name as performance_consultant_name,
        o.performance_second_level_department_name as performance_department,
        max(o.pay_success_timestamp) as pay_success_timestamp,
        max(o.trade_timestamp) as trade_timestamp,
        max(coalesce(cast(o.income_amount as double), 0.0)) as income_amount_fen,
        max(coalesce(cast(o.refund_amount as double), 0.0)) as raw_refund_amount_fen,
        max(coalesce(o.is_pay_success_order, 0)) as is_pay_success_order,
        max(coalesce(o.is_full_refund_order, 0)) as is_full_refund_order,
        concat(o.dt, o.hour) as finance_snapshot_key
    from finance_source o
    -- 同时命中线索和用户可产生两份输入。此层 MAX 对倍数不敏感。
    cross join finance_key_kinds k
    inner join transfer_finance_scope s
      on s.key_kind = k.key_kind
     and s.key_id = case k.key_kind
         when 1 then cast(o.lead_id as bigint)
         else try_cast(o.original_order_user_number as bigint)
     end
    where o.order_number is not null
      and coalesce(o.pay_success_timestamp, o.trade_timestamp)
          >= timestamp '2026-04-01 00:00:00'
    group by
        try_cast(o.original_order_user_number as bigint),
        cast(o.lead_id as bigint),
        cast(o.order_number as varchar),
        o.performance_employee_email_name,
        o.performance_second_level_department_name,
        concat(o.dt, o.hour)
),
finance_order as (
    select
        finance_user_id,
        finance_lead_id,
        order_number,
        performance_consultant_name,
        coalesce(pay_success_timestamp, trade_timestamp) as order_event_time,
        round(
            (
                income_amount_fen
                - greatest(
                    raw_refund_amount_fen,
                    case
                        when is_full_refund_order = 1 then income_amount_fen
                        else 0.0
                    end
                )
            ) / 100.0,
            2
        ) as net_amount_yuan,
        case
            when is_pay_success_order = 1 or income_amount_fen > 0 then 1
            else 0
        end as is_deal_order
    from finance_order_grouped
),
finance_match_keys as (
    select *
    from (
        select
            f.*,
            k.key_kind,
            case k.key_kind when 1 then f.finance_lead_id else f.finance_user_id end as key_id
        from finance_order f
        cross join finance_key_kinds k
    ) f
    where f.key_id is not null
),
order_candidate_scored as (
    select
        t.prelead_id,
        t.transfer_lead_id,
        t.transfer_event_id,
        t.transfer_occurrence,
        t.first_receiver_time,
        t.first_extraction_time,
        t.match_type,
        f.finance_lead_id,
        f.order_number,
        f.performance_consultant_name,
        f.order_event_time,
        f.net_amount_yuan,
        f.is_deal_order,
        case
            when f.order_number is null then 9
            when t.match_type = 'transfer_lead' then 1
            when t.match_type = 'prelead' then 2
            when f.finance_user_id = t.user_id
             and f.order_event_time >= t.first_receiver_time then 3
            else 4
        end as attribution_priority,
        abs(
            coalesce(
                date_diff('second', t.first_receiver_time, f.order_event_time),
                9223372036854775807
            )
        ) as transfer_order_diff_seconds
    from transfer_match_keys t
    inner join finance_match_keys f
      on f.key_kind = t.key_kind and f.key_id = t.key_id
     and (
         t.match_type <> 'user'
         or (
             t.first_receiver_time is not null
             and f.order_event_time between
                 t.first_receiver_time - interval '30' day
                 and t.first_receiver_time + interval '90' day
         )
     )
    where t.transfer_occurrence = 1
       or f.order_event_time >= t.first_receiver_time
),
first_extraction_order_ranked as (
    select
        c.*,
        row_number() over (
            partition by
                c.transfer_occurrence,
                c.finance_lead_id,
                c.order_number,
                c.performance_consultant_name
            order by
                c.attribution_priority,
                c.transfer_order_diff_seconds,
                c.first_receiver_time desc nulls last,
                c.transfer_lead_id,
                c.transfer_event_id,
                c.match_type
        ) as occurrence_order_rn
    from order_candidate_scored c
),
first_extraction_payment_evidence as (
    select
        c.*,
        case when transfer_occurrence = 1
                   and occurrence_order_rn = 1
                   and is_deal_order = 1
                   and order_event_time between first_extraction_time
                       and first_extraction_time + interval '30' day
             then 1 else 0 end as is_first_extraction_paid
    from first_extraction_order_ranked c
),
first_extractions_paid_within_30_days as (
    select distinct prelead_id
    from first_extraction_payment_evidence
    where is_first_extraction_paid = 1
),
transfer_enriched as (
    select t.*
    from transfer_event_candidates t
    left join first_extractions_paid_within_30_days p
      on t.prelead_id = p.prelead_id
     and t.transfer_occurrence = 2
    where p.prelead_id is null
),
order_candidates_with_payment_gate as (
    -- 同一潜客任一首析订单通过 30 天门槛时，排除该潜客的第二次析出订单候选。
    select
        c.*,
        max(is_first_extraction_paid) over (partition by prelead_id) as first_paid_for_prelead
    from first_extraction_payment_evidence c
),
order_candidate_ranked as (
    select
        c.*,
        row_number() over (
            partition by
                c.finance_lead_id,
                c.order_number,
                c.performance_consultant_name
            order by
                c.attribution_priority,
                c.transfer_order_diff_seconds,
                c.first_receiver_time desc nulls last,
                c.transfer_lead_id,
                c.transfer_event_id,
                c.match_type
        ) as transfer_chain_rn
    from order_candidates_with_payment_gate c
    where c.transfer_occurrence is distinct from 2
       or c.prelead_id is null
       or c.first_paid_for_prelead = 0
),
order_attribution as (
    select
        transfer_event_id,
        count(distinct order_number) as matched_order_count,
        round(
            sum(case when is_deal_order = 1 then net_amount_yuan else 0.0 end),
            2
        ) as net_amount_yuan
    from order_candidate_ranked
    where transfer_chain_rn = 1
    group by transfer_event_id
),
sec_finance_lead_candidates as (
    select
        case when keys.key_kind = 1 then l.prelead_id else cast(l.transfer_lead_id as bigint) end as finance_lead_id,
        l.prelead_id,
        coalesce(l.lead_source_qici, l.lead_qici) as source_qici,
        l.tmk_assign_time,
        l.app_user_id
    from crm_linked_rows l
    cross join (values (1), (2)) keys(key_kind)
    where l.lead_qici >= '20260925期'
      and (
          keys.key_kind = 1
          or (l.model_type = 0 and l.has_origin = 1 and l.transfer_lead_id is not null)
      )
),
sec_finance_lead_keys as (
    select
        finance_lead_id,
        min(prelead_id) as prelead_id,
        min(source_qici) as source_qici,
        min(tmk_assign_time) as tmk_assign_time,
        min(app_user_id) as app_user_id
    from sec_finance_lead_candidates
    group by finance_lead_id
    having min(prelead_id) = max(prelead_id)
),
sec_intake_trades as (
    select
        k.prelead_id,
        k.source_qici,
        cast(o.trade_timestamp as date) as trade_day,
        concat(
            date_format(date_trunc('week', o.trade_timestamp) + interval '4' day, '%Y%m%d'),
            '期'
        ) as trade_qici,
        o.order_number,
        o.trade_timestamp,
        o.original_order_user_number as paid_user_id,
        o.mapping_school_subject_name as paid_subject,
        a.raw_rule_name,
        a.tmk_consultant_name,
        a.xiaozu,
        a.lead_grade,
        a.channel_map_1,
        a.channel_map_2,
        a.current_department_path,
        a.current_first_department,
        a.current_second_department,
        a.current_third_department,
        coalesce(o.income_amount, 0) as income_amount_fen,
        coalesce(o.refund_amount, 0) as refund_amount_fen
    from finance_source o
    inner join sec_finance_lead_keys k on k.finance_lead_id = o.lead_id
    inner join prelead_enriched a on a.prelead_id = k.prelead_id
    where o.performance_second_level_department_name = '青橙项目部'
      and o.trade_timestamp >= timestamp '2026-09-21 00:00:00'
      and o.trade_timestamp >= k.tmk_assign_time
      and (coalesce(o.income_amount, 0) <> 0 or coalesce(o.refund_amount, 0) <> 0)
      and coalesce(o.transfer_in_amount, 0) <= 0
      and coalesce(o.transfer_out_amount, 0) <= 0
),
sec_intake_trades_ranked as (
    select
        t.*,
        row_number() over (
            partition by t.trade_qici, t.channel_map_1, t.channel_map_2, t.lead_grade,
                         t.xiaozu, t.tmk_consultant_name, t.paid_user_id, t.paid_subject
            order by case when t.income_amount_fen > 0 then 0 else 1 end,
                     t.trade_timestamp, t.raw_rule_name nulls last, t.order_number, t.prelead_id
        ) as paid_subject_rn,
        row_number() over (
            partition by t.trade_qici, t.channel_map_1, t.channel_map_2, t.lead_grade,
                         t.xiaozu, t.tmk_consultant_name, t.paid_user_id
            order by case when t.income_amount_fen > 0 then 0 else 1 end,
                     t.trade_timestamp, t.raw_rule_name nulls last, t.order_number, t.prelead_id
        ) as paid_user_rn,
        row_number() over (
            partition by t.trade_qici, t.channel_map_1, t.channel_map_2, t.lead_grade,
                         t.xiaozu, t.tmk_consultant_name, t.paid_user_id
            order by case when t.income_amount_fen > 0 and t.source_qici = t.trade_qici then 0 else 1 end,
                     t.trade_timestamp, t.raw_rule_name nulls last, t.order_number, t.prelead_id
        ) as current_paid_user_rn,
        sum(t.income_amount_fen) over (partition by t.trade_qici, t.channel_map_1, t.channel_map_2, t.lead_grade,
                         t.xiaozu, t.tmk_consultant_name, t.paid_user_id) as user_income_fen,
        sum(case when t.source_qici = t.trade_qici then t.income_amount_fen else 0 end)
            over (partition by t.trade_qici, t.channel_map_1, t.channel_map_2, t.lead_grade,
                         t.xiaozu, t.tmk_consultant_name, t.paid_user_id) as current_user_income_fen
    from sec_intake_trades t
),
sec_intake_daily_finance as (
    select
        prelead_id,
        trade_qici,
        trade_day,
        max(tmk_consultant_name) as tmk_consultant_name,
        max(xiaozu) as xiaozu,
        max(lead_grade) as lead_grade,
        max(channel_map_1) as channel_map_1,
        max(channel_map_2) as channel_map_2,
        max(current_department_path) as current_department_path,
        max(current_first_department) as current_first_department,
        max(current_second_department) as current_second_department,
        max(current_third_department) as current_third_department,
        count_if(income_amount_fen > 0 and paid_subject <> '定制方案' and paid_subject_rn = 1) as paid_orders,
        count_if(user_income_fen > 0 and paid_user_id is not null and paid_user_rn = 1) as paid_users,
        sum(income_amount_fen) as income_amount_fen,
        sum(refund_amount_fen) as refund_amount_fen,
        sum(case when source_qici = trade_qici then income_amount_fen else 0 end)
            as current_income_amount_fen,
        count_if(user_income_fen > 0 and current_user_income_fen > 0 and paid_user_id is not null
                 and source_qici = trade_qici and current_paid_user_rn = 1) as current_paid_users
    from sec_intake_trades_ranked
    group by 1, 2, 3
),
lead_assign_events as (
    select
        a.lead_qici as qici,
        cast('tmk_assign_time' as varchar(24)) as qici_basis,
        cast(a.tmk_assign_time as date) as assign_day,
        a.tmk_consultant_name,
        a.xiaozu,
        a.lead_grade,
        a.channel_map_1,
        a.channel_map_2,
        cast(null as varchar) as first_receiver_name,
        cast(1 as bigint) as v_lead,
        cast(0 as bigint) as transfer_lead_count,
        cast(0 as bigint) as deal_lead_count,
        cast(
            case
                when coalesce(
                    c.connected_call_count,
                    a.source_call_connected_count,
                    0
                ) > 0 then 1
                else 0
            end as bigint
        ) as is_connected_lead,
        cast(
            coalesce(
                c.call_duration_seconds,
                a.source_call_duration_seconds,
                0
            ) as double
        ) / 60.00 as call_duration,
        cast(
            coalesce(
                c.total_call_count,
                a.source_call_connected_count + a.source_call_missed_count,
                0
            ) as bigint
        ) as zong_call_ci,
        cast(
            coalesce(
                c.connected_call_count,
                a.source_call_connected_count,
                0
            ) as bigint
        ) as call_status,
        cast(0 as bigint) as deal_order_count,
        cast(0 as bigint) as matched_order_count,
        cast(null as double) as deal_amount,
        cast(null as double) as refund_amount,
        cast(null as double) as net_amount,
        cast(null as timestamp) as first_receiver_time,
        a.current_department_path,
        a.current_first_department,
        a.current_second_department,
        a.current_third_department,
        cast(0.0 as double) as current_period_income,
        cast(0.0 as double) as prior_period_income,
        cast(0.0 as double) as post_transfer_net_amount,
        a.source_friend_count as friend_lead_count,
        cast(0 as bigint) as current_deal_lead_count
    from prelead_enriched a
    left join call_c c
      on c.user_number = a.app_user_id
     and c.lead_id = a.prelead_id
     and c.section_assign_employee_email_prefix = a.tmk_consultant_email_prefix
    where a.lead_qici >= '20260925期'
),
lead_transfer_events as (
    select
        t.transfer_qici as qici,
        cast('transfer_time' as varchar(24)) as qici_basis,
        cast(t.first_receiver_time as date) as assign_day,
        t.tmk_consultant_name,
        t.xiaozu,
        t.lead_grade,
        t.channel_map_1,
        t.channel_map_2,
        t.first_receiver_name,
        cast(0 as bigint) as v_lead,
        cast(1 as bigint) as transfer_lead_count,
        cast(0 as bigint) as deal_lead_count,
        cast(0 as bigint) as is_connected_lead,
        cast(0.0 as double) as call_duration,
        cast(0 as bigint) as zong_call_ci,
        cast(0 as bigint) as call_status,
        cast(0 as bigint) as deal_order_count,
        coalesce(o.matched_order_count, 0) as matched_order_count,
        cast(null as double) as deal_amount,
        cast(null as double) as refund_amount,
        cast(null as double) as net_amount,
        t.first_receiver_time,
        t.current_department_path,
        t.current_first_department,
        t.current_second_department,
        t.current_third_department,
        cast(0.0 as double) as current_period_income,
        cast(0.0 as double) as prior_period_income,
        coalesce(o.net_amount_yuan, 0.0) as post_transfer_net_amount,
        cast(0 as bigint) as friend_lead_count,
        cast(0 as bigint) as current_deal_lead_count
    from transfer_enriched t
    left join order_attribution o
      on o.transfer_event_id = t.transfer_event_id
    where t.transfer_qici >= '20260925期'
),
lead_finance_events as (
    select
        f.trade_qici as qici,
        cast('trade_time' as varchar(24)) as qici_basis,
        f.trade_day as assign_day,
        f.tmk_consultant_name,
        f.xiaozu,
        f.lead_grade,
        f.channel_map_1,
        f.channel_map_2,
        cast(null as varchar) as first_receiver_name,
        cast(0 as bigint) as v_lead,
        cast(0 as bigint) as transfer_lead_count,
        f.paid_users as deal_lead_count,
        cast(0 as bigint) as is_connected_lead,
        cast(0.0 as double) as call_duration,
        cast(0 as bigint) as zong_call_ci,
        cast(0 as bigint) as call_status,
        f.paid_orders as deal_order_count,
        cast(0 as bigint) as matched_order_count,
        cast(f.income_amount_fen as double) / 100.0 as deal_amount,
        cast(f.refund_amount_fen as double) / 100.0 as refund_amount,
        cast(f.income_amount_fen - f.refund_amount_fen as double) / 100.0 as net_amount,
        cast(null as timestamp) as first_receiver_time,
        f.current_department_path,
        f.current_first_department,
        f.current_second_department,
        f.current_third_department,
        cast(f.current_income_amount_fen as double) / 100.0 as current_period_income,
        cast(f.income_amount_fen - f.current_income_amount_fen as double) / 100.0 as prior_period_income,
        cast(0.0 as double) as post_transfer_net_amount,
        cast(0 as bigint) as friend_lead_count,
        f.current_paid_users as current_deal_lead_count
    from sec_intake_daily_finance f
),
lead_output as (
    select * from lead_assign_events
    union all
    select * from lead_transfer_events
    union all
    select * from lead_finance_events
),
dashboard_fact as (
    select
        qici,
        assign_day,
        tmk_consultant_name,
        xiaozu,
        lead_grade,
        channel_map_1,
        channel_map_2,
        first_receiver_name,
        qici_basis,
        sum(v_lead) as v_lead,
        sum(transfer_lead_count) as transfer_lead_count,
        sum(deal_lead_count) as deal_lead_count,
        sum(is_connected_lead) as is_connected_lead,
        sum(call_duration) as call_duration,
        sum(zong_call_ci) as zong_call_ci,
        sum(call_status) as call_status,
        sum(deal_order_count) as deal_order_count,
        sum(matched_order_count) as matched_order_count,
        round(sum(coalesce(deal_amount, 0.0)), 2) as deal_amount,
        round(sum(coalesce(refund_amount, 0.0)), 2) as refund_amount,
        round(sum(coalesce(net_amount, 0.0)), 2) as net_amount,
        min(first_receiver_time) as first_receiver_time_min,
        max(first_receiver_time) as first_receiver_time_max,
        max(current_department_path) as current_department_path,
        max(current_first_department) as current_first_department,
        max(current_second_department) as current_second_department,
        max(current_third_department) as current_third_department,
        count(*) as source_detail_row_count,
        round(sum(current_period_income), 2) as current_period_income,
        round(sum(prior_period_income), 2) as prior_period_income,
        round(sum(post_transfer_net_amount), 2) as post_transfer_net_amount,
        sum(friend_lead_count) as friend_lead_count,
        sum(current_deal_lead_count) as current_deal_lead_count
    from lead_output
    group by
        qici,
        assign_day,
        tmk_consultant_name,
        xiaozu,
        lead_grade,
        channel_map_1,
        channel_map_2,
        first_receiver_name,
        qici_basis
)
select
    qici,
    assign_day,
    tmk_consultant_name,
    lead_grade,
    first_receiver_name,
    xiaozu,
    channel_map_1,
    channel_map_2,
    qici_basis,
    first_receiver_time_min,
    first_receiver_time_max,
    current_department_path,
    current_first_department,
    current_second_department,
    current_third_department,
    transfer_lead_count as lead_count,
    deal_amount,
    refund_amount,
    net_amount,
    matched_order_count,
    deal_lead_count,
    v_lead,
    transfer_lead_count,
    is_connected_lead,
    call_duration,
    zong_call_ci,
    call_status,
    deal_order_count,
    source_detail_row_count,
    current_period_income,
    prior_period_income,
    post_transfer_net_amount,
    friend_lead_count,
    current_deal_lead_count
from dashboard_fact
