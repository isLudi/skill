WITH
data_pre as (
    select distinct
        coalesce(
            case
                when cast(date_parse(replace(concat(t1.group_period_year, t1.group_period_term), '期', ''), '%Y%m%d') as date) between date '2026-07-14' and date '2026-07-19' then '20260716期'
                when cast(date_parse(replace(concat(t1.group_period_year, t1.group_period_term), '期', ''), '%Y%m%d') as date) between date '2026-07-20' and date '2026-07-25' then '20260722期'
                when cast(date_parse(replace(concat(t1.group_period_year, t1.group_period_term), '期', ''), '%Y%m%d') as date) between date '2026-07-26' and date '2026-07-31' then '20260728期'
                when cast(date_parse(replace(concat(t1.group_period_year, t1.group_period_term), '期', ''), '%Y%m%d') as date) between date '2026-08-01' and date '2026-08-06' then '20260803期'
                when cast(date_parse(replace(concat(t1.group_period_year, t1.group_period_term), '期', ''), '%Y%m%d') as date) between date '2026-08-07' and date '2026-08-12' then '20260808期'
                when cast(date_parse(replace(concat(t1.group_period_year, t1.group_period_term), '期', ''), '%Y%m%d') as date) between date '2026-08-13' and date '2026-08-18' then '20260815期'
                else null
                end,
            concat(
                date_format(
                    date_trunc('week', date_parse(replace(concat(t1.group_period_year, t1.group_period_term), '期', ''), '%Y%m%d')) + interval '4' day,
                    '%Y%m%d'
                ),
                '期'
            )
        ) as period_name,
        t1.virtual_third_department_name as depart_1,
        t1.virtual_fourth_department_name as depart,
        t1.virtual_leader_email_name as jingli,
        t1.virtual_direct_leader_email_name as zhuguan,
        t1.employee_email_name,
        t1.employee_email_prefix,
        t1.rule_name,
        t1.lead_id,
        t1.user_id,
        t1.flow_pool_name,
        t1.third_department_name,
        t1.sku_id_name,
        t1.ad_account_name,
        t1.source_manager_name,
        t1.channel_name_1,
        t1.channel_name_2,
        t1.channel_name_3,
        t1.virtual_second_department_name,
        t1.virtual_fourth_department_name,
        t1.virtual_fifth_department_name,
        t1.put_plan_name,
        t1.channel_provider_name,
        t1.channel_second_provider_name,
        t1.page_id_name,
        t1.source_put_plan_name,
        t1.first_department_name,
        t1.second_department_name,
        t1.lead_purchase_intention_name,
        t1.lead_purchase_intention_level1_category_name,
        t1.lead_purchase_intention_level2_category_name,
        t1.flow_original_order_activity_price,
        t1.flow_order_price,
        t1.flow_orders_income_amount,
        t1.get_customer_way_name,
        t1.trace_type_name,
  t1.lead_create_time,
case 
    when rule_name like '%高一%' then '高一'
    when rule_name like '%高二%' then '高二'
    when rule_name like '%高三%' then '高三'
    when rule_name like '%初二%' then '初二'
    when rule_name like '%初三%' then '初三'
    when rule_name like '%初一%' then '初一'
    else coalesce(
        nullif(trim(cast(lead_purchase_intention_level2_category_name as varchar)), ''),
        nullif(trim(cast(t1.stats_grade_name as varchar)), '')
    )
end as grade_1,
        coalesce(t1.lead_count, 0) as lead_count,
        coalesce(t1.valid_lead_count, 0) as valid_lead_count,
        coalesce(t1.conversion_lead_count, 0) as conversion_lead_count,
        coalesce(t1.subject_count, 0) as subject_count,
        coalesce(t1.same_lead_period_subject_count, 0) as same_lead_period_subject_count,
        coalesce(t1.lb_subject_count, 0) as lb_subject_count,
        coalesce(t1.same_lead_period_lb_subject_count, 0) as same_lead_period_lb_subject_count,
        coalesce(t1.order_count, 0) as order_count,
        coalesce(t1.income_amount, 0) as income_amount,
        coalesce(t1.in_pay_period_refund_amount, 0) as in_pay_period_refund_amount,
        coalesce(t1.non_pay_period_refund_amount, 0) as non_pay_period_refund_amount,
        coalesce(t1.jp_cross_department_refund_amount, 0) as jp_cross_department_refund_amount,
        coalesce(t1.same_lead_period_order_count, 0) as same_lead_period_order_count,
        coalesce(t1.same_lead_period_conversion_lead_count, 0) as same_lead_period_conversion_lead_count,
        coalesce(t1.same_lead_period_income_amount, 0) as same_lead_period_income_amount,
        coalesce(t1.same_lead_period_refund_amount, 0) as same_lead_period_refund_amount,

        date_diff('hour', cast(t1.section_assign_time as timestamp), cast(t1.first_call_time as timestamp)) as first_call_time_diff_hour,
        coalesce(case when t1.valid_lead_count = 1 then t1.friend_lead_count else 0 end, 0) as is_friend_lead,
        coalesce(case when t.jieduan in ('深沟','已双沟') then 1 else 0 end, 0) as is_shengou,
        coalesce(case
            when cast(t.sale_flow_stage_sequence as varchar) in ('470', '700', '850', '950', '955', '1050')
            then 1 else 0
        end, 0) as is_shuanggou,
        coalesce(case
            when cast(t.sale_flow_stage_sequence as varchar) in ('450', '470', '700', '850', '950', '955', '1050')
            then 1 else 0
        end, 0) as has_reached_shengou,
        coalesce(case
            when cast(t.sale_flow_stage_sequence as varchar) in ('470', '700', '850', '950', '955', '1050')
            then 1 else 0
        end, 0) as has_reached_shuanggou,
        coalesce(case
            when cast(t.sale_flow_stage_sequence as varchar) in ('450', '470', '700', '850', '950', '955', '1050')
             and t1.conversion_lead_count = 1
            then 1 else 0
        end, 0) as sg_payers,
        coalesce(case
            when cast(t.sale_flow_stage_sequence as varchar) in ('470', '700', '850', '950', '955', '1050')
             and t1.conversion_lead_count = 1
            then 1 else 0
        end, 0) as ssg_payers,
        coalesce(case when t1.intention_level in ('A', 'B') and t.jieduan in ('深沟','已双沟') then 1 else 0 end, 0) as AB_intention_level,
        coalesce(case when t1.intention_level in ('A', 'B') and t1.conversion_lead_count = 1 then 1 else 0 end, 0) as AB_zhuanhua,
        case
            when upper(trim(cast(t1.intention_level as varchar))) in ('A', 'B') then 1
            else 0
        end as consultant_ab_flag,
        case
            when trim(cast(t1.crm_intention_level as varchar)) in ('1', '2') then 1
            else 0
        end as system_ab_flag
    from bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df t1
    left join (
        select
            user_number,
            sale_flow_stage_sequence,
            sale_flow_stage_name_1,
            jieduan_1 as jieduan
        from (
            select
                user_number,
                sale_flow_stage_sequence,
                case
                    when sale_flow_stage_sequence = '450' then '深沟'
                    when sale_flow_stage_sequence = '470' then '已双沟'
                    else '其他'
                end as jieduan_1,
                case
                    when sale_flow_stage_sequence = '50' then '新线索'
                    when sale_flow_stage_sequence = '60' then '待跟进'
                    when sale_flow_stage_sequence = '70' then '已接收'
                    when sale_flow_stage_sequence = '100' then '未接通'
                    when sale_flow_stage_sequence = '150' then '已建联'
                    when sale_flow_stage_sequence = '200' then '首call'
                    when sale_flow_stage_sequence = '250' then '商机'
                    when sale_flow_stage_sequence = '300' then '学情沟通'
                    when sale_flow_stage_sequence = '350' then '浅沟'
                    when sale_flow_stage_sequence = '400' then '已约课'
                    when sale_flow_stage_sequence = '450' then '深沟'
                    when sale_flow_stage_sequence = '470' then '已双沟'
                    else '未知状态'
                end as sale_flow_stage_name_1,
                row_number() over (partition by user_number order by private_sea_update_time desc) as rn
            from service_dw.dwd_crm_assign_private_detail_hf
            where dt = format_datetime(now() - interval '2' hour, 'YYYYMMdd')
              and hour = format_datetime(now() - interval '3' hour, 'HH')
              and assign_employee_first_level_department_name = 'H业务线'
              and assign_employee_second_level_department_name = '市场部'
              and assign_employee_third_level_department_name = '市场顾问部'
        ) x
        where rn = 1
    ) t on t1.user_id = t.user_number
    where t1.dt = format_datetime(now() - interval '2' hour, 'YYYYMMdd')
      and t1.hour = format_datetime(now() - interval '3' hour, 'HH')
      and t1.section_assign_employee_first_level_department_name = 'H业务线'
      and t1.section_assign_employee_second_level_department_name = '市场部'
      and t1.section_assign_employee_third_level_department_name = '市场顾问部'
      and t1.period_mapping_first_level_department_name = 'H业务线'
      and t1.period_mapping_second_level_department_name IN ('精品班学部', '市场部', '菁英班学部', '本地化大班学部', '一对一学部') 

),
data as (
    select
        period_name,
        depart_1,
        depart,
        jingli,
        zhuguan,
        employee_email_name,
        employee_email_prefix,
        rule_name,
        lead_id,
        user_id,
  case



when get_customer_way_name in ('平台自播') and flow_pool_name in ('赢战广东中考','高途专版图书','状元帮教辅','高途专版视频书','本地化专版图书','广东专版图书') then '广东图书'







when get_customer_way_name in ('平台自播') and flow_pool_name in ('途铭文化专版图书','途铭文化','博慧星辰文化图书','启迪蔚来','智慧航迹图书','高途浙江初中','高途浙江高中','高途浙江新高一','浙江专版图书教辅') then '浙江图书'







when get_customer_way_name in ('平台自播') and flow_pool_name in ('沪上名校','沪上领航社','简学文化','魔都校友助学馆','沪上领航高中','沪上领航初中') then '上海图书'







when get_customer_way_name in ('平台自播') and flow_pool_name in ('高途江苏中考','高途赢战中考') then '江苏图书'







when flow_pool_name='领跑新高中北京专版' then '菁英直播北京'



when flow_pool_name='高阶教辅资料 星真欣小诗' then '菁英直播山东'



when second_department_name='菁英班学部' and channel_name_1='短直电商' then '菁英自然流'
--定制学



when flow_pool_name in ('定制学系统（启迪蔚来）','积微-定制学系统','京赋-星义老师数理化打卡系统','定制学系统-智能分析','定制学系统-数理化','乐学帮-赵老师定制学系统','高途《基础2000题》','高途定制学','数理系统赵老师-启迪') then '物理系统'



when flow_pool_name='抖音平台自然流' and (sku_id_name like '%数理系统%' or sku_id_name like '%定制学系统%') then '物理系统'
--市场部



when source_put_plan_name='H-市场部-广点通-高中全科-企微' then '信息流加好友'



when flow_pool_name='电商退款用户池' and rule_name like '%赠失%' and rule_name like '%朱博士%' then '赠课失败-朱汉祺'







when flow_pool_name='电商退款用户池' and rule_name like '%赠失%' and rule_name like '%春春%' then '赠课失败-陈瑞春'







when flow_pool_name='电商退款用户池' and rule_name like '%赠失%' and rule_name like '%亚飞%' then '赠课失败-孟亚飞'







when flow_pool_name='电商退款用户池' and rule_name like '%赠失%' and rule_name like '%星义%' then '赠课失败-赵星义'







when flow_pool_name='电商退款用户池' and rule_name like '%赠失%' and rule_name like '%郭艺%' then '赠课失败-郭艺'







when second_department_name='本地化大班学部' or source_manager_name in ('鲍大海','杨文卓','喻新桥') then '本地化市场流量'







when third_department_name in ('中价产品项目部','新媒体内容运营部') and rule_name like '%曹忆%' then '曹忆'







when rule_name like '%语数英%' and third_department_name = '新媒体内容运营部' then '语数英'







when third_department_name = '直播部' and sku_id_name like '%山东专版%' then '北京直播山东'







when third_department_name = '直播部' and sku_id_name like '%河南专版%' then '北京直播河南'







WHEN third_department_name = '直播部' AND sku_id_name LIKE '%山西专版%' THEN '北京直播山西'

WHEN third_department_name = '直播部' AND (sku_id_name LIKE '%陕西专版%' OR sku_id_name LIKE '%陕西本地化%') THEN '北京直播陕西'

when third_department_name = '直播部' and sku_id_name like '%浙江首考%' then '浙江首考'





when third_department_name = '直播部' and sku_id_name like '%广东专版%' then '广东本地化'





when second_department_name = '市场二部' AND (put_plan_name LIKE '%汤雪健%' OR put_plan_name LIKE '%汤老师%') then '市场二部-汤雪健'
  




when sku_id_name like '%江苏%' and third_department_name = '直播部'  then '北京直播江苏'







when third_department_name like '%锋途%' and channel_name_2 = '抖音' then '锋途KOC'







when third_department_name='线上商务部' and flow_pool_name like '%图书订单%' then '图书解密'







when put_plan_name like '%小红书打粉%' then 'EM-小红书合作'







WHEN source_manager_name = '张雷53' THEN '自孵化KOC-2组'

when third_department_name in ('投放部','线上商务部','小红书攻坚组') and channel_name_2 ='小红书' then '小红书-闯闯组'








when (third_department_name IN ('新媒体内容运营部') OR second_department_name IN ('新媒体内容部')) AND channel_name_2 = '小红书' then '小红书直投-绍孜组'








when page_id_name like '%0元领课%'  and third_department_name ='投放部'  then '信息流0元'







when page_id_name like '%周帅0元腾讯%'  and third_department_name ='投放部'  then '信息流0转低'







when page_id_name like '%信息流下引%'  and third_department_name ='私域运营部'  then '信息流0转低'







when sku_id_name like '%数理系统%' and third_department_name in ('快乐成长组','直播部','市场效能部','运营部') then '物理系统'







when trace_type_name like '%转介绍%' then '转介绍'







when ad_account_name in ('高途-高中-DYD搜索-QZ49','高途-高中-DYD搜索-XLHD49','高途-高中-DYD搜索-XLHD50','高途-高中-DYD搜索-QZ50') or ad_account_name like '%DYD1元搜索%' then '搜索1元'







when (flow_pool_name like '%江苏预习%' or  flow_pool_name like '%江苏专版预习%' or flow_pool_name like '%江苏百事%') and channel_name_2 ='抖音' then '西安直播江苏-抖音'







when flow_pool_name like '%自然流%' and rule_name like '%江苏%' and third_department_name='图书营销部' and channel_name_2 ='抖音' then '西安直播江苏-抖音'







when (flow_pool_name like '%江苏预习%' or  flow_pool_name like '%江苏专版预习%') and channel_name_2 ='视频号' then '西安直播江苏-视频号'







when flow_pool_name like '%退款%' and third_department_name ='图书营销部' then '西安直播-退款订单复用'







when flow_pool_name like '%自然流%' and rule_name like '%江苏%' and third_department_name='图书营销部' and channel_name_2 ='视频号' then '西安直播江苏-视频号'







when sku_id_name like '%2000题%' and third_department_name='图书营销部' then '西安直播2000题'







when sku_id_name like '%五年高考%' and third_department_name='图书营销部' then '西安直播五年真题'







when (rule_name like '%北京图书%' or sku_id_name like '%北京专版%') and third_department_name='图书营销部' then '西安直播北京'







when sku_id_name like '%安徽%' and third_department_name='图书营销部' then '西安直播安徽'







when put_plan_name like '%全国教考%' and third_department_name='图书营销部' then '西安直播全国'







when flow_pool_name like '%自然流%' and rule_name like '%北京%' and third_department_name='图书营销部' then '西安直播北京'







when sku_id_name like '%2000题%' and third_department_name='直播部' then 'IP直播-2000题'







when flow_pool_name like '%星义大大%' or flow_pool_name like '%星义物理%' then '赵星义'







when (source_manager_name IN ('马思雨02', '袁银') AND rule_name LIKE '%集团%') AND NOT COALESCE(((third_department_name = '私域运营部' AND source_manager_name IN ('陈雷19', '崔慧敏01', '侯佳林01', '郑天琪02', '杨彬屹', '曹义鹏', '王硕阳', '于超研', '岳一帆02', '田起帆', '王绍阳', '肖佳兴', '姚佳03', '秦金萍', '李冞萤', '李靖伟02')) OR (flow_pool_name LIKE '%南通欣创%' OR flow_pool_name LIKE '%人人通科技%' OR flow_pool_name LIKE '%易而购%' OR flow_pool_name LIKE '%济南梦航%' OR flow_pool_name LIKE '%晨硕智学%' OR flow_pool_name LIKE '%兴尧文化%' OR flow_pool_name LIKE '%济南映像%' OR flow_pool_name LIKE '%山东简单%' OR flow_pool_name LIKE '%争鸣科技%') OR ((flow_pool_name LIKE '%家校共育%' OR flow_pool_name LIKE '%保持热爱%' OR flow_pool_name LIKE '%青松%' OR flow_pool_name LIKE '%悟之道%') AND put_plan_name NOT LIKE '%0元%') OR (source_manager_name = '李宁24' AND put_plan_name LIKE '%0转低%') OR (third_department_name = '私域运营部' AND flow_original_order_activity_price IN ('100.0', '900.0', '300.0')) OR (third_department_name = '私域运营部' AND flow_original_order_activity_price IN ('0.0') AND source_manager_name IN ('陈雷19', '崔慧敏01', '侯佳林01', '郑天琪02', '杨彬屹', '曹义鹏', '王硕阳', '于超研', '李靖伟02')) OR (flow_pool_name LIKE '公导私') OR (flow_pool_name LIKE '%0转低转正%' OR channel_name_2 = '产研测试')), FALSE)
then '集团私域'







when rule_name like '%途途私域%' or (rule_name like '%私域%' and first_department_name = 'TT') or rule_name like '%私域1元%' or (third_department_name='私域招生中心' and flow_pool_name like '%APP%') then '途途私域'







when third_department_name='图书营销部' and (sku_id_name like '%孟亚飞99%' or sku_id_name like '%亚飞%') and channel_name_2 = '百度' then '孟亚飞-2组-百度'







when third_department_name='图书营销部' and (sku_id_name like '%孟亚飞99%' or sku_id_name like '%亚飞%') and channel_name_2 = '抖音' then '孟亚飞-2组-抖音'







when third_department_name = '投放部' and (ad_account_name like '%周帅%') then '信息流-周帅'







when source_manager_name in ('韩正卿') then '抖音私信'







when channel_name_1='市场私域' and (put_plan_name like '%孟亚飞汇总%'  or rule_name like '%小红书自然流%') then '小红书自然流-绍孜组'








when channel_name_1='市场私域' and (virtual_fourth_department_name in ('郑州学习顾问二部','郑州学习顾问七部','郑州训练营') and (rule_name like '%表单%' or trace_type_name like '%引流课%')) then '市场私域低价单'








when third_department_name = '私域运营部' and source_manager_name in ('陈雷19','崔慧敏01','侯佳林01','郑天琪02','杨彬屹','曹义鹏','王硕阳','于超研','岳一帆02','田起帆','王绍阳','肖佳兴','姚佳03','秦金萍','李冞萤','李靖伟02') and (rule_name like '%koc自孵化下引%' or rule_name like '%koc下引%' or page_id_name like '%自营%') then '自孵化KOC下引'







when third_department_name = '私域运营部' and source_manager_name in ('陈雷19','崔慧敏01','侯佳林01','郑天琪02','杨彬屹','曹义鹏','王硕阳','于超研','岳一帆02','田起帆','王绍阳','肖佳兴','姚佳03','秦金萍','李冞萤','李靖伟02') then '进校私域合作'







when channel_name_1='市场私域' and (virtual_fourth_department_name in ('郑州学习顾问二部','郑州学习顾问七部','郑州训练营') or virtual_fifth_department_name in ('罗江博团队')) then '市场私域入群'







when third_department_name = '图书营销部' and (rule_name like '%点睛卷%' or sku_id_name like '%押题卷%')  then '押题卷'







when third_department_name = '投放部' and channel_name_2 = '小红书' and channel_name_1 <> '搜索营销' then '信息流-小红书'







when third_department_name = '线上商务部' and channel_name_2 = '小红书' then '小红书'







when (flow_pool_name like '%北大汤哥%' or flow_pool_name like '%海淀名师高阶%' or flow_pool_name like '%海淀高阶%' or flow_pool_name like '%高阶英语887%') and sku_id_name like '%小艺%'  then '郭艺'







when  third_department_name like '%私域%' and rule_name like '%私域%' and rule_name like '%图书%' then '市场私域图书'







when  third_department_name like '%私域%' and rule_name like '%公域自然流%' then '小红书自然流-绍孜组'







when  third_department_name like '%私域%' and rule_name like '%品效%'  then '市场私域品效'







when  third_department_name like '%私域%' and put_plan_name like '%会话%'  then '市场私域会话'







when  third_department_name like '%私域%' and rule_name like '%公域学霸%'  then '市场私域公域组'







when third_department_name in ('线上商务部') and source_manager_name in ('孙晗01','方俊结01','刘亦鹏02','何木玲','杨梓月','张可意03','任颖迪','曹蕊07','曲默晗') and flow_pool_name like '%退款%' then 'KOC-退款订单复用'







when third_department_name in ('直播部','新媒体内容运营部','市场一组','私域运营部') and flow_pool_name ='电商退款用户池'  then 'IP退款订单复用'







when third_department_name in ('直播部','新媒体内容运营部','市场一组','私域运营部') and put_plan_name like '%失败%' and flow_pool_name ='电商退款用户池'  then '赠课失败'







when third_department_name in ('直播部','新媒体内容运营部','市场一组')  and (flow_pool_name ='初阶化学规划' or flow_pool_name like '%启迪-初阶老师%')  then '曹忆'







when (third_department_name = '图书营销部' and sku_id_name like '%真题%') or (third_department_name='直播部' and sku_id_name like '%真题%') then '西安图书直播间-直播'







when (third_department_name = '图书营销部' and sku_id_name not like '%真题%') or (third_department_name='直播部' and sku_id_name  like '%秒懂%') or (third_department_name='直播部' and sku_id_name  like '%图书赠送%') then '西安图书直播间-挂链'







when third_department_name in ('直播部','新媒体内容运营部','市场一组') and (flow_pool_name like '%海淀高阶名师%' or flow_pool_name like '%海淀老师高阶%' or flow_pool_name like '%小艺%' or flow_pool_name like '%老蒋文化%') then '郭艺'







when third_department_name in ('直播部','新媒体内容运营部','市场一组') and flow_pool_name like '%电商退款%' and rule_name like '%郭艺99%' then '郭艺'







when put_plan_name like '%国培教育-0元%' or put_plan_name like '%易喆教育-0元%' or put_plan_name like '%钟情-0元%' or put_plan_name like '%中望达-0元%' or put_plan_name like '%晨硕-0元%' or put_plan_name like '%彩石-0元入群%'  then '创新商务入群'







when third_department_name='KOC孵化部' and flow_pool_name like '%电商退款%' and put_plan_name like '%失败%' then '自孵化KOC-赠课失败'







when third_department_name='KOC孵化部' and flow_pool_name like '%电商退款%' and put_plan_name like '%退%' then '自孵化KOC-退款订单复用'







when source_manager_name = '方俊结01' and put_plan_name like '%赠课后退款%' then 'KOC-赠课后退款'







when third_department_name = '直播部' and (sku_id_name like '%春春%' or sku_id_name like '%瑞春%' or rule_name like '%春春%' or rule_name like '%瑞春%') and channel_name_2='百度' then '陈瑞春-百度'







when third_department_name = '直播部' and (sku_id_name like '%春春%' or sku_id_name like '%瑞春%' or rule_name like '%春春%' or rule_name like '%瑞春%') and channel_name_2='B站' then '陈瑞春-B站'







when third_department_name = '直播部' and (sku_id_name like '%春春%' or sku_id_name like '%瑞春%' or rule_name like '%春春%' or rule_name like '%瑞春%') and channel_name_2='抖音' then '陈瑞春-抖音199'







when third_department_name in ('直播部','新媒体内容运营部') and (sku_id_name like '%春春%' or sku_id_name like '%瑞春%' or rule_name like '%春春%' or rule_name like '%瑞春%') and channel_name_2='视频号' then '陈瑞春-视频号49'







when third_department_name = '直播部' and (sku_id_name like '%朱博士99%' or rule_name like '%朱汉祺99%' or rule_name like '%朱博士%' or flow_pool_name like '%朱博士%' or sku_id_name like '%朱博士%') and channel_name_2 = 'B站' then '朱博士-B站'







when third_department_name = '直播部' and (sku_id_name like '%朱博士99%' or rule_name like '%朱汉祺99%' or rule_name like '%朱博士%' or flow_pool_name like '%朱博士%' or sku_id_name like '%朱博士%') and channel_name_2 = '百度' then '朱博士-百度'







when third_department_name = '直播部' and (sku_id_name like '%抖音99%' and sku_id_name like '%朱博士%') and channel_name_2 = '抖音' then '朱博士-抖音99'








when third_department_name = '直播部' and (sku_id_name like '%朱博士99%') and channel_name_2 = '抖音' then '朱博士-抖音99'







when third_department_name = '直播部' and (sku_id_name like '%朱博士99%' or rule_name like '%朱汉祺99%' or rule_name like '%朱博士%' or flow_pool_name like '%朱博士%' or sku_id_name like '%朱博士%' or rule_name like '%朱汉祺199%') and channel_name_2 = '抖音' then '朱博士-抖音199'







when third_department_name = '直播部' and (sku_id_name like '%朱博士99%' or rule_name like '%朱汉祺99%' or rule_name like '%朱博士%' or flow_pool_name like '%朱博士%' or sku_id_name like '%朱博士%' or rule_name like '%朱汉祺49%') and channel_name_2 = '视频号' then '朱博士-视频号49'







when (third_department_name = '直播部' and (sku_id_name like '%朱博士%' or sku_id_name like '%朱汉祺%') and rule_name like '%9%' and rule_name not like '%29%' and sku_id_name not like '%急%' and sku_id_name not like '%礼盒29%') or (third_department_name = '直播部' and sku_id_name like '%朱博士9%') then '朱博士9元'







when ad_account_name like '%春春%' and channel_name_1 = '信息流' then '信息流-陈瑞春'







when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and ad_account_name like '%私信%' then 'B站信息流-私信'



when channel_name_1 = '信息流' and channel_name_2='B站' and (page_id_name like '%0元物化%') then 'B站信息流-曹忆'







when channel_name_1 = '信息流' and channel_name_2='B站' and (page_id_name like '%赵星义%') then 'B站信息流-赵星义'







when channel_name_1 = '信息流' and channel_name_2='B站' and (page_id_name like '%亚飞%' or source_put_plan_name like '%亚飞%'   or page_id_name like '%初中-0元%') then 'B站信息流-亚飞'







when (flow_pool_name like '%朱博士%' or flow_pool_name like '%双博士%' or flow_pool_name like '%教育规划%') and third_department_name <> '线上商务部' and period_name not like '%多学科拓展%' and rule_name not like '%张杰%' and sku_id_name not like '%马凯鹏IP%' and third_department_name='直播部' then '朱博士29'







when put_plan_name like '%朱博士说教育%' and period_name not like '%多学科拓展%' and flow_pool_name not like '%高分讲堂%' and  flow_pool_name not like '%总裁%' and third_department_name='直播部' then '朱博士29'







when (flow_pool_name like '%朱博士讲英语%' or flow_pool_name like '%朱博士英语%' or flow_pool_name like '%朱汉祺说英语%' or flow_pool_name like '%朱博士说英语%' or flow_pool_name like '%教育规划%' or flow_pool_name like '%双博士英语规划%' or flow_pool_name like '%朱博士满分英语%' or flow_pool_name like '%英语教父朱博士%' or (flow_pool_name like '%中考决胜天团%' and lead_purchase_intention_level1_category_name = '规划系统')) and third_department_name = '直播部' and period_name not like '%多学科拓展%' and sku_id_name not like '%马凯鹏IP%' and third_department_name='直播部' then '朱博士29'







when (flow_pool_name like '%汤哥%' or flow_pool_name like '%汤老师%') and period_name not like '%多学科拓展%' and third_department_name in ('直播部','新媒体内容运营部')  then '汤老师'







when source_manager_name = '陈晓菁04' and channel_provider_name not like '%开拓%' and put_plan_name not like '%九学%' then '商务低价'







when (flow_pool_name like '%孟帝%' or flow_pool_name like '%孟老师%' or flow_pool_name like '%中考数学冲刺%' or flow_pool_name like '%8升9数学%' or flow_pool_name like '%孟亚飞讲数学%' or flow_pool_name like '%中考冲刺%' or flow_pool_name like '%中考满分冲刺%' or flow_pool_name like '%押题王孟亚飞%' or flow_pool_name like '%中考数学大通关%' or flow_pool_name like '%中考数学规划%' or flow_pool_name like '%亚飞数学%' or flow_pool_name like '%孟帝数学%' or flow_pool_name like '%亚飞秒解思维%' or flow_pool_name like '%亚飞解题%')  and period_name not like '%多学科拓展%' and channel_name_2 not like '%KOL%' and third_department_name='直播部' and channel_name_2 = '抖音'  then '孟亚飞-1组-抖音'







when (flow_pool_name like '%孟帝%' or flow_pool_name like '%孟老师%' or flow_pool_name like '%中考数学冲刺%' or flow_pool_name like '%8升9数学%' or flow_pool_name like '%孟亚飞讲数学%' or flow_pool_name like '%中考冲刺%' or flow_pool_name like '%中考满分冲刺%' or flow_pool_name like '%押题王孟亚飞%' or flow_pool_name like '%中考数学大通关%' or flow_pool_name like '%中考数学规划%' or flow_pool_name like '%亚飞数学%' or flow_pool_name like '%孟帝数学%')  and period_name not like '%多学科拓展%' and channel_name_2 not like '%KOL%' and third_department_name='直播部' and channel_name_2 = '视频号'  then '孟亚飞-1组-视频号'







when (flow_pool_name like '%孟帝%' or flow_pool_name like '%孟老师%' or flow_pool_name like '%中考数学冲刺%' or flow_pool_name like '%8升9数学%' or flow_pool_name like '%孟亚飞讲数学%' or flow_pool_name like '%中考冲刺%' or flow_pool_name like '%中考满分冲刺%' or flow_pool_name like '%押题王孟亚飞%' or flow_pool_name like '%中考数学大通关%' or flow_pool_name like '%中考数学规划%' or flow_pool_name like '%亚飞数学%' or flow_pool_name like '%孟帝数学%')  and period_name not like '%多学科拓展%' and channel_name_2 not like '%KOL%' and third_department_name='直播部' and channel_name_2 = 'B站'  then '孟亚飞-1组-B站'







when (flow_pool_name like '%孟帝%' or flow_pool_name like '%孟老师%' or flow_pool_name like '%中考数学冲刺%' or flow_pool_name like '%8升9数学%' or flow_pool_name like '%孟亚飞讲数学%' or flow_pool_name like '%中考冲刺%' or flow_pool_name like '%中考满分冲刺%' or flow_pool_name like '%押题王孟亚飞%' or flow_pool_name like '%中考数学大通关%' or flow_pool_name like '%中考数学规划%' or flow_pool_name like '%亚飞数学%' or flow_pool_name like '%孟帝数学%')  and period_name not like '%多学科拓展%' and channel_name_2 not like '%KOL%' and third_department_name='直播部' and channel_name_2 not like '%百度%'  then '孟亚飞99-1组'







when (flow_pool_name like '%孟帝%' or flow_pool_name like '%孟老师%' or flow_pool_name like '%中考数学冲刺%' or flow_pool_name like '%8升9数学%' or flow_pool_name like '%孟亚飞讲数学%' or flow_pool_name like '%中考冲刺%' or flow_pool_name like '%中考满分冲刺%' or flow_pool_name like '%押题王孟亚飞%' or flow_pool_name like '%中考数学大通关%' or flow_pool_name like '%中考数学规划%' or flow_pool_name like '%亚飞数学%')  and period_name not like '%多学科拓展%' and channel_name_2 not like '%KOL%' and third_department_name='直播部' and channel_name_2 = '百度'  then '孟亚飞-1组-百度'







when put_plan_name like '%刘家晋讲图文%' or put_plan_name like '%孟帝数学%' and third_department_name='直播部' then '孟亚飞9元'







when flow_pool_name like '%汐子%' and period_name not like '%多学科拓展%' and sku_id_name  like '%亚飞%' and third_department_name='直播部' and rule_name like '%99%'  then '孟亚飞99-1组'







when (flow_pool_name like '%曹忆%' or flow_pool_name like '%dudu%' or flow_pool_name like '%中考决胜天团%' or flow_pool_name like '%具象思维%' or flow_pool_name like '%在逃发面馒头%' or flow_pool_name like '%库洛米%' and lead_purchase_intention_level1_category_name <> '规划系统') and period_name not like '%多学科拓展%' and third_department_name in ('直播部','新媒体内容运营部') then '曹忆'







when (first_department_name = '市场部' AND channel_name_1 <> '站内获客' AND channel_name_2 <> 'APP') AND NOT COALESCE(((third_department_name = '私域运营部' AND source_manager_name IN ('陈雷19', '崔慧敏01', '侯佳林01', '郑天琪02', '杨彬屹', '曹义鹏', '王硕阳', '于超研', '岳一帆02', '田起帆', '王绍阳', '肖佳兴', '姚佳03', '秦金萍', '李冞萤', '李靖伟02')) OR (flow_pool_name LIKE '%南通欣创%' OR flow_pool_name LIKE '%人人通科技%' OR flow_pool_name LIKE '%易而购%' OR flow_pool_name LIKE '%济南梦航%' OR flow_pool_name LIKE '%晨硕智学%' OR flow_pool_name LIKE '%兴尧文化%' OR flow_pool_name LIKE '%济南映像%' OR flow_pool_name LIKE '%山东简单%' OR flow_pool_name LIKE '%争鸣科技%') OR ((flow_pool_name LIKE '%家校共育%' OR flow_pool_name LIKE '%保持热爱%' OR flow_pool_name LIKE '%青松%' OR flow_pool_name LIKE '%悟之道%') AND put_plan_name NOT LIKE '%0元%') OR (source_manager_name = '李宁24' AND put_plan_name LIKE '%0转低%') OR (third_department_name = '私域运营部' AND flow_original_order_activity_price IN ('100.0', '900.0', '300.0')) OR (third_department_name = '私域运营部' AND flow_original_order_activity_price IN ('0.0') AND source_manager_name IN ('陈雷19', '崔慧敏01', '侯佳林01', '郑天琪02', '杨彬屹', '曹义鹏', '王硕阳', '于超研', '李靖伟02')) OR (flow_pool_name LIKE '公导私') OR (flow_pool_name LIKE '%0转低转正%' OR channel_name_2 = '产研测试')), FALSE)
then '集团私域'







when flow_pool_name like '%未加好友%' then '市场私域未加好友'







when put_plan_name like '%首期掉海%' and flow_pool_name like '%内部换量%' then '市场私域首期掉海'





when third_department_name = '私域运营部' and rule_name not like '%训练营%' and virtual_fifth_department_name not in ('罗江博团队') and rule_name not like '%复用%' and rule_name not like '%未加好友%' and channel_name_2 <> '内部换量' then '市场私域低价单'







when third_department_name = '私域运营部' and rule_name not like '%训练营%'  and rule_name not like '%复用%' and rule_name not like '%未加好友%' and channel_name_2 <> '内部换量' and flow_original_order_activity_price = '0.0' then '市场私域低价单'







when channel_name_2 in ('APP','M站','PC') and flow_pool_name not like '%途途%' then 'APP'







when channel_name_2 in ('小程序') and flow_pool_name  like '%高途体验课%' then 'APP'







when channel_provider_name like '%唐山TMK%' then '唐山TMK'







when source_manager_name in ('高文羽') and channel_provider_name not like '%唐山TMK%' and channel_provider_name not like '%郑州%' then '人工外呼'







WHEN source_manager_name IN ('高曼曼01') AND (channel_provider_name LIKE '%罗梅罗%' OR channel_provider_name LIKE '%智齿%' OR channel_provider_name LIKE '%星睿%' OR channel_provider_name LIKE '%一起学%') THEN '人工外呼'

when source_manager_name = '冯银晨' and channel_name_2 = '小红书' then '信息流-小红书'







when channel_name_1 = '信息流' AND channel_name_2 = 'B站' AND third_department_name NOT LIKE '%投放%' AND flow_original_order_activity_price NOT LIKE '%2980%' AND flow_original_order_activity_price NOT LIKE '%2990%' AND flow_original_order_activity_price NOT LIKE '%1980%' AND (flow_original_order_activity_price = '10' OR rule_name LIKE '%B站0.1%') AND rule_name NOT LIKE '%高二%' AND rule_name NOT LIKE '%高三%' then 'B站信息流-0.1元'



when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and (rule_name like '%0904期-短期班-新高二-市场私域低价单%' or flow_original_order_activity_price='100' or page_id_name like '%1元%') then 'B站信息流-朱汉祺-1元'







when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and page_id_name like '%汤雪%'  then 'B站信息流-汤学健'







when (channel_name_1 = '信息流' and channel_name_2 <> 'B站' and third_department_name NOT LIKE '%商务%' and third_department_name NOT LIKE '%B站%' and put_plan_name not like '%初三0元%' and put_plan_name not like '%抖音私信%' and put_plan_name not like '%高中0元%' and flow_original_order_activity_price not like '%1990%') or (channel_name_2 = 'B站' and third_department_name like '%投放%') then '信息流'







when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and (page_id_name like '%郭艺%') then 'B站信息流-郭艺'







when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and (page_id_name like '%朱博士%') then 'B站信息流-朱汉祺'







when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and rule_name like '%朱汉祺%' and flow_original_order_activity_price like '%1980%' then 'B站信息流-朱汉祺'




when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and page_id_name like '%肖晗%' then 'B站信息流'







when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and (page_id_name like '%马凯鹏%' or ad_account_name like '%化学%') then 'B站信息流-马凯鹏'







when channel_name_1 = '信息流'  and channel_name_2 = 'B站' and third_department_name not like '%投放%' and  (sku_id_name like '%陈瑞春%' or rule_name like '%陈瑞春%') and (ad_account_name  like '%语文%' or source_put_plan_name like '%自然流%' or page_id_name like '%春春%') then 'B站信息流-陈瑞春'







when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and (flow_original_order_activity_price like '%2990%' or sku_id_name like '%帅师%' or sku_id_name like '%周帅%') and ad_account_name like '%语文%' and  (flow_original_order_activity_price like '%1980%' or flow_original_order_activity_price like '%2980%' or flow_original_order_activity_price like '%2990%') then 'B站信息流-陈瑞春'







when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and (flow_original_order_activity_price like '%2990%' or sku_id_name like '%帅师%' or sku_id_name like '%周帅%') and ad_account_name not like '%语文%' then 'B站信息流-周帅'







when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and flow_order_price like '%1980%' and ad_account_name like '%数学%' then 'B站信息流-周帅'







when channel_name_1 = '短直电商' and channel_name_2 = 'B站' and (third_department_name  like '%商务%' or third_department_name  like '%B站%') and   (flow_pool_name like '%春春%' or sku_id_name like '%陈瑞春%')  then 'B站信息流-陈瑞春'







when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and rule_name like '%陈瑞春%' and flow_original_order_activity_price like '%1980%' then 'B站信息流-陈瑞春'




when channel_name_1 = '短直电商' and channel_name_2 = 'B站' and (third_department_name  like '%商务%' or third_department_name  like '%B站%') and  (flow_pool_name like '%朱博士%')  then 'B站信息流-朱汉祺'
--when third_department_name = '线上商务部' and channel_name_2 = 'B站' and put_plan_name like '%春春%' then 'B站信息流-陈瑞春'
--when third_department_name = '线上商务部' and channel_name_2 = 'B站' and put_plan_name like '%朱博士%' then 'B站信息流-朱汉祺'







when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and flow_original_order_activity_price not like '%2980%' and flow_original_order_activity_price not like '%2990%' and flow_original_order_activity_price not like '%1980%' then 'B站信息流'







when flow_pool_name = '百度搜索引擎' or channel_name_1='搜索营销' then '信息流搜索'







when  flow_pool_name like '%小红书班课%' then '小红书投放'







when third_department_name = '投放部' and get_customer_way_name = '短视频信息流' and flow_original_order_activity_price like '%100%' then '信息流'







when put_plan_name like  '%福哥私域0元%'  then 'KOC-下引0元'







when (put_plan_name LIKE '%福哥私域1元%' OR put_plan_name LIKE '%1元新计划%') AND source_manager_name IN ('孙晗01', '方俊结01', '刘亦鹏02', '何木玲', '杨梓月', '张可意03', '任颖迪', '曹蕊07', '曲默晗')  then 'KOC-书商1元'



when (put_plan_name LIKE '%福哥私域5元%' OR put_plan_name LIKE '%5元%') AND source_manager_name IN ('孙晗01', '方俊结01', '刘亦鹏02', '何木玲', '杨梓月', '张可意03', '任颖迪', '曹蕊07', '曲默晗')  then 'KOC-下引5元'







when flow_pool_name = '中考加油' and sku_id_name like '%孟帝%' then 'KOC-孟亚飞数学'







when flow_pool_name = '中考加油' and sku_id_name  like '%帅师%' then 'KOC-周帅数学'







when  source_manager_name in ('孙晗01','方俊结01','刘亦鹏02','何木玲','杨梓月','张可意03','任颖迪','曹蕊07','曲默晗') and (sku_id_name like '%孟帝%' or sku_id_name like '%dudu%' or sku_id_name like '%市场初二%' or rule_name like '%亚飞%' or sku_id_name like '%初二高阳%' or sku_id_name like '%高阳初二%' or sku_id_name like '%精品初二%' or rule_name like '%初二%' or sku_id_name like '%菁英初三%' or (virtual_second_department_name = '菁英班学部' and lead_purchase_intention_level2_category_name='初级' and lead_create_time>= '2026-04-15 00:00:00')) then 'KOC-孟亚飞数学'







when  source_manager_name in ('孙晗01','方俊结01','刘亦鹏02','何木玲','杨梓月','张可意03','任颖迪','曹蕊07','曲默晗') and (sku_id_name like '%帅师%' or rule_name like '%周帅%' or sku_id_name like '%9月升高三%' or sku_id_name like '%新高二%') then 'KOC-周帅数学'







when  source_manager_name in ('孙晗01','方俊结01','刘亦鹏02','何木玲','杨梓月','张可意03','任颖迪','曹蕊07','曲默晗') and (sku_id_name like '%肖晗%' or rule_name like '%肖晗%') then 'KOC-肖晗'







when  source_manager_name in ('孙晗01','方俊结01','刘亦鹏02','何木玲','杨梓月','张可意03','任颖迪','曹蕊07','曲默晗') and period_name not like '%多学科拓展%' and sku_id_name not like '%朱汉祺%' and sku_id_name not like '%朱博士%' and sku_id_name not like '%周帅%' and sku_id_name not like '%29元%' then 'KOC-5元纯课'







when  source_manager_name in ('孙晗01','方俊结01','刘亦鹏02','何木玲','杨梓月','张可意03','任颖迪','曹蕊07','曲默晗') and sku_id_name like '%周帅%' then 'KOC-周帅'
--when (channel_name_2 like '%KOL%' and source_manager_name in ('崔文轩','孙培尧')) or (channel_name_2 like '%抖音%' and source_manager_name in ('徐绮鹤')) and period_name not like '%多学科拓展%' then '自孵化KOC'







when third_department_name in ('品牌效能部','KOC孵化部') and channel_name_2 in ('抖音','视频号','快手','KOL')  then '自孵化KOC-5元纯课'







when third_department_name in ('品牌效能部','KOC孵化部') and channel_name_2 in ('抖音','视频号','快手','KOL') and (sku_id_name like '%5元%'or sku_id_name like '%11元%' or flow_original_order_activity_price like '%1100%' or flow_original_order_activity_price like '%500%' or flow_orders_income_amount  like '%1100%' or flow_orders_income_amount  like '%500%' ) then '自孵化KOC-5元纯课'







when source_manager_name in ('包青青','蔡瑞涵','李文迁','李佳馨44','孙昊17','王洁雅01','王硕北','朱文','贾铭锐','李壮壮04','陈晓菁04','赵艺雅','李梦凡01') and (channel_name_2 like '%社群%' or channel_provider_name = '王老师公司') then '进校社群'







when source_manager_name in ('包青青','蔡瑞涵','李文迁','李佳馨44','孙昊17','王洁雅01','王硕北','朱文','贾铭锐','李壮壮04','陈晓菁04','赵艺雅','李梦凡01') and (channel_name_2 like '%直推%' or (put_plan_name like '%良师益友%' or put_plan_name like '%弘诚1元%' or channel_provider_name ='深圳市中鹏云创')) then '进校直推'







when source_manager_name in ('包青青','蔡瑞涵','李文迁','李佳馨44','孙昊17','王洁雅01','王硕北','朱文','贾铭锐','李壮壮04','陈晓菁04','赵艺雅','李梦凡01') and channel_name_2 like '%TMK%' and (page_id_name like '%1元%' or channel_provider_name like '%禾顺云%') then '进校TMK1元'







when source_manager_name in ('包青青','蔡瑞涵','李文迁','李佳馨44','孙昊17','王洁雅01','王硕北','朱文','贾铭锐','李壮壮04','陈晓菁04','赵艺雅','李梦凡01') and channel_name_2 like '%TMK%' and page_id_name like '%9元%' then '进校TMK9元'







when source_manager_name in ('包青青','蔡瑞涵','李文迁','李佳馨44','孙昊17','王洁雅01','王硕北','朱文','贾铭锐','李壮壮04','陈晓菁04','赵艺雅','李梦凡01') and channel_name_2 like '%书商%' then '进校书商'







when source_manager_name in ('包青青','蔡瑞涵','李文迁','李佳馨44','孙昊17','王洁雅01','王硕北','朱文','贾铭锐','李壮壮04','陈晓菁04','赵艺雅','李梦凡01') and channel_name_2 like '%综合%' and put_plan_name like '%18%' then '进校直播'







when source_manager_name in ('包青青','蔡瑞涵','李文迁','李佳馨44','孙昊17','王洁雅01','王硕北','朱文','贾铭锐','李壮壮04','陈晓菁04','赵艺雅','李梦凡01') and channel_name_2 like '%直播%' then '进校直播'







when source_manager_name in ('包青青','蔡瑞涵','李文迁','李佳馨44','孙昊17','王洁雅01','王硕北','朱文','贾铭锐','李壮壮04','赵艺雅','李梦凡01') and put_plan_name not like '%0元%' and flow_pool_name not like '%家校共育%' and flow_pool_name not like '%保持热爱%' and flow_pool_name not like '%青松%' and flow_pool_name not like '%原子初三%' and flow_pool_name not like '%南通欣创%' and flow_pool_name not like '%悟之道%' and flow_pool_name not like '%济南梦航%' and channel_name_3 <> '社群' and put_plan_name not like '%善悟%' and put_plan_name not like '%人人通%'  and put_plan_name not like '%%济南格乐' and flow_pool_name not like '%晨硕智学%' and flow_pool_name not like '%兴尧文化%'  and flow_pool_name not like '%济南映像%' and flow_pool_name not like '%山东简单%' and flow_pool_name not like '%争鸣科技%'  then '商务低价'








when flow_pool_name like '%南通欣创%' or  flow_pool_name like '%人人通科技%' or flow_pool_name like '%易而购%' or flow_pool_name like '%济南梦航%' or flow_pool_name like '%晨硕智学%' or flow_pool_name like '%兴尧文化%' or flow_pool_name like '%济南映像%' or flow_pool_name like '%山东简单%' or flow_pool_name like '%争鸣科技%'  then '进校私域合作'







when (flow_pool_name like '%家校共育%' or flow_pool_name like '%保持热爱%' or flow_pool_name like '%青松%' or flow_pool_name like '%悟之道%') and put_plan_name not like '%0元%'  then '进校私域合作'







when source_manager_name = '李宁24' and put_plan_name like '%0转低%' then '进校私域合作'







when third_department_name = '私域运营部' and  flow_original_order_activity_price in ('100.0','900.0','300.0')  then '进校私域合作'







when third_department_name = '私域运营部' and  flow_original_order_activity_price in ('0.0') and source_manager_name in ('陈雷19','崔慧敏01','侯佳林01','郑天琪02','杨彬屹','曹义鹏','王硕阳','于超研','李靖伟02') then '进校私域合作'







when third_department_name = '私域运营部' and channel_name_1='市场私域' and put_plan_name not like '%公导私%' and put_plan_name not like '%公转私%' and flow_original_order_activity_price = '0.0' and rule_name not like '%激活%' and rule_name not like '%咨询%' and rule_name not like '%训练营%'  and virtual_fifth_department_name not like '%罗江博%' and virtual_fifth_department_name not like '%郑州学习顾问二部%' and source_manager_name not in ('陈雷19','崔慧敏01','侯佳林01','郑天琪02','杨彬屹','曹义鹏','王硕阳','于超研') then '市场私域低价单'







when source_manager_name in ('耿文超','晋翠翠','赵语诗','王慧敏13','于新茹','梁超01','刘晓20','王玉120','吕佳乐01') and channel_provider_name like '%格乐教育%' and channel_name_2 like '%直播%' then '创新社群'







when source_manager_name in ('耿文超','晋翠翠','赵语诗','王慧敏13','于新茹','梁超01','刘晓20','王玉120','吕佳乐01') and channel_name_2 like '%社群%' then '创新社群'







WHEN put_plan_name LIKE '%郑州寻岳%' THEN '创新社群'

when source_manager_name in ('耿文超','晋翠翠','赵语诗','王慧敏13','于新茹','梁超01','刘晓20','王玉120','吕佳乐01') and (channel_name_2 like '%直推%' or put_plan_name like '%直推%') then '创新直推'







when source_manager_name in ('耿文超','晋翠翠','赵语诗','王慧敏13','于新茹','梁超01','刘晓20','王玉120','吕佳乐01') and (channel_name_2 like '%书商%' or put_plan_name like '%书商%' or page_id_name like '%书商%') then '创新书商'







when source_manager_name in ('耿文超','晋翠翠','赵语诗','王慧敏13','于新茹','梁超01','刘晓20','王玉120','吕佳乐01') and channel_name_2 like '%TMK%' and page_id_name like '%1元%' then '创新TMK1元'







when source_manager_name in ('耿文超','晋翠翠','赵语诗','王慧敏13','于新茹','梁超01','刘晓20','王玉120','吕佳乐01') and channel_name_2 like '%TMK%' and page_id_name like '%9元%' then '创新TMK9元'







when source_manager_name in ('耿文超','晋翠翠','赵语诗','王慧敏13','于新茹','梁超01','刘晓20','王玉120','吕佳乐01') and (channel_name_2 like '%直播%' or page_id_name like '%进校%') then '创新直播'







when source_manager_name in ('耿文超','晋翠翠','赵语诗','王慧敏13','于新茹','梁超01','刘晓20','王玉120','吕佳乐01') and channel_name_2<>'公众号' and channel_name_1 = '商务' and flow_pool_name <> '高途云集图书专营店-自然流' and flow_pool_name <> '高途旗舰店—线索—yuxinru' and put_plan_name not like '%社群%' and put_plan_name not like '%小红书班课%' and put_plan_name not like '%外部图书供量%' and channel_second_provider_name not like '%沃德丰店铺线索赠课%' and channel_second_provider_name not like '%智慧城-图书%' and put_plan_name not like '%育甲%' and flow_pool_name not like '%周长磊%'  then '创新商务'







when source_manager_name in ('高曼曼01','杨思怡','宋向函') and sku_id_name like '%帅师%' then '武汉KOC'




when source_manager_name in ('高曼曼01','杨思怡','宋向函') then '图书KOC达人'
--when flow_pool_name like '%市场部-原子合作%' then '原子'







when flow_pool_name like '%市场部-微信私域%' or flow_pool_name like '%市场部-规划报告%' or flow_pool_name like '%规划报告%' or flow_pool_name like '%市场部-小红书%' or flow_pool_name like '%孟浩宇%' then '市场私域低价单'







WHEN rule_name LIKE '%一元表单%' AND third_department_name = '私域运营部' THEN '市场私域低价单'

when flow_pool_name like '公导私' then '进校私域合作'







when ((flow_pool_name LIKE '%增长组%' OR channel_name_3 = '公众号' OR second_department_name = '微信生态部') AND channel_name_2 <> 'APP') AND NOT COALESCE(((third_department_name = '私域运营部' AND source_manager_name IN ('陈雷19', '崔慧敏01', '侯佳林01', '郑天琪02', '杨彬屹', '曹义鹏', '王硕阳', '于超研', '岳一帆02', '田起帆', '王绍阳', '肖佳兴', '姚佳03', '秦金萍', '李冞萤', '李靖伟02')) OR (flow_pool_name LIKE '%南通欣创%' OR flow_pool_name LIKE '%人人通科技%' OR flow_pool_name LIKE '%易而购%' OR flow_pool_name LIKE '%济南梦航%' OR flow_pool_name LIKE '%晨硕智学%' OR flow_pool_name LIKE '%兴尧文化%' OR flow_pool_name LIKE '%济南映像%' OR flow_pool_name LIKE '%山东简单%' OR flow_pool_name LIKE '%争鸣科技%') OR ((flow_pool_name LIKE '%家校共育%' OR flow_pool_name LIKE '%保持热爱%' OR flow_pool_name LIKE '%青松%' OR flow_pool_name LIKE '%悟之道%') AND put_plan_name NOT LIKE '%0元%') OR (source_manager_name = '李宁24' AND put_plan_name LIKE '%0转低%') OR (third_department_name = '私域运营部' AND flow_original_order_activity_price IN ('100.0', '900.0', '300.0')) OR (third_department_name = '私域运营部' AND flow_original_order_activity_price IN ('0.0') AND source_manager_name IN ('陈雷19', '崔慧敏01', '侯佳林01', '郑天琪02', '杨彬屹', '曹义鹏', '王硕阳', '于超研', '李靖伟02')) OR (flow_pool_name LIKE '公导私') OR (flow_pool_name LIKE '%0转低转正%' OR channel_name_2 = '产研测试')), FALSE)
then '集团私域'







when put_plan_name like '%星耀%' or put_plan_name like '%物理展博%' or  put_plan_name like '%物理谢丽荣%' or put_plan_name like '%牟恩伯%' or  put_plan_name like '%王赞%' or put_plan_name like '%张磊老师高中数学%' or put_plan_name like '%雯姐高中物理大讲堂%' then '百度星耀'







when source_manager_name = '刘福云' and (sku_id_name like '%瑞春%' or sku_id_name like '%春春%') then '陈瑞春'







when third_department_name = '直播部' and sku_id_name like '%周帅%' and channel_name_2 in ('百度','B站')  then '周帅'







when third_department_name = '直播部' and sku_id_name like '%孟亚飞%' and rule_name like '%99%' then '孟亚飞99-1组'







when third_department_name = '直播部' and sku_id_name like '%朱汉祺%' then '朱博士99'







when flow_pool_name like '%0转低转正%' or channel_name_2='产研测试' then '进校私域合作'







when flow_pool_name like '%天津智慧双子%'        then '创新社群'







when third_department_name like '%城市定制%' then '点睛卷'







when period_name like '%多学科拓展%' and third_department_name like '%私域运营%' then '市场私域入群'







when put_plan_name like '%赠课失败%' and third_department_name = '线上商务部' then 'KOC赠课失败'







when flow_pool_name like '%自然流%' and source_manager_name in ('孙晗01','方俊结01','刘亦鹏02','何木玲','杨梓月','张可意03','任颖迪','曹蕊07','曲默晗') and sku_id_name like '%周帅%' then 'KOC-周帅'







when flow_pool_name like '%自然流%' and source_manager_name in ('孙晗01','方俊结01','刘亦鹏02','何木玲','杨梓月','张可意03','任颖迪','曹蕊07','曲默晗') and sku_id_name like '%肖晗%' then 'KOC-肖晗'







when flow_pool_name like '%自然流%' and source_manager_name in ('孙晗01','方俊结01','刘亦鹏02','何木玲','杨梓月','张可意03','任颖迪','曹蕊07','曲默晗') and sku_id_name like '%朱汉祺%'  and flow_original_order_activity_price like '%1100%' then 'KOC-5元朱汉祺'







when flow_pool_name like '%自然流%' and source_manager_name in ('赵语诗','崔文轩','孙培尧')        then '自孵化KOC-5元纯课'







when flow_pool_name like '%自然流%' and (sku_id_name like '%朱博士%' or sku_id_name like '%朱汉祺%') and rule_name like '%9%' and rule_name not like '%29%' and third_department_name  in ('直播部','新媒体内容运营部','市场一组') then '朱博士99'







when flow_pool_name like '%自然流%' and sku_id_name like '%朱博士%' and third_department_name  in ('直播部','新媒体内容运营部','市场一组') then '朱博士99'







when flow_pool_name like '%自然流%' and sku_id_name like '%亚飞%' and rule_name like '%99%' and third_department_name  in ('直播部','新媒体内容运营部','市场一组') then '孟亚飞99-1组'







when flow_pool_name like '%自然流%' and sku_id_name like '%亚飞%' and third_department_name  in ('直播部','新媒体内容运营部','市场一组')  then '孟亚飞9元'







when flow_pool_name like '%自然流%' and sku_id_name like '%曹忆%' then '曹忆'







when flow_pool_name like '%自然流%' and rule_name like '%朱博士%' and third_department_name  in ('直播部','新媒体内容运营部','市场一组') then '朱博士99'







when flow_pool_name like '%自然流%' and source_manager_name like '%邵万昕%' and third_department_name  in ('直播部','新媒体内容运营部','市场一组') then '朱博士99'







when flow_pool_name like '%自然流%' and rule_name like '%亚飞%' and rule_name like '%99%' then '孟亚飞99-1组'







when flow_pool_name like '%自然流%' and rule_name like '%亚飞%'  then '孟亚飞9元'







when flow_pool_name like '%自然流%' and rule_name like '%郭艺%'  then '郭艺'







when flow_pool_name like '%自然流%' and rule_name like '%汤雪%'  then '汤老师'







when flow_pool_name like '%自然流%' and rule_name like '%曹忆%' then '曹忆'







when flow_pool_name like '%途途教室%' or first_department_name like 'TUTU' then '途途APP'







when source_manager_name in ('宋莹莹','辛世如') and channel_name_2 in ('视频号') then '信息流-虚拟号挂车'







when rule_name like '%训练营%' and rule_name like '%市场私域%' then '市场私域入群'







when channel_name_1= '信息流' and (put_plan_name like '%抖音私信%' or put_plan_name like '%初三0元%' or put_plan_name like '%高中0元%') then '信息流-抖音私信'







when rule_name like '%途途私域%' or (rule_name like '%私域%' and first_department_name = 'TT') then '途途私域'
WHEN second_department_name = '菁英班学部' AND channel_name_1 = '短直电商' THEN '菁英市场流量'

else '其他未知流量' end as channel_map,
        grade_1,
        lead_count,
        valid_lead_count,
        conversion_lead_count,
        subject_count,
        same_lead_period_subject_count,
        lb_subject_count,
        same_lead_period_lb_subject_count,
        order_count,
        income_amount,
        in_pay_period_refund_amount,
        non_pay_period_refund_amount,
        jp_cross_department_refund_amount,
        same_lead_period_order_count,
        same_lead_period_conversion_lead_count,
        same_lead_period_income_amount,
        same_lead_period_refund_amount,
        first_call_time_diff_hour,
        is_friend_lead,
        is_shengou,
        is_shuanggou,
        has_reached_shengou,
        has_reached_shuanggou,
        sg_payers,
        ssg_payers,
        AB_intention_level,
        AB_zhuanhua,
        consultant_ab_flag,
        system_ab_flag
    from data_pre
),
base_contributions AS (SELECT period_name, channel_map, rule_name, grade_1, depart_1, depart, jingli, zhuguan, employee_email_name, lead_id, user_id, employee_email_prefix, sum(lead_count) AS bucket_user_cnt,
       sum(valid_lead_count) AS bucket_valid_lead_cnt,
       sum(conversion_lead_count) AS conversion_user_cnt,
       sum(order_count) AS order_cnt,
       sum(income_amount / 100) AS trade_income_amt,
       sum(income_amount / 100 - in_pay_period_refund_amount / 100 - non_pay_period_refund_amount / 100) AS section_profit_amt,
       sum(subject_count) AS subject_cnt, count(*) AS source_rows FROM data WHERE period_name >= '20260925期' GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12),
