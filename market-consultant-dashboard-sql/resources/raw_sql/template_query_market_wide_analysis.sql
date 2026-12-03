-----------------------------------APP登录
with denglu_app as 
(
    select distinct 
        user_latest.user_number,
        user_latest.last_event_time,
        user_latest.product_name,
        user_latest.appliction_name,
        case when user_latest.event_timestamp >= now() - interval '7' day and user_latest.appliction_name in ('PC客户端','APP','PC') then 1 else 0 end as is_app_denglu,
        user_latest.event_timestamp,
        now() - interval '7' day as seven_days_ago,
        date_diff('day', cast(user_latest.event_timestamp as date), current_date) as days_diff_simple
    from 
    (
        select
            ul.user_number,
            ul.last_event_time,
            ul.product_name,
            ul.appliction_name,
            try(date_parse(ul.last_event_time, '%Y-%m-%d %H:%i:%s:%f')) as event_timestamp
        from (
            select *,
                row_number() over (partition by user_number order by try(date_parse(last_event_time, '%Y-%m-%d %H:%i:%s:%f')) desc) as rn
            from dw.dim_cstm_active_user_c_appliction_mb_df
            where dt = format_datetime(now() - interval '24' hour, 'YYYYMMdd') 
                and product_name in ('高途','规划精品')
        ) ul
        where rn = 1
    ) user_latest
)
------------------------用户最新登录设备
,app_ph as 
(
    select distinct 
        user_latest.user_number,
        user_latest.last_event_time,
        user_latest.last_app_channel
    from 
    (
        select
            ul.user_number,
            ul.last_event_time,
            ul.last_app_channel,
            try(date_parse(ul.last_event_time, '%Y-%m-%d %H:%i:%s:%f')) as event_timestamp
        from (
            select *,
                row_number() over (partition by user_number order by try(date_parse(last_event_time, '%Y-%m-%d %H:%i:%s:%f')) desc) as rn
            from dw.dim_cstm_active_user_c_appliction_mb_df
            where dt = format_datetime(now() - interval '24' hour, 'YYYYMMdd') 
                and appliction_name = 'APP'
        ) ul
        where rn = 1
    ) user_latest
)
------------------------基础数据	
,src AS (
    select t1.*
    from bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df t1
    where t1.dt = format_datetime(now() - interval '2' hour, 'YYYYMMdd')
      and t1.hour = format_datetime(now() - interval '2' hour, 'HH')
      and t1.section_assign_employee_first_level_department_name = 'H业务线'
      and t1.section_assign_employee_second_level_department_name = '市场部'
      and t1.section_assign_employee_third_level_department_name = '市场顾问部'
      and t1.period_mapping_first_level_department_name = 'H业务线'
      and t1.period_mapping_second_level_department_name in ('精品班学部','青橙项目部','一对一学部','本地化大班学部','市场部','菁英班学部')
      and (case
    when cast(date_parse(replace(concat(group_period_year,group_period_term),'期',''),'%Y%m%d') as date)
        between date '2026-07-14' and date '2026-07-19'
    then '20260716期'
    when cast(date_parse(replace(concat(group_period_year,group_period_term),'期',''),'%Y%m%d') as date)
        between date '2026-07-20' and date '2026-07-25'
    then '20260722期'
    when cast(date_parse(replace(concat(group_period_year,group_period_term),'期',''),'%Y%m%d') as date)
        between date '2026-07-26' and date '2026-07-31'
    then '20260728期'
    when cast(date_parse(replace(concat(group_period_year,group_period_term),'期',''),'%Y%m%d') as date)
        between date '2026-08-01' and date '2026-08-06'
    then '20260803期'
    when cast(date_parse(replace(concat(group_period_year,group_period_term),'期',''),'%Y%m%d') as date)
        between date '2026-08-07' and date '2026-08-12'
    then '20260808期'
    when cast(date_parse(replace(concat(group_period_year,group_period_term),'期',''),'%Y%m%d') as date)
        between date '2026-08-13' and date '2026-08-18'
    then '20260815期'
    else concat(
        date_format(
            date_trunc('week', cast(date_parse(replace(concat(group_period_year,group_period_term),'期',''),'%Y%m%d') as date)) + interval '4' day,
            '%Y%m%d'
        ),
        '期'
    )
end) >= ${period_name1}
      and (case
    when cast(date_parse(replace(concat(group_period_year,group_period_term),'期',''),'%Y%m%d') as date)
        between date '2026-07-14' and date '2026-07-19'
    then '20260716期'
    when cast(date_parse(replace(concat(group_period_year,group_period_term),'期',''),'%Y%m%d') as date)
        between date '2026-07-20' and date '2026-07-25'
    then '20260722期'
    when cast(date_parse(replace(concat(group_period_year,group_period_term),'期',''),'%Y%m%d') as date)
        between date '2026-07-26' and date '2026-07-31'
    then '20260728期'
    when cast(date_parse(replace(concat(group_period_year,group_period_term),'期',''),'%Y%m%d') as date)
        between date '2026-08-01' and date '2026-08-06'
    then '20260803期'
    when cast(date_parse(replace(concat(group_period_year,group_period_term),'期',''),'%Y%m%d') as date)
        between date '2026-08-07' and date '2026-08-12'
    then '20260808期'
    when cast(date_parse(replace(concat(group_period_year,group_period_term),'期',''),'%Y%m%d') as date)
        between date '2026-08-13' and date '2026-08-18'
    then '20260815期'
    else concat(
        date_format(
            date_trunc('week', cast(date_parse(replace(concat(group_period_year,group_period_term),'期',''),'%Y%m%d') as date)) + interval '4' day,
            '%Y%m%d'
        ),
        '期'
    )
end) < ${period_name2}
)
,src_keyed AS (
    select
        s.*,
        concat(case when s.ad_account_name is null then 'N' else concat('V', cast(length(cast(s.ad_account_name as varchar)) as varchar), ':', cast(s.ad_account_name as varchar)) end, '|', case when s.channel_name_1 is null then 'N' else concat('V', cast(length(cast(s.channel_name_1 as varchar)) as varchar), ':', cast(s.channel_name_1 as varchar)) end, '|', case when s.channel_name_2 is null then 'N' else concat('V', cast(length(cast(s.channel_name_2 as varchar)) as varchar), ':', cast(s.channel_name_2 as varchar)) end, '|', case when s.channel_name_3 is null then 'N' else concat('V', cast(length(cast(s.channel_name_3 as varchar)) as varchar), ':', cast(s.channel_name_3 as varchar)) end, '|', case when s.channel_provider_name is null then 'N' else concat('V', cast(length(cast(s.channel_provider_name as varchar)) as varchar), ':', cast(s.channel_provider_name as varchar)) end, '|', case when s.channel_second_provider_name is null then 'N' else concat('V', cast(length(cast(s.channel_second_provider_name as varchar)) as varchar), ':', cast(s.channel_second_provider_name as varchar)) end, '|', case when s.first_department_name is null then 'N' else concat('V', cast(length(cast(s.first_department_name as varchar)) as varchar), ':', cast(s.first_department_name as varchar)) end, '|', case when s.flow_order_price is null then 'N' else concat('V', cast(length(cast(s.flow_order_price as varchar)) as varchar), ':', cast(s.flow_order_price as varchar)) end, '|', case when s.flow_orders_income_amount is null then 'N' else concat('V', cast(length(cast(s.flow_orders_income_amount as varchar)) as varchar), ':', cast(s.flow_orders_income_amount as varchar)) end, '|', case when s.flow_original_order_activity_price is null then 'N' else concat('V', cast(length(cast(s.flow_original_order_activity_price as varchar)) as varchar), ':', cast(s.flow_original_order_activity_price as varchar)) end, '|', case when s.flow_pool_name is null then 'N' else concat('V', cast(length(cast(s.flow_pool_name as varchar)) as varchar), ':', cast(s.flow_pool_name as varchar)) end, '|', case when s.get_customer_way_name is null then 'N' else concat('V', cast(length(cast(s.get_customer_way_name as varchar)) as varchar), ':', cast(s.get_customer_way_name as varchar)) end, '|', case when s.lead_create_time is null then 'N' else concat('V', cast(length(cast(s.lead_create_time as varchar)) as varchar), ':', cast(s.lead_create_time as varchar)) end, '|', case when s.lead_purchase_intention_level1_category_name is null then 'N' else concat('V', cast(length(cast(s.lead_purchase_intention_level1_category_name as varchar)) as varchar), ':', cast(s.lead_purchase_intention_level1_category_name as varchar)) end, '|', case when s.lead_purchase_intention_level2_category_name is null then 'N' else concat('V', cast(length(cast(s.lead_purchase_intention_level2_category_name as varchar)) as varchar), ':', cast(s.lead_purchase_intention_level2_category_name as varchar)) end, '|', case when s.page_id_name is null then 'N' else concat('V', cast(length(cast(s.page_id_name as varchar)) as varchar), ':', cast(s.page_id_name as varchar)) end, '|', case when s.period_name is null then 'N' else concat('V', cast(length(cast(s.period_name as varchar)) as varchar), ':', cast(s.period_name as varchar)) end, '|', case when s.put_plan_name is null then 'N' else concat('V', cast(length(cast(s.put_plan_name as varchar)) as varchar), ':', cast(s.put_plan_name as varchar)) end, '|', case when s.rule_name is null then 'N' else concat('V', cast(length(cast(s.rule_name as varchar)) as varchar), ':', cast(s.rule_name as varchar)) end, '|', case when s.second_department_name is null then 'N' else concat('V', cast(length(cast(s.second_department_name as varchar)) as varchar), ':', cast(s.second_department_name as varchar)) end, '|', case when s.sku_id_name is null then 'N' else concat('V', cast(length(cast(s.sku_id_name as varchar)) as varchar), ':', cast(s.sku_id_name as varchar)) end, '|', case when s.source_manager_name is null then 'N' else concat('V', cast(length(cast(s.source_manager_name as varchar)) as varchar), ':', cast(s.source_manager_name as varchar)) end, '|', case when s.source_put_plan_name is null then 'N' else concat('V', cast(length(cast(s.source_put_plan_name as varchar)) as varchar), ':', cast(s.source_put_plan_name as varchar)) end, '|', case when s.third_department_name is null then 'N' else concat('V', cast(length(cast(s.third_department_name as varchar)) as varchar), ':', cast(s.third_department_name as varchar)) end, '|', case when s.trace_type_name is null then 'N' else concat('V', cast(length(cast(s.trace_type_name as varchar)) as varchar), ':', cast(s.trace_type_name as varchar)) end, '|', case when s.virtual_fifth_department_name is null then 'N' else concat('V', cast(length(cast(s.virtual_fifth_department_name as varchar)) as varchar), ':', cast(s.virtual_fifth_department_name as varchar)) end, '|', case when s.virtual_fourth_department_name is null then 'N' else concat('V', cast(length(cast(s.virtual_fourth_department_name as varchar)) as varchar), ':', cast(s.virtual_fourth_department_name as varchar)) end, '|', case when s.virtual_second_department_name is null then 'N' else concat('V', cast(length(cast(s.virtual_second_department_name as varchar)) as varchar), ':', cast(s.virtual_second_department_name as varchar)) end) as channel_key
    from src s
)
,src_channel_dimensions AS (
    select distinct
        channel_key,
        ad_account_name,
        channel_name_1,
        channel_name_2,
        channel_name_3,
        channel_provider_name,
        channel_second_provider_name,
        first_department_name,
        flow_order_price,
        flow_orders_income_amount,
        flow_original_order_activity_price,
        flow_pool_name,
        get_customer_way_name,
        lead_create_time,
        lead_purchase_intention_level1_category_name,
        lead_purchase_intention_level2_category_name,
        page_id_name,
        period_name,
        put_plan_name,
        rule_name,
        second_department_name,
        sku_id_name,
        source_manager_name,
        source_put_plan_name,
        third_department_name,
        trace_type_name,
        virtual_fifth_department_name,
        virtual_fourth_department_name,
        virtual_second_department_name
    from src_keyed
)
,src_channel_candidates AS (
    select
        channel_key,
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








WHEN flow_pool_name = '吾师-陕西中考百事通' THEN '北京直播陕西'

WHEN flow_pool_name = '山西备考总复习-知行远航' OR rule_name LIKE '%北京直播山西%' THEN '北京直播山西'

when third_department_name = '直播部' and sku_id_name like '%浙江首考%' then '浙江首考'






when third_department_name = '直播部' and sku_id_name like '%广东专版%' then '广东本地化'






when second_department_name = '市场二部' and put_plan_name like '%汤雪健%' then '市场二部-汤雪健'
  





when sku_id_name like '%江苏%' and third_department_name = '直播部'  then '北京直播江苏'








when third_department_name like '%锋途%' and channel_name_2 = '抖音' then '锋途KOC'








when third_department_name='线上商务部' and flow_pool_name like '%图书订单%' then '图书解密'








when put_plan_name like '%小红书打粉%' then 'EM-小红书合作'








when third_department_name in ('投放部','线上商务部','小红书攻坚组') and channel_name_2 ='小红书' then '小红书-闯闯组'









when third_department_name in ('新媒体内容运营部') and channel_name_2 ='小红书' then '小红书直投-绍孜组'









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







else cast(null as varchar)
end as channel,
        1 as rule_group
    from src_channel_dimensions
    union all
    select
        channel_key,
        case
when sku_id_name like '%2000题%' and third_department_name='图书营销部' then '西安直播2000题'








when sku_id_name like '%五年高考%' and third_department_name='图书营销部' then '西安直播五年真题'







when (rule_name like '%北京图书%' or sku_id_name like '%北京专版%') and third_department_name='图书营销部' then '西安直播北京'








when sku_id_name like '%安徽%' and third_department_name='图书营销部' then '西安直播安徽'








when put_plan_name like '%全国教考%' and third_department_name='图书营销部' then '西安直播全国'








when flow_pool_name like '%自然流%' and rule_name like '%北京%' and third_department_name='图书营销部' then '西安直播北京'





when sku_id_name like '%2000题%' and third_department_name='直播部' then 'IP直播-2000题'








when flow_pool_name like '%星义大大%' or flow_pool_name like '%星义物理%' then '赵星义'






when (source_manager_name IN ('马思雨02', '袁银') AND rule_name LIKE '%集团%') AND NOT COALESCE(((third_department_name = '私域运营部' AND source_manager_name IN ('陈雷19', '崔慧敏01', '侯佳林01', '郑天琪02', '杨彬屹', '曹义鹏', '王硕阳', '于超研', '岳一帆02', '田起帆', '王绍阳', '肖佳兴', '姚佳03', '秦金萍', '李冞萤', '李靖伟02')) OR (flow_pool_name LIKE '%南通欣创%' OR flow_pool_name LIKE '%人人通科技%' OR flow_pool_name LIKE '%易而购%' OR flow_pool_name LIKE '%济南梦航%' OR flow_pool_name LIKE '%晨硕智学%' OR flow_pool_name LIKE '%兴尧文化%' OR flow_pool_name LIKE '%济南映像%' OR flow_pool_name LIKE '%山东简单%' OR flow_pool_name LIKE '%争鸣科技%') OR ((flow_pool_name LIKE '%家校共育%' OR flow_pool_name LIKE '%保持热爱%' OR flow_pool_name LIKE '%青松%' OR flow_pool_name LIKE '%悟之道%') AND put_plan_name NOT LIKE '%0元%') OR (source_manager_name = '李宁24' AND put_plan_name LIKE '%0转低%') OR (third_department_name = '私域运营部' AND flow_original_order_activity_price IN ('100.0', '900.0', '300.0')) OR (third_department_name = '私域运营部' AND flow_original_order_activity_price IN ('0.0') AND source_manager_name IN ('陈雷19', '崔慧敏01', '侯佳林01', '郑天琪02', '杨彬屹', '曹义鹏', '王硕阳', '于超研', '李靖伟02')) OR (flow_pool_name LIKE '公导私') OR (flow_pool_name LIKE '%0转低转正%' OR channel_name_2 = '产研测试')), FALSE) then '集团私域'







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







else cast(null as varchar)
end as channel,
        2 as rule_group
    from src_channel_dimensions
    union all
    select
        channel_key,
        case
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








when (first_department_name = '市场部' AND channel_name_1 <> '站内获客' AND channel_name_2 <> 'APP') AND NOT COALESCE(((third_department_name = '私域运营部' AND source_manager_name IN ('陈雷19', '崔慧敏01', '侯佳林01', '郑天琪02', '杨彬屹', '曹义鹏', '王硕阳', '于超研', '岳一帆02', '田起帆', '王绍阳', '肖佳兴', '姚佳03', '秦金萍', '李冞萤', '李靖伟02')) OR (flow_pool_name LIKE '%南通欣创%' OR flow_pool_name LIKE '%人人通科技%' OR flow_pool_name LIKE '%易而购%' OR flow_pool_name LIKE '%济南梦航%' OR flow_pool_name LIKE '%晨硕智学%' OR flow_pool_name LIKE '%兴尧文化%' OR flow_pool_name LIKE '%济南映像%' OR flow_pool_name LIKE '%山东简单%' OR flow_pool_name LIKE '%争鸣科技%') OR ((flow_pool_name LIKE '%家校共育%' OR flow_pool_name LIKE '%保持热爱%' OR flow_pool_name LIKE '%青松%' OR flow_pool_name LIKE '%悟之道%') AND put_plan_name NOT LIKE '%0元%') OR (source_manager_name = '李宁24' AND put_plan_name LIKE '%0转低%') OR (third_department_name = '私域运营部' AND flow_original_order_activity_price IN ('100.0', '900.0', '300.0')) OR (third_department_name = '私域运营部' AND flow_original_order_activity_price IN ('0.0') AND source_manager_name IN ('陈雷19', '崔慧敏01', '侯佳林01', '郑天琪02', '杨彬屹', '曹义鹏', '王硕阳', '于超研', '李靖伟02')) OR (flow_pool_name LIKE '公导私') OR (flow_pool_name LIKE '%0转低转正%' OR channel_name_2 = '产研测试')), FALSE) then '集团私域'








when flow_pool_name like '%未加好友%' then '市场私域未加好友'








when put_plan_name like '%首期掉海%' and flow_pool_name like '%内部换量%' then '市场私域首期掉海'






when third_department_name = '私域运营部' and rule_name not like '%训练营%' and virtual_fifth_department_name not in ('罗江博团队') and rule_name not like '%复用%' and rule_name not like '%未加好友%' and channel_name_2 <> '内部换量' then '市场私域低价单'








when third_department_name = '私域运营部' and rule_name not like '%训练营%'  and rule_name not like '%复用%' and rule_name not like '%未加好友%' and channel_name_2 <> '内部换量' and flow_original_order_activity_price = '0.0' then '市场私域低价单'








when channel_name_2 in ('APP','M站','PC') and flow_pool_name not like '%途途%' then 'APP'








when channel_name_2 in ('小程序') and flow_pool_name  like '%高途体验课%' then 'APP'








when channel_provider_name like '%唐山TMK%' then '唐山TMK'








when source_manager_name in ('高文羽') and channel_provider_name not like '%唐山TMK%' and channel_provider_name not like '%郑州%' then '人工外呼'








when source_manager_name = '冯银晨' and channel_name_2 = '小红书' then '信息流-小红书'








when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and flow_original_order_activity_price not like '%2980%' and flow_original_order_activity_price not like '%2990%' and flow_original_order_activity_price not like '%1980%' and (flow_original_order_activity_price='10' or rule_name like '%B站0.1%') then 'B站信息流-0.1元'



when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and (rule_name like '%0904期-短期班-新高二-市场私域低价单%' or flow_original_order_activity_price='100' or page_id_name like '%1元%') then 'B站信息流-朱汉祺-1元'








when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and page_id_name like '%汤雪%'  then 'B站信息流-汤学健'








when (channel_name_1 = '信息流' and channel_name_2 <> 'B站' and third_department_name NOT LIKE '%商务%' and third_department_name NOT LIKE '%B站%' and put_plan_name not like '%初三0元%' and put_plan_name not like '%抖音私信%' and put_plan_name not like '%高中0元%' and flow_original_order_activity_price not like '%1990%') or (channel_name_2 = 'B站' and third_department_name like '%投放%') then '信息流'








when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and (page_id_name like '%郭艺%') then 'B站信息流-郭艺'







else cast(null as varchar)
end as channel,
        3 as rule_group
    from src_channel_dimensions
    union all
    select
        channel_key,
        case
when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and (page_id_name like '%朱博士%') then 'B站信息流-朱汉祺'








when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and rule_name like '%朱汉祺%' and flow_original_order_activity_price like '%1980%' then 'B站信息流-朱汉祺'




when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and page_id_name like '%肖晗%' then 'B站信息流'








when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and (page_id_name like '%马凯鹏%' or ad_account_name like '%化学%') then 'B站信息流-马凯鹏'






when channel_name_1 = '信息流'  and channel_name_2 = 'B站' and third_department_name not like '%投放%' and  (sku_id_name like '%陈瑞春%' or rule_name like '%陈瑞春%') and (ad_account_name  like '%语文%' or source_put_plan_name like '%自然流%' or page_id_name like '%春春%') then 'B站信息流-陈瑞春'







when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and (flow_original_order_activity_price like '%2990%' or sku_id_name like '%帅师%' or sku_id_name like '%周帅%') and ad_account_name like '%语文%' and  (flow_original_order_activity_price like '%1980%' or flow_original_order_activity_price like '%2980%' or flow_original_order_activity_price like '%2990%') then 'B站信息流-陈瑞春'






when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and (flow_original_order_activity_price like '%2990%' or sku_id_name like '%帅师%' or sku_id_name like '%周帅%') and ad_account_name not like '%语文%' then 'B站信息流-周帅'








when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and flow_order_price like '%1980%' and ad_account_name like '%数学%' then 'B站信息流-周帅'







when channel_name_1 = '短直电商' and channel_name_2 = 'B站' and (third_department_name  like '%商务%' or third_department_name  like '%B站%') and   (flow_pool_name like '%春春%' or sku_id_name like '%陈瑞春%') then 'B站信息流-陈瑞春'








when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and rule_name like '%陈瑞春%' and flow_original_order_activity_price like '%1980%' then 'B站信息流-陈瑞春'





when channel_name_1 = '短直电商' and channel_name_2 = 'B站' and (third_department_name  like '%商务%' or third_department_name  like '%B站%') and  (flow_pool_name like '%朱博士%') then 'B站信息流-朱汉祺'
--when third_department_name = '线上商务部' and channel_name_2 = 'B站' and put_plan_name like '%春春%' then 'B站信息流-陈瑞春'
--when third_department_name = '线上商务部' and channel_name_2 = 'B站' and put_plan_name like '%朱博士%' then 'B站信息流-朱汉祺'








when channel_name_1 = '信息流' and channel_name_2 = 'B站' and third_department_name not like '%投放%' and flow_original_order_activity_price not like '%2980%' and flow_original_order_activity_price not like '%2990%' and flow_original_order_activity_price not like '%1980%' then 'B站信息流'








when flow_pool_name = '百度搜索引擎' or channel_name_1='搜索营销' then '信息流搜索'








when  flow_pool_name like '%小红书班课%' then '小红书投放'








when third_department_name = '投放部' and get_customer_way_name = '短视频信息流' and flow_original_order_activity_price like '%100%' then '信息流'








when put_plan_name like  '%福哥私域0元%'  then 'KOC-下引0元'








when put_plan_name like  '%福哥私域1元%'  then 'KOC-书商1元'



when put_plan_name like  '%福哥私域5元%'  then 'KOC-下引5元'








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








when source_manager_name in ('包青青','蔡瑞涵','李文迁','李佳馨44','孙昊17','王洁雅01','王硕北','朱文','贾铭锐','李壮壮04','赵艺雅','李梦凡01') and put_plan_name not like '%0元%' and flow_pool_name not like '%家校共育%' and flow_pool_name not like '%保持热爱%' and flow_pool_name not like '%青松%' and flow_pool_name not like '%原子初三%' and flow_pool_name not like '%南通欣创%' and flow_pool_name not like '%悟之道%' and flow_pool_name not like '%济南梦航%' and channel_name_3 <> '社群' and put_plan_name not like '%善悟%' and put_plan_name not like '%人人通%'  and put_plan_name not like '%%济南格乐' and flow_pool_name not like '%晨硕智学%' and flow_pool_name not like '%兴尧文化%'  and flow_pool_name not like '%济南映像%' and flow_pool_name not like '%山东简单%' and flow_pool_name not like '%争鸣科技%' then '商务低价'









when flow_pool_name like '%南通欣创%' or  flow_pool_name like '%人人通科技%' or flow_pool_name like '%易而购%' or flow_pool_name like '%济南梦航%' or flow_pool_name like '%晨硕智学%' or flow_pool_name like '%兴尧文化%' or flow_pool_name like '%济南映像%' or flow_pool_name like '%山东简单%' or flow_pool_name like '%争鸣科技%'  then '进校私域合作'








when (flow_pool_name like '%家校共育%' or flow_pool_name like '%保持热爱%' or flow_pool_name like '%青松%' or flow_pool_name like '%悟之道%') and put_plan_name not like '%0元%'  then '进校私域合作'








when source_manager_name = '李宁24' and put_plan_name like '%0转低%' then '进校私域合作'








when third_department_name = '私域运营部' and  flow_original_order_activity_price in ('100.0','900.0','300.0')  then '进校私域合作'








when third_department_name = '私域运营部' and  flow_original_order_activity_price in ('0.0') and source_manager_name in ('陈雷19','崔慧敏01','侯佳林01','郑天琪02','杨彬屹','曹义鹏','王硕阳','于超研','李靖伟02') then '进校私域合作'








when third_department_name = '私域运营部' and channel_name_1='市场私域' and put_plan_name not like '%公导私%' and put_plan_name not like '%公转私%' and flow_original_order_activity_price = '0.0' and rule_name not like '%激活%' and rule_name not like '%咨询%' and rule_name not like '%训练营%'  and virtual_fifth_department_name not like '%罗江博%' and virtual_fifth_department_name not like '%郑州学习顾问二部%' and source_manager_name not in ('陈雷19','崔慧敏01','侯佳林01','郑天琪02','杨彬屹','曹义鹏','王硕阳','于超研') then '市场私域低价单'








when source_manager_name in ('耿文超','晋翠翠','赵语诗','王慧敏13','于新茹','梁超01','刘晓20','王玉120','吕佳乐01') and channel_provider_name like '%格乐教育%' and channel_name_2 like '%直播%' then '创新社群'







else cast(null as varchar)
end as channel,
        4 as rule_group
    from src_channel_dimensions
    union all
    select
        channel_key,
        case
when source_manager_name in ('耿文超','晋翠翠','赵语诗','王慧敏13','于新茹','梁超01','刘晓20','王玉120','吕佳乐01') and channel_name_2 like '%社群%' then '创新社群'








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








when flow_pool_name like '公导私' then '进校私域合作'








when ((flow_pool_name LIKE '%增长组%' OR channel_name_3 = '公众号' OR second_department_name = '微信生态部') AND channel_name_2 <> 'APP') AND NOT COALESCE(((third_department_name = '私域运营部' AND source_manager_name IN ('陈雷19', '崔慧敏01', '侯佳林01', '郑天琪02', '杨彬屹', '曹义鹏', '王硕阳', '于超研', '岳一帆02', '田起帆', '王绍阳', '肖佳兴', '姚佳03', '秦金萍', '李冞萤', '李靖伟02')) OR (flow_pool_name LIKE '%南通欣创%' OR flow_pool_name LIKE '%人人通科技%' OR flow_pool_name LIKE '%易而购%' OR flow_pool_name LIKE '%济南梦航%' OR flow_pool_name LIKE '%晨硕智学%' OR flow_pool_name LIKE '%兴尧文化%' OR flow_pool_name LIKE '%济南映像%' OR flow_pool_name LIKE '%山东简单%' OR flow_pool_name LIKE '%争鸣科技%') OR ((flow_pool_name LIKE '%家校共育%' OR flow_pool_name LIKE '%保持热爱%' OR flow_pool_name LIKE '%青松%' OR flow_pool_name LIKE '%悟之道%') AND put_plan_name NOT LIKE '%0元%') OR (source_manager_name = '李宁24' AND put_plan_name LIKE '%0转低%') OR (third_department_name = '私域运营部' AND flow_original_order_activity_price IN ('100.0', '900.0', '300.0')) OR (third_department_name = '私域运营部' AND flow_original_order_activity_price IN ('0.0') AND source_manager_name IN ('陈雷19', '崔慧敏01', '侯佳林01', '郑天琪02', '杨彬屹', '曹义鹏', '王硕阳', '于超研', '李靖伟02')) OR (flow_pool_name LIKE '公导私') OR (flow_pool_name LIKE '%0转低转正%' OR channel_name_2 = '产研测试')), FALSE) then '集团私域'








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
else cast(null as varchar)
end as channel,
        5 as rule_group
    from src_channel_dimensions
)
,src_channel_pick AS (
    select
        channel_key,
        min_by(channel, rule_group) as channel
    from src_channel_candidates
    where channel is not null
    group by channel_key
)
,src_mapped AS (
    select
        s.*,
        coalesce(p.channel, '其他未知流量') as channel_map
    from src_keyed s
    left join src_channel_pick p
      on s.channel_key = p.channel_key
)

