with data_pre as (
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
)
, metric_lead_keys AS (
    SELECT period_name, channel_map, rule_name, grade_1, depart_1, depart, jingli, zhuguan,
           employee_email_name, lead_id, user_id, employee_email_prefix,
           max(if(valid_lead_count = 1, 1, 0)) AS eligible,
           max(if(conversion_lead_count > 0, 1, 0)) AS converted
    FROM data
    WHERE period_name >= '20260306期'
      AND lead_id > 0 AND user_id > 0 AND nullif(trim(employee_email_prefix), '') IS NOT NULL
    GROUP BY 1,2,3,4,5,6,7,8,9,10,11,12
), scoped_metric_leads AS (
    SELECT *,
           count(*) OVER (PARTITION BY period_name, lead_id, user_id) AS eligible_ownerships
    FROM metric_lead_keys WHERE eligible = 1
), metric_schedule AS (
    SELECT DISTINCT qici, qudao, grade, try_cast(ke_1 AS integer) AS lesson_no,
           try_cast(begin_time AS timestamp) AS start_at
    FROM temp_table.lvshuai01_daoke_1_6_t
    WHERE qici >= '20260306期' AND try_cast(ke_1 AS integer) BETWEEN 1 AND 6
      AND try_cast(begin_time AS timestamp) IS NOT NULL
), metric_learning_clean AS (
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
      AND l.is_need_attend = 1 AND l.begin_time >= '2026-02-27'
      AND l.clazz_lesson_number > 0
    GROUP BY 1,2,3
), metric_slot_end AS (
    SELECT slot_at, min(end_at) AS earliest_end, max(end_at) AS latest_end
    FROM metric_learning_clean WHERE end_at > slot_at
    GROUP BY 1
), metric_call_windows AS (
    SELECT s.qici, s.qudao, s.grade,
           CASE WHEN count_if(s.lesson_no = 1) = 1
                THEN min(if(s.lesson_no = 1, s.start_at, NULL)) END AS first_start,
           -- 初三按第二节开课，高一至高三按第一节开课。其余年级保留首节下课口径。
           CASE WHEN s.grade = '初三' THEN
                    CASE WHEN count_if(s.lesson_no = 2) = 1
                         THEN min(if(s.lesson_no = 2, s.start_at, NULL)) END
                WHEN s.grade IN ('高一', '高二', '高三') THEN
                    CASE WHEN count(*) = 1 THEN min(s.start_at) END
                WHEN count(*) = 1 AND min(e.earliest_end) = max(e.latest_end)
                    THEN min(e.earliest_end)
           END AS post_start
    FROM metric_schedule s LEFT JOIN metric_slot_end e ON date_trunc('minute', s.start_at) = e.slot_at
    WHERE s.lesson_no = 1 OR (s.grade = '初三' AND s.lesson_no = 2)
    GROUP BY 1,2,3
), metric_watch_per_lesson AS (
    SELECT b.period_name, b.lead_id, b.user_id, b.employee_email_prefix, b.channel_map, b.grade_1, s.lesson_no,
           count(DISTINCT if(l.watch_seconds > 0, l.clazz_lesson_number, NULL)) AS watched_lessons,
           max(l.watch_seconds) AS longest_watch
    FROM scoped_metric_leads b
    JOIN metric_schedule s ON b.period_name = s.qici AND b.channel_map = s.qudao AND b.grade_1 = s.grade
    JOIN metric_learning_clean l ON b.user_id = l.user_number AND date_trunc('minute', s.start_at) = l.slot_at
    WHERE b.eligible_ownerships = 1
    GROUP BY 1,2,3,4,5,6,7
), metric_watch AS (
    SELECT period_name, lead_id, user_id, employee_email_prefix, channel_map, grade_1,
           sum(if(watched_lessons = 1, longest_watch, 0)) AS watch_seconds,
           sum(longest_watch) AS watch_upper_seconds,
           count_if(watched_lessons > 1) AS watch_ambiguous
    FROM metric_watch_per_lesson GROUP BY 1,2,3,4,5,6
), metric_call_source AS (
    SELECT c.lead_id, c.user_number, c.section_assign_employee_email_prefix,
           c.call_id, c.call_time, c.call_duration,
           try(date_parse(replace(concat(c.lead_group_period_year, c.lead_group_period_term), '期', ''), '%Y%m%d')) AS group_period_at
    FROM service_dw.app_h_crm_lead_employee_workload_detail_hf c
    WHERE c.dt = format_datetime(now() - interval '2' hour, 'YYYYMMdd')
      AND c.hour = format_datetime(now() - interval '3' hour, 'HH')
      AND cast(c.call_status AS varchar) = '1' AND c.call_time >= '2026-02-27'
      AND c.lead_id > 0 AND nullif(trim(c.call_id), '') IS NOT NULL
), metric_calls AS (
    SELECT src.lead_id, src.user_number, src.section_assign_employee_email_prefix,
           CASE
               WHEN cast(src.group_period_at AS date) BETWEEN date '2026-07-14' AND date '2026-07-19' THEN '20260716期'
               WHEN cast(src.group_period_at AS date) BETWEEN date '2026-07-20' AND date '2026-07-25' THEN '20260722期'
               WHEN cast(src.group_period_at AS date) BETWEEN date '2026-07-26' AND date '2026-07-31' THEN '20260728期'
               WHEN cast(src.group_period_at AS date) BETWEEN date '2026-08-01' AND date '2026-08-06' THEN '20260803期'
               WHEN cast(src.group_period_at AS date) BETWEEN date '2026-08-07' AND date '2026-08-12' THEN '20260808期'
               WHEN cast(src.group_period_at AS date) BETWEEN date '2026-08-13' AND date '2026-08-18' THEN '20260815期'
               ELSE concat(date_format(date_trunc('week', src.group_period_at) + interval '4' day, '%Y%m%d'), '期')
           END AS period_name,
           src.call_id, min(try_cast(src.call_time AS timestamp)) AS call_at,
           min(try_cast(src.call_duration AS bigint)) AS seconds
    FROM metric_call_source src
    GROUP BY 1,2,3,4,5
    HAVING min(try_cast(src.call_time AS timestamp)) = max(try_cast(src.call_time AS timestamp))
       AND min(try_cast(src.call_duration AS bigint)) = max(try_cast(src.call_duration AS bigint))
       AND min(try_cast(src.call_duration AS bigint)) > 0
), metric_call_durations AS (
    SELECT b.period_name, b.lead_id, b.user_id, b.employee_email_prefix, b.channel_map, b.grade_1,
           sum(if(f.first_start IS NOT NULL,
                 greatest(0, least(c.seconds, date_diff('second', c.call_at, f.first_start))), 0)) AS pre_seconds,
           sum(if(f.post_start IS NOT NULL,
                 greatest(0, c.seconds - greatest(0, date_diff('second', c.call_at, f.post_start))), 0)) AS post_seconds
    FROM scoped_metric_leads b
    JOIN metric_call_windows f ON b.period_name = f.qici AND b.channel_map = f.qudao AND b.grade_1 = f.grade
    JOIN metric_calls c ON c.period_name = b.period_name AND c.lead_id = b.lead_id AND c.user_number = b.user_id
      AND c.section_assign_employee_email_prefix = b.employee_email_prefix
    WHERE b.eligible_ownerships = 1
    GROUP BY 1,2,3,4,5,6
), lead_metrics AS (
    SELECT b.*, f.first_start, f.post_start, w.watch_seconds, w.watch_upper_seconds, w.watch_ambiguous,
           if(c.pre_seconds > 300, 1, 0) AS pre_class_5m_num,
           if(c.pre_seconds > 300, b.converted, 0) AS pre_class_5m_conversion_num,
           if(c.post_seconds > 600, 1, 0) AS post_class_10m_num,
           if(c.post_seconds > 600, b.converted, 0) AS post_class_10m_conversion_num,
           if(w.watch_seconds > 3600, 1, 0) AS learn_60m_num,
           if(w.watch_seconds > 3600, b.converted, 0) AS learn_60m_conversion_num
    FROM scoped_metric_leads b
    LEFT JOIN metric_call_windows f ON b.period_name = f.qici AND b.channel_map = f.qudao AND b.grade_1 = f.grade
    LEFT JOIN metric_call_durations c ON b.period_name = c.period_name AND b.lead_id = c.lead_id
      AND b.user_id = c.user_id AND b.employee_email_prefix = c.employee_email_prefix
      AND b.channel_map IS NOT DISTINCT FROM c.channel_map AND b.grade_1 IS NOT DISTINCT FROM c.grade_1
    LEFT JOIN metric_watch w ON b.period_name = w.period_name AND b.lead_id = w.lead_id
      AND b.user_id = w.user_id AND b.employee_email_prefix = w.employee_email_prefix
      AND b.channel_map IS NOT DISTINCT FROM w.channel_map AND b.grade_1 IS NOT DISTINCT FROM w.grade_1
), new_counts AS (
    SELECT period_name, channel_map, rule_name, grade_1, depart_1, depart, jingli, zhuguan, employee_email_name,
           sum(pre_class_5m_num) AS pre_class_5m_num,
           sum(pre_class_5m_conversion_num) AS pre_class_5m_conversion_num,
           sum(post_class_10m_num) AS post_class_10m_num,
           sum(post_class_10m_conversion_num) AS post_class_10m_conversion_num,
           sum(learn_60m_num) AS learn_60m_num,
           sum(learn_60m_conversion_num) AS learn_60m_conversion_num
    FROM lead_metrics GROUP BY 1,2,3,4,5,6,7,8,9
)
--------------------------5min比例、外呼次数、外呼接通次数