metric_lead_keys AS (
    SELECT period_name, channel_map, rule_name, grade_1, depart_1, depart, jingli, zhuguan,
           employee_email_name, lead_id, user_id, employee_email_prefix,
           max(if(valid_lead_count = 1, 1, 0)) AS eligible,
           max(if(conversion_lead_count > 0, 1, 0)) AS converted
    FROM data
    WHERE period_name >= '20260925期'
      AND lead_id > 0 AND user_id > 0 AND nullif(trim(employee_email_prefix), '') IS NOT NULL
    GROUP BY 1,2,3,4,5,6,7,8,9,10,11,12
),
scoped_metric_leads AS (
    SELECT *,
           count(*) OVER (PARTITION BY period_name, lead_id, user_id) AS eligible_ownerships
    FROM metric_lead_keys WHERE eligible = 1
),
metric_schedule AS (
    SELECT DISTINCT qici, qudao, grade, try_cast(ke_1 AS integer) AS lesson_no,
           try_cast(begin_time AS timestamp) AS start_at
    FROM temp_table.lvshuai01_daoke_1_6_t
    WHERE qici >= '20260925期' AND try_cast(ke_1 AS integer) BETWEEN 1 AND 6
      AND try_cast(begin_time AS timestamp) IS NOT NULL
),
metric_learning_clean AS (
    SELECT l.user_number, l.clazz_lesson_number,
           date_trunc('minute', try_cast(l.begin_time AS timestamp)) AS slot_at,
           CASE WHEN min(try_cast(l.end_time AS timestamp)) = max(try_cast(l.end_time AS timestamp))
                THEN min(try_cast(l.end_time AS timestamp)) END AS end_at,
           max(greatest(coalesce(l.learn_duration, 0), 0)) AS watch_seconds
    FROM service_dw.dws_service_user_learn_detail_hf l
    WHERE l.dt = date_format(now() - interval '2' hour, '%Y%m%d')
      AND l.hour = date_format(now() - interval '2' hour, '%H')
      AND l.course_first_level_department_name = 'H业务线'
      AND l.course_second_level_department_name IN ('精品班学部','市场部','青橙项目部')
      AND l.is_need_attend = 1 AND l.begin_time >= '2026-09-18'
      AND l.clazz_lesson_number > 0
    GROUP BY 1,2,3
),
metric_slot_end AS (
    SELECT slot_at, min(end_at) AS earliest_end, max(end_at) AS latest_end
    FROM metric_learning_clean WHERE end_at > slot_at
    GROUP BY 1
),
metric_first_lesson AS (
    SELECT s.qici, s.qudao, s.grade,
           CASE WHEN count(*) = 1 THEN min(s.start_at) END AS first_start,
           CASE WHEN count(*) = 1 AND min(e.earliest_end) = max(e.latest_end)
                THEN min(e.earliest_end) END AS first_end
    FROM metric_schedule s LEFT JOIN metric_slot_end e ON date_trunc('minute', s.start_at) = e.slot_at
    WHERE s.lesson_no = 1
    GROUP BY 1,2,3
),
metric_calls AS (
    SELECT c.lead_id, c.user_number, c.section_assign_employee_email_prefix,
           concat(date_format(date_trunc('week', try(date_parse(replace(
               concat(c.lead_group_period_year, c.lead_group_period_term), '期', ''), '%Y%m%d')))
               + interval '4' day, '%Y%m%d'), '期') AS period_name,
           c.call_id, min(try_cast(c.call_time AS timestamp)) AS call_at,
           min(try_cast(c.call_duration AS bigint)) AS seconds
    FROM service_dw.app_h_crm_lead_employee_workload_detail_hf c
    WHERE c.dt = format_datetime(now() - interval '2' hour, 'YYYYMMdd')
      AND c.hour = format_datetime(now() - interval '3' hour, 'HH')
      AND cast(c.call_status AS varchar) = '1' AND c.call_time >= '2026-09-18'
      AND c.lead_id > 0 AND nullif(trim(c.call_id), '') IS NOT NULL
    GROUP BY 1,2,3,4,5
    HAVING min(try_cast(c.call_time AS timestamp)) = max(try_cast(c.call_time AS timestamp))
       AND min(try_cast(c.call_duration AS bigint)) = max(try_cast(c.call_duration AS bigint))
       AND min(try_cast(c.call_duration AS bigint)) > 0
),
metric_call_durations AS (
    SELECT b.period_name, b.lead_id, b.user_id, b.employee_email_prefix, b.channel_map, b.grade_1,
           sum(if(f.first_start IS NOT NULL,
                 greatest(0, least(c.seconds, date_diff('second', c.call_at, f.first_start))), 0)) AS pre_seconds,
           sum(if(f.first_end IS NOT NULL,
                 greatest(0, c.seconds - greatest(0, date_diff('second', c.call_at, f.first_end))), 0)) AS post_seconds
    FROM scoped_metric_leads b
    JOIN metric_first_lesson f ON b.period_name = f.qici AND b.channel_map = f.qudao AND b.grade_1 = f.grade
    JOIN metric_calls c ON c.period_name = b.period_name AND c.lead_id = b.lead_id AND c.user_number = b.user_id
      AND c.section_assign_employee_email_prefix = b.employee_email_prefix
    WHERE b.eligible_ownerships = 1
    GROUP BY 1,2,3,4,5,6
),
eligible_bucket_keys AS (
      SELECT b.*, coalesce(c.pre_seconds, 0) AS pre_seconds, coalesce(c.post_seconds, 0) AS post_seconds,
             if(c.period_name IS NOT NULL, 1, 0) AS duration_row_present
      FROM scoped_metric_leads b LEFT JOIN metric_call_durations c ON b.period_name IS NOT DISTINCT FROM c.period_name AND b.lead_id IS NOT DISTINCT FROM c.lead_id AND b.user_id IS NOT DISTINCT FROM c.user_id AND b.employee_email_prefix IS NOT DISTINCT FROM c.employee_email_prefix AND b.channel_map IS NOT DISTINCT FROM c.channel_map AND b.grade_1 IS NOT DISTINCT FROM c.grade_1
      WHERE b.eligible_ownerships = 1
    ),