,data as
(select distinct
case
    when cast(date_parse(replace(concat(group_period_year,group_period_term),'期',''),'%Y%m%d') as date)
        between date '2026-07-14' and date '2026-07-19'
    then '20260716期'
    when cast(date_parse(replace(concat(group_period_year,group_period_term),'期',''),'%Y%m%d') as date)
        between date '2026-07-20' and date '2026-07-25'
    then '20260722期'
    when cast(date_parse(replace(concat(group_period_year,group_period_term),'期',''),'%Y%m%d') as date)
        between date '2026-07-26' and date '2026-07-31'
    then '20260728期'
    when cast(date_parse(replace(concat(group_period_year,group_period_term),'期',''),'%Y%m%d') as date)
        between date '2026-08-01' and date '2026-08-06'
    then '20260803期'
    when cast(date_parse(replace(concat(group_period_year,group_period_term),'期',''),'%Y%m%d') as date)
        between date '2026-08-07' and date '2026-08-12'
    then '20260808期'
    when cast(date_parse(replace(concat(group_period_year,group_period_term),'期',''),'%Y%m%d') as date)
        between date '2026-08-13' and date '2026-08-18'
    then '20260815期'
    else concat(
        date_format(
            date_trunc('week', cast(date_parse(replace(concat(group_period_year,group_period_term),'期',''),'%Y%m%d') as date)) + interval '4' day,
            '%Y%m%d'
        ),
        '期'
    )
end period_name,
 virtual_third_department_name  depart_1,
virtual_fourth_department_name  depart,
    virtual_leader_email_name  jingli,-- 大组长
    virtual_direct_leader_email_name  zhuguan, -- 小组长
    employee_email_name,
     employee_email_prefix,
    lead_purchase_intention_level1_category_name,
    t1.lead_id,
    user_id,
    substr(section_assign_time, 1, 10) as assign_day,
channel_map as channel_map,
case 
            when rule_name like '%高一%' then '高一'
            when rule_name like '%高二%' then '高二'
            when rule_name like '%高三%' then '高三'
            when rule_name like '%初二%' then '初二'
            when rule_name like '%初三%' then '初三'
            else '未知' 
        end as grade_1,
 province_name,
city_name,
 city_level_name,
  coalesce(lead_count, 0) as lead_count,
    coalesce(valid_lead_count, 0) as valid_lead_count,
    coalesce(conversion_lead_count, 0) as conversion_lead_count,
    coalesce(subject_count, 0) as subject_count,
    coalesce(same_lead_period_subject_count, 0) as same_lead_period_subject_count,
    coalesce(lb_subject_count, 0) as lb_subject_count,
    coalesce(same_lead_period_lb_subject_count, 0) as same_lead_period_lb_subject_count,
    coalesce(order_count, 0) as order_count,
    coalesce(income_amount, 0) as income_amount,
    coalesce(in_pay_period_refund_amount, 0) as in_pay_period_refund_amount,
    coalesce(non_pay_period_refund_amount, 0) as non_pay_period_refund_amount,
    coalesce(jp_cross_department_refund_amount, 0) as jp_cross_department_refund_amount,
    coalesce(same_lead_period_order_count, 0) as same_lead_period_order_count,
    coalesce(same_lead_period_conversion_lead_count, 0) as same_lead_period_conversion_lead_count,
    coalesce(same_lead_period_income_amount, 0) as same_lead_period_income_amount,
    coalesce(same_lead_period_refund_amount, 0) as same_lead_period_refund_amount,
 -- 这三个特殊字段
coalesce(date_diff('hour', cast(t1.section_assign_time as timestamp), cast(t1.first_call_time as timestamp)),0) as first_call_time_diff_hour,
    coalesce(case when cast(valid_lead_count as varchar) = '1' then friend_lead_count else 0 end, 0) as is_friend_lead,
    coalesce(case when t.jieduan in ('深沟','已双沟') then 1 else 0 end, 0) as is_shengou,
 	coalesce(case when intention_level in ('A', 'B') and t.jieduan in ('深沟','已双沟') then 1 else 0 end, 0) as AB_intention_level,
    coalesce(case when intention_level in ('A', 'B') and conversion_lead_count = '1' then 1 else 0 end, 0) as AB_zhuanhua 
from src_mapped t1
left join 
    (
        select 
            user_number,
            sale_flow_stage_sequence,
            sale_flow_stage_name_1,
            jieduan_1 as jieduan
        from (
            select 
                user_number,
                sale_flow_stage_sequence,
                CASE 
                    WHEN sale_flow_stage_sequence = '50' THEN '新线索'
                    WHEN sale_flow_stage_sequence = '60' THEN '待跟进'
                    WHEN sale_flow_stage_sequence = '70' THEN '已接收'
                    WHEN sale_flow_stage_sequence = '100' THEN '未接通'
                    WHEN sale_flow_stage_sequence = '150' THEN '已建联'
                    WHEN sale_flow_stage_sequence = '200' THEN '首call'
                    WHEN sale_flow_stage_sequence = '250' THEN '商机'
                    WHEN sale_flow_stage_sequence = '300' THEN '学情沟通'
                    WHEN sale_flow_stage_sequence = '350' THEN '浅沟'
                    WHEN sale_flow_stage_sequence = '400' THEN '已约课'
                    WHEN sale_flow_stage_sequence = '450' THEN '深沟'
                    WHEN sale_flow_stage_sequence = '470' THEN '已双沟'
                    WHEN sale_flow_stage_sequence = '500' THEN '再次建联'
                    WHEN sale_flow_stage_sequence = '550' THEN '约课'
                    WHEN sale_flow_stage_sequence = '600' THEN '诺访'
                    WHEN sale_flow_stage_sequence = '650' THEN '已排课'
                    WHEN sale_flow_stage_sequence = '660' THEN '已摸底测'
                    WHEN sale_flow_stage_sequence = '680' THEN '促到课'
                    WHEN sale_flow_stage_sequence = '700' THEN '已到课'
                    WHEN sale_flow_stage_sequence = '710' THEN '中教完课'
                    WHEN sale_flow_stage_sequence = '720' THEN '外教完课'
                    WHEN sale_flow_stage_sequence = '750' THEN '已完课'
                    WHEN sale_flow_stage_sequence = '800' THEN '到访'
                    WHEN sale_flow_stage_sequence = '820' THEN '看回放'
                    WHEN sale_flow_stage_sequence = '850' THEN '铺课'
                    WHEN sale_flow_stage_sequence = '900' THEN '已推课'
                    WHEN sale_flow_stage_sequence = '920' THEN '定金'
                    WHEN sale_flow_stage_sequence = '925' THEN '已挖需'
                    WHEN sale_flow_stage_sequence = '930' THEN '已规划'
                    WHEN sale_flow_stage_sequence = '935' THEN '已报价'
                    WHEN sale_flow_stage_sequence = '950' THEN '关单'
                    WHEN sale_flow_stage_sequence = '955' THEN '追单'
                    WHEN sale_flow_stage_sequence = '960' THEN '流转成功'
                    WHEN sale_flow_stage_sequence = '1000' THEN '未成交'
                    WHEN sale_flow_stage_sequence = '1050' THEN '成单'
                    ELSE '未知状态'
                END AS sale_flow_stage_name_1,
                CASE 
                    WHEN sale_flow_stage_sequence = '450' THEN '深沟'
                    WHEN sale_flow_stage_sequence = '470' THEN '已双沟'
                    ELSE '其他'
                END AS jieduan_1,
                ROW_NUMBER() OVER (PARTITION BY user_number ORDER BY private_sea_update_time DESC) as rn
            from service_dw.dwd_crm_assign_private_detail_hf 
            where dt = format_datetime(now() - interval '2' hour, 'YYYYMMdd')
                and hour = format_datetime(now() - interval '2' hour, 'HH')
                and assign_employee_first_level_department_name = 'H业务线'
                and assign_employee_second_level_department_name = '市场部'
                and assign_employee_third_level_department_name = '市场顾问部'
        ) 
        where rn = 1
    ) t on t1.user_id = t.user_number 
where dt=format_datetime(NOW()-interval '2' hour,'YYYYMMdd') and hour=format_datetime(NOW()-interval '2' hour,'HH' )
 	and section_assign_employee_first_level_department_name = 'H业务线'
    and section_assign_employee_second_level_department_name = '市场部'
 and section_assign_employee_third_level_department_name = '市场顾问部'
    and period_mapping_first_level_department_name = 'H业务线'
    and period_mapping_second_level_department_name in ('精品班学部','青橙项目部','一对一学部','本地化大班学部','市场部','菁英班学部')
)
--------------------------5min比例、外呼次数、外呼接通次数
,call_c as (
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
            and wf.hour = format_datetime(now() - interval '2' hour, 'HH')
    ) sub
    group by 1,2,3
)
---------------------------------首节到课
,daoke as (
    select 
        dk.period_name,
        dk.employee_email_prefix,
        dk.lead_id,
        dk.user_id,
        dk.channel_map,
	    dk.begin_time,
        dk.live_learn_duration,
	    dk.is_valid_live_learn,
        dk.period_total_learn_duration,
	    ke.ke_1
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
            t2.period_total_learn_duration,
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
                user_number,
                begin_time,
                substr(begin_time, 12, 5) as ke_time,
case
    when cast(begin_time as date)
        between date '2026-07-14' and date '2026-07-19'
    then '20260716期'
    when cast(begin_time as date)
        between date '2026-07-20' and date '2026-07-25'
    then '20260722期'
    when cast(begin_time as date)
        between date '2026-07-26' and date '2026-07-31'
    then '20260728期'
    when cast(begin_time as date)
        between date '2026-08-01' and date '2026-08-06'
    then '20260803期'
    when cast(begin_time as date)
        between date '2026-08-07' and date '2026-08-12'
    then '20260808期'
    when cast(begin_time as date)
        between date '2026-08-13' and date '2026-08-18'
    then '20260815期'
    else concat(
        date_format(
            date_trunc('week', cast(begin_time as date)) + interval '4' day,
            '%Y%m%d'
        ),
        '期'
    )
end as qici,
                mod(date_diff('day', cast('2021-02-01' as date), cast(begin_time as date)), 7) as dow,
                is_need_attend,
                live_learn_duration,
                is_valid_live_learn
                ,sum(coalesce(learn_duration, 0)) over (
                    partition by user_number,
                        case
                            when cast(begin_time as date) between date '2026-07-14' and date '2026-07-19' then '20260716期'
                            when cast(begin_time as date) between date '2026-07-20' and date '2026-07-25' then '20260722期'
                            when cast(begin_time as date) between date '2026-07-26' and date '2026-07-31' then '20260728期'
                            when cast(begin_time as date) between date '2026-08-01' and date '2026-08-06' then '20260803期'
                            when cast(begin_time as date) between date '2026-08-07' and date '2026-08-12' then '20260808期'
                            when cast(begin_time as date) between date '2026-08-13' and date '2026-08-18' then '20260815期'
                            else concat(
                                date_format(
                                    date_trunc('week', cast(begin_time as date)) + interval '4' day,
                                    '%Y%m%d'
                                ),
                                '期'
                            )
                        end
                ) as period_total_learn_duration
            from service_dw.dws_service_user_learn_detail_hf  
            where dt = date_format(now() - interval '2' hour, '%Y%m%d') 
                and hour = date_format(now() - interval '2' hour, '%H')
                and course_first_level_department_name = 'H业务线'
                and course_second_level_department_name in ('精品班学部','市场部','青橙项目部')
                and is_need_attend = 1
        ) t2 on t1.period_name = t2.qici and t1.user_id = t2.user_number) dk
	left join temp_table.lvshuai01_daoke_1_6_t ke on dk.period_name = ke.qici and dk.channel_map = ke.channel and dk.grade_1 = ke.grade and dk.begin_time = ke.begin_time)
