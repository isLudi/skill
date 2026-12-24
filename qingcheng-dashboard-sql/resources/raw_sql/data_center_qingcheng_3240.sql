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
        gmv.order_number,
        coalesce(gmv.refund_amount / 100, 0) as refund_amount,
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
        t.order_number,
        ld.channel_map_1,
        ld.rule_name0,
        ld.grade_0,
        t.refund_amount,
        t.service_transfer_in_amount_yuan,
        t.service_transfer_out_amount_yuan
    from service_txns t
    left join lead_map ld
      on t.lead_id = ld.lead_id
     and ld.employee_email_name = t.performance_employee_email_name
    -- 历史正退费仍供补格标签取值。金额汇总另外收紧到有效交易期。
    where t.qici >= '20260501期'
)
,service_gmv as (
    select
        dd.qici,
        dd.channel_map_1,
        dd.rule_name0 as qudao,
        dd.grade_0 as grade_0,
        dd.performance_employee_email_name as name,
        -- 原 UNION 另一支的 user_id 为 BIGINT。保留共同类型的推导。
        coalesce(dd.original_order_user_number, cast(null as bigint)) as uid,
        dd.order_number,
        -- 保持原 UNION ALL 合并零退款补收支路后的金额类型。
        cast(case
            when dd.service_transfer_in_amount_yuan > 0 or dd.service_transfer_out_amount_yuan > 0 then 0
            else dd.refund_amount
        end as double) as refund_amount
    from dd
)
,positive_refund as (
    select *
    from service_gmv
    where refund_amount > 0
)
,gmv_order as (
select
    qici,
    coalesce(channel_map_1, '未知') as channel_1,
    coalesce(qudao, '未知') as channel_map_2,
    coalesce(grade_0, '未知') as grade_list,
    name,
    cast(uid as varchar) as uid,
    order_number,
    sum(refund_amount) as order_refund_amount
from positive_refund
where qici >= '20260925期'
group by qici, coalesce(channel_map_1, '未知'), coalesce(qudao, '未知'), coalesce(grade_0, '未知'), name, cast(uid as varchar), order_number
)
,refund_reason_txn as (
    select
        r.order_number,
        coalesce(nullif(trim(r.refund_reason), ''), '未获取到退费原因') as refund_reason,
        cast(abs(coalesce(r.refund_amount, 0)) as double) / 100.0 as reason_source_amount,
        r.order_number is not null as has_reason_row
    from (select distinct order_number from positive_refund) s
    left join (
        select order_number, refund_reason, refund_amount
        from finance_dw.dwd_finance_order_refund_df
        where dt = format_datetime(now() - interval '24' hour, 'YYYYMMdd')
          and refund_type = 1
    ) r on r.order_number = s.order_number
)
,refund_reason_by_order as (
select order_number, refund_reason, sum(reason_source_amount) as reason_source_amount
from refund_reason_txn
where has_reason_row
group by order_number, refund_reason
)
,refund_reason_order_total as (
select order_number, sum(reason_source_amount) as reason_source_total, count(*) as reason_count
from refund_reason_by_order
group by order_number
)
,order_reason_alloc as (
select
    go.qici, go.channel_1, go.channel_map_2, go.grade_list, go.name, go.uid, go.order_number,
    coalesce(rr.refund_reason, '未获取到退费原因') as refund_reason,
    case
        when rt.reason_source_total > 0 then go.order_refund_amount * rr.reason_source_amount / rt.reason_source_total
        when rt.reason_count > 0 then go.order_refund_amount / rt.reason_count
        else go.order_refund_amount
    end as refund_amount
from gmv_order go
left join refund_reason_by_order rr on go.order_number = rr.order_number
left join refund_reason_order_total rt on go.order_number = rt.order_number
)
,user_reason_detail as (
select
    qici, channel_1, channel_map_2, grade_list, name, uid, refund_reason,
    sum(refund_amount) as refund_amount
from order_reason_alloc
group by qici, channel_1, channel_map_2, grade_list, name, uid, refund_reason
)
,user_reason_with_total as (
select ur.*,
    sum(ur.refund_amount) over (
        partition by ur.qici, ur.channel_1, ur.channel_map_2, ur.grade_list, ur.name, ur.uid
    ) as user_total_refund_amount
from user_reason_detail ur
)
,reason_detail_with_org as (
select
    ur.qici, ur.name, ur.channel_1, ur.channel_map_2,
    coalesce(jg.xuebu, '-') as dept_2,
    coalesce(jg.dazu, '-') as dazu,
    coalesce(jg.leader_employee_email_name, '-') as xiaozu,
    coalesce(jg.jingli, '-') as jingli,
    ur.grade_list, ur.uid,
    case when ur.user_total_refund_amount > 500 and ur.uid is not null then concat(
        ur.qici, '|', ur.channel_1, '|', ur.channel_map_2, '|', ur.grade_list, '|', ur.name, '|', ur.uid
    ) else null end as refund_head_key,
    ur.refund_reason, ur.refund_amount, ur.user_total_refund_amount
from user_reason_with_total ur
left join (
    select distinct qici, employee_email_name, xuebu, dazu, leader_employee_email_name, jingli
    from temp_table.lvshuai01_qing_team_jg
) jg
  on ur.qici = jg.qici
 and ur.name = jg.employee_email_name
)
,refund_reason_dim as (
-- 历史订单仅用于补格原因。无原因订单仍贡献兜底标签。
select distinct refund_reason
from refund_reason_txn
)
,filter_group as (
select
    qici, name, channel_1, channel_map_2, dept_2, dazu, xiaozu, jingli, grade_list,
    sum(refund_amount) as total_refund_amount,
    count(distinct refund_head_key) as total_refund_headcount
from reason_detail_with_org
where refund_amount > 0
group by qici, name, channel_1, channel_map_2, dept_2, dazu, xiaozu, jingli, grade_list
)
,reason_metric as (
select
    qici, name, channel_1, channel_map_2, dept_2, dazu, xiaozu, jingli, grade_list, refund_reason,
    sum(refund_amount) as refund_amount,
    count(distinct refund_head_key) as refund_headcount
from reason_detail_with_org
where refund_amount > 0
group by qici, name, channel_1, channel_map_2, dept_2, dazu, xiaozu, jingli, grade_list, refund_reason
)
,reason_result as (
select
    fg.qici, fg.name, fg.channel_1, fg.channel_map_2, fg.dept_2, fg.dazu, fg.xiaozu, fg.jingli,
    fg.grade_list, rd.refund_reason,
    coalesce(rm.refund_amount, cast(0 as double)) as refund_amount,
    fg.total_refund_amount,
    coalesce(rm.refund_headcount, cast(0 as bigint)) as refund_headcount,
    fg.total_refund_headcount
from filter_group fg
cross join refund_reason_dim rd
left join reason_metric rm
    on rm.qici = fg.qici
   and rm.name is not distinct from fg.name
   and rm.channel_1 = fg.channel_1
   and rm.channel_map_2 = fg.channel_map_2
   and rm.dept_2 = fg.dept_2
   and rm.dazu = fg.dazu
   and rm.xiaozu = fg.xiaozu
   and rm.jingli = fg.jingli
   and rm.grade_list = fg.grade_list
   and rm.refund_reason = rd.refund_reason
)
select
    qici, name, channel_1, channel_map_2, dept_2, dazu, xiaozu, jingli,
    grade_list, refund_reason, refund_amount, refund_headcount,
    total_refund_amount, total_refund_headcount
from reason_result
order by qici, channel_1, channel_map_2, dept_2, dazu, xiaozu, jingli, grade_list, name, refund_reason