classified_contributions AS (
      SELECT b.*, coalesce(e.pre_seconds, 0) AS pre_seconds, coalesce(e.post_seconds, 0) AS post_seconds,
             e.eligible AS has_eligible_duration_key, coalesce(e.duration_row_present, 0) AS duration_row_present
      FROM base_contributions b LEFT JOIN eligible_bucket_keys e ON b.period_name IS NOT DISTINCT FROM e.period_name AND b.channel_map IS NOT DISTINCT FROM e.channel_map AND b.rule_name IS NOT DISTINCT FROM e.rule_name AND b.grade_1 IS NOT DISTINCT FROM e.grade_1 AND b.depart_1 IS NOT DISTINCT FROM e.depart_1 AND b.depart IS NOT DISTINCT FROM e.depart AND b.jingli IS NOT DISTINCT FROM e.jingli AND b.zhuguan IS NOT DISTINCT FROM e.zhuguan AND b.employee_email_name IS NOT DISTINCT FROM e.employee_email_name AND b.lead_id IS NOT DISTINCT FROM e.lead_id AND b.user_id IS NOT DISTINCT FROM e.user_id AND b.employee_email_prefix IS NOT DISTINCT FROM e.employee_email_prefix
    ),
bucket_contributions AS (
      SELECT b.*, a.analysis_type,
        CASE WHEN a.analysis_type = '课前沟通时长' THEN
          CASE WHEN pre_seconds <= 300 THEN 1 WHEN pre_seconds <= 600 THEN 2 WHEN pre_seconds <= 900 THEN 3 ELSE 4 END
        ELSE CASE WHEN post_seconds <= 300 THEN 1 WHEN post_seconds <= 600 THEN 2 WHEN post_seconds <= 1200 THEN 3 ELSE 4 END END AS bucket_sort
      FROM classified_contributions b CROSS JOIN UNNEST(ARRAY['课前沟通时长', '课后沟通时长']) AS a(analysis_type)
    ),
