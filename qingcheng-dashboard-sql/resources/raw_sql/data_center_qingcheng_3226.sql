with historical_prelead_calendar as (
    -- 早期潜客可能映射到在有效交易期内收退费的转后线索。
    select *
    from (
        values
            ('20260710期', date '2026-07-06', date '2026-07-12'),
            ('20260716期', date '2026-07-13', date '2026-07-19'),
            ('20260722期', date '2026-07-20', date '2026-07-26'),
            ('20260728期', date '2026-07-27', date '2026-08-02'),
            ('20260803期', date '2026-08-03', date '2026-08-09'),
            ('20260808期', date '2026-08-10', date '2026-08-16')
    ) as t(qici, period_start_date, period_end_date)
)
,douyin_refund_prelead_raw as (
select
    cast(f.lead_id as bigint) as prelead_id,
    f.rule_name as prelead_rule_name,
    f.employee_email_name,
    f.virtual_direct_leader_email_name,
    coalesce(
        f.stats_grade_name,
        f.lead_purchase_intention_level2_category_name,
        case
            when f.rule_name like '%高一%' then '高一'
            when f.rule_name like '%高二%' then '高二'
            when f.rule_name like '%高三%' then '高三'
            when f.rule_name like '%高中预科%' then '高中预科'
        end
    ) as grade_1,
    coalesce(
        lead_cal.qici,
        concat(
            cast(
                date_format(
                    date_trunc('week',
                        date_parse(
                            replace(concat(f.group_period_year, f.group_period_term), '期', ''),
                            '%Y%m%d'
                        )) + interval '4' day,
                    '%Y%m%d'
                ) as varchar
            ),
            '期'
        )
    ) as qici,
    coalesce(try_cast(f.valid_lead_count as bigint), 0) as valid_lead_count,
    row_number() over (
        partition by cast(f.lead_id as bigint)
        order by
            coalesce(try_cast(f.valid_lead_count as bigint), 0) desc,
            case when f.rule_name is not null then 0 else 1 end,
            case when f.employee_email_name is not null then 0 else 1 end,
            f.section_assign_time desc,
            f.employee_email_prefix
    ) as prelead_rn
from bdg_ba.app_crm_prelead_cost_gmv_full_link_data_hf f
left join historical_prelead_calendar lead_cal
  on cast(
      try(
          date_parse(
              replace(concat(f.group_period_year, f.group_period_term), '期', ''),
              '%Y%m%d'
          )
      ) as date
  ) between lead_cal.period_start_date and lead_cal.period_end_date
where f.dt = format_datetime(NOW() - interval '2' hour, 'YYYYMMdd')
  and f.hour = format_datetime(NOW() - interval '2' hour, 'HH')
  and f.lead_model_type = 1
  and f.section_assign_employee_first_level_department_name = 'H业务线'
  and f.virtual_third_department_name = '学习顾问部'
  and f.virtual_fourth_department_name = 'SEC创新部'
  and f.rule_name like '%抖音正价退费%'
)
,douyin_refund_prelead as (
select
    p.prelead_id,
    p.prelead_rule_name,
    p.employee_email_name,
    p.virtual_direct_leader_email_name,
    p.grade_1,
    p.qici
from douyin_refund_prelead_raw p
join (
    select distinct qici, employee_email_name
    from temp_table.lvshuai01_jiagou_db
    where dept_2 = 'SEC'
      and qici is not null
      and employee_email_name is not null
) jg
  on p.qici = jg.qici
 and p.employee_email_name = jg.employee_email_name
where p.prelead_rn = 1
  and valid_lead_count > 0
  and p.employee_email_name is not null
)
,douyin_refund_transfer as (
select distinct
    p.prelead_id,
    cast(l.crm_leads_id as bigint) as transfer_lead_id,
    p.prelead_rule_name
from douyin_refund_prelead p
join data_lake_fuwu.dwd_crm_leads_rt l
  on cast(l.previous_model_id as bigint) = p.prelead_id
where l.model_type = 0
  and l.previous_model_id > 0
)
,lead_map as (
select lead_id,put_plan_name,employee_email_name,channel_name_1,channel_name_2,channel_name_3,flow_pool_name,get_customer_way_name
  ,rule_name,case
    WHEN lm.lead_model_type = 0 AND (LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙sec后转-%' OR LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙sec-sec后转-%') THEN 'SEC后转'
    WHEN lm.lead_model_type = 0 AND (LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙私域-表单本地化-%' OR LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙私域-表单本地化') THEN '私域'
    WHEN LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙私域-一元表单-%' THEN '私域'
    WHEN LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙付费-江苏直播间-%' THEN '付费'
    WHEN LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%app%' THEN 'APP'
    WHEN LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙付费-山东直播间-%' THEN '付费'
    WHEN LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙本地化-安徽app-%' THEN 'APP'
    WHEN (rule_name LIKE '%SEC内部未加好友%' OR rule_name LIKE '%SEC内部复用%') THEN '公海'
    WHEN LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙公海-0元信息流-%' THEN '公海'
    WHEN LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙公海-顾问未加好友-%' THEN '公海'
    WHEN LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙本地化-河南未加好友-%' THEN 'APP'
    WHEN LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙本地化-河南私域-%' THEN 'APP'
    WHEN LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙本地化-河南app-%' THEN 'APP'
    WHEN rule_name LIKE '%青橙私域-表单浙江-%' OR rule_name = '表单浙江' THEN '私域'
    WHEN rule_name LIKE '%青橙私域-表单江苏-%' OR rule_name = '表单江苏' THEN '私域'
    WHEN rule_name LIKE '%私域裂变%' THEN '私域'
    WHEN rule_name LIKE '%公域自然流%' THEN '公域'
    WHEN rule_name LIKE '%公域-自然流%' THEN '公域'
    WHEN rule_name LIKE '%内部图书%' THEN '图书'
    WHEN rule_name LIKE '%SEC内部未加好友%' THEN '公海'
when (
    replace(coalesce(rule_name, ''), ' ', '') like '%青橙IP-招生退费-春春%'
    or replace(coalesce(rule_name, ''), ' ', '') like '%青橙IP-招生退费-朱博士%'
    or replace(coalesce(rule_name, ''), ' ', '') like '%青橙IP-招生退费-郭艺%'
) then 'IP退费'
when rule_name like '%抖音正价退费%' then '抖音复用'
when (rule_name like '%赠失-星义%'
  or rule_name like '%赠失-朱博士%'
  or rule_name like '%赠失-春春%'
  or rule_name like '%赠失-郭艺%'
  or rule_name like '%赠失-亚飞%'
  or rule_name like '%青橙IP%') then concat('IP', chr(36192), chr(35838), chr(22833), chr(36133))
when (rule_name like '%私域本地化%'
  or rule_name like '%河南本地化%'
  or rule_name like '%青橙本地化%') then 'APP'
when (rule_name like '%私域会话%'
  or rule_name like '%私域表单%'
  or rule_name like '%私域品效%'
  or rule_name like '%私域图书%') then '私域'
when (rule_name like '%公域学霸%'
  or rule_name like '%青橙公域%') then '公域'
when (rule_name like '%武汉图书%'
  or rule_name like '%西安图书%') then '图书'
when rule_name like '%亚飞IP%' then '主讲IP'
when (rule_name like '%SEC未加好友%'
  or rule_name like '%SEC首期掉海%'
  or rule_name like '%SEC招生退费%'
  or rule_name like '%招生退费%') then '公海'
when (rule_name like '%顾问未加好友%'
  or rule_name like '%公海%') then '公海'
when rule_name like '%抖音私信%' then '抖音私信'
when (rule_name like '%进校9元%'
  or rule_name like '%进校%') then '进校9元'
else '未知' end as channel_map_1
,case
    WHEN lm.lead_model_type = 0 AND (LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙sec后转-%' OR LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙sec-sec后转-%') THEN 'SEC后转'
    WHEN lm.lead_model_type = 0 AND (LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙私域-表单本地化-%' OR LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙私域-表单本地化') THEN '表单本地化'
    WHEN LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙私域-一元表单-%' THEN '一元表单'
    WHEN LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙公域-单词带背-%' THEN '单词带背'
    WHEN LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙付费-江苏直播间-%' THEN '江苏直播间'
    WHEN LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙公海-sec一对一复用-%' THEN 'SEC一对一复用'
    WHEN LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙公海-secai提效复用-%' THEN 'SECAI提效复用'
    WHEN LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙公海-sec进校复用-%' THEN 'SEC进校复用'
    WHEN (LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙app-河南-%' OR LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%河南app%') THEN '河南'
    WHEN (LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙app-安徽-%' OR LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%安徽app%') THEN '安徽'
    WHEN LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%app%' THEN 'APP'
    WHEN LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙付费-山东直播间-%' THEN '山东直播间'
    WHEN LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙本地化-安徽app-%' THEN 'APP'
    WHEN (rule_name LIKE '%SEC内部未加好友%' OR rule_name LIKE '%SEC内部复用%') THEN 'SEC内部复用'
    WHEN LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙公海-0元信息流-%' THEN '0元信息流'
    WHEN LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙公海-顾问未加好友-%' THEN '顾问未加好友'
    WHEN LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙本地化-河南未加好友-%' THEN '河南未加好友'
    WHEN LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙本地化-河南私域-%' THEN '河南私域'
    WHEN LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%青橙本地化-河南app-%' THEN 'APP'
    WHEN rule_name LIKE '%青橙私域-表单浙江-%' OR rule_name = '表单浙江' THEN '表单浙江'
    WHEN rule_name LIKE '%青橙私域-表单江苏-%' OR rule_name = '表单江苏' THEN '表单江苏'
    WHEN rule_name LIKE '%私域裂变%' THEN '私域裂变'
    WHEN rule_name LIKE '%公域自然流%' THEN '公域自然流'
    WHEN rule_name LIKE '%公域-自然流%' THEN '公域自然流'
    WHEN rule_name LIKE '%内部图书%' THEN '内部图书'
    WHEN rule_name LIKE '%SEC内部未加好友%' THEN 'SEC内部复用'
when replace(coalesce(rule_name, ''), ' ', '') like '%青橙IP-招生退费-春春%' then '春春'
when replace(coalesce(rule_name, ''), ' ', '') like '%青橙IP-招生退费-朱博士%' then '朱博士'
when replace(coalesce(rule_name, ''), ' ', '') like '%青橙IP-招生退费-郭艺%' then '郭艺'
when rule_name like '%抖音正价退费%' then '抖音正价退费'
when rule_name like '%赠失-星义%' then '星义IP'
when rule_name like '%赠失-朱博士%' then '朱博士IP'
when rule_name like '%赠失-春春%' then '春春IP'
when rule_name like '%赠失-郭艺%' then '郭艺IP'
when rule_name like '%赠失-亚飞%' then '亚飞IP'
when rule_name like '%青橙IP%' then '亚飞IP'
when rule_name like '%私域会话%' then '私域会话'
when rule_name like '%私域表单%' then '私域表单'
when rule_name like '%私域图书%' then '私域图书'
when rule_name like '%私域品效%' then '私域品效'
when rule_name like '%私域本地化%' then '河南私域'
WHEN LOWER(REPLACE(COALESCE(rule_name, ''), ' ', '')) LIKE '%河南本地化%' THEN '河南'
    when (rule_name like '%河南本地化%'
  or rule_name like '%青橙本地化%') then 'APP'
when rule_name like '%亚飞IP%' then '亚飞IP'
when rule_name like '%SEC未加好友%' then 'SEC未加好友'
when rule_name like '%SEC首期掉海%' then 'SEC首期掉海'
when (rule_name like '%SEC招生退费%'
  or rule_name like '%招生退费%') then 'SEC招生退费'
when (rule_name like '%顾问未加好友%'
  or rule_name like '%公海%') then '顾问未加好友'
when rule_name like '%武汉图书%' then '武汉图书'
when rule_name like '%西安图书%' then '西安图书'
when (rule_name like '%公域学霸%'
  or rule_name like '%青橙公域%') then '公域学霸'
when rule_name like '%抖音私信%' then '抖音私信'
when (rule_name like '%进校9元%'
  or rule_name like '%进校%') then '进校9元'
else '未知' end as rule_name0
,case
when rule_name like '%高一%' then '高一'
when rule_name like '%高二%' then '高二'
when rule_name like '%高三%' then '高三'
when rule_name like '%初二%' then '初二'
when rule_name like '%初三%' then '初三'
else lead_purchase_intention_level2_category_name end as grade_0,
virtual_direct_leader_email_name
from (
    select
           f.lead_id,
           f.put_plan_name,
           f.employee_email_name,
           f.channel_name_1,
           f.channel_name_2,
           f.channel_name_3,
           f.flow_pool_name,
           f.get_customer_way_name,
           f.lead_model_type,
           coalesce(t.prelead_rule_name, f.rule_name) as rule_name,
           f.lead_purchase_intention_level2_category_name,
           f.virtual_direct_leader_email_name,
           f.section_assign_time,
           row_number() over (
               partition by f.lead_id, f.employee_email_name
               order by f.section_assign_time desc,
                        regexp_extract(coalesce(t.prelead_rule_name, f.rule_name), '(\d{4}期)', 1) desc
           ) as rn
    from bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df f
    left join douyin_refund_transfer t
      on cast(f.lead_id as bigint) = t.transfer_lead_id
    where f.dt=format_datetime(NOW()-interval '2' hour,'YYYYMMdd') and f.hour=format_datetime(NOW()-interval '2' hour,'HH')
      and f.section_assign_employee_first_level_department_name = 'H业务线'
      and f.section_assign_employee_second_level_department_name = '青橙项目部'
      and f.period_mapping_first_level_department_name = 'H业务线'
      AND f.period_mapping_second_level_department_name IN ('精品班学部', '菁英班学部', '市场部', '青橙项目部', '一对一学部', '清北班学部', '本地化大班学部', '语言一对一学部')
) lm
where lm.rn = 1
)
,service_txns as (
    select
        gmv.lead_id,
        gmv.performance_employee_email_name,
        gmv.original_order_user_number,
        gmv.mapping_school_subject_name,
        coalesce(gmv.income_amount / 100, 0) as income_amount,
        coalesce(gmv.refund_amount / 100, 0) as refund_amount,
        coalesce(gmv.income_amount / 100, 0) - coalesce(gmv.refund_amount / 100, 0) as promit_amount,
        cast(coalesce(gmv.transfer_in_amount, 0) as double) / 100.0 as service_transfer_in_amount_yuan,
        cast(coalesce(gmv.transfer_out_amount, 0) as double) / 100.0 as service_transfer_out_amount_yuan,
        concat(date_format(date_trunc('week', cast(gmv.trade_timestamp as timestamp)) + interval '4' day, '%Y%m%d'), '期') as qici
    from service_dw.dws_crm_order_lead_attribute_income_refund_stats_detail_hf gmv
    where gmv.dt = format_datetime(now() - interval '2' hour, 'YYYYMMdd')
      and gmv.hour = format_datetime(now() - interval '2' hour, 'HH')
      and gmv.performance_second_level_department_name = '青橙项目部'
      and gmv.course_first_level_department_name in ('H业务线','LL业务线','TUTU','TT','A业务线','EM业务线','TT业务线','创新中心')
      and gmv.course_second_level_department_name in (
        'V项目部', '本地化部', '私域营销组', '青少成长学部', '创新技术组', '成长中心供应链组', 'APP运营组',
        '英语产品部', '职场服务部', '用户平台部', '微师产品部', '上海中心综合部', 'CAL技术组', '财务核算部',
        '财经项目部', '人才发展部', '财务信息化部', '运营部', '基础架构组', '数学产品部', '营销产品部',
        '雅思学部', '商品部', '磨课组', '升学规划部', '升学规划中心', '郑州中心', '组织部',
        '留学申请学部', '质检部', '架构平台部', '师训组', '投放商务组', '系统班部', '编程素养学部',
        '市场运营组', '项目运营组', 'KM技术组', '二讲老师部', '成都中心综合部', '业务设计部', '专题课部',
        '微师职教产品部', '高校学部', '教学服务部', '平台产品部', '数字化学部', '品牌运营组', '校长办公室',
        '运营中心财务', '视效部', '数据与商业分析中心', 'X项目', '教学产品部', 'XA学部', '语言学部',
        '图书产品部', '主播部', '业务支持部', 'HL技术组', '武汉中心综合部', '成人供应链组', '途途课堂',
        '信息平台部', 'HL经营分析组', '大数据部', '直播运营组', '市场部', '金刚产品部', '教学产品运营中心',
        '平台电商组', '企业效能部', '品牌与内容部', '产品研发部', '小学部', '技术质量部', '财务报告部',
        '税务部', '用户产品部', '直播二部', '招聘部', 'HR共享中心', '清北', '增长策略部',
        '督察部', '商品运营部', '资金管理部', '美好家庭学部', '设计支持中心', '初中部', 'AIGC创新部',
        '财务部', '人力资源部', '人才保障部一部', 'CAL经营分析组', '基础技术部', '综合素养学部', '热线呼入部',
        '品牌部', '语文产品部', '供应链部', '题库', 'GZ学部', '政府关系部', 'HRBP部',
        '招生运营部', '督检组', '耀师项目部', '产品运营部', '营运部', '多媒体技术部', '人工智能部',
        '体验设计部', '狮王项目部', '资产服务部', '专升本项目部', '郑州中心综合部', '考研学部', '线上考研学部',
        '内容营销组', '公关部', '公职学部', '客服部', '运营平台部', 'CS学部', '财务FP&A部',
        '商学院学部', '行政部', '直播三部', '营销技术部', '私域运营组', '飞花产品部', '星火产品部',
        '客户端技术部', '薪酬绩效部', '图书项目部', 'NJ学部', '直播一部', '法务部', '在线服务部',
        '履约部', 'KML经营分析组', '社会保障部', '精品班部', '教学教研部', '医疗项目部', '菁英班部',
        '菁英班学部', '精品班学部', '一对一学部', '北京学部', '图书学部', '河南学部', '清北班学部',
        '湖广学部', '山西学部', 'K学部', 'M学部', '大学生学习学部', '合肥学校', '太原学校',
        '苏州学校', '郑州学校', '北京学校', '上海学校', '运营中心', '广州学校', '市场中心',
        '南京学校', '深圳学校', '成都学校', '财务中心', '武汉学校', '济南学校', '天津学校',
        '学校办公室', '重庆学校', '西安学校', '长沙学校', '市场二部', '留学学部', '国际考试学部',
        '出国语培线下项目', '广州学校（IE）', '国际竞赛项目', '剑桥英语项目', '上海学校（IE）', '心理学部', '创新项目部',
        '创新学部', '素质成长学部', '国际考试在线学部', '毛豆学部', '青少学部', '市场三部', '市场四部',
        '青橙项目部', '文旅学部', '本地化大班学部', '市场营销部', '直播市场部', '创新增长部', '学习规划中心',
        '素养初中学部', '素养青藤学部', '素养小学学部', '用户运营部', '经营策略部', '校园招聘', '直播创新部',
        '战略创新部', '产研部', '业务研发部', '教学质量部', 'Theta项目部', 'AI素养学部', '文旅项目',
        'Theta智学项目部', 'Theta产研部', 'V学部', 'TT初中学部', 'TT小学学部', '产研部', 'T学部',
        '初中组'
      )
      and (gmv.income_amount <> 0 or gmv.refund_amount <> 0)
)
,dd as (
    select
        t.qici,
        t.performance_employee_email_name,
        t.original_order_user_number,
        t.mapping_school_subject_name,
        regexp_extract(ld.rule_name, '(\d{4}期)', 1) as qici0,
        regexp_extract(t.qici, '\d{4}(\d{4}期)', 1) as period,
        ld.channel_map_1,
        ld.rule_name0,
        ld.grade_0,
        ld.virtual_direct_leader_email_name,
        t.income_amount, t.promit_amount,
        t.refund_amount,
        t.service_transfer_in_amount_yuan,
        t.service_transfer_out_amount_yuan
    from service_txns t
    left join lead_map ld
      on t.lead_id = ld.lead_id
     and ld.employee_email_name = t.performance_employee_email_name
    -- 交易期按本流水的 trade_timestamp 计算。同订单早期支付日期不参与筛选。
    where t.qici >= '20260925期'
)
,service_gmv as (
    select
        dd.qici,
        dd.channel_map_1,
        dd.rule_name0 as qudao,
        dd.grade_0 as grade_0,
        dd.performance_employee_email_name as name,
        case when dd.qici0 = dd.period then 1 else 0 end as is_on_period,
        dd.virtual_direct_leader_email_name as zhuguan,
        dd.original_order_user_number as uid,
        dd.mapping_school_subject_name as sub,
        case
            when dd.service_transfer_in_amount_yuan > 0 or dd.service_transfer_out_amount_yuan > 0 then 0
            else dd.income_amount
        end as income_amount,
        case
            when dd.service_transfer_in_amount_yuan > 0 or dd.service_transfer_out_amount_yuan > 0 then 0
            else dd.refund_amount
        end as refund_amount,
        case
            when dd.service_transfer_in_amount_yuan > 0 or dd.service_transfer_out_amount_yuan > 0 then 0
            else dd.promit_amount
        end as promit_amount
    from dd
)
-- 课程转移按原窗口先汇总正价补收，再判保护期与交易期。
,course_transfer_orders as (
    select distinct latest_child_order_number as order_number
    from finance_dw.dim_finance_order_change_df
    where dt = format_datetime(now() - interval '24' hour, 'YYYYMMdd')
      and latest_child_order_status in (2, 6, 7)
      and biz_type in (2, 7)
      and order_change_type = 1
      and latest_child_order_number is not null
)
,course_transfer_finance_detail as (
select
    f.order_number,
    f.user_id as target_user_number,
    f.employee_email_name,
    cast(f.trade_time as timestamp) as trade_time,
    case
        when f.course_subject like '%英语%' or f.course_subject like '%英文%' then '英语'
        when f.course_subject like '%语文%' then '语文'
        when f.course_subject like '%数学%' then '数学'
        when f.course_subject like '%物理%' then '物理'
        when f.course_subject like '%化学%' then '化学'
        when f.course_subject like '%历史%' then '历史'
        when f.course_subject like '%政治%' then '政治'
        when f.course_subject like '%生物%' then '生物'
        when f.course_subject like '%地理%' then '地理'
        when f.course_subject like '%日语%' then '日语'
        else f.course_subject
    end as mapping_school_subject_name,
    cast(coalesce(f.price, 0) as double) as income_amount
from finance_dw.app_finance_performance_extend_details_hf f
inner join course_transfer_orders o
  on f.order_number = o.order_number
where f.dt = format_datetime(now() - interval '2' hour, 'YYYYMMdd')
  and f.hour = format_datetime(now() - interval '2' hour, 'HH')
  and f.employee_first_level_department_name = 'H业务线'
  and f.employee_second_level_department_name = '青橙项目部'
  and f.course_first_level_department_name in (
      'H业务线', 'LL业务线', 'TUTU', 'TT', 'A业务线',
      'EM业务线', 'TT业务线'
  )
  and f.course_second_level_department_name in (
      '精品班学部', '菁英班学部', '一对一学部', '图书学部', '本地化大班学部'
  )
  and cast(f.trade_time as date) >= date '2026-07-20'
  and f.trade_type = '调课调班'
  and f.trade_status like '%支付%'
  and f.price > 0
)
,course_transfer_finance as (
select
    order_number,
    target_user_number,
    employee_email_name,
    min(trade_time) as trade_time,
    mapping_school_subject_name,
    sum(income_amount) as income_amount
from course_transfer_finance_detail
group by
    order_number,
    target_user_number,
    employee_email_name,
    mapping_school_subject_name
)
,course_transfer_protected_finance as (
select
    f.*,
    p.lead_id,
    row_number() over (
        partition by f.order_number, f.mapping_school_subject_name
        order by
            cast(p.assign_time as timestamp) desc,
            p.private_sea_update_time desc,
            p.private_sea_id desc
    ) as protection_rank
from course_transfer_finance f
inner join service_dw.dwd_crm_assign_private_detail_hf p
  on cast(p.user_number as varchar) = cast(f.target_user_number as varchar)
 and p.employee_email_name = f.employee_email_name
where p.dt = format_datetime(now() - interval '2' hour, 'YYYYMMdd')
  and p.hour = format_datetime(now() - interval '2' hour, 'HH')
  and p.model_type = 0
  and p.is_del = 0
  and p.assign_employee_first_level_department_name = 'H业务线'
  and p.assign_employee_second_level_department_name = '青橙项目部'
  and cast(p.assign_time as timestamp) <= f.trade_time
  and (
      try_cast(p.close_time as timestamp) is null
      or try_cast(p.close_time as timestamp) = timestamp '1970-01-01 08:00:00'
      or try_cast(p.close_time as timestamp) > f.trade_time
  )
  and coalesce(
      try_cast(p.fall_sea_time as timestamp),
      timestamp '9999-12-31 23:59:59'
  ) > f.trade_time
)
,course_transfer_base as (
    select
        concat(date_format(date_trunc('week', f.trade_time) + interval '4' day, '%Y%m%d'), '期') as qici,
        ld.channel_map_1,
        ld.rule_name0 as qudao,
        ld.grade_0,
        f.employee_email_name as name,
        ld.virtual_direct_leader_email_name as zhuguan,
        f.target_user_number as uid,
        f.mapping_school_subject_name as sub,
        f.income_amount,
        ld.rule_name
    from course_transfer_protected_finance f
    inner join lead_map ld
      on f.lead_id = ld.lead_id
     and f.employee_email_name = ld.employee_email_name
    where f.protection_rank = 1
)
,course_transfer_gmv as (
    select
        c.qici, c.channel_map_1, c.qudao, c.grade_0, c.name,
        case when regexp_extract(c.rule_name, '(\d{4}期)', 1) = regexp_extract(c.qici, '\d{4}(\d{4}期)', 1)
             then 1 else 0 end as is_on_period,
        c.zhuguan, c.uid, c.sub,
        c.income_amount,
        cast(0 as double) as refund_amount,
        c.income_amount as promit_amount
    from course_transfer_base c
    where c.qici >= '20260925期'
)
,gmv as (
    select * from service_gmv
    union all
    select * from course_transfer_gmv
)
,udd_base as (
select
qici,channel_map_1,qudao,grade_0,zhuguan,name,uid,
count(distinct case when income_amount > 0 and sub != '定制方案' then sub end) as pay_sub,
count(distinct case when income_amount > 0 and is_on_period = 1 and sub != '定制方案' then sub end) as p_pay_sub,
sum(income_amount) as income,
sum(refund_amount) as refund,
sum(promit_amount) as promit,
sum(case when is_on_period = 1 then income_amount else 0 end) as p_income,
sum(case when is_on_period = 1 then refund_amount else 0 end) as p_refund
from gmv
group by qici,channel_map_1,qudao,grade_0,zhuguan,name,uid
)