-------------------业绩订单明细--科目数
,dd as (select
d.qici,d.user_id,d.employee_email_name,count(distinct d.course_subject ) as subject
 from 
	(select *,
        case
    when cast(trade_time as date)
        between date '2026-07-14' and date '2026-07-19'
    then '20260716期'
    when cast(trade_time as date)
        between date '2026-07-20' and date '2026-07-25'
    then '20260722期'
    when cast(trade_time as date)
        between date '2026-07-26' and date '2026-07-31'
    then '20260728期'
    when cast(trade_time as date)
        between date '2026-08-01' and date '2026-08-06'
    then '20260803期'
    when cast(trade_time as date)
        between date '2026-08-07' and date '2026-08-12'
    then '20260808期'
    when cast(trade_time as date)
        between date '2026-08-13' and date '2026-08-18'
    then '20260815期'
    else concat(
        date_format(
            date_trunc('week', cast(trade_time as date)) + interval '4' day,
            '%Y%m%d'
        ),
        '期'
    )
end as qici
    from finance_dw.app_finance_performance_extend_details_hf 
    where dt = FORMAT_DATETIME(NOW() - INTERVAL '2' HOUR,'YYYYMMdd')
        and hour = FORMAT_DATETIME(NOW() - INTERVAL '2' HOUR,'HH')
        and employee_first_level_department_name = 'H业务线'
	    and employee_second_level_department_name = '市场部'
        and employee_third_level_department_name = '市场顾问部'
        and real_price <> 0) d
    where d.qici >=  ${period_name1} and d.qici < ${period_name2}
	group by d.qici,d.user_id,d.employee_email_name	)
