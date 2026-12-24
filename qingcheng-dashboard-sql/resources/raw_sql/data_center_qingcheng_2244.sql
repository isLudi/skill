with biz_qici_calendar as (
    select *
    from (
        values
            ('20260716期', date '2026-07-13', date '2026-07-19'),
            ('20260722期', date '2026-07-20', date '2026-07-26'),
            ('20260728期', date '2026-07-27', date '2026-08-02'),
            ('20260803期', date '2026-08-03', date '2026-08-09'),
            ('20260808期', date '2026-08-10', date '2026-08-16'),
            ('20260815期', date '2026-08-17', date '2026-08-23'),
            ('20260821期', date '2026-08-24', date '2026-08-30')
    ) as t(qici, period_start_date, period_end_date)
),
data as (
-- 去重保留全部下游分组、关联及应到课分母字段。
select distinct
        f.lead_id,
        f.user_id,
        f.employee_email_prefix,
        f.employee_email_name,
        f.valid_lead_count,
        coalesce(
            lead_cal.qici,
            concat(date_format(date_trunc('week', cast(f.group_period_date as timestamp)) + interval '4' day, '%Y%m%d'), '期')
        ) as qici
,case
    WHEN f.lead_model_type = 0 AND (LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙sec后转-%' OR LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙sec-sec后转-%') THEN 'SEC后转'
    WHEN f.lead_model_type = 0 AND (LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙私域-表单本地化-%' OR LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙私域-表单本地化') THEN '私域'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙私域-一元表单-%' THEN '私域'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙公域-单词带背-%' THEN '公域'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙付费-江苏直播间-%' THEN '付费'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%app%' THEN 'APP'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙付费-山东直播间-%' THEN '付费'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙本地化-安徽app-%' THEN 'APP'
    WHEN (f.rule_name LIKE '%SEC内部未加好友%' OR f.rule_name LIKE '%SEC内部复用%') THEN '公海'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙本地化-河南未加好友-%' THEN 'APP'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙本地化-河南私域-%' THEN 'APP'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙本地化-河南app-%' THEN 'APP'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%私域本地化%' THEN 'APP'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%河南本地化%' OR LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙本地化%' THEN 'APP' 
when f.rule_name like '%私域%' then '青橙私域'
when f.rule_name like '%青橙IP%' then '青橙IP'
when f.rule_name like '%青橙公海%' then '公海'
when f.rule_name like '%青橙图书%' then '青橙图书'
when f.rule_name like '%青橙公域%' then '青橙公域'
when f.rule_name like '%进校%' then '进校'
end as channel_map_1
  ,case
    WHEN f.lead_model_type = 0 AND (LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙sec后转-%' OR LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙sec-sec后转-%') THEN 'SEC后转'
    WHEN f.lead_model_type = 0 AND (LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙私域-表单本地化-%' OR LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙私域-表单本地化') THEN '表单本地化'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙私域-一元表单-%' THEN '一元表单'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙公域-单词带背-%' THEN '单词带背'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙付费-江苏直播间-%' THEN '江苏直播间'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙公海-sec一对一复用-%' THEN 'SEC一对一复用'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙公海-secai提效复用-%' THEN 'SECAI提效复用'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙公海-sec进校复用-%' THEN 'SEC进校复用'
    WHEN (LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙app-河南-%' OR LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%河南app%') THEN '河南'
    WHEN (LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙app-安徽-%' OR LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%安徽app%') THEN '安徽'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%app%' THEN 'APP'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙付费-山东直播间-%' THEN '山东直播间'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙本地化-安徽app-%' THEN 'APP'
    WHEN (f.rule_name LIKE '%SEC内部未加好友%' OR f.rule_name LIKE '%SEC内部复用%') THEN 'SEC内部复用'
    WHEN f.rule_name LIKE '%SEC招生退费%' THEN 'SEC招生退费'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙公海-0元信息流-%' THEN '0元信息流'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙公海-顾问未加好友-%' THEN '顾问未加好友'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙本地化-河南未加好友-%' THEN '河南未加好友'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙本地化-河南私域-%' THEN '河南私域'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙本地化-河南app-%' THEN 'APP'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%私域本地化%' THEN '河南私域'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%河南本地化%' THEN '河南'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%河南本地化%' OR LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙本地化%' THEN 'APP'
    WHEN f.rule_name LIKE '%青橙私域-表单浙江-%' OR f.rule_name = '表单浙江' THEN '表单浙江'
    WHEN f.rule_name LIKE '%青橙私域-表单江苏-%' OR f.rule_name = '表单江苏' THEN '表单江苏' 
when f.rule_name like '%私域会话%' then '私域会话'
when f.rule_name like '%私域表单%' then '私域表单'
when f.rule_name like '%私域图书%' then '私域图书'
when f.rule_name like '%私域裂变%' then '私域裂变'
when f.rule_name like '%私域品效%' then '私域品效'
when f.rule_name like '%亚飞IP%' then '亚飞IP'
when f.rule_name like '%SEC未加好友%' then 'SEC未加好友'
when f.rule_name like '%SEC首期掉海%' then 'SEC首期掉海'
when f.rule_name like '%顾问未加好友%' then '顾问未加好友'
when f.rule_name like '%武汉图书%' then '武汉图书'
when f.rule_name like '%西安图书%' then '西安图书'
when f.rule_name like '%公域学霸%' then '公域学霸'
when f.rule_name like '%进校9元%' then '进校9元'
end as channel_map_2
,case 
when f.rule_name like '%高一%' then '高一'
when f.rule_name like '%高二%' then '高二'
when f.rule_name like '%高三%' then '高三'
when f.rule_name like '%初二%' then '初二'
when f.rule_name like '%初三%' then '初三'
else '未知' end as grade_1
    from (
        select
            f0.lead_id,
            f0.user_id,
            f0.employee_email_prefix,
            f0.employee_email_name,
            f0.valid_lead_count,
            f0.rule_name,
            f0.lead_model_type,
            cast(try(date_parse(replace(concat(f0.group_period_year, f0.group_period_term), '期', ''), '%Y%m%d')) as date) as group_period_date
        from bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df f0
        where f0.dt = format_datetime(now() - interval '3' hour, 'YYYYMMdd')
          and f0.hour = format_datetime(now() - interval '3' hour, 'HH')
          and f0.section_assign_employee_first_level_department_name = 'H业务线'
          and f0.section_assign_employee_second_level_department_name = '青橙项目部'
          and f0.period_mapping_first_level_department_name in ('H业务线')
          and f0.period_mapping_second_level_department_name in ('精品班学部','青橙项目部')
          and f0.valid_lead_count = 1
    ) f
    left join biz_qici_calendar lead_cal
      on f.group_period_date between lead_cal.period_start_date and lead_cal.period_end_date
),
daoke as (
    -- 最终仅按这三个字段关联，十二个标记均为存在性指标。
    select
        t1.qici,
        t1.employee_email_prefix,
        t1.lead_id,
        max(case when ke.ke_1 = '1' and t2.live_learn_duration > 0 then 1 else 0 end) as ke_1,
        max(case when ke.ke_1 = '2' and t2.live_learn_duration > 0 then 1 else 0 end) as ke_2,
        max(case when ke.ke_1 = '3' and t2.live_learn_duration > 0 then 1 else 0 end) as ke_3,
        max(case when ke.ke_1 = '4' and t2.live_learn_duration > 0 then 1 else 0 end) as ke_4,
        max(case when ke.ke_1 = '5' and t2.live_learn_duration > 0 then 1 else 0 end) as ke_5,
        max(case when ke.ke_1 = '6' and t2.live_learn_duration > 0 then 1 else 0 end) as ke_6,
        max(case when ke.ke_1 = '1' and t2.is_valid_live_learn = 1 then 1 else 0 end) as v_ke_1,
        max(case when ke.ke_1 = '2' and t2.is_valid_live_learn = 1 then 1 else 0 end) as v_ke_2,
        max(case when ke.ke_1 = '3' and t2.is_valid_live_learn = 1 then 1 else 0 end) as v_ke_3,
        max(case when ke.ke_1 = '4' and t2.is_valid_live_learn = 1 then 1 else 0 end) as v_ke_4,
        max(case when ke.ke_1 = '5' and t2.is_valid_live_learn = 1 then 1 else 0 end) as v_ke_5,
        max(case when ke.ke_1 = '6' and t2.is_valid_live_learn = 1 then 1 else 0 end) as v_ke_6
    from (
        select
            lead_id, user_id, employee_email_prefix, qici,
            channel_map_1, channel_map_2, grade_1
        from data
        group by lead_id, user_id, employee_email_prefix, qici, channel_map_1, channel_map_2, grade_1
    ) t1
    left join (
        select
            user_number,
            begin_time,
            coalesce(
                learn_cal.qici,
                concat(date_format(date_trunc('week', cast(begin_time as timestamp)) + interval '4' day, '%Y%m%d'), '期')
            ) as qici,
            live_learn_duration,
            is_valid_live_learn
        from service_dw.dws_service_user_learn_detail_hf learn_src
        left join biz_qici_calendar learn_cal
          on cast(learn_src.begin_time as date) between learn_cal.period_start_date and learn_cal.period_end_date
        where dt = date_format(now() - interval '2' hour, '%Y%m%d')
          and hour = date_format(now() - interval '2' hour, '%H')
          and course_first_level_department_name = 'H业务线'
          and course_second_level_department_name in ('精品班学部','市场部','青橙项目部')
          and is_need_attend = 1
    ) t2 on t1.qici = t2.qici and t1.user_id = t2.user_number
    left join temp_table.lvshuai01_qing_daoke ke on t1.qici = ke.qici and CASE WHEN t1.channel_map_2 IN ('河南', '安徽') THEN 'APP' ELSE t1.channel_map_2 END = CASE
    WHEN LOWER(REPLACE(COALESCE(ke.qudao, ''), ' ', '')) IN ('河南', '安徽') THEN 'APP' WHEN LOWER(REPLACE(COALESCE(ke.qudao, ''), ' ', '')) LIKE '%app%' THEN 'APP' WHEN LOWER(REPLACE(COALESCE(ke.qudao, ''), ' ', '')) = '安徽app' THEN 'APP' WHEN LOWER(REPLACE(COALESCE(ke.qudao, ''), ' ', '')) IN ('河南app', '河南本地化') THEN 'APP' WHEN LOWER(REPLACE(COALESCE(ke.qudao, ''), ' ', '')) IN ('河南私域', '私域本地化') THEN '河南私域' ELSE ke.qudao END and t1.grade_1 = ke.grade and t2.begin_time = ke.begin_time
    group by 1,2,3
)
select
data.qici, data.channel_map_1, data.channel_map_2, data.grade_1, jg.xiaozu, jg.department,
data.employee_email_prefix, data.employee_email_name, jg.dept_2,
coalesce(data.valid_lead_count,0) as lead, data.user_id,
case when max(daoke.ke_1) > 0 then 1 else 0 end as ke_1,
case when max(daoke.ke_2) > 0 then 1 else 0 end as ke_2,
case when max(daoke.ke_3) > 0 then 1 else 0 end as ke_3,
case when max(daoke.ke_4) > 0 then 1 else 0 end as ke_4,
case when max(daoke.ke_5) > 0 then 1 else 0 end as ke_5,
case when max(daoke.ke_6) > 0 then 1 else 0 end as ke_6,
case when max(daoke.v_ke_1) > 0 then 1 else 0 end as v_ke_1,
case when max(daoke.v_ke_2) > 0 then 1 else 0 end as v_ke_2,
case when max(daoke.v_ke_3) > 0 then 1 else 0 end as v_ke_3,
case when max(daoke.v_ke_4) > 0 then 1 else 0 end as v_ke_4,
case when max(daoke.v_ke_5) > 0 then 1 else 0 end as v_ke_5,
case when max(daoke.v_ke_6) > 0 then 1 else 0 end as v_ke_6
from data
left join daoke on data.employee_email_prefix = daoke.employee_email_prefix and data.qici = daoke.qici and data.lead_id = daoke.lead_id
left join temp_table.lvshuai01_jiagou_db jg on data.employee_email_prefix = jg.employee_email_prefix and data.qici = jg.qici
where data.qici > '20260501期'
and jg.department is not null
and data.channel_map_1 is not null
and data.channel_map_2 is not null
group by 1,2,3,4,5,6,7,8,9,10,11