dim_totals AS (
      SELECT period_name, channel_map, grade_1 AS grade_name, sum(bucket_user_cnt) AS total_lead_cnt,
             sum(bucket_valid_lead_cnt) AS total_valid_lead_cnt
      FROM base_contributions GROUP BY 1,2,3
    ),
bucket_agg AS (SELECT period_name, channel_map, grade_1 AS grade_name, analysis_type, bucket_sort, sum(bucket_user_cnt) AS bucket_user_cnt, sum(bucket_valid_lead_cnt) AS bucket_valid_lead_cnt, sum(conversion_user_cnt) AS conversion_user_cnt, sum(order_cnt) AS order_cnt, sum(trade_income_amt) AS trade_income_amt, sum(section_profit_amt) AS section_profit_amt, sum(subject_cnt) AS subject_cnt FROM bucket_contributions GROUP BY 1,2,3,4,5),
bucket_definitions AS (SELECT * FROM (VALUES ('课前沟通时长', '0-5min', 1), ('课前沟通时长', '5-10min', 2), ('课前沟通时长', '10-15min', 3), ('课前沟通时长', '15min以上', 4), ('课后沟通时长', '0-5min', 1), ('课后沟通时长', '5-10min', 2), ('课后沟通时长', '10-20min', 3), ('课后沟通时长', '20min以上', 4)) AS d(analysis_type, bucket_name, bucket_sort)),
complete_buckets AS (SELECT d.*, v.analysis_type, v.bucket_name, v.bucket_sort, coalesce(a.bucket_user_cnt, 0) AS bucket_user_cnt, coalesce(a.bucket_valid_lead_cnt, 0) AS bucket_valid_lead_cnt, coalesce(a.conversion_user_cnt, 0) AS conversion_user_cnt, coalesce(a.order_cnt, 0) AS order_cnt, coalesce(a.trade_income_amt, 0) AS trade_income_amt, coalesce(a.section_profit_amt, 0) AS section_profit_amt, coalesce(a.subject_cnt, 0) AS subject_cnt FROM dim_totals d CROSS JOIN bucket_definitions v LEFT JOIN bucket_agg a ON a.period_name IS NOT DISTINCT FROM d.period_name AND a.channel_map IS NOT DISTINCT FROM d.channel_map AND a.grade_name IS NOT DISTINCT FROM d.grade_name AND a.analysis_type = v.analysis_type AND a.bucket_sort = v.bucket_sort),
channel_group AS (
    SELECT channel, MAX(channel_group) AS channel_group
    FROM temp_table.shenbaoxin_channel_group
    GROUP BY channel
)
SELECT b.period_name,
       b.channel_map,
       cg.channel_group,
       b.grade_name,
       b.analysis_type,
       b.bucket_name,
       b.bucket_sort,
       CAST(b.bucket_user_cnt AS BIGINT) AS bucket_user_cnt,
       CAST(b.bucket_valid_lead_cnt AS BIGINT) AS bucket_valid_lead_cnt,
       CAST(b.total_lead_cnt AS BIGINT) AS total_lead_cnt,
       CAST(b.total_valid_lead_cnt AS BIGINT) AS total_valid_lead_cnt,
       CAST(CASE WHEN b.bucket_sort = 1 THEN b.total_lead_cnt ELSE 0 END AS BIGINT) AS total_lead_cnt_once,
       CAST(CASE WHEN b.bucket_sort = 1 THEN b.total_valid_lead_cnt ELSE 0 END AS BIGINT) AS total_valid_lead_cnt_once,
       CAST(b.conversion_user_cnt AS BIGINT) AS conversion_user_cnt,
       CAST(b.order_cnt AS BIGINT) AS order_cnt,
       CAST(b.trade_income_amt AS DOUBLE) AS trade_income_amt,
       CAST(b.section_profit_amt AS DOUBLE) AS section_profit_amt,
       coalesce(round(CAST(b.conversion_user_cnt AS DOUBLE) / nullif(b.bucket_valid_lead_cnt, 0), 6), 0e0) AS head_conversion_rate,
       coalesce(round(CAST(b.subject_cnt AS DOUBLE) / nullif(b.bucket_valid_lead_cnt, 0), 6), 0e0) AS order_conversion_rate,
       coalesce(round(CAST(b.section_profit_amt AS DOUBLE) / nullif(b.bucket_valid_lead_cnt, 0), 6), 0e0) AS section_unit_efficiency,
       CAST(b.subject_cnt AS BIGINT) AS subject_cnt FROM complete_buckets b LEFT JOIN channel_group cg ON b.channel_map = cg.channel