---------------------------crm首call任务

---------------------------------首节到课




-----------------------整合 


select
    fre.*,
    dense_rank() over (order by fre.period_name desc) as period_rank
from (

    select
        frh.period_name,
        frh.channel_map,
        frh.rule_name,
        frh.grade_1,
        frh.depart_1,
        frh.depart,
        coalesce(nullif(trim(cast(frh.jingli as varchar)), ''), '未知经理') as jingli,
        coalesce(nullif(trim(cast(frh.zhuguan as varchar)), ''), '未知主管') as zhuguan,
        frh.employee_email_name,
        case
            when coalesce(frh.lead_count, 0) > 0
              or coalesce(frh.can_renew_ds_count_a, 0) > 0
            then frh.employee_email_name
            else null
        end as current_take_employee_email_name,
        case
            when coalesce(frh.lead_count, 0) > 0
              or coalesce(frh.can_renew_ds_count_a, 0) > 0
            then 1
            else 0
        end as current_take_headcount_row,
        frh.lead_count,
        frh.can_renew_ds_count_a,
        frh.friend_lead,
        frh.shengou_lead,
        frh.shuanggou_lead,
        frh.sg_payers,
        frh.ssg_payers,
        frh.AB_lead,
        frh.AB_zhuan,
        frh.first_call_in_48h,
        frh.is_long_call,
        frh.is_f_call,
        frh.is_5m_call,
        frh.is_20m_call,
        frh.is_40m_call,
        frh.long_call_z,
        frh.call_20m_z,
        frh.call_40m_z,
        frh.call_5m_z,
        frh.daoke_1,
        frh.first_lesson_attendance_num,
        frh.first_lesson_attendance_den,
        frh.deep_effective_attendance_num,
        frh.deep_effective_attendance_den,
        frh.double_effective_attendance_num,
        frh.double_effective_attendance_den,
        frh.consultant_ab_share_num,
        frh.consultant_ab_share_den,
        frh.consultant_ab_conversion_num,
        frh.consultant_ab_conversion_den,
        frh.consultant_ab_valid_attendance_num,
        frh.consultant_ab_valid_attendance_den,
        frh.system_ab_share_num,
        frh.system_ab_share_den,
        frh.system_ab_conversion_num,
        frh.system_ab_conversion_den,
        frh.system_ab_valid_attendance_num,
        frh.system_ab_valid_attendance_den,
        frh.pay_users,
        frh.pay_users_on_period,
        frh.pay_users_not_on_period,
        frh.pay_user_subs,
        frh.pay_user_subs_on_period,
        frh.pay_user_subs_not_on_period,
        frh.pay_user_subs_joint,
        frh.pay_user_subs_joint_onp,
        frh.pay_user_subs_joint_nonp,
        frh.trade_income,
        frh.trade_refund,
        frh.trade_profit,
        frh.xb_trade_income,
        frh.xb_trade_profit,
        frh.kk_trade_income,
        frh.pre_refund,
        frh.s_lead,
        case
            when frh.employee_podan_flag_all > 0
             and frh.rn_employee_podan_all = 1 then 1
            else 0
        end as podan,
        case
            when frh.employee_podan_flag_all > 0
             and frh.rn_employee_podan_all = 1 then 1
            else 0
        end as podan_employee_once,
        frh.name1,
        coalesce(nullif(trim(cast(frh.xiaozu as varchar)), ''), '未知主管') as xiaozu,
        coalesce(nullif(trim(cast(frh.jingli_11 as varchar)), ''), '未知经理') as jingli_11,
        frh.cb_cb,
        frh.gl_gl,
        frh.pre_class_5m_num,
        frh.pre_class_5m_conversion_num,
        frh.post_class_10m_num,
        frh.post_class_10m_conversion_num,
        frh.learn_60m_num,
        frh.learn_60m_conversion_num,
        frh.channel_mix_cnt_all,
        frh.employee_total_lead_count_all,
        case
            when frh.employee_total_lead_count_all > 0
             and frh.rn_employee_channel_all = 1 then 1
            else 0
        end as jieliang_channel_row_all,
        case
            when frh.employee_total_lead_count_all > 0
             and frh.channel_mix_cnt_all >= 2
             and frh.rn_employee_channel_all = 1 then 1
            else 0
        end as mix_channel_row_all,
        case
            when frh.employee_total_lead_count_all > 0
             and frh.rn_employee_all = 1 then 1
            else 0
        end as jieliang_true_once_all,
        case
            when frh.employee_total_lead_count_all > 0
             and frh.channel_mix_cnt_all >= 2
             and frh.rn_employee_all = 1 then 1
            else 0
        end as mix_employee_once_all,
        case
            when frh.employee_total_lead_count_all > 0
             and frh.rn_employee_all = 1 then frh.channel_mix_cnt_all - 1
            else 0
        end as mix_extra_once_all,
        case
            when frh.employee_total_lead_count_all > 0
             and frh.rn_employee_channel_all = 1
            then cast(1.0 / frh.channel_mix_cnt_all as decimal(18, 6))
            else cast(0 as decimal(18, 6))
        end as jieliang_weight_row_all
    from (

    select
        feb.*,
        sum(
            case
                when feb.rn_employee_channel_base = 1 and feb.channel_lead_count_all > 0 then 1
                else 0
            end
        ) over (
            partition by feb.period_name, feb.depart, feb.employee_email_name
        ) as channel_mix_cnt_all,
        feb.rn_employee_channel_base as rn_employee_channel_all,
        row_number() over (
            partition by feb.period_name, feb.depart, feb.employee_email_name
            order by feb.channel_map, feb.rule_name, feb.grade_1
        ) as rn_employee_all,
        max(coalesce(feb.podan, 0)) over (
            partition by feb.period_name, feb.depart, feb.employee_email_name
        ) as employee_podan_flag_all,
        row_number() over (
            partition by feb.period_name, feb.depart, feb.employee_email_name
            order by
                case when coalesce(feb.podan, 0) > 0 then 0 else 1 end,
                feb.channel_map,
                feb.rule_name,
                feb.grade_1
        ) as rn_employee_podan_all
    from (

    select
        fr.*,
        max(coalesce(fr.lead_count, 0)) over (
            partition by fr.period_name, fr.depart, fr.employee_email_name, fr.channel_map
        ) as channel_lead_count_all,
        sum(coalesce(fr.lead_count, 0)) over (
            partition by fr.period_name, fr.depart, fr.employee_email_name
        ) as employee_total_lead_count_all,
        row_number() over (
            partition by fr.period_name, fr.depart, fr.employee_email_name, fr.channel_map
            order by fr.rule_name, fr.grade_1, fr.employee_email_name
        ) as rn_employee_channel_base
    from (

    select *
    from (

select
    row_number() over (
        partition by zz.period_name, zz.channel_map, zz.rule_name, zz.grade_1, zz.depart_1, zz.depart, zz.jingli, zz.zhuguan, zz.employee_email_name
        order by org.priority
    ) as org_rn,
    zz.period_name,
    zz.channel_map,
    zz.rule_name,
    zz.grade_1,
    zz.depart_1,
    zz.depart,
    coalesce(org.jingli, zz.jingli) as jingli,
    coalesce(org.xiaozu, zz.zhuguan) as zhuguan,
    zz.employee_email_name,
    zz.lead_count,
    zz.can_renew_ds_count_a,
    zz.friend_lead,
    zz.shengou_lead,
    zz.shuanggou_lead,
    zz.sg_payers,
    zz.ssg_payers,
    zz.AB_lead,
    zz.AB_zhuan,
    zz.first_call_in_48h,
    zz.is_long_call,
    zz.is_f_call,
    zz.is_5m_call,
    zz.is_20m_call,
    zz.is_40m_call,
    zz.long_call_z,
    zz.call_20m_z,
    zz.call_40m_z,
    zz.call_5m_z,
    zz.daoke_1,
    zz.first_lesson_attendance_num,
    zz.first_lesson_attendance_den,
    zz.deep_effective_attendance_num,
    zz.deep_effective_attendance_den,
    zz.double_effective_attendance_num,
    zz.double_effective_attendance_den,
    zz.consultant_ab_share_num,
    zz.consultant_ab_share_den,
    zz.consultant_ab_conversion_num,
    zz.consultant_ab_conversion_den,
    zz.consultant_ab_valid_attendance_num,
    zz.consultant_ab_valid_attendance_den,
    zz.system_ab_share_num,
    zz.system_ab_share_den,
    zz.system_ab_conversion_num,
    zz.system_ab_conversion_den,
    zz.system_ab_valid_attendance_num,
    zz.system_ab_valid_attendance_den,
    zz.pay_users,
    zz.pay_users_on_period,
    zz.pay_users_not_on_period,
    zz.pay_user_subs,
    zz.pay_user_subs_on_period,
    zz.pay_user_subs_not_on_period,
    zz.pay_user_subs_joint,
    zz.pay_user_subs_joint_onp,
    zz.pay_user_subs_joint_nonp,
    zz.trade_income,
    zz.trade_refund,
    zz.trade_profit,
    zz.xb_trade_income,
    zz.xb_trade_profit,
    zz.kk_trade_income,
    zz.pre_refund,
    coalesce(new_n.pre_class_5m_num, 0) AS pre_class_5m_num,
    coalesce(new_n.pre_class_5m_conversion_num, 0) AS pre_class_5m_conversion_num,
    coalesce(new_n.post_class_10m_num, 0) AS post_class_10m_num,
    coalesce(new_n.post_class_10m_conversion_num, 0) AS post_class_10m_conversion_num,
    coalesce(new_n.learn_60m_num, 0) AS learn_60m_num,
    coalesce(new_n.learn_60m_conversion_num, 0) AS learn_60m_conversion_num,
    case
        when zz.can_renew_ds_count_a >= 5 then zz.can_renew_ds_count_a
        else 0
    end as s_lead,
    case
        when zz.can_renew_ds_count_a >= 5 and zz.trade_income > 0 then 1
        else 0
    end as podan,
    case
        when zz.can_renew_ds_count_a >= 5 then zz.employee_email_name
        else '未知'
    end as name1,
    coalesce(org.xiaozu, zz.zhuguan) as xiaozu,
    coalesce(org.jingli, zz.jingli) as jingli_11,
    coalesce(ce.cost, cz.cost, 0) as cb_cb,
    coalesce(ce.goal, cz.goal, 0) as gl_gl
from (
select
    period_name,
	channel_map,
	rule_name,
	grade_1,
	depart_1,
    depart,
    jingli,-- 大组长
    zhuguan, -- 小组长
    employee_email_name,
    sum(lead_count) lead_count,
    sum(valid_lead_count) can_renew_ds_count_a,
    sum(is_friend_lead) friend_lead,
	sum(is_shengou) shengou_lead,
	sum(is_shuanggou) shuanggou_lead,
	sum(sg_payers) sg_payers,
	sum(ssg_payers) ssg_payers,
	 sum(AB_intention_level) AB_lead,
	 sum(AB_zhuanhua) AB_zhuan,
    sum(first_call_in_48h) first_call_in_48h,
   sum(is_long_call) is_long_call,
   sum(is_f_call) is_f_call,
	sum(is_5m_call) is_5m_call,sum(is_20m_call) is_20m_call,sum(is_40m_call) is_40m_call,
	sum(long_call_z) long_call_z,sum(call_20m_z) call_20m_z,sum(call_40m_z) call_40m_z,
	sum(call_5m_z) call_5m_z,
    sum(daoke1) daoke_1,
    sum(first_lesson_attendance_num) first_lesson_attendance_num,
    sum(first_lesson_attendance_den) first_lesson_attendance_den,
    sum(deep_effective_attendance_num) deep_effective_attendance_num,
    sum(deep_effective_attendance_den) deep_effective_attendance_den,
    sum(double_effective_attendance_num) double_effective_attendance_num,
    sum(double_effective_attendance_den) double_effective_attendance_den,
    sum(consultant_ab_share_num) consultant_ab_share_num,
    sum(consultant_ab_share_den) consultant_ab_share_den,
    sum(consultant_ab_conversion_num) consultant_ab_conversion_num,
    sum(consultant_ab_conversion_den) consultant_ab_conversion_den,
    sum(consultant_ab_valid_attendance_num) consultant_ab_valid_attendance_num,
    sum(consultant_ab_valid_attendance_den) consultant_ab_valid_attendance_den,
    sum(system_ab_share_num) system_ab_share_num,
    sum(system_ab_share_den) system_ab_share_den,
    sum(system_ab_conversion_num) system_ab_conversion_num,
    sum(system_ab_conversion_den) system_ab_conversion_den,
    sum(system_ab_valid_attendance_num) system_ab_valid_attendance_num,
    sum(system_ab_valid_attendance_den) system_ab_valid_attendance_den,
    sum(conversion_lead_count) pay_users,
    sum(same_lead_period_conversion_lead_count)  pay_users_on_period,
    sum(conversion_lead_count-same_lead_period_conversion_lead_count) pay_users_not_on_period,
    sum(subject_count) pay_user_subs,
    sum(same_lead_period_subject_count) pay_user_subs_on_period,
    sum(subject_count-same_lead_period_subject_count) pay_user_subs_not_on_period,
    sum(lb_subject_count) pay_user_subs_joint,
    sum(same_lead_period_lb_subject_count) pay_user_subs_joint_onp,
    sum(lb_subject_count-same_lead_period_lb_subject_count) pay_user_subs_joint_nonp,
    sum(income_amount/100) trade_income,
    sum(in_pay_period_refund_amount/100+non_pay_period_refund_amount/100) trade_refund,
    sum(income_amount/100-in_pay_period_refund_amount/100-non_pay_period_refund_amount/100) trade_profit,
    sum(same_lead_period_income_amount/100) xb_trade_income,
    sum(same_lead_period_income_amount/100-same_lead_period_refund_amount/100) xb_trade_profit,
    sum(income_amount/100-same_lead_period_income_amount/100) kk_trade_income,
    sum(non_pay_period_refund_amount/100) pre_refund
from (

    select
        base_raw.*,
        case
            when cast(valid_lead_count as varchar) = '1'
             and period_name >= '20260306期'
             and first_lesson_attended = 1 then 1
            else 0
        end as first_lesson_attendance_num,
        case
            when cast(valid_lead_count as varchar) = '1'
             and period_name >= '20260306期' then 1
            else 0
        end as first_lesson_attendance_den,
        case
            when cast(valid_lead_count as varchar) = '1'
             and period_name >= '20260306期'
             and has_reached_shengou = 1
             and first_lesson_attended = 1 then 1
            else 0
        end as deep_effective_attendance_num,
        case
            when cast(valid_lead_count as varchar) = '1'
             and period_name >= '20260306期'
             and has_reached_shengou = 1 then 1
            else 0
        end as deep_effective_attendance_den,
        case
            when cast(valid_lead_count as varchar) = '1'
             and period_name >= '20260306期'
             and has_reached_shuanggou = 1
             and first_lesson_attended = 1 then 1
            else 0
        end as double_effective_attendance_num,
        case
            when cast(valid_lead_count as varchar) = '1'
             and period_name >= '20260306期'
             and has_reached_shuanggou = 1 then 1
            else 0
        end as double_effective_attendance_den,
        case
            when cast(valid_lead_count as varchar) = '1'
             and consultant_ab_flag = 1 then 1
            else 0
        end as consultant_ab_share_num,
        case
            when cast(valid_lead_count as varchar) = '1' then 1
            else 0
        end as consultant_ab_share_den,
        case
            when cast(valid_lead_count as varchar) = '1'
             and consultant_ab_flag = 1
             and coalesce(conversion_lead_count, 0) > 0 then 1
            else 0
        end as consultant_ab_conversion_num,
        case
            when cast(valid_lead_count as varchar) = '1'
             and consultant_ab_flag = 1 then 1
            else 0
        end as consultant_ab_conversion_den,
        case
            when cast(valid_lead_count as varchar) = '1'
             and period_name >= '20260306期'
             and consultant_ab_flag = 1
             and first_lesson_valid_attended = 1 then 1
            else 0
        end as consultant_ab_valid_attendance_num,
        case
            when cast(valid_lead_count as varchar) = '1'
             and period_name >= '20260306期'
             and consultant_ab_flag = 1 then 1
            else 0
        end as consultant_ab_valid_attendance_den,
        case
            when cast(valid_lead_count as varchar) = '1'
             and system_ab_flag = 1 then 1
            else 0
        end as system_ab_share_num,
        case
            when cast(valid_lead_count as varchar) = '1' then 1
            else 0
        end as system_ab_share_den,
        case
            when cast(valid_lead_count as varchar) = '1'
             and system_ab_flag = 1
             and coalesce(conversion_lead_count, 0) > 0 then 1
            else 0
        end as system_ab_conversion_num,
        case
            when cast(valid_lead_count as varchar) = '1'
             and system_ab_flag = 1 then 1
            else 0
        end as system_ab_conversion_den,
        case
            when cast(valid_lead_count as varchar) = '1'
             and period_name >= '20260306期'
             and system_ab_flag = 1
             and first_lesson_valid_attended = 1 then 1
            else 0
        end as system_ab_valid_attendance_num,
        case
            when cast(valid_lead_count as varchar) = '1'
             and period_name >= '20260306期'
             and system_ab_flag = 1 then 1
            else 0
        end as system_ab_valid_attendance_den
    from (
select
data.*,
case when data.first_call_time_diff_hour >= 0 and data.first_call_time_diff_hour <= 48 and data.valid_lead_count > 0 then 1 else 0 end as first_call_in_48h,
case when data.valid_lead_count = '1' then coalesce(call_c.is_long_call, 0) else 0 end as is_long_call,
case when data.valid_lead_count = '1' then coalesce(f_call0.call_answer_lead_count, 0) else 0 end as is_f_call,
case when call_c.call_duration_1 >= 30 and call_c.call_duration_1 < 1200 then 1 else 0 end  as is_5m_call,
case when call_c.call_duration_1 >= 1200 and call_c.call_duration_1 < 2400 then 1 else 0 end  as is_20m_call,
case when call_c.call_duration_1 >= 2400 then 1 else 0 end as is_40m_call,
case when data.valid_lead_count = '1' and conversion_lead_count = '1' then coalesce(call_c.is_long_call, 0) else 0 end as long_call_z,
case when  conversion_lead_count = '1' and call_c.call_duration_1 >= 30 and call_c.call_duration_1 < 1200 then 1 else 0 end as call_5m_z,	
case when  conversion_lead_count = '1' and call_c.call_duration_1 >= 1200 and call_c.call_duration_1 < 2400 then 1 else 0 end as call_20m_z,
case when  conversion_lead_count = '1' and call_c.call_duration_1 >= 2400 then 1 else 0 end as call_40m_z,	
	---------------到课用的渠道！！
	case
            when data.channel_map = '曹忆' then coalesce(daoke_flags.daoke_3, 0)
            else coalesce(daoke_flags.daoke_1, 0)
        end as daoke1,
        coalesce(first_lesson_attendance.first_lesson_attended, 0) as first_lesson_attended,
        coalesce(first_lesson_attendance.first_lesson_valid_attended, 0) as first_lesson_valid_attended
    from data
left join (

    select
        dk.period_name,
        dk.employee_email_prefix,
        dk.lead_id,
        dk.user_id,
        dk.channel_map,
        max(case when cast(ke.ke_1 as varchar) = '3' and dk.live_learn_duration > 0 then 1 else 0 end) as daoke_3,
        max(case when cast(ke.ke_1 as varchar) = '1' and dk.live_learn_duration > 0 then 1 else 0 end) as daoke_1

    from (
        select distinct 
            t1.period_name,
            t1.employee_email_prefix,
            t1.lead_id,
            t1.user_id,
            t1.channel_map,
            t1.grade_1,
            t2.live_learn_duration,
		    t2.is_valid_live_learn,
		    t2.begin_time,
		    t2.dow
        from (
            select 
                lead_id,
                user_id,
                employee_email_prefix,
                period_name,
                channel_map,
                grade_1
            from data 
            group by lead_id, user_id, employee_email_prefix, period_name, channel_map, grade_1
        ) t1
        left join (
            select 
                tlearn.user_number,
                tlearn.begin_time,
                substr(tlearn.begin_time, 12, 5) as ke_time,
coalesce(
    case
    when cast(tlearn.begin_time as date) between date '2026-07-14' and date '2026-07-19' then '20260716期'
    when cast(tlearn.begin_time as date) between date '2026-07-20' and date '2026-07-25' then '20260722期'
    when cast(tlearn.begin_time as date) between date '2026-07-26' and date '2026-07-31' then '20260728期'
    when cast(tlearn.begin_time as date) between date '2026-08-01' and date '2026-08-06' then '20260803期'
    when cast(tlearn.begin_time as date) between date '2026-08-07' and date '2026-08-12' then '20260808期'
    when cast(tlearn.begin_time as date) between date '2026-08-13' and date '2026-08-18' then '20260815期'
    else null
    end,
    case
	when cast(tlearn.begin_time as date) >= date '2026-02-25' and cast(tlearn.begin_time as date) <= date '2026-03-02' then '20260227期'
	when cast(tlearn.begin_time as date) >= date '2026-02-17' and cast(tlearn.begin_time as date) <= date '2026-02-24' then '20260220期'
	when cast(tlearn.begin_time as date) >= date '2026-02-09' and cast(tlearn.begin_time as date) <= date '2026-02-16' then '20260213期'
	when cast(tlearn.begin_time as date) >= date '2026-02-03' and cast(tlearn.begin_time as date) <= date '2026-02-08' then '20260206期'
    -- 对于其他日期，使用原有的周逻辑
    else 
        case 
            when day_of_week(cast(tlearn.begin_time as date)) = 2
                then date_format(date_trunc('week', cast(tlearn.begin_time as date)) + interval '4' day, '%Y%m%d') || '期'
            else date_format(date_trunc('week', cast(tlearn.begin_time as date)) + interval '4' day, '%Y%m%d') || '期'
        end
    end
) as qici,
                mod(date_diff('day', cast('2021-02-01' as date), cast(tlearn.begin_time as date)), 7) as dow,
                tlearn.is_need_attend,
                tlearn.live_learn_duration,
                tlearn.is_valid_live_learn
            from service_dw.dws_service_user_learn_detail_hf
              tlearn
            where tlearn.dt = date_format(now() - interval '2' hour, '%Y%m%d')
                and tlearn.hour = date_format(now() - interval '3' hour, '%H')
                and tlearn.course_first_level_department_name = 'H业务线'
                and tlearn.course_second_level_department_name in ('精品班学部','市场部','青橙项目部')
                and tlearn.is_need_attend = 1
        ) t2 on t1.period_name = t2.qici and t1.user_id = t2.user_number) dk
	left join temp_table.lvshuai01_daoke_1_6_t ke on dk.period_name = ke.qici and dk.channel_map = ke.channel and dk.grade_1 = ke.grade and dk.begin_time = ke.begin_time
    group by
        dk.period_name,
        dk.employee_email_prefix,
        dk.lead_id,
        dk.user_id,
        dk.channel_map

) daoke_flags
  on daoke_flags.user_id = data.user_id
 and daoke_flags.lead_id = data.lead_id
 and daoke_flags.employee_email_prefix = data.employee_email_prefix
 and daoke_flags.period_name = data.period_name
 and daoke_flags.channel_map = data.channel_map
left join (

    select 
        sub.user_number as user_number,
        sub.lead_id,
        sub.section_assign_employee_email_prefix,
        max(case when sub.call_duration > 300 then 1 else 0 end) as is_long_call,
        sum(sub.call_duration) as call_duration_1,
        sum(case when sub.call_status in ('1','0') then 1 else 0 end) as zong_call_ci_1,
        sum(case when sub.call_status = '1' then 1 else 0 end) as call_status_1
    from (
        select distinct 
            wf.user_number,
            wf.lead_id,
            wf.section_assign_employee_email_prefix,
            wf.call_duration,
            wf.call_status,
            wf.call_time,
            wf.call_type_name,
            wf.data_source,
            wf.msg_type_name
        from service_dw.app_h_crm_lead_employee_workload_detail_hf wf
        where wf.dt = format_datetime(now() - interval '2' hour, 'YYYYMMdd') 
            and wf.hour = format_datetime(now() - interval '3' hour, 'HH')
    ) sub
    group by 1,2,3
) call_c on call_c.user_number = data.user_id and call_c.section_assign_employee_email_prefix = data.employee_email_prefix and call_c.lead_id = data.lead_id
left join (

select 
     a.user_id 
	,b.employee_email_name assign_employee_email_name
	,case when sum(if(first_call_status=3,1,0)) > 0 then 1 else 0 end as call_answer_lead_count
	from  
	    (select 
	        distinct user_id
	        ,first_call_status	--	int	首call状态 1.未开始 2.进行中 3.已完成 4.未完成
	        ,expired_time --过期时间点
	        ,finished_time --完成时间点
	        ,start_time --开始时间点
	        ,task_generate_rule_type --任务类型 2 顾问首call
	        ,task_rule_config
	        ,condition_relation --完成条件间关系：1-AND（所有条件都要满足），2-OR（任意条件满足即可）
	        ,is_del
	        ,account_id --顾问id
-- 	        ,org_number
	        ,task_tag --任务当前标签：1-有效，2-无效
	        ,biz_number --期次id
	        ,create_time
	        ,update_time
            from gaotu_crm_offline_statistics.app_mcrm_first_call_task_hf
	        where  dt=format_datetime(NOW()-interval '2' hour,'YYYYMMdd') and hour=format_datetime(NOW()-interval '3' hour,'HH' )
	        and start_time > '2026-01-01'
	        and is_del = 0
		 ) a
	left join (select account_id,employee_email_name
from finance_dw.dim_finance_employee_df
where  dt=format_datetime(NOW()-interval '24' hour,'YYYYMMdd')
and first_level_department_name = 'H业务线'
and second_level_department_name  = '市场部'
and third_level_department_name = '市场顾问部') b  on a.account_id = b.account_id
	group by a.user_id,b.employee_email_name
) f_call0 on f_call0.assign_employee_email_name = data.employee_email_name and f_call0.user_id = data.user_id 
left join (

    select
        lead_period.lead_id,
        lead_period.user_id,
        lead_period.employee_email_prefix,
        lead_period.period_name,
        lead_period.channel_map,
        lead_period.grade_1,
        case
            when sum(
                case
                    when ke.ke_1 = '1'
                     and learn.live_learn_duration > 0 then 1
                    else 0
                end
            ) > 0 then 1
            else 0
        end as first_lesson_attended,
        case
            when sum(
                case
                    when ke.ke_1 = '1'
                     and cast(learn.is_valid_live_learn as varchar) = '1' then 1
                    else 0
                end
            ) > 0 then 1
            else 0
        end as first_lesson_valid_attended
    from (
        select
            lead_id,
            user_id,
            employee_email_prefix,
            period_name,
            channel_map,
            grade_1,
            cast(date_parse(substr(period_name, 1, 8), '%Y%m%d') as date) as period_date
        from data
        where cast(valid_lead_count as varchar) = '1'
          and period_name >= '20260306期'
        group by
            lead_id,
            user_id,
            employee_email_prefix,
            period_name,
            channel_map,
            grade_1,
            cast(date_parse(substr(period_name, 1, 8), '%Y%m%d') as date)
    ) lead_period
    join (

    select
        qudao,
        begin_time,
        qici,
        grade,
        cast(ke_1 as varchar) as ke_1
    from (
        select
            ke.*,
            row_number() over (
                partition by ke.qici, ke.qudao, ke.grade, ke.begin_time
                order by cast(ke.ke_1 as varchar), ke.channel
            ) as rn
        from temp_table.lvshuai01_daoke_1_6_t ke
        where ke.qici >= '20260306期'
    ) t
    where rn = 1
) ke
      on lead_period.period_name = ke.qici
     and lead_period.channel_map = ke.qudao
     and lead_period.grade_1 = ke.grade
    left join (

    select
        learn_source.user_number,
        learn_source.begin_time,
        cast(learn_source.begin_time as date) as begin_date,
        learn_source.live_learn_duration,
        learn_source.is_valid_live_learn
    from service_dw.dws_service_user_learn_detail_hf learn_source
    where learn_source.dt = date_format(now() - interval '2' hour, '%Y%m%d')
      and learn_source.hour = date_format(now() - interval '2' hour, '%H')
      and learn_source.course_first_level_department_name = 'H业务线'
      and learn_source.course_second_level_department_name in ('精品班学部','市场部','青橙项目部')
      and learn_source.is_need_attend = 1
) learn
      on cast(lead_period.user_id as varchar) = cast(learn.user_number as varchar)
     and date_format(cast(learn.begin_time as timestamp), '%Y-%m-%d %H:%i:00') = ke.begin_time
     and learn.begin_date >= lead_period.period_date - interval '3' day
     and learn.begin_date < lead_period.period_date + interval '4' day
    group by
        lead_period.lead_id,
        lead_period.user_id,
        lead_period.employee_email_prefix,
        lead_period.period_name,
        lead_period.channel_map,
        lead_period.grade_1
) first_lesson_attendance
  on first_lesson_attendance.lead_id = data.lead_id
 and cast(first_lesson_attendance.user_id as varchar) = cast(data.user_id as varchar)
 and first_lesson_attendance.employee_email_prefix = data.employee_email_prefix
 and first_lesson_attendance.period_name = data.period_name
 and first_lesson_attendance.channel_map = data.channel_map
 and first_lesson_attendance.grade_1 = data.grade_1
) base_raw
) base
group by
    period_name,
	channel_map,
	rule_name,
	 grade_1,
	 depart_1,
    depart,
    jingli,-- 大组长
    zhuguan, -- 小组长
    employee_email_name
) zz
left join new_counts new_n
  on new_n.period_name = zz.period_name
 and new_n.channel_map is not distinct from zz.channel_map
 and new_n.rule_name is not distinct from zz.rule_name
 and new_n.grade_1 is not distinct from zz.grade_1
 and new_n.depart_1 is not distinct from zz.depart_1
 and new_n.depart is not distinct from zz.depart
 and new_n.jingli is not distinct from zz.jingli
 and new_n.zhuguan is not distinct from zz.zhuguan
 and new_n.employee_email_name is not distinct from zz.employee_email_name
left join (

    select
        qici,
        channel,
        grade,
        max(coalesce(cost, 0)) as cost,
        max(coalesce(goal, 0)) as goal
    from temp_table.lvshuai01_cost
    where grade <> '0'
    group by qici, channel, grade
) ce
  on ce.channel = zz.channel_map
 and ce.grade = zz.grade_1
 and ce.qici = zz.period_name
left join (

    select
        qici,
        channel,
        max(coalesce(cost, 0)) as cost,
        max(coalesce(goal, 0)) as goal
    from temp_table.lvshuai01_cost
    where grade = '0'
    group by qici, channel
) cz
  on cz.channel = zz.channel_map
 and cz.qici = zz.period_name
 and ce.channel is null
left join (

    select
        qici,
        department,
        employee_email_name,
        xiaozu,
        jingli,
        0 as priority
    from (

    select
        qici,
        department,
        employee_email_name,
        xiaozu,
        jingli
    from (
        select
            nullif(trim(cast(jg.qici as varchar)), '') as qici,
            nullif(trim(cast(jg.department as varchar)), '') as department,
            nullif(trim(cast(jg.employee_email_name as varchar)), '') as employee_email_name,
            nullif(trim(cast(jg.xiaozu as varchar)), '') as xiaozu,
            nullif(trim(cast(jg.jingli as varchar)), '') as jingli,
            row_number() over (
                partition by
                    nullif(trim(cast(jg.qici as varchar)), ''),
                    nullif(trim(cast(jg.department as varchar)), ''),
                    nullif(trim(cast(jg.employee_email_name as varchar)), '')
                order by
                    case when nullif(trim(cast(jg.xiaozu as varchar)), '') is not null then 0 else 1 end,
                    nullif(trim(cast(jg.xiaozu as varchar)), ''),
                    nullif(trim(cast(jg.jingli as varchar)), '')
            ) as rn
        from temp_table.lvshuai01_jiagou_db jg
    ) t
    where rn = 1
) jiagou_period
    union all
    select
        cast(null as varchar) as qici,
        cast(null as varchar) as department,
        employee_email_name,
        xiaozu,
        jingli,
        1 as priority
    from (

    select
        employee_email_name,
        xiaozu,
        jingli
    from (
        select
            zx.*,
            row_number() over (
                partition by zx.employee_email_name
                order by
                    case
                        when zx.department = '郑州顾问部' then 1
                        when zx.department = '西安一部' then 2
                        when zx.department = '西安二部' then 3
                        else 9
                    end,
                    zx.employee_email_prefix,
                    zx.xiaozu,
                    zx.jingli
            ) as rn
        from temp_table.lvshuai01_jiagou_zx zx
        where cast(zx.zaizhi as varchar) = '1'
          and zx.department in ('郑州顾问部', '西安一部', '西安二部')
    ) t
    where rn = 1
) zx_active
) org
  on org.employee_email_name = zz.employee_email_name
 and (
      (org.priority = 0 and org.qici = zz.period_name and org.department = zz.depart)
      or org.priority = 1
 )
where zz.period_name >= '20260306期'
) final_result_org_ranked
    where org_rn = 1
) fr
) feb
) frh
) fre
