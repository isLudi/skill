---------------伙伴在部门开始时间
with org_t as (
    select
        array_join(slice(split(path_name, '-'), 1, 3), '-') as dep_path,
        email_prefix,
        name,
        min(begin_time) as begin_time,
        max(end_time) as end_time
    from dw.dim_employee_chain
    where dt = format_datetime(now() - interval '24' hour, 'YYYYMMdd')
      and array_join(slice(split(path_name, '-'), 1, 3), '-') = '高途-H业务线-青橙项目部'
    group by 1,2,3
)
-- 先在财务物理表内限定业绩归属与交易范围。
,finance_scoped as (
    select *
    from finance_dw.app_finance_performance_extend_details_hf
    where dt = FORMAT_DATETIME(NOW() - INTERVAL '2' HOUR, 'YYYYMMdd')
      and hour = FORMAT_DATETIME(NOW() - INTERVAL '2' HOUR, 'HH')
      and employee_first_level_department_name = 'H业务线'
      and employee_second_level_department_name = '青橙项目部'
      and concat(date_format(date_trunc('week', cast(trade_time as timestamp)) + interval '4' day, '%Y%m%d'), '期') >= '20260605期'
      and trade_type in ('调课调班', '正常订单')
)
,dd_0 as (
    select
        id, order_number, clazz_name, user_id AS user_id1,
        trade_status, trade_time, trade_type, email_prefix,
        employee_email_name as name,
        course_grade as grade_list,
        course_subject as subject,
        concat(date_format(date_trunc('week', cast(trade_time as timestamp)) + interval '4' day, '%Y%m%d'), '期') as qici,
        case course_term_id
            when 'C' then '春季'
            when 'X' then '夏季'
            when 'Q' then '秋季'
            when 'D' then '冬季'
            else '其他'
        end as school_term_id,
        teacher_name, course_first_level_department_name,
        course_second_level_department_name, price
    from finance_scoped
)
,dd as (
    select dd_0.*
    from dd_0
    left join org_t ot on ot.name = dd_0.name
    where dd_0.trade_time >= ot.begin_time and dd_0.trade_time <= ot.end_time
)
-- 调课调班（按 name, user_id1 汇总并保留 id 最小的一条代表行）
,gmv_t as (
    select
        id, order_number, clazz_name, user_id1, trade_status, trade_time,
        trade_type, email_prefix, name, grade_list, subject,
        qici, school_term_id, teacher_name,
        course_first_level_department_name,
        course_second_level_department_name,
        name_total_price
    from (
        select
            *,
            row_number() over (
                partition by name, user_id1
                order by id
            ) as dup_rn
        from (
            select
                *,
                round(sum(price) over (partition by name, user_id1), 3) as name_total_price
            from dd
            where trade_type = '调课调班'
        ) t1
        where name_total_price != 0
    ) t2
    where dup_rn = 1
)
-- 正常订单（保持原 Hash GROUP BY 聚合路径，避免窗口重排引发 wa 按浮点分组的边界漂移）
,gmv_z as (
    select
        id, order_number, clazz_name, user_id1, trade_status, trade_time,
        trade_type, email_prefix, name, grade_list, subject,
        qici, school_term_id, teacher_name,
        course_first_level_department_name,
        course_second_level_department_name,
        sum(price) as name_total_price
    from dd
    where trade_type = '正常订单'
    group by
        id, order_number, clazz_name, user_id1, trade_status, trade_time,
        trade_type, email_prefix, name, grade_list, subject,
        qici, school_term_id, teacher_name,
        course_first_level_department_name,
        course_second_level_department_name
)
-- 整合结果
,rd as (
    select
        id, order_number, clazz_name, user_id1, trade_status, trade_time,
        trade_type, email_prefix, name, grade_list, subject,
        qici, school_term_id, teacher_name,
        course_first_level_department_name,
        course_second_level_department_name,
        name_total_price
    from gmv_z
    union all
    select
        id, order_number, clazz_name, user_id1, trade_status, trade_time,
        trade_type, email_prefix, name, grade_list, subject,
        qici, school_term_id, teacher_name,
        course_first_level_department_name,
        course_second_level_department_name,
        name_total_price
    from gmv_t
)
---------------------关键条件筛选
,rd_0 as (select 
rd.qici,course_first_level_department_name,course_second_level_department_name,name,user_id1,
case when trade_status like '%退款%' then '退款' when trade_status like '%支付%' then '支付' else '未知' end as trade_status,
zz.leader_employee_email_name,zz.dazhuguan,zz.xuebu,grade_list,-------------------------新增年级字段
date(max(cast(trade_time as timestamp))) as max_trade_date,
cast(year(max(cast(trade_time as timestamp))) as varchar) || '年' as max_year,
'Q' || cast(quarter(max(cast(trade_time as timestamp))) as varchar ) as max_quarter,
cast(month(max(cast(trade_time as timestamp))) as varchar) || '月' as max_month,
sum(case when name_total_price >= 0 then name_total_price else 0 end) as income,
sum(case when name_total_price < 0 then abs(name_total_price) else 0 end) as refund,
sum(name_total_price) as promit,
count(distinct case when subject not in ('选科志愿','定制方案') then subject end) as sub
from rd
left join temp_table.lvshuai01_qing_zz zz on zz.employee_email_name = rd.name
group by rd.qici,course_first_level_department_name,course_second_level_department_name,name,user_id1,trade_status,zz.leader_employee_email_name,zz.dazhuguan,zz.xuebu,grade_list)
---------------------------------
,wa as (select *,
case when trade_status = '支付' then sum(sub) else 0 end as p_sub,        
case when trade_status = '退款' and refund > 500 then sum(sub) else 0 end as r_sub
from rd_0
group by 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18
)

-- 最终查询：按已发布字段顺序投影
select
    course_first_level_department_name,
    course_second_level_department_name,
    trade_status,
    qici,
    max_trade_date,
    max_year,
    max_quarter,
    max_month,
    leader_employee_email_name,
    dazhuguan,
    xuebu,
    grade_list,
    sum(income) as income,
    sum(refund) as refund,
    sum(promit) as promit,
    sum(p_sub) as p_sub,
    count(distinct(case when trade_status = '支付' then user_id1 end)) as p_payer,
    sum(r_sub) as r_sub,
    count(distinct(case when trade_status = '退款' and refund > 500 then user_id1 end)) as r_payer
from wa
group by 
    qici,grade_list,
    course_first_level_department_name,
    course_second_level_department_name,
    trade_status,
    leader_employee_email_name,
    dazhuguan,
    xuebu,
    max_trade_date,
    max_year,
    max_quarter,
    max_month