-----------------------------整合 
,base as 
(
    select  
  data.*,
case when data.first_call_time_diff_hour >= 0 and data.first_call_time_diff_hour <= 24 and data.valid_lead_count > 0 then 1 else 0 end as first_call_in_24h,
    case when data.first_call_time_diff_hour >= 0 and data.first_call_time_diff_hour <= 48 and data.valid_lead_count > 0 then 1 else 0 end as first_call_in_48h,
	coalesce(call_c.is_long_call, 0) as is_long_call,
    case when denglu_app.user_number is not null then denglu_app.is_app_denglu else 0 end as is_app_denglu,
	app_ph.last_app_channel,
	case when dd.subject = '1' then '1科' 
	when dd.subject = '2' then '2科'
	when dd.subject = '3' then '3科'
	when dd.subject = '4' then '4科'
	when dd.subject = '5' then '5科'
        when dd.subject = '6' then '6科'
        when dd.subject = '7' then '7科'
	else '0科' end as sub,
        case 
            when data.channel_map = '曹忆' 
                then case when exists (
                    select 1 
                    from daoke 
                    where daoke.user_id = data.user_id and daoke.employee_email_prefix = data.employee_email_prefix and daoke.period_name = data.period_name and data.channel_map = daoke.channel_map and daoke.ke_1 = '3' and daoke.live_learn_duration > 0) then 1 else 0 end
            else case when exists (
                    select 1 
                    from daoke 
                    where daoke.user_id = data.user_id and daoke.employee_email_prefix = data.employee_email_prefix and daoke.period_name = data.period_name and data.channel_map = daoke.channel_map and daoke.ke_1 = '1' and daoke.live_learn_duration > 0) then 1 else 0 end
        end as daoke1,
	case 
            when data.channel_map = '曹忆' 
                then case when exists (
                    select 1 
                    from daoke 
                    where daoke.user_id = data.user_id and daoke.employee_email_prefix = data.employee_email_prefix and daoke.period_name = data.period_name and data.channel_map = daoke.channel_map and daoke.ke_1 = '3' and daoke.is_valid_live_learn = '1') then 1 else 0 end
            else case when exists (
                    select 1 
                    from daoke 
                    where daoke.user_id = data.user_id and daoke.employee_email_prefix = data.employee_email_prefix and daoke.period_name = data.period_name and data.channel_map = daoke.channel_map and daoke.ke_1 = '1' and daoke.is_valid_live_learn = '1') then 1 else 0 end
        end as daoke_v1
    from data 
	left join call_c on call_c.user_number = data.user_id and call_c.section_assign_employee_email_prefix = data.employee_email_prefix
	left join denglu_app on denglu_app.user_number = data.user_id
	left join app_ph on app_ph.user_number = data.user_id
	left join dd on dd.qici = data.period_name and dd.user_id = data.user_id 
	where period_name >= ${period_name1} and period_name < ${period_name2}
      and exists (
          select 1
          from daoke qualified_learn
          where qualified_learn.user_id = data.user_id
            and qualified_learn.period_name = data.period_name
            and qualified_learn.period_total_learn_duration >= 1800
      )
)