,udd as (
select
    ub.*,
    case when ub.pay_sub = 1 then ub.income else 0 end as income_1_subject_gmv,
    case when ub.pay_sub = 1 then ub.refund else 0 end as refund_1_subject_gmv,
    case when ub.pay_sub = 2 then ub.income else 0 end as income_2_subject_gmv,
    case when ub.pay_sub = 2 then ub.refund else 0 end as refund_2_subject_gmv,
    case when ub.pay_sub = 3 then ub.income else 0 end as income_3_subject_gmv,
    case when ub.pay_sub = 3 then ub.refund else 0 end as refund_3_subject_gmv,
    case when ub.pay_sub = 4 then ub.income else 0 end as income_4_subject_gmv,
    case when ub.pay_sub = 4 then ub.refund else 0 end as refund_4_subject_gmv,
    case when ub.pay_sub = 5 then ub.income else 0 end as income_5_subject_gmv,
    case when ub.pay_sub = 5 then ub.refund else 0 end as refund_5_subject_gmv,
    case when ub.pay_sub = 6 then ub.income else 0 end as income_6_subject_gmv,
    case when ub.pay_sub = 6 then ub.refund else 0 end as refund_6_subject_gmv
from udd_base ub
)
-- 汇总订单至顾问
,ud as (
select
qici,channel_map_1,qudao,grade_0,zhuguan,name,
sum(case when uid is not null and income > 0 then 1 else 0 end) as pay_user,
sum(pay_sub) as pay_sub,
sum(p_pay_sub) as p_pay_sub,
sum(income) as income,
sum(refund) as refund,
sum(promit) as promit,
sum(p_income) as p_income,
sum(p_refund) as p_refund,

sum(income_1_subject_gmv) as income_1_subject_gmv,
sum(refund_1_subject_gmv) as refund_1_subject_gmv,
sum(income_2_subject_gmv) as income_2_subject_gmv,
sum(refund_2_subject_gmv) as refund_2_subject_gmv,
sum(income_3_subject_gmv) as income_3_subject_gmv,
sum(refund_3_subject_gmv) as refund_3_subject_gmv,
sum(income_4_subject_gmv) as income_4_subject_gmv,
sum(refund_4_subject_gmv) as refund_4_subject_gmv,
sum(income_5_subject_gmv) as income_5_subject_gmv,
sum(refund_5_subject_gmv) as refund_5_subject_gmv,
sum(income_6_subject_gmv) as income_6_subject_gmv,
sum(refund_6_subject_gmv) as refund_6_subject_gmv,
sum(case when uid is not null and pay_sub = 1 and refund > 500 then 1 else 0 end) as refund_1_subject_user,
sum(case when uid is not null and pay_sub = 1 and income > 0 then 1 else 0 end) as pay_1_subject_user,
sum(case when uid is not null and pay_sub = 2 and refund > 500 then 1 else 0 end) as refund_2_subject_user,
sum(case when uid is not null and pay_sub = 2 and income > 0 then 1 else 0 end) as pay_2_subject_user,
sum(case when uid is not null and pay_sub = 3 and refund > 500 then 1 else 0 end) as refund_3_subject_user,
sum(case when uid is not null and pay_sub = 3 and income > 0 then 1 else 0 end) as pay_3_subject_user,
sum(case when uid is not null and pay_sub = 4 and refund > 500 then 1 else 0 end) as refund_4_subject_user,
sum(case when uid is not null and pay_sub = 4 and income > 0 then 1 else 0 end) as pay_4_subject_user,
sum(case when uid is not null and pay_sub = 5 and refund > 500 then 1 else 0 end) as refund_5_subject_user,
sum(case when uid is not null and pay_sub = 5 and income > 0 then 1 else 0 end) as pay_5_subject_user,
sum(case when uid is not null and pay_sub = 6 and refund > 500 then 1 else 0 end) as refund_6_subject_user,
sum(case when uid is not null and pay_sub = 6 and income > 0 then 1 else 0 end) as pay_6_subject_user,
sum(case when uid is not null and refund > 500 then 1 else 0 end) as refund_user
from udd
group by qici,channel_map_1,qudao,grade_0,zhuguan,name
)
,normal_bb as (
select qici,channel_map_1,channel_map_2,grade_1,virtual_direct_leader_email_name,employee_email_name,sum(v_lead) as v_lead
from(
select distinct f.*
,f.derived_qici as qici
,case
    WHEN f.lead_model_type = 0 AND (LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙sec后转-%' OR LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙sec-sec后转-%') THEN 'SEC后转'
    WHEN f.lead_model_type = 0 AND (LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙私域-表单本地化-%' OR LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙私域-表单本地化') THEN '私域'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙私域-一元表单-%' THEN '私域'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙付费-江苏直播间-%' THEN '付费'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%app%' THEN 'APP'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙付费-山东直播间-%' THEN '付费'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙本地化-安徽app-%' THEN 'APP'
    WHEN (f.rule_name LIKE '%SEC内部未加好友%' OR f.rule_name LIKE '%SEC内部复用%') THEN '公海'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙公海-0元信息流-%' THEN '公海'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙公海-顾问未加好友-%' THEN '公海'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙本地化-河南未加好友-%' THEN 'APP'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙本地化-河南私域-%' THEN 'APP'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙本地化-河南app-%' THEN 'APP'
    WHEN f.rule_name LIKE '%青橙私域-表单浙江-%' OR f.rule_name = '表单浙江' THEN '私域'
    WHEN f.rule_name LIKE '%青橙私域-表单江苏-%' OR f.rule_name = '表单江苏' THEN '私域'
    WHEN f.rule_name LIKE '%私域裂变%' THEN '私域'
    WHEN f.rule_name LIKE '%公域自然流%' THEN '公域'
    WHEN f.rule_name LIKE '%公域-自然流%' THEN '公域'
    WHEN f.rule_name LIKE '%内部图书%' THEN '图书'
    WHEN f.rule_name LIKE '%SEC内部未加好友%' THEN '公海'
when (
    replace(coalesce(f.rule_name, ''), ' ', '') like '%青橙IP-招生退费-春春%'
    or replace(coalesce(f.rule_name, ''), ' ', '') like '%青橙IP-招生退费-朱博士%'
    or replace(coalesce(f.rule_name, ''), ' ', '') like '%青橙IP-招生退费-郭艺%'
) then 'IP退费'
when f.rule_name like '%抖音正价退费%' then '抖音复用'
when (f.rule_name like '%赠失-星义%'
  or f.rule_name like '%赠失-朱博士%'
  or f.rule_name like '%赠失-春春%'
  or f.rule_name like '%赠失-郭艺%'
  or f.rule_name like '%赠失-亚飞%'
  or f.rule_name like '%青橙IP%') then concat('IP', chr(36192), chr(35838), chr(22833), chr(36133))
when (f.rule_name like '%私域本地化%'
  or f.rule_name like '%河南本地化%'
  or f.rule_name like '%青橙本地化%') then 'APP'
when (f.rule_name like '%私域会话%'
  or f.rule_name like '%私域表单%'
  or f.rule_name like '%私域品效%'
  or f.rule_name like '%私域图书%') then '私域'
when (f.rule_name like '%公域学霸%'
  or f.rule_name like '%青橙公域%') then '公域'
when (f.rule_name like '%武汉图书%'
  or f.rule_name like '%西安图书%') then '图书'
when f.rule_name like '%亚飞IP%' then '主讲IP'
when (f.rule_name like '%SEC未加好友%'
  or f.rule_name like '%SEC首期掉海%'
  or f.rule_name like '%SEC招生退费%'
  or f.rule_name like '%招生退费%') then '公海'
when (f.rule_name like '%顾问未加好友%'
  or f.rule_name like '%公海%') then '公海'
when f.rule_name like '%抖音私信%' then '抖音私信'
when (f.rule_name like '%进校9元%'
  or f.rule_name like '%进校%') then '进校9元'
else '未知'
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
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙公海-0元信息流-%' THEN '0元信息流'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙公海-顾问未加好友-%' THEN '顾问未加好友'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙本地化-河南未加好友-%' THEN '河南未加好友'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙本地化-河南私域-%' THEN '河南私域'
    WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%青橙本地化-河南app-%' THEN 'APP'
    WHEN f.rule_name LIKE '%青橙私域-表单浙江-%' OR f.rule_name = '表单浙江' THEN '表单浙江'
    WHEN f.rule_name LIKE '%青橙私域-表单江苏-%' OR f.rule_name = '表单江苏' THEN '表单江苏'
    WHEN f.rule_name LIKE '%私域裂变%' THEN '私域裂变'
    WHEN f.rule_name LIKE '%公域自然流%' THEN '公域自然流'
    WHEN f.rule_name LIKE '%公域-自然流%' THEN '公域自然流'
    WHEN f.rule_name LIKE '%内部图书%' THEN '内部图书'
    WHEN f.rule_name LIKE '%SEC内部未加好友%' THEN 'SEC内部复用'
when replace(coalesce(f.rule_name, ''), ' ', '') like '%青橙IP-招生退费-春春%' then '春春'
when replace(coalesce(f.rule_name, ''), ' ', '') like '%青橙IP-招生退费-朱博士%' then '朱博士'
when replace(coalesce(f.rule_name, ''), ' ', '') like '%青橙IP-招生退费-郭艺%' then '郭艺'
when f.rule_name like '%抖音正价退费%' then '抖音正价退费'
when f.rule_name like '%赠失-星义%' then '星义IP'
when f.rule_name like '%赠失-朱博士%' then '朱博士IP'
when f.rule_name like '%赠失-春春%' then '春春IP'
when f.rule_name like '%赠失-郭艺%' then '郭艺IP'
when f.rule_name like '%赠失-亚飞%' then '亚飞IP'
when f.rule_name like '%青橙IP%' then '亚飞IP'
when f.rule_name like '%私域会话%' then '私域会话'
when f.rule_name like '%私域表单%' then '私域表单'
when f.rule_name like '%私域图书%' then '私域图书'
when f.rule_name like '%私域品效%' then '私域品效'
when f.rule_name like '%私域本地化%' then '河南私域'
WHEN LOWER(REPLACE(COALESCE(f.rule_name, ''), ' ', '')) LIKE '%河南本地化%' THEN '河南'
    when (f.rule_name like '%河南本地化%'
  or f.rule_name like '%青橙本地化%') then 'APP'
when f.rule_name like '%亚飞IP%' then '亚飞IP'
when f.rule_name like '%SEC未加好友%' then 'SEC未加好友'
when f.rule_name like '%SEC首期掉海%' then 'SEC首期掉海'
when (f.rule_name like '%SEC招生退费%'
  or f.rule_name like '%招生退费%') then 'SEC招生退费'
when (f.rule_name like '%顾问未加好友%'
  or f.rule_name like '%公海%') then '顾问未加好友'
when f.rule_name like '%武汉图书%' then '武汉图书'
when f.rule_name like '%西安图书%' then '西安图书'
when (f.rule_name like '%公域学霸%'
  or f.rule_name like '%青橙公域%') then '公域学霸'
when f.rule_name like '%抖音私信%' then '抖音私信'
when (f.rule_name like '%进校9元%'
  or f.rule_name like '%进校%') then '进校9元'
else '未知'
end as channel_map_2
,case
when f.rule_name like '%高一%' then '高一'
when f.rule_name like '%高二%' then '高二'
when f.rule_name like '%高三%' then '高三'
when f.rule_name like '%初一%' then '初一'
when f.rule_name like '%初二%' then '初二'
when f.rule_name like '%初三%' then '初三'
else f.lead_purchase_intention_level2_category_name end as grade_1
,case when coalesce(try_cast(f.valid_lead_count as bigint), 0) = 1 then 1 else 0 end as v_lead
from (
    select
        f.*,
        concat(cast(date_format(date_trunc('week', date_parse(replace(concat(group_period_year, group_period_term), '期', ''), '%Y%m%d')) + interval '4' day, '%Y%m%d') as varchar), '期') as derived_qici
    from bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df f
    left join douyin_refund_transfer t
      on cast(f.lead_id as bigint) = t.transfer_lead_id
    where f.dt=format_datetime(NOW()-interval '2' hour,'YYYYMMdd') and f.hour=format_datetime(NOW()-interval '2' hour,'HH')
    and f.section_assign_employee_first_level_department_name = 'H业务线'
    and f.section_assign_employee_second_level_department_name = '青橙项目部'
    and f.period_mapping_first_level_department_name = 'H业务线'
      AND f.period_mapping_second_level_department_name IN ('精品班学部', '菁英班学部', '市场部', '青橙项目部', '一对一学部', '清北班学部', '本地化大班学部', '语言一对一学部')
    and coalesce(try_cast(f.valid_lead_count as bigint), 0) = 1
    and t.transfer_lead_id is null
) f )
where qici >= '20260925期'
group by qici,channel_map_1,channel_map_2,grade_1,virtual_direct_leader_email_name,employee_email_name)
,prelead_bb as (
select
    p.qici,
    case
        when p.prelead_rule_name like '%抖音正价退费%' then '抖音复用'
        else '未知'
    end as channel_map_1,
    case
        when p.prelead_rule_name like '%抖音正价退费%' then '抖音正价退费'
        else '未知'
    end as channel_map_2,
    p.grade_1,
    p.virtual_direct_leader_email_name,
    p.employee_email_name,
    count(*) as v_lead
from douyin_refund_prelead p
where p.qici >= '20260925期'
group by
    p.qici,
    case
        when p.prelead_rule_name like '%抖音正价退费%' then '抖音复用'
        else '未知'
    end,
    case
        when p.prelead_rule_name like '%抖音正价退费%' then '抖音正价退费'
        else '未知'
    end,
    p.grade_1,
    p.virtual_direct_leader_email_name,
    p.employee_email_name
)
,bb as (
select
    qici,
    channel_map_1,
    channel_map_2,
    grade_1,
    virtual_direct_leader_email_name,
    employee_email_name,
    sum(v_lead) as v_lead
from (
    select
        qici,
        channel_map_1,
        channel_map_2,
        grade_1,
        virtual_direct_leader_email_name,
        employee_email_name,
        v_lead
    from normal_bb
    union all
    select
        qici,
        channel_map_1,
        channel_map_2,
        grade_1,
        virtual_direct_leader_email_name,
        employee_email_name,
        v_lead
    from prelead_bb
) lead_union
group by
    qici,
    channel_map_1,
    channel_map_2,
    grade_1,
    virtual_direct_leader_email_name,
    employee_email_name
)
,mm as (select
coalesce(bb1.qici, ud.qici) as qici,
coalesce(bb1.channel_map_1, ud.channel_map_1, '未知') as channel_1,
coalesce(bb1.channel_map_2, ud.qudao, '未知') as channel_map_2,
coalesce(bb1.grade_1, ud.grade_0, '未知') as grade_1,
coalesce(bb1.employee_email_name, ud.name) as employee_email_name,
coalesce(bb1.v_lead, 0) as v_lead,
coalesce(bb1.virtual_direct_leader_email_name, ud.zhuguan) as virtual_direct_leader_email_name,
coalesce(ud.pay_user, 0) as pay_user,
coalesce(ud.pay_sub, 0) as pay_sub,
coalesce(ud.p_pay_sub, 0) as p_pay_sub,
coalesce(ud.income, 0) as income,
coalesce(ud.refund, 0) as refund,
coalesce(ud.promit, 0) as promit,
coalesce(ud.p_income, 0) as p_income,
coalesce(ud.p_refund, 0) as p_refund,

coalesce(ud.income_1_subject_gmv, 0) as income_1_subject_gmv,
coalesce(ud.refund_1_subject_gmv, 0) as refund_1_subject_gmv,
coalesce(ud.income_2_subject_gmv, 0) as income_2_subject_gmv,
coalesce(ud.refund_2_subject_gmv, 0) as refund_2_subject_gmv,
coalesce(ud.income_3_subject_gmv, 0) as income_3_subject_gmv,
coalesce(ud.refund_3_subject_gmv, 0) as refund_3_subject_gmv,
coalesce(ud.income_4_subject_gmv, 0) as income_4_subject_gmv,
coalesce(ud.refund_4_subject_gmv, 0) as refund_4_subject_gmv,
coalesce(ud.income_5_subject_gmv, 0) as income_5_subject_gmv,
coalesce(ud.refund_5_subject_gmv, 0) as refund_5_subject_gmv,
coalesce(ud.income_6_subject_gmv, 0) as income_6_subject_gmv,
coalesce(ud.refund_6_subject_gmv, 0) as refund_6_subject_gmv,
coalesce(ud.refund_1_subject_user, 0) as refund_1_subject_user,
coalesce(ud.pay_1_subject_user, 0) as pay_1_subject_user,
coalesce(ud.refund_2_subject_user, 0) as refund_2_subject_user,
coalesce(ud.pay_2_subject_user, 0) as pay_2_subject_user,
coalesce(ud.refund_3_subject_user, 0) as refund_3_subject_user,
coalesce(ud.pay_3_subject_user, 0) as pay_3_subject_user,
coalesce(ud.refund_4_subject_user, 0) as refund_4_subject_user,
coalesce(ud.pay_4_subject_user, 0) as pay_4_subject_user,
coalesce(ud.refund_5_subject_user, 0) as refund_5_subject_user,
coalesce(ud.pay_5_subject_user, 0) as pay_5_subject_user,
coalesce(ud.refund_6_subject_user, 0) as refund_6_subject_user,
coalesce(ud.pay_6_subject_user, 0) as pay_6_subject_user,
coalesce(ud.refund_user, 0) as refund_user
from bb bb1
full outer join ud
    on ud.name = bb1.employee_email_name
   and ud.qici = bb1.qici
   and ud.channel_map_1 = bb1.channel_map_1
   and ud.qudao = bb1.channel_map_2
   and ud.grade_0 = bb1.grade_1
   and ud.zhuguan = bb1.virtual_direct_leader_email_name
)
,c as (
    select
        mm.*,
        jg.xuebu as dept_2,
        jg.leader_employee_email_name as xiaozu,
        jg.dazu,
        jg.jingli
    from mm
    left join (
        select distinct qici, employee_email_name, xuebu, leader_employee_email_name, dazu, jingli
        from temp_table.lvshuai01_qing_team_jg
    ) jg on mm.employee_email_name = jg.employee_email_name and mm.qici = jg.qici
)
select
    c.qici,
    coalesce(c.dept_2, '-') as dept_2,
    coalesce(c.xiaozu, '-') as xiaozu,
    coalesce(c.dazu, '-') as dazu,
    coalesce(c.jingli, '-') as jingli,
    coalesce(c.channel_1, '未知') as channel_1,
    coalesce(c.channel_map_2, '未知') as channel_map_2,
    coalesce(c.grade_1, '未知') as grade_1,
    coalesce(c.employee_email_name, '-') as employee_email_name,
    coalesce(c.virtual_direct_leader_email_name, '-') as virtual_direct_leader_email_name,
    c.qici as filter_qici,
    coalesce(c.xiaozu, '-') as filter_xiaozu,
    coalesce(c.dazu, '-') as filter_dazu,
    coalesce(c.channel_1, '未知') as filter_channel_1,
    coalesce(c.channel_map_2, '未知') as filter_channel_2,
    coalesce(c.v_lead, 0) as lead_count,
    coalesce(c.income, 0) as income_gmv,
    coalesce(c.refund, 0) as refund_amount,
    coalesce(c.refund_user, 0) as refund_headcount,
    coalesce(c.pay_user, 0) as pay_headcount,
    coalesce(c.promit, 0) as net_income,
    coalesce(c.p_income, 0) as current_period_income,
    coalesce(c.pay_sub, 0) as pay_sub,
    coalesce(c.p_pay_sub, 0) as p_pay_sub,
    coalesce(c.refund_1_subject_gmv, 0) as refund_1_subject_gmv,
    coalesce(c.income_1_subject_gmv, 0) as income_1_subject_gmv,
    coalesce(c.refund_2_subject_gmv, 0) as refund_2_subject_gmv,
    coalesce(c.income_2_subject_gmv, 0) as income_2_subject_gmv,
    coalesce(c.refund_3_subject_gmv, 0) as refund_3_subject_gmv,
    coalesce(c.income_3_subject_gmv, 0) as income_3_subject_gmv,
    coalesce(c.refund_4_subject_gmv, 0) as refund_4_subject_gmv,
    coalesce(c.income_4_subject_gmv, 0) as income_4_subject_gmv,
    coalesce(c.refund_5_subject_gmv, 0) as refund_5_subject_gmv,
    coalesce(c.income_5_subject_gmv, 0) as income_5_subject_gmv,
    coalesce(c.refund_6_subject_gmv, 0) as refund_6_subject_gmv,
    coalesce(c.income_6_subject_gmv, 0) as income_6_subject_gmv,
    coalesce(c.p_refund, 0) as current_period_refund_amount,
    coalesce(c.refund_1_subject_user, 0) as refund_1_subject_user,
    coalesce(c.pay_1_subject_user, 0) as pay_1_subject_user,
    coalesce(c.refund_2_subject_user, 0) as refund_2_subject_user,
    coalesce(c.pay_2_subject_user, 0) as pay_2_subject_user,
    coalesce(c.refund_3_subject_user, 0) as refund_3_subject_user,
    coalesce(c.pay_3_subject_user, 0) as pay_3_subject_user,
    coalesce(c.refund_4_subject_user, 0) as refund_4_subject_user,
    coalesce(c.pay_4_subject_user, 0) as pay_4_subject_user,
    coalesce(c.refund_5_subject_user, 0) as refund_5_subject_user,
    coalesce(c.pay_5_subject_user, 0) as pay_5_subject_user,
    coalesce(c.refund_6_subject_user, 0) as refund_6_subject_user,
    coalesce(c.pay_6_subject_user, 0) as pay_6_subject_user
from c
where c.qici >= '20260925期'
order by c.qici, c.channel_1, c.channel_map_2, c.grade_1, c.employee_email_name
