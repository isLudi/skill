with source_data as (
    select
        t1.period_name,
        t1.virtual_leader_email_name as manager_name,
        t1.lead_id,
        t1.user_id,
        t1.employee_email_prefix,
        t1.stats_grade_name,
        coalesce(t1.lead_count, 0) as lead_count,
        coalesce(t1.valid_lead_count, 0) as valid_lead_count,
        coalesce(t1.friend_lead_count, 0) as friend_lead_count,
        coalesce(t1.conversion_lead_count, 0) as conversion_lead_count,
        coalesce(t1.order_count, 0) as order_count,
        coalesce(t1.subject_count, 0) as subject_count,
        coalesce(t1.income_amount, 0) / 100.0 as trade_income,
        (
            coalesce(t1.income_amount, 0)
            - coalesce(t1.in_pay_period_refund_amount, 0)
            - coalesce(t1.non_pay_period_refund_amount, 0)
        ) / 100.0 as net_income,
        coalesce(t1.section_assign_call_duration, 0) as section_assign_call_duration,
        coalesce(t1.section_assign_all_call_duration, 0) as section_assign_all_call_duration,
        t1.flow_pool_name,
        t1.rule_name,
        t1.third_department_name,
        t1.sku_id_name,
        t1.ad_account_name,
        t1.source_manager_name,
        t1.channel_name_1,
        t1.channel_name_2,
        t1.channel_name_3,
        t1.channel_provider_name,
        t1.channel_second_provider_name,
        t1.page_id_name,
        t1.source_put_plan_name,
        t1.put_plan_name,
        t1.virtual_fourth_department_name,
        t1.virtual_fifth_department_name,
        t1.virtual_second_department_name,
        t1.lead_purchase_intention_name,
        t1.lead_purchase_intention_level1_category_name,
        t1.lead_purchase_intention_level2_category_name,
        t1.lead_create_time,
        cast(t1.flow_original_order_activity_price as varchar) as flow_original_order_activity_price,
        cast(t1.flow_order_price as varchar) as flow_order_price,
        cast(t1.flow_orders_income_amount as varchar) as flow_orders_income_amount,
        t1.get_customer_way_name,
        t1.trace_type_name,
        t1.second_department_name,
        t1.first_department_name
    from bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df t1
    where t1.dt = format_datetime(now() - interval '2' hour, 'YYYYMMdd')
      and t1.hour = format_datetime(now() - interval '3' hour, 'HH')
      and t1.section_assign_employee_first_level_department_name = 'H业务线'
      and t1.section_assign_employee_second_level_department_name = '市场部'
      and t1.section_assign_employee_third_level_department_name = '市场顾问部'
      and t1.period_mapping_first_level_department_name = 'H业务线'
      and t1.period_mapping_second_level_department_name in (
          '精品班学部','青橙项目部','一对一学部','本地化大班学部','市场部','菁英班学部'
      )
),
data as (
    select
        period_name,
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
        case
            when rule_name like '%高一%' then '高一'
            when rule_name like '%高二%' then '高二'
            when rule_name like '%高三%' then '高三'
            when rule_name like '%初二%' then '初二'
            when rule_name like '%初三%' then '初三'
            else coalesce(stats_grade_name, '未知')
        end as grade_1,
        manager_name,
        lead_id,
        user_id,
        employee_email_prefix,
        lead_count,
        valid_lead_count,
        friend_lead_count,
        conversion_lead_count,
        order_count,
        subject_count,
        trade_income,
        net_income,
        section_assign_call_duration,
        section_assign_all_call_duration
    from source_data
),
attend_c as (
    select
        t.user_number,
        t.qici as period_name,
        sum(coalesce(t.live_learn_duration, 0)) as total_live_learn_duration_seconds
    from (
        select
            ld.user_number,
            ld.live_learn_duration,
            case
                when cast(substr(ld.begin_time, 1, 10) as date) between date '2026-02-25' and date '2026-03-02' then '20260227期'
                when cast(substr(ld.begin_time, 1, 10) as date) between date '2026-02-17' and date '2026-02-24' then '20260220期'
                when cast(substr(ld.begin_time, 1, 10) as date) between date '2026-02-09' and date '2026-02-16' then '20260213期'
                when cast(substr(ld.begin_time, 1, 10) as date) between date '2026-02-03' and date '2026-02-08' then '20260206期'
                else case
                    when day_of_week(cast(substr(ld.begin_time, 1, 10) as date)) = 2
                        then date_format(
                            cast(date_trunc('week', cast(substr(ld.begin_time, 1, 10) as date)) + interval '4' day as timestamp),
                            '%Y%m%d'
                        ) || '期'
                    else date_format(
                            cast(date_trunc('week', cast(substr(ld.begin_time, 1, 10) as date)) + interval '4' day as timestamp),
                            '%Y%m%d'
                        ) || '期'
                end
            end as qici
        from service_dw.dws_service_user_learn_detail_hf ld
        where ld.dt = format_datetime(now() - interval '2' hour, 'YYYYMMdd')
          and ld.hour = format_datetime(now() - interval '2' hour, 'HH')
          and ld.course_first_level_department_name = 'H业务线'
          and ld.course_second_level_department_name in ('精品班学部','市场部','青橙项目部')
          and ld.is_need_attend = 1
    ) t
    group by t.user_number, t.qici
),
private_stage as (
    select
        user_number,
        sale_flow_stage_sequence
    from (
        select
            p.user_number,
            p.sale_flow_stage_sequence,
            row_number() over (
                partition by p.user_number
                order by p.private_sea_update_time desc
            ) as rn
        from service_dw.dwd_crm_assign_private_detail_hf p
        where p.dt = format_datetime(now() - interval '2' hour, 'YYYYMMdd')
          and p.hour = format_datetime(now() - interval '2' hour, 'HH')
          and p.assign_employee_first_level_department_name = 'H业务线'
          and p.assign_employee_second_level_department_name = '市场部'
          and p.assign_employee_third_level_department_name = '市场顾问部'
    ) x
    where rn = 1
),
base as (
    select
        d.*,
        coalesce(d.section_assign_all_call_duration, 0) as total_call_duration_seconds,
        coalesce(a.total_live_learn_duration_seconds, 0) as total_live_learn_duration_seconds,
        case
            when coalesce(d.section_assign_all_call_duration, 0) <= 300 then '5min以内'
            when coalesce(d.section_assign_all_call_duration, 0) <= 600 then '5min-10min'
            when coalesce(d.section_assign_all_call_duration, 0) <= 900 then '10min-15min'
            when coalesce(d.section_assign_all_call_duration, 0) <= 1200 then '15min-20min'
            else '20min以上'
        end as call_duration_bucket,
        case
            when coalesce(d.section_assign_all_call_duration, 0) <= 300 then 1
            when coalesce(d.section_assign_all_call_duration, 0) <= 600 then 2
            when coalesce(d.section_assign_all_call_duration, 0) <= 900 then 3
            when coalesce(d.section_assign_all_call_duration, 0) <= 1200 then 4
            else 5
        end as call_duration_bucket_sort,
        case
            when coalesce(a.total_live_learn_duration_seconds, 0) <= 0 then '没上课'
            when coalesce(a.total_live_learn_duration_seconds, 0) <= 1800 then '30min以内'
            when coalesce(a.total_live_learn_duration_seconds, 0) <= 3600 then '30-60min'
            when coalesce(a.total_live_learn_duration_seconds, 0) <= 7200 then '60-120min'
            when coalesce(a.total_live_learn_duration_seconds, 0) <= 10800 then '120-180min'
            else '180min以上'
        end as attend_duration_bucket,
        case
            when coalesce(a.total_live_learn_duration_seconds, 0) <= 0 then 1
            when coalesce(a.total_live_learn_duration_seconds, 0) <= 1800 then 2
            when coalesce(a.total_live_learn_duration_seconds, 0) <= 3600 then 3
            when coalesce(a.total_live_learn_duration_seconds, 0) <= 7200 then 4
            when coalesce(a.total_live_learn_duration_seconds, 0) <= 10800 then 5
            else 6
        end as attend_duration_bucket_sort,
        case
            when ps.sale_flow_stage_sequence = '470' then '双沟（全靠顾问手动）'
            when ps.sale_flow_stage_sequence = '450' then '深沟（全靠顾问手动）'
            when d.friend_lead_count > 0 then '已建联（加好友未深沟）'
            else '新线索（未加好友）'
        end as deep_stage_bucket,
        case
            when ps.sale_flow_stage_sequence = '470' then 4
            when ps.sale_flow_stage_sequence = '450' then 3
            when d.friend_lead_count > 0 then 2
            else 1
        end as deep_stage_bucket_sort
    from data d
    left join attend_c a
        on cast(d.user_id as varchar) = cast(a.user_number as varchar)
       and d.period_name = a.period_name
    left join private_stage ps
        on cast(d.user_id as varchar) = cast(ps.user_number as varchar)
),
user_profile as (
    select
        period_name,
        channel_map,
        grade_1,
        manager_name,
        cast(user_id as varchar) as user_id,
        sum(lead_count) as lead_count,
        sum(valid_lead_count) as valid_lead_count,
        max(case when conversion_lead_count > 0 then 1 else 0 end) as is_pay_user,
        sum(order_count) as order_count,
        sum(subject_count) as subject_count,
        sum(trade_income) as trade_income,
        sum(net_income) as net_income
    from base
    group by period_name, channel_map, grade_1, manager_name, cast(user_id as varchar)
),
overall_result as (
    select
        '1_市场渠道整体数据' as report_section,
        period_name,
        channel_map,
        grade_1,
        manager_name,
        cast(null as varchar) as process_type,
        cast(null as varchar) as process_bucket,
        cast(null as integer) as process_sort,
        sum(lead_count) as lead_count,
        sum(valid_lead_count) as valid_lead_count,
        sum(is_pay_user) as pay_user_count,
        sum(order_count) as pay_order_count,
        sum(trade_income) as trade_income,
        sum(net_income) as net_income,
        sum(trade_income) / nullif(cast(sum(is_pay_user) as double), 0.0) as income_per_pay_user,
        sum(trade_income) / nullif(cast(sum(order_count) as double), 0.0) as income_per_order,
        cast(null as bigint) as subject_1_user_count,
        cast(null as double) as subject_1_gmv,
        cast(null as double) as subject_1_user_ratio,
        cast(null as double) as subject_1_gmv_ratio,
        cast(null as bigint) as subject_2_3_user_count,
        cast(null as double) as subject_2_3_gmv,
        cast(null as double) as subject_2_3_user_ratio,
        cast(null as double) as subject_2_3_gmv_ratio,
        cast(null as bigint) as subject_3_plus_user_count,
        cast(null as double) as subject_3_plus_gmv,
        cast(null as double) as subject_3_plus_user_ratio,
        cast(null as double) as subject_3_plus_gmv_ratio,
        cast(null as bigint) as bucket_user_count,
        cast(null as double) as user_conversion_rate,
        cast(null as double) as order_conversion_rate,
        cast(null as double) as section_unit_effect,
        cast(null as double) as avg_first_call_duration_seconds,
        cast(null as double) as avg_total_call_duration_seconds,
        cast(null as double) as avg_attend_duration_minutes
    from user_profile
    group by period_name, channel_map, grade_1, manager_name
),
subject_result as (
    select
        '2_成单用户科目画像' as report_section,
        period_name,
        channel_map,
        grade_1,
        manager_name,
        cast(null as varchar) as process_type,
        cast(null as varchar) as process_bucket,
        cast(null as integer) as process_sort,
        sum(lead_count) as lead_count,
        sum(valid_lead_count) as valid_lead_count,
        sum(is_pay_user) as pay_user_count,
        sum(order_count) as pay_order_count,
        sum(trade_income) as trade_income,
        sum(net_income) as net_income,
        cast(null as double) as income_per_pay_user,
        cast(null as double) as income_per_order,
        sum(case when is_pay_user = 1 and subject_count = 1 then 1 else 0 end) as subject_1_user_count,
        sum(case when is_pay_user = 1 and subject_count = 1 then net_income else 0 end) as subject_1_gmv,
        sum(case when is_pay_user = 1 and subject_count = 1 then 1 else 0 end) / nullif(cast(sum(is_pay_user) as double), 0.0) as subject_1_user_ratio,
        sum(case when is_pay_user = 1 and subject_count = 1 then net_income else 0 end) / nullif(sum(net_income), 0.0) as subject_1_gmv_ratio,
        sum(case when is_pay_user = 1 and subject_count between 2 and 3 then 1 else 0 end) as subject_2_3_user_count,
        sum(case when is_pay_user = 1 and subject_count between 2 and 3 then net_income else 0 end) as subject_2_3_gmv,
        sum(case when is_pay_user = 1 and subject_count between 2 and 3 then 1 else 0 end) / nullif(cast(sum(is_pay_user) as double), 0.0) as subject_2_3_user_ratio,
        sum(case when is_pay_user = 1 and subject_count between 2 and 3 then net_income else 0 end) / nullif(sum(net_income), 0.0) as subject_2_3_gmv_ratio,
        sum(case when is_pay_user = 1 and subject_count >= 3 then 1 else 0 end) as subject_3_plus_user_count,
        sum(case when is_pay_user = 1 and subject_count >= 3 then net_income else 0 end) as subject_3_plus_gmv,
        sum(case when is_pay_user = 1 and subject_count >= 3 then 1 else 0 end) / nullif(cast(sum(is_pay_user) as double), 0.0) as subject_3_plus_user_ratio,
        sum(case when is_pay_user = 1 and subject_count >= 3 then net_income else 0 end) / nullif(sum(net_income), 0.0) as subject_3_plus_gmv_ratio,
        cast(null as bigint) as bucket_user_count,
        cast(null as double) as user_conversion_rate,
        cast(null as double) as order_conversion_rate,
        cast(null as double) as section_unit_effect,
        cast(null as double) as avg_first_call_duration_seconds,
        cast(null as double) as avg_total_call_duration_seconds,
        cast(null as double) as avg_attend_duration_minutes
    from user_profile
    group by period_name, channel_map, grade_1, manager_name
),
process_result as (
    select
        report_section,
        period_name,
        channel_map,
        grade_1,
        manager_name,
        process_type,
        process_bucket,
        process_sort,
        sum(lead_count) as lead_count,
        sum(valid_lead_count) as valid_lead_count,
        count(distinct case when valid_lead_count > 0 then cast(user_id as varchar) end) as bucket_user_count,
        count(distinct case when conversion_lead_count > 0 then cast(user_id as varchar) end) as pay_user_count,
        sum(order_count) as pay_order_count,
        sum(trade_income) as trade_income,
        sum(net_income) as net_income,
        avg(case when valid_lead_count > 0 then cast(section_assign_call_duration as double) end) as avg_first_call_duration_seconds,
        avg(case when valid_lead_count > 0 then cast(total_call_duration_seconds as double) end) as avg_total_call_duration_seconds,
        avg(case when valid_lead_count > 0 then total_live_learn_duration_seconds / 60.0 end) as avg_attend_duration_minutes
    from (
        select
            '3.1_总通时过程分析' as report_section,
            period_name,
            channel_map,
            grade_1,
            manager_name,
            '总通时' as process_type,
            call_duration_bucket as process_bucket,
            call_duration_bucket_sort as process_sort,
            lead_count,
            valid_lead_count,
            user_id,
            conversion_lead_count,
            order_count,
            trade_income,
            net_income,
            section_assign_call_duration,
            total_call_duration_seconds,
            total_live_learn_duration_seconds
        from base

        union all

        select
            '3.2_上课时长过程分析' as report_section,
            period_name,
            channel_map,
            grade_1,
            manager_name,
            '总出勤时长' as process_type,
            attend_duration_bucket as process_bucket,
            attend_duration_bucket_sort as process_sort,
            lead_count,
            valid_lead_count,
            user_id,
            conversion_lead_count,
            order_count,
            trade_income,
            net_income,
            section_assign_call_duration,
            total_call_duration_seconds,
            total_live_learn_duration_seconds
        from base

        union all

        select
            '3.3_深沟阶段过程分析' as report_section,
            period_name,
            channel_map,
            grade_1,
            manager_name,
            '深沟阶段' as process_type,
            deep_stage_bucket as process_bucket,
            deep_stage_bucket_sort as process_sort,
            lead_count,
            valid_lead_count,
            user_id,
            conversion_lead_count,
            order_count,
            trade_income,
            net_income,
            section_assign_call_duration,
            total_call_duration_seconds,
            total_live_learn_duration_seconds
        from base
    ) p
    group by
        report_section,
        period_name,
        channel_map,
        grade_1,
        manager_name,
        process_type,
        process_bucket,
        process_sort
),
process_final as (
    select
        report_section,
        period_name,
        channel_map,
        grade_1,
        manager_name,
        process_type,
        process_bucket,
        process_sort,
        lead_count,
        valid_lead_count,
        pay_user_count,
        pay_order_count,
        trade_income,
        net_income,
        cast(null as double) as income_per_pay_user,
        cast(null as double) as income_per_order,
        cast(null as bigint) as subject_1_user_count,
        cast(null as double) as subject_1_gmv,
        cast(null as double) as subject_1_user_ratio,
        cast(null as double) as subject_1_gmv_ratio,
        cast(null as bigint) as subject_2_3_user_count,
        cast(null as double) as subject_2_3_gmv,
        cast(null as double) as subject_2_3_user_ratio,
        cast(null as double) as subject_2_3_gmv_ratio,
        cast(null as bigint) as subject_3_plus_user_count,
        cast(null as double) as subject_3_plus_gmv,
        cast(null as double) as subject_3_plus_user_ratio,
        cast(null as double) as subject_3_plus_gmv_ratio,
        bucket_user_count,
        cast(pay_user_count as double) / nullif(cast(bucket_user_count as double), 0.0) as user_conversion_rate,
        cast(pay_order_count as double) / nullif(cast(bucket_user_count as double), 0.0) as order_conversion_rate,
        net_income / nullif(cast(valid_lead_count as double), 0.0) as section_unit_effect,
        avg_first_call_duration_seconds,
        avg_total_call_duration_seconds,
        avg_attend_duration_minutes
    from process_result
),
final_result as (
    select * from overall_result

    union all

    select * from subject_result

    union all

    select * from process_final
)
select
    report_section,
    period_name,
    channel_map,
    grade_1,
    manager_name,
    process_type,
    process_bucket,
    process_sort,
    lead_count,
    valid_lead_count,
    pay_user_count,
    pay_order_count,
    trade_income,
    net_income,
    income_per_pay_user,
    income_per_order,
    subject_1_user_count,
    subject_1_gmv,
    subject_1_user_ratio,
    subject_1_gmv_ratio,
    subject_2_3_user_count,
    subject_2_3_gmv,
    subject_2_3_user_ratio,
    subject_2_3_gmv_ratio,
    subject_3_plus_user_count,
    subject_3_plus_gmv,
    subject_3_plus_user_ratio,
    subject_3_plus_gmv_ratio,
    bucket_user_count,
    user_conversion_rate,
    order_conversion_rate,
    section_unit_effect,
    avg_first_call_duration_seconds,
    avg_total_call_duration_seconds,
    avg_attend_duration_minutes
from final_result
order by
    report_section,
    period_name,
    channel_map,
    grade_1,
    manager_name,
    process_sort