---------------------------转化
,zhuanhua as
(select
    period_name,
    user_id as userid,
    channel_map,
 	grade_1,
	depart_1,
    depart,
    jingli,-- 大组长
    zhuguan, -- 小组长
    employee_email_name,
    employee_email_prefix,
    lead_purchase_intention_level1_category_name,
 province_name,
city_name,
    city_level_name,
    last_app_channel,
    sub,
    sum(lead_count) IP_lead_count,
    sum(valid_lead_count) can_renew_ds_count_a,
    sum(first_call_in_24h) first_call_24h,
    sum(first_call_in_48h) first_call_48h,
    sum(is_friend_lead) friend_lead,
    sum(is_shengou) shengou_lead,
 	sum(AB_intention_level) AB_lead,
	sum(AB_zhuanhua) AB_zhuan,
    sum(is_long_call) long_call_5,
    sum(is_app_denglu) app_denglu,
    sum(daoke1) daoke_1,
    sum(daoke_v1) daoke_v1,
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
from base
group by
    period_name,
    user_id,
    channel_map,
 	 grade_1,
	 depart_1,
    depart,
    jingli,-- 大组长
    zhuguan, -- 小组长
   employee_email_name,
  employee_email_prefix,
  lead_purchase_intention_level1_category_name,
  province_name,
city_name,
   city_level_name,
  last_app_channel,
 sub
)
-------------结果指标
select  zz.*,
case when zz.can_renew_ds_count_a >=5  then zz.can_renew_ds_count_a else 0 end as s_lead,
case when zz.can_renew_ds_count_a >=5 and zz.trade_income > 0 then 1 else 0 end as podan,---线索量>10且有净营收且带班
case when zz.can_renew_ds_count_a >=5  then zz.employee_email_name else '未知' end as name1,
zx.xiaozu ,
coalesce(ct.cost,0) cb_cb,  --单例子成本
coalesce(ct.goal,0) gl_gl--单例子标
from zhuanhua zz
----渠道
left join (select * from temp_table.lvshuai01_channel_group) channel_grp on channel_grp.channel=zz.channel_map
left join (select * from temp_table.lvshuai01_cost) ct on ct.channel =zz.channel_map and ct.grade=zz.grade_1 and zz.period_name=ct.qici
left join temp_table.lvshuai01_jiagou_db jg on jg.qici = zz.period_name and jg.department = zz.depart and zz.zhuguan = jg.xiaozu and zz.employee_email_name = jg.employee_email_name
left join temp_table.lvshuai01_jiagou_zx zx on zx.employee_email_name = zz.employee_email_name
