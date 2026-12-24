/* 2026-12-05: income and leads reuse one canonical channel CASE; unmatched or ambiguous keys use the canonical unknown label. */
/* 2026-07-16 update: map summer business dates 2026-07-14..2026-08-12 to actual operation qici ranges. */
/* Dataset: 2424 daily conversion table */
WITH finance_scope AS (
  SELECT
    *
  FROM finance_dw.app_finance_performance_extend_details_hf
  WHERE
    dt = FORMAT_DATETIME(CURRENT_TIMESTAMP - INTERVAL '2' HOUR, 'YYYYMMdd')
    AND hour = FORMAT_DATETIME(CURRENT_TIMESTAMP - INTERVAL '3' HOUR, 'HH')
    AND employee_first_level_department_name = 'H业务线'
    AND employee_second_level_department_name = '市场部'
    AND employee_third_level_department_name = '市场顾问部'
), dd AS (
  SELECT
    *
  FROM (
    SELECT
      id,
      order_number,
      SUBSTR(biz_number, 1, 10) AS sub_biz_number,
      pre_biz_number,
      clazz_name,
      user_id AS user_id1,
      pre_employee_id,
      type,
      trade_status,
      trade_type,
      order_paid_time AS paid_time,
      trade_time,
      CASE WHEN trade_status IN ('全部退款', '部分退款') THEN -real_price ELSE real_price END AS real_price_0,
      transfer_price,
      price,
      email_prefix,
      employee_email_name AS name,
      talent_type_name,
      city_name AS city,
      department,
      biz_number,
      course_grade AS grade_list,
      course_subject AS subject,
      CASE DAY_OF_WEEK(CAST(SUBSTR(trade_time, 1, 10) AS DATE))
        WHEN 1
        THEN '周1'
        WHEN 2
        THEN '周2'
        WHEN 3
        THEN '周3'
        WHEN 4
        THEN '周4'
        WHEN 5
        THEN '周5'
        WHEN 6
        THEN '周6'
        WHEN 7
        THEN '周7'
      END AS weekday_name,
      CASE
        WHEN SUBSTR(trade_time, 1, 10) >= '2026-07-14'
        AND SUBSTR(trade_time, 1, 10) <= '2026-07-19'
        THEN '20260716期'
        WHEN SUBSTR(trade_time, 1, 10) >= '2026-07-20'
        AND SUBSTR(trade_time, 1, 10) <= '2026-07-25'
        THEN '20260722期'
        WHEN SUBSTR(trade_time, 1, 10) >= '2026-07-26'
        AND SUBSTR(trade_time, 1, 10) <= '2026-07-31'
        THEN '20260728期'
        WHEN SUBSTR(trade_time, 1, 10) >= '2026-08-01'
        AND SUBSTR(trade_time, 1, 10) <= '2026-08-06'
        THEN '20260803期'
        WHEN SUBSTR(trade_time, 1, 10) >= '2026-08-07'
        AND SUBSTR(trade_time, 1, 10) <= '2026-08-12'
        THEN '20260808期'
        WHEN SUBSTR(trade_time, 1, 10) >= '2026-08-13'
        AND SUBSTR(trade_time, 1, 10) <= '2026-08-18'
        THEN '20260815期'
        WHEN SUBSTR(trade_time, 1, 10) >= '2026-02-25'
        AND SUBSTR(trade_time, 1, 10) <= '2026-03-02'
        THEN '20260227期'
        WHEN SUBSTR(trade_time, 1, 10) >= '2026-02-17'
        AND SUBSTR(trade_time, 1, 10) <= '2026-02-24'
        THEN '20260220期'
        WHEN SUBSTR(trade_time, 1, 10) >= '2026-02-09'
        AND SUBSTR(trade_time, 1, 10) <= '2026-02-16'
        THEN '20260213期'
        WHEN SUBSTR(trade_time, 1, 10) >= '2026-02-03'
        AND SUBSTR(trade_time, 1, 10) <= '2026-02-08'
        THEN '20260206期'
        WHEN SUBSTR(trade_time, 1, 10) >= '2026-01-27'
        AND SUBSTR(trade_time, 1, 10) <= '2026-02-02'
        THEN '20260130期'
        WHEN SUBSTR(trade_time, 1, 10) >= '2026-01-20'
        AND SUBSTR(trade_time, 1, 10) <= '2026-01-26'
        THEN '20260123期'
        ELSE CONCAT(
          DATE_FORMAT(DATE_TRUNC('WEEK', CAST(trade_time AS TIMESTAMP)) + INTERVAL '4' DAY, '%Y%m%d'),
          '期'
        )
      END AS qici,
      leader_employee_email_name,
      teacher_name,
      CASE course_term_id
        WHEN 'C'
        THEN '春季'
        WHEN 'X'
        THEN '夏季'
        WHEN 'Q'
        THEN '秋季'
        WHEN 'D'
        THEN '冬季'
        ELSE '其他'
      END AS school_term_id,
      note,
      course_first_level_department_name,
      course_second_level_department_name,
      course_top_level_department_name
    FROM finance_scope
  )
  WHERE
    qici > '20260424期'
), gmv_t AS (
  SELECT
    id,
    order_number,
    clazz_name,
    user_id1,
    trade_status,
    trade_time,
    weekday_name,
    trade_type,
    email_prefix,
    name,
    grade_list,
    subject,
    qici,
    school_term_id,
    teacher_name,
    course_first_level_department_name,
    course_second_level_department_name,
    name_total_price
  FROM (
    SELECT
      *,
      ROW_NUMBER() OVER (PARTITION BY name, user_id1 ORDER BY id) AS dup_rn
    FROM (
      SELECT
        *,
        ROUND(SUM(price) OVER (PARTITION BY name, user_id1), 3) AS name_total_price
      FROM dd
      WHERE
        trade_type = '调课调班'
    ) AS t1
    WHERE
      name_total_price <> 0
  ) AS t2
  WHERE
    dup_rn = 1
), gmv_z AS (
  SELECT
    id,
    order_number,
    clazz_name,
    user_id1,
    trade_status,
    trade_time,
    weekday_name,
    trade_type,
    email_prefix,
    name,
    grade_list,
    subject,
    qici,
    school_term_id,
    teacher_name,
    course_first_level_department_name,
    course_second_level_department_name,
    SUM(price) AS name_total_price
  FROM dd
  WHERE
    trade_type = '正常订单'
  GROUP BY
    id,
    order_number,
    clazz_name,
    user_id1,
    trade_status,
    trade_time,
    weekday_name,
    trade_type,
    email_prefix,
    name,
    grade_list,
    subject,
    qici,
    school_term_id,
    teacher_name,
    course_first_level_department_name,
    course_second_level_department_name
), rd AS (
  SELECT
    id,
    order_number,
    clazz_name,
    user_id1,
    trade_status,
    trade_time,
    weekday_name,
    trade_type,
    email_prefix,
    name,
    grade_list,
    subject,
    qici,
    school_term_id,
    teacher_name,
    course_first_level_department_name,
    course_second_level_department_name,
    name_total_price
  FROM gmv_z
  UNION ALL
  SELECT
    id,
    order_number,
    clazz_name,
    user_id1,
    trade_status,
    trade_time,
    weekday_name,
    trade_type,
    email_prefix,
    name,
    grade_list,
    subject,
    qici,
    school_term_id,
    teacher_name,
    course_first_level_department_name,
    course_second_level_department_name,
    name_total_price
  FROM gmv_t
), n_uid AS (
  SELECT
    aa.*,
    MAX(qici) OVER (PARTITION BY original_order_user_number) AS latest_qici,
    MAX(qici) OVER (
      PARTITION BY order_number_key, original_order_user_number, performance_employee_email_name
    ) AS latest_order_qici
  FROM (
    SELECT
      lead_id,
      original_order_user_number,
      performance_employee_email_name,
      CASE
        WHEN CAST(DATE_PARSE(
          REPLACE(CONCAT(trade_group_period_year, trade_group_period_term), '期', ''),
          '%Y%m%d'
        ) AS DATE) BETWEEN CAST('2026-07-14' AS DATE) AND CAST('2026-07-19' AS DATE)
        THEN '20260716期'
        WHEN CAST(DATE_PARSE(
          REPLACE(CONCAT(trade_group_period_year, trade_group_period_term), '期', ''),
          '%Y%m%d'
        ) AS DATE) BETWEEN CAST('2026-07-20' AS DATE) AND CAST('2026-07-25' AS DATE)
        THEN '20260722期'
        WHEN CAST(DATE_PARSE(
          REPLACE(CONCAT(trade_group_period_year, trade_group_period_term), '期', ''),
          '%Y%m%d'
        ) AS DATE) BETWEEN CAST('2026-07-26' AS DATE) AND CAST('2026-07-31' AS DATE)
        THEN '20260728期'
        WHEN CAST(DATE_PARSE(
          REPLACE(CONCAT(trade_group_period_year, trade_group_period_term), '期', ''),
          '%Y%m%d'
        ) AS DATE) BETWEEN CAST('2026-08-01' AS DATE) AND CAST('2026-08-06' AS DATE)
        THEN '20260803期'
        WHEN CAST(DATE_PARSE(
          REPLACE(CONCAT(trade_group_period_year, trade_group_period_term), '期', ''),
          '%Y%m%d'
        ) AS DATE) BETWEEN CAST('2026-08-07' AS DATE) AND CAST('2026-08-12' AS DATE)
        THEN '20260808期'
        WHEN CAST(DATE_PARSE(
          REPLACE(CONCAT(trade_group_period_year, trade_group_period_term), '期', ''),
          '%Y%m%d'
        ) AS DATE) BETWEEN CAST('2026-08-13' AS DATE) AND CAST('2026-08-18' AS DATE)
        THEN '20260815期'
        ELSE CONCAT(
          DATE_FORMAT(
            DATE_TRUNC(
              'WEEK',
              DATE_PARSE(
                REPLACE(CONCAT(trade_group_period_year, trade_group_period_term), '期', ''),
                '%Y%m%d'
              )
            ) + INTERVAL '4' DAY,
            '%Y%m%d'
          ),
          '期'
        )
      END AS qici,
      CAST(order_number AS VARCHAR) AS order_number_key
    FROM service_dw.dws_crm_order_lead_attribute_income_refund_stats_detail_hf
    WHERE
      dt = FORMAT_DATETIME(CURRENT_TIMESTAMP - INTERVAL '2' HOUR, 'YYYYMMdd')
      AND hour = FORMAT_DATETIME(CURRENT_TIMESTAMP - INTERVAL '3' HOUR, 'HH')
      AND course_first_level_department_name IN ('H业务线', 'A业务线', 'EM业务线', 'LL业务线', 'TT', 'TUTU', 'TT业务线')
      AND course_second_level_department_name IN (
        'V项目部',
        '本地化部',
        '私域营销组',
        '青少成长学部',
        '创新技术组',
        '成长中心供应链组',
        'APP运营组',
        '英语产品部',
        '职场服务部',
        '用户平台部',
        '微师产品部',
        '上海中心综合部',
        'CAL技术组',
        '财务核算部',
        '财经项目部',
        '人才发展部',
        '财务信息化部',
        '图书项目部（关闭）',
        '运营部',
        '基础架构组',
        '数学产品部',
        '营销产品部',
        '雅思学部',
        '商品部',
        '磨课组',
        '升学规划部',
        '郑州中心',
        '组织部',
        '留学申请学部',
        '质检部',
        '架构平台部',
        '师训组',
        '投放商务组',
        '系统班部',
        '编程素养学部',
        '市场运营组',
        '项目运营组',
        'KM技术组',
        '二讲老师部',
        '成都中心综合部',
        '业务设计部',
        '专题课部',
        '微师职教产品部',
        '高校学部',
        '教学服务部',
        '平台产品部',
        '数字化学部',
        '品牌运营组',
        '校长办公室',
        '运营中心财务',
        '视效部',
        '数据与商业分析中心',
        'X项目',
        '教学产品部',
        'XA学部',
        '语言学部',
        '图书产品部',
        '主播部',
        '业务支持部',
        'HL技术组',
        '武汉中心综合部',
        '成人供应链组',
        '途途课堂',
        '信息平台部',
        'HL经营分析组',
        '大数据部',
        '直播运营组',
        '市场部',
        '金刚产品部',
        '教学产品运营中心',
        '平台电商组',
        '企业效能部',
        '品牌与内容部',
        '产品研发部',
        '小学部',
        '技术质量部',
        '财务报告部',
        '税务部',
        '用户产品部',
        '直播二部',
        '招聘部',
        'HR共享中心',
        '清北',
        '增长策略部',
        '督察部',
        '商品运营部',
        '资金管理部',
        '美好家庭学部',
        '设计支持中心',
        '初中部',
        'AIGC创新部',
        '财务部',
        '人力资源部',
        '人才保障部一部',
        'CAL经营分析组',
        '基础技术部',
        '综合素养学部',
        '热线呼入部',
        '品牌部',
        '语文产品部',
        '供应链部',
        '题库',
        'GZ学部',
        '政府关系部',
        'HRBP部',
        '招生运营部',
        '督检组',
        '耀师项目部',
        '产品运营部',
        '营运部',
        '多媒体技术部',
        '跟谁学郑州中心(失效）',
        '人工智能部',
        '体验设计部',
        '狮王项目部',
        '资产服务部',
        '专升本项目部',
        '基础技术部(失效)',
        '郑州中心综合部',
        '考研学部',
        '内容营销组',
        '公关部',
        '公职学部',
        '客服部',
        '运营平台部',
        'CS学部',
        '财务FP&A部',
        '商学院学部',
        '行政部',
        '直播三部',
        '营销技术部',
        '私域运营组',
        '飞花产品部',
        '星火产品部',
        '客户端技术部',
        '薪酬绩效部',
        '图书项目部',
        'NJ学部',
        '直播一部',
        '法务部',
        '在线服务部',
        '履约部',
        'KML经营分析组',
        '社会保障部',
        '精品班部',
        '教学教研部',
        '医疗项目部',
        '菁英班部',
        '菁英班学部',
        '精品班学部',
        '一对一学部',
        '北京学部',
        '图书学部',
        '河南学部',
        '清北班学部',
        '湖广学部',
        '山西学部',
        'K学部',
        'M学部',
        '大学生学习学部',
        '合肥学校',
        '太原学校',
        '苏州学校',
        '郑州学校',
        '北京学校',
        '上海学校',
        '运营中心',
        '广州学校',
        '市场中心',
        '南京学校',
        '深圳学校',
        '成都学校',
        '财务中心',
        '武汉学校',
        '济南学校',
        '天津学校',
        '学校办公室',
        '重庆学校',
        '西安学校',
        '长沙学校',
        '市场二部',
        '留学学部',
        '国际考试学部',
        '出国语培线下项目',
        '广州学校（IE）',
        '国际竞赛项目',
        '剑桥英语项目',
        '上海学校（IE）',
        '心理学部',
        '创新项目部',
        '素质成长学部',
        '国际考试在线学部',
        '毛豆学部',
        '青少学部',
        '市场三部',
        '市场四部',
        '青橙项目部',
        '文旅学部',
        '本地化大班学部',
        '市场营销部',
        '直播市场部',
        '创新增长部',
        '学习规划中心',
        '素养初中学部',
        '素养青藤学部',
        '素养小学学部',
        '用户运营部',
        '经营策略部',
        '校园招聘',
        '直播创新部',
        '战略创新部',
        '产研部',
        '业务研发部',
        '教学质量部',
        'Theta项目部',
        'AI素养学部',
        '文旅项目',
        'Theta智学项目部',
        'Theta产研部',
        'V学部',
        'TT初中学部',
        'TT小学学部',
        '产研部',
        'T学部',
        '专题课部（失效）',
        '初中组',
        '文旅项目（失效）'
      )
      AND performance_third_level_department_name = '市场顾问部'
  ) AS aa
), market_lead_scope AS (
  SELECT
    f.*
  FROM bdg_ba.dm_crm_lead_cost_gmv_communication_learn_full_link_df AS f
  WHERE
    f.dt = FORMAT_DATETIME(CURRENT_TIMESTAMP - INTERVAL '2' HOUR, 'YYYYMMdd')
    AND f.hour = FORMAT_DATETIME(CURRENT_TIMESTAMP - INTERVAL '3' HOUR, 'HH')
    AND f.section_assign_employee_first_level_department_name = 'H业务线'
    AND f.section_assign_employee_second_level_department_name = '市场部'
    AND f.period_mapping_first_level_department_name = 'H业务线'
    AND CONCAT(
      DATE_FORMAT(
        DATE_TRUNC(
          'WEEK',
          DATE_PARSE(REPLACE(CONCAT(f.group_period_year, f.group_period_term), '期', ''), '%Y%m%d')
        ) + INTERVAL '4' DAY,
        '%Y%m%d'
      ),
      '期'
    ) > '20260424期'
), market_lead_channels AS (
  SELECT
    f.*,
    CASE
      WHEN CAST(DATE_PARSE(REPLACE(CONCAT(f.group_period_year, f.group_period_term), '期', ''), '%Y%m%d') AS DATE) BETWEEN CAST('2026-07-14' AS DATE) AND CAST('2026-07-19' AS DATE)
      THEN '20260716期'
      WHEN CAST(DATE_PARSE(REPLACE(CONCAT(f.group_period_year, f.group_period_term), '期', ''), '%Y%m%d') AS DATE) BETWEEN CAST('2026-07-20' AS DATE) AND CAST('2026-07-25' AS DATE)
      THEN '20260722期'
      WHEN CAST(DATE_PARSE(REPLACE(CONCAT(f.group_period_year, f.group_period_term), '期', ''), '%Y%m%d') AS DATE) BETWEEN CAST('2026-07-26' AS DATE) AND CAST('2026-07-31' AS DATE)
      THEN '20260728期'
      WHEN CAST(DATE_PARSE(REPLACE(CONCAT(f.group_period_year, f.group_period_term), '期', ''), '%Y%m%d') AS DATE) BETWEEN CAST('2026-08-01' AS DATE) AND CAST('2026-08-06' AS DATE)
      THEN '20260803期'
      WHEN CAST(DATE_PARSE(REPLACE(CONCAT(f.group_period_year, f.group_period_term), '期', ''), '%Y%m%d') AS DATE) BETWEEN CAST('2026-08-07' AS DATE) AND CAST('2026-08-12' AS DATE)
      THEN '20260808期'
      WHEN CAST(DATE_PARSE(REPLACE(CONCAT(f.group_period_year, f.group_period_term), '期', ''), '%Y%m%d') AS DATE) BETWEEN CAST('2026-08-13' AS DATE) AND CAST('2026-08-18' AS DATE)
      THEN '20260815期'
      ELSE CONCAT(
        DATE_FORMAT(
          DATE_TRUNC(
            'WEEK',
            DATE_PARSE(REPLACE(CONCAT(f.group_period_year, f.group_period_term), '期', ''), '%Y%m%d')
          ) + INTERVAL '4' DAY,
          '%Y%m%d'
        ),
        '期'
      )
    END AS qici,
    CASE
      WHEN f.get_customer_way_name IN ('平台自播')
      AND f.flow_pool_name IN ('赢战广东中考', '高途专版图书', '状元帮教辅', '高途专版视频书', '本地化专版图书', '广东专版图书')
      THEN '广东图书'
      WHEN f.get_customer_way_name IN ('平台自播')
      AND f.flow_pool_name IN (
        '途铭文化专版图书',
        '途铭文化',
        '博慧星辰文化图书',
        '启迪蔚来',
        '智慧航迹图书',
        '高途浙江初中',
        '高途浙江高中',
        '高途浙江新高一',
        '浙江专版图书教辅'
      )
      THEN '浙江图书'
      WHEN f.get_customer_way_name IN ('平台自播')
      AND f.flow_pool_name IN ('沪上名校', '沪上领航社', '简学文化', '魔都校友助学馆', '沪上领航高中', '沪上领航初中')
      THEN '上海图书'
      WHEN f.get_customer_way_name IN ('平台自播') AND f.flow_pool_name IN ('高途江苏中考', '高途赢战中考')
      THEN '江苏图书'
      WHEN f.flow_pool_name = '领跑新高中北京专版'
      THEN '菁英直播北京'
      WHEN f.flow_pool_name = '高阶教辅资料 星真欣小诗'
      THEN '菁英直播山东'
      WHEN f.second_department_name = '菁英班学部' AND f.channel_name_1 = '短直电商'
      THEN '菁英自然流'
      WHEN f.flow_pool_name IN (
        '定制学系统（启迪蔚来）',
        '积微-定制学系统',
        '京赋-星义老师数理化打卡系统',
        '定制学系统-智能分析',
        '定制学系统-数理化',
        '乐学帮-赵老师定制学系统',
        '高途《基础2000题》',
        '高途定制学',
        '数理系统赵老师-启迪'
      )
      THEN '物理系统'
      WHEN f.flow_pool_name = '抖音平台自然流'
      AND (
        f.sku_id_name LIKE '%数理系统%' OR f.sku_id_name LIKE '%定制学系统%'
      )
      THEN '物理系统'
      WHEN f.source_put_plan_name = 'H-市场部-广点通-高中全科-企微'
      THEN '信息流加好友'
      WHEN f.flow_pool_name = '电商退款用户池'
      AND f.rule_name LIKE '%赠失%'
      AND f.rule_name LIKE '%朱博士%'
      THEN '赠课失败-朱汉祺'
      WHEN f.flow_pool_name = '电商退款用户池'
      AND f.rule_name LIKE '%赠失%'
      AND f.rule_name LIKE '%春春%'
      THEN '赠课失败-陈瑞春'
      WHEN f.flow_pool_name = '电商退款用户池'
      AND f.rule_name LIKE '%赠失%'
      AND f.rule_name LIKE '%亚飞%'
      THEN '赠课失败-孟亚飞'
      WHEN f.flow_pool_name = '电商退款用户池'
      AND f.rule_name LIKE '%赠失%'
      AND f.rule_name LIKE '%星义%'
      THEN '赠课失败-赵星义'
      WHEN f.flow_pool_name = '电商退款用户池'
      AND f.rule_name LIKE '%赠失%'
      AND f.rule_name LIKE '%郭艺%'
      THEN '赠课失败-郭艺'
      WHEN f.second_department_name = '本地化大班学部'
      OR f.source_manager_name IN ('鲍大海', '杨文卓', '喻新桥')
      THEN '本地化市场流量'
      WHEN f.third_department_name IN ('中价产品项目部', '新媒体内容运营部') AND f.rule_name LIKE '%曹忆%'
      THEN '曹忆'
      WHEN f.rule_name LIKE '%语数英%' AND f.third_department_name = '新媒体内容运营部'
      THEN '语数英'
      WHEN f.third_department_name = '直播部' AND f.sku_id_name LIKE '%山东专版%'
      THEN '北京直播山东'
      WHEN f.third_department_name = '直播部' AND f.sku_id_name LIKE '%河南专版%'
      THEN '北京直播河南'
      WHEN f.third_department_name = '直播部' AND f.sku_id_name LIKE '%山西专版%'
      THEN '北京直播山西'
      WHEN f.third_department_name = '直播部' AND (f.sku_id_name LIKE '%陕西专版%' OR f.sku_id_name LIKE '%陕西本地化%')
      THEN '北京直播陕西'
      WHEN f.third_department_name = '直播部' AND f.sku_id_name LIKE '%浙江首考%'
      THEN '浙江首考'
      WHEN f.third_department_name = '直播部' AND f.sku_id_name LIKE '%广东专版%'
      THEN '广东本地化'
      WHEN f.second_department_name = '市场二部' AND (f.put_plan_name LIKE '%汤雪健%' OR f.put_plan_name LIKE '%汤老师%')
      THEN '市场二部-汤雪健'
      WHEN f.sku_id_name LIKE '%江苏%' AND f.third_department_name = '直播部'
      THEN '北京直播江苏'
      WHEN f.third_department_name LIKE '%锋途%' AND f.channel_name_2 = '抖音'
      THEN '锋途KOC'
      WHEN f.third_department_name = '线上商务部' AND f.flow_pool_name LIKE '%图书订单%'
      THEN '图书解密'
      WHEN f.put_plan_name LIKE '%小红书打粉%'
      THEN 'EM-小红书合作'
      WHEN f.source_manager_name = '张雷53' THEN '自孵化KOC-2组'

WHEN f.third_department_name IN ('投放部', '线上商务部', '小红书攻坚组')
      AND f.channel_name_2 = '小红书'
      THEN '小红书-闯闯组'
      WHEN (f.third_department_name IN ('新媒体内容运营部') OR f.second_department_name IN ('新媒体内容部')) AND f.channel_name_2 = '小红书'
      THEN '小红书直投-绍孜组'
      WHEN f.page_id_name LIKE '%0元领课%' AND f.third_department_name = '投放部'
      THEN '信息流0元'
      WHEN f.page_id_name LIKE '%周帅0元腾讯%' AND f.third_department_name = '投放部'
      THEN '信息流0转低'
      WHEN f.page_id_name LIKE '%信息流下引%' AND f.third_department_name = '私域运营部'
      THEN '信息流0转低'
      WHEN f.sku_id_name LIKE '%数理系统%'
      AND f.third_department_name IN ('快乐成长组', '直播部', '市场效能部', '运营部')
      THEN '物理系统'
      WHEN f.trace_type_name LIKE '%转介绍%'
      THEN '转介绍'
      WHEN f.ad_account_name IN (
        '高途-高中-DYD搜索-QZ49',
        '高途-高中-DYD搜索-XLHD49',
        '高途-高中-DYD搜索-XLHD50',
        '高途-高中-DYD搜索-QZ50'
      )
      OR f.ad_account_name LIKE '%DYD1元搜索%'
      THEN '搜索1元'
      WHEN (
        f.flow_pool_name LIKE '%江苏预习%'
        OR f.flow_pool_name LIKE '%江苏专版预习%'
        OR f.flow_pool_name LIKE '%江苏百事%'
      )
      AND f.channel_name_2 = '抖音'
      THEN '西安直播江苏-抖音'
      WHEN f.flow_pool_name LIKE '%自然流%'
      AND f.rule_name LIKE '%江苏%'
      AND f.third_department_name = '图书营销部'
      AND f.channel_name_2 = '抖音'
      THEN '西安直播江苏-抖音'
      WHEN (
        f.flow_pool_name LIKE '%江苏预习%' OR f.flow_pool_name LIKE '%江苏专版预习%'
      )
      AND f.channel_name_2 = '视频号'
      THEN '西安直播江苏-视频号'
      WHEN f.flow_pool_name LIKE '%退款%' AND f.third_department_name = '图书营销部'
      THEN '西安直播-退款订单复用'
      WHEN f.flow_pool_name LIKE '%自然流%'
      AND f.rule_name LIKE '%江苏%'
      AND f.third_department_name = '图书营销部'
      AND f.channel_name_2 = '视频号'
      THEN '西安直播江苏-视频号'
      WHEN f.sku_id_name LIKE '%2000题%' AND f.third_department_name = '图书营销部'
      THEN '西安直播2000题'
      WHEN f.sku_id_name LIKE '%五年高考%' AND f.third_department_name = '图书营销部'
      THEN '西安直播五年真题'
      WHEN (
        f.rule_name LIKE '%北京图书%' OR f.sku_id_name LIKE '%北京专版%'
      )
      AND f.third_department_name = '图书营销部'
      THEN '西安直播北京'
      WHEN f.sku_id_name LIKE '%安徽%' AND f.third_department_name = '图书营销部'
      THEN '西安直播安徽'
      WHEN f.put_plan_name LIKE '%全国教考%' AND f.third_department_name = '图书营销部'
      THEN '西安直播全国'
      WHEN f.flow_pool_name LIKE '%自然流%'
      AND f.rule_name LIKE '%北京%'
      AND f.third_department_name = '图书营销部'
      THEN '西安直播北京'
      WHEN f.sku_id_name LIKE '%2000题%' AND f.third_department_name = '直播部'
      THEN 'IP直播-2000题'
      WHEN f.flow_pool_name LIKE '%星义大大%' OR f.flow_pool_name LIKE '%星义物理%'
      THEN '赵星义'
      WHEN (
        f.source_manager_name IN ('马思雨02', '袁银') AND f.rule_name LIKE '%集团%'
      )
      AND NOT COALESCE(
        (
          (
            f.third_department_name = '私域运营部'
            AND f.source_manager_name IN (
              '陈雷19',
              '崔慧敏01',
              '侯佳林01',
              '郑天琪02',
              '杨彬屹',
              '曹义鹏',
              '王硕阳',
              '于超研',
              '岳一帆02',
              '田起帆',
              '王绍阳',
              '肖佳兴',
              '姚佳03',
              '秦金萍',
              '李冞萤',
              '李靖伟02'
            )
          )
          OR (
            f.flow_pool_name LIKE '%南通欣创%'
            OR f.flow_pool_name LIKE '%人人通科技%'
            OR f.flow_pool_name LIKE '%易而购%'
            OR f.flow_pool_name LIKE '%济南梦航%'
            OR f.flow_pool_name LIKE '%晨硕智学%'
            OR f.flow_pool_name LIKE '%兴尧文化%'
            OR f.flow_pool_name LIKE '%济南映像%'
            OR f.flow_pool_name LIKE '%山东简单%'
            OR f.flow_pool_name LIKE '%争鸣科技%'
          )
          OR (
            (
              f.flow_pool_name LIKE '%家校共育%'
              OR f.flow_pool_name LIKE '%保持热爱%'
              OR f.flow_pool_name LIKE '%青松%'
              OR f.flow_pool_name LIKE '%悟之道%'
            )
            AND f.put_plan_name NOT LIKE '%0元%'
          )
          OR (
            f.source_manager_name = '李宁24' AND f.put_plan_name LIKE '%0转低%'
          )
          OR (
            f.third_department_name = '私域运营部'
            AND f.flow_original_order_activity_price IN ('100.0', '900.0', '300.0')
          )
          OR (
            f.third_department_name = '私域运营部'
            AND f.flow_original_order_activity_price IN ('0.0')
            AND f.source_manager_name IN ('陈雷19', '崔慧敏01', '侯佳林01', '郑天琪02', '杨彬屹', '曹义鹏', '王硕阳', '于超研', '李靖伟02')
          )
          OR (
            f.flow_pool_name LIKE '公导私'
          )
          OR (
            f.flow_pool_name LIKE '%0转低转正%' OR f.channel_name_2 = '产研测试'
          )
        ),
        FALSE
      )
      THEN '集团私域'
      WHEN f.rule_name LIKE '%途途私域%'
      OR (
        f.rule_name LIKE '%私域%' AND f.first_department_name = 'TT'
      )
      OR f.rule_name LIKE '%私域1元%'
      OR (
        f.third_department_name = '私域招生中心' AND f.flow_pool_name LIKE '%APP%'
      )
      THEN '途途私域'
      WHEN f.third_department_name = '图书营销部'
      AND (
        f.sku_id_name LIKE '%孟亚飞99%' OR f.sku_id_name LIKE '%亚飞%'
      )
      AND f.channel_name_2 = '百度'
      THEN '孟亚飞-2组-百度'
      WHEN f.third_department_name = '图书营销部'
      AND (
        f.sku_id_name LIKE '%孟亚飞99%' OR f.sku_id_name LIKE '%亚飞%'
      )
      AND f.channel_name_2 = '抖音'
      THEN '孟亚飞-2组-抖音'
      WHEN f.third_department_name = '投放部' AND (
        f.ad_account_name LIKE '%周帅%'
      )
      THEN '信息流-周帅'
      WHEN f.source_manager_name IN ('韩正卿')
      THEN '抖音私信'
      WHEN f.channel_name_1 = '市场私域'
      AND (
        f.put_plan_name LIKE '%孟亚飞汇总%' OR f.rule_name LIKE '%小红书自然流%'
      )
      THEN '小红书自然流-绍孜组'
      WHEN f.channel_name_1 = '市场私域'
      AND (
        f.virtual_fourth_department_name IN ('郑州学习顾问二部', '郑州学习顾问七部', '郑州训练营')
        AND (
          f.rule_name LIKE '%表单%' OR f.trace_type_name LIKE '%引流课%'
        )
      )
      THEN '市场私域低价单'
      WHEN f.third_department_name = '私域运营部'
      AND f.source_manager_name IN (
        '陈雷19',
        '崔慧敏01',
        '侯佳林01',
        '郑天琪02',
        '杨彬屹',
        '曹义鹏',
        '王硕阳',
        '于超研',
        '岳一帆02',
        '田起帆',
        '王绍阳',
        '肖佳兴',
        '姚佳03',
        '秦金萍',
        '李冞萤',
        '李靖伟02'
      )
      AND (
        f.rule_name LIKE '%koc自孵化下引%'
        OR f.rule_name LIKE '%koc下引%'
        OR f.page_id_name LIKE '%自营%'
      )
      THEN '自孵化KOC下引'
      WHEN f.third_department_name = '私域运营部'
      AND f.source_manager_name IN (
        '陈雷19',
        '崔慧敏01',
        '侯佳林01',
        '郑天琪02',
        '杨彬屹',
        '曹义鹏',
        '王硕阳',
        '于超研',
        '岳一帆02',
        '田起帆',
        '王绍阳',
        '肖佳兴',
        '姚佳03',
        '秦金萍',
        '李冞萤',
        '李靖伟02'
      )
      THEN '进校私域合作'
      WHEN f.channel_name_1 = '市场私域'
      AND (
        f.virtual_fourth_department_name IN ('郑州学习顾问二部', '郑州学习顾问七部', '郑州训练营')
        OR f.virtual_fifth_department_name IN ('罗江博团队')
      )
      THEN '市场私域入群'
      WHEN f.third_department_name = '图书营销部'
      AND (
        f.rule_name LIKE '%点睛卷%' OR f.sku_id_name LIKE '%押题卷%'
      )
      THEN '押题卷'
      WHEN f.third_department_name = '投放部'
      AND f.channel_name_2 = '小红书'
      AND f.channel_name_1 <> '搜索营销'
      THEN '信息流-小红书'
      WHEN f.third_department_name = '线上商务部' AND f.channel_name_2 = '小红书'
      THEN '小红书'
      WHEN (
        f.flow_pool_name LIKE '%北大汤哥%'
        OR f.flow_pool_name LIKE '%海淀名师高阶%'
        OR f.flow_pool_name LIKE '%海淀高阶%'
        OR f.flow_pool_name LIKE '%高阶英语887%'
      )
      AND f.sku_id_name LIKE '%小艺%'
      THEN '郭艺'
      WHEN f.third_department_name LIKE '%私域%'
      AND f.rule_name LIKE '%私域%'
      AND f.rule_name LIKE '%图书%'
      THEN '市场私域图书'
      WHEN f.third_department_name LIKE '%私域%' AND f.rule_name LIKE '%公域自然流%'
      THEN '小红书自然流-绍孜组'
      WHEN f.third_department_name LIKE '%私域%' AND f.rule_name LIKE '%品效%'
      THEN '市场私域品效'
      WHEN f.third_department_name LIKE '%私域%' AND f.put_plan_name LIKE '%会话%'
      THEN '市场私域会话'
      WHEN f.third_department_name LIKE '%私域%' AND f.rule_name LIKE '%公域学霸%'
      THEN '市场私域公域组'
      WHEN f.third_department_name IN ('线上商务部')
      AND f.source_manager_name IN ('孙晗01', '方俊结01', '刘亦鹏02', '何木玲', '杨梓月', '张可意03', '任颖迪', '曹蕊07', '曲默晗')
      AND f.flow_pool_name LIKE '%退款%'
      THEN 'KOC-退款订单复用'
      WHEN f.third_department_name IN ('直播部', '新媒体内容运营部', '市场一组', '私域运营部')
      AND f.flow_pool_name = '电商退款用户池'
      THEN 'IP退款订单复用'
      WHEN f.third_department_name IN ('直播部', '新媒体内容运营部', '市场一组', '私域运营部')
      AND f.put_plan_name LIKE '%失败%'
      AND f.flow_pool_name = '电商退款用户池'
      THEN '赠课失败'
      WHEN f.third_department_name IN ('直播部', '新媒体内容运营部', '市场一组')
      AND (
        f.flow_pool_name = '初阶化学规划' OR f.flow_pool_name LIKE '%启迪-初阶老师%'
      )
      THEN '曹忆'
      WHEN (
        f.third_department_name = '图书营销部' AND f.sku_id_name LIKE '%真题%'
      )
      OR (
        f.third_department_name = '直播部' AND f.sku_id_name LIKE '%真题%'
      )
      THEN '西安图书直播间-直播'
      WHEN (
        f.third_department_name = '图书营销部' AND f.sku_id_name NOT LIKE '%真题%'
      )
      OR (
        f.third_department_name = '直播部' AND f.sku_id_name LIKE '%秒懂%'
      )
      OR (
        f.third_department_name = '直播部' AND f.sku_id_name LIKE '%图书赠送%'
      )
      THEN '西安图书直播间-挂链'
      WHEN f.third_department_name IN ('直播部', '新媒体内容运营部', '市场一组')
      AND (
        f.flow_pool_name LIKE '%海淀高阶名师%'
        OR f.flow_pool_name LIKE '%海淀老师高阶%'
        OR f.flow_pool_name LIKE '%小艺%'
        OR f.flow_pool_name LIKE '%老蒋文化%'
      )
      THEN '郭艺'
      WHEN f.third_department_name IN ('直播部', '新媒体内容运营部', '市场一组')
      AND f.flow_pool_name LIKE '%电商退款%'
      AND f.rule_name LIKE '%郭艺99%'
      THEN '郭艺'
      WHEN f.put_plan_name LIKE '%国培教育-0元%'
      OR f.put_plan_name LIKE '%易喆教育-0元%'
      OR f.put_plan_name LIKE '%钟情-0元%'
      OR f.put_plan_name LIKE '%中望达-0元%'
      OR f.put_plan_name LIKE '%晨硕-0元%'
      OR f.put_plan_name LIKE '%彩石-0元入群%'
      THEN '创新商务入群'
      WHEN f.third_department_name = 'KOC孵化部'
      AND f.flow_pool_name LIKE '%电商退款%'
      AND f.put_plan_name LIKE '%失败%'
      THEN '自孵化KOC-赠课失败'
      WHEN f.third_department_name = 'KOC孵化部'
      AND f.flow_pool_name LIKE '%电商退款%'
      AND f.put_plan_name LIKE '%退%'
      THEN '自孵化KOC-退款订单复用'
      WHEN f.source_manager_name = '方俊结01' AND f.put_plan_name LIKE '%赠课后退款%'
      THEN 'KOC-赠课后退款'
      WHEN f.third_department_name = '直播部'
      AND (
        f.sku_id_name LIKE '%春春%'
        OR f.sku_id_name LIKE '%瑞春%'
        OR f.rule_name LIKE '%春春%'
        OR f.rule_name LIKE '%瑞春%'
      )
      AND f.channel_name_2 = '百度'
      THEN '陈瑞春-百度'
      WHEN f.third_department_name = '直播部'
      AND (
        f.sku_id_name LIKE '%春春%'
        OR f.sku_id_name LIKE '%瑞春%'
        OR f.rule_name LIKE '%春春%'
        OR f.rule_name LIKE '%瑞春%'
      )
      AND f.channel_name_2 = 'B站'
      THEN '陈瑞春-B站'
      WHEN f.third_department_name = '直播部'
      AND (
        f.sku_id_name LIKE '%春春%'
        OR f.sku_id_name LIKE '%瑞春%'
        OR f.rule_name LIKE '%春春%'
        OR f.rule_name LIKE '%瑞春%'
      )
      AND f.channel_name_2 = '抖音'
      THEN '陈瑞春-抖音199'
      WHEN f.third_department_name IN ('直播部', '新媒体内容运营部')
      AND (
        f.sku_id_name LIKE '%春春%'
        OR f.sku_id_name LIKE '%瑞春%'
        OR f.rule_name LIKE '%春春%'
        OR f.rule_name LIKE '%瑞春%'
      )
      AND f.channel_name_2 = '视频号'
      THEN '陈瑞春-视频号49'
      WHEN f.third_department_name = '直播部'
      AND (
        f.sku_id_name LIKE '%朱博士99%'
        OR f.rule_name LIKE '%朱汉祺99%'
        OR f.rule_name LIKE '%朱博士%'
        OR f.flow_pool_name LIKE '%朱博士%'
        OR f.sku_id_name LIKE '%朱博士%'
      )
      AND f.channel_name_2 = 'B站'
      THEN '朱博士-B站'
      WHEN f.third_department_name = '直播部'
      AND (
        f.sku_id_name LIKE '%朱博士99%'
        OR f.rule_name LIKE '%朱汉祺99%'
        OR f.rule_name LIKE '%朱博士%'
        OR f.flow_pool_name LIKE '%朱博士%'
        OR f.sku_id_name LIKE '%朱博士%'
      )
      AND f.channel_name_2 = '百度'
      THEN '朱博士-百度'
      WHEN f.third_department_name = '直播部'
      AND (
        f.sku_id_name LIKE '%抖音99%' AND f.sku_id_name LIKE '%朱博士%'
      )
      AND f.channel_name_2 = '抖音'
      THEN '朱博士-抖音99'
      WHEN f.third_department_name = '直播部'
      AND (
        f.sku_id_name LIKE '%朱博士99%'
      )
      AND f.channel_name_2 = '抖音'
      THEN '朱博士-抖音99'
      WHEN f.third_department_name = '直播部'
      AND (
        f.sku_id_name LIKE '%朱博士99%'
        OR f.rule_name LIKE '%朱汉祺99%'
        OR f.rule_name LIKE '%朱博士%'
        OR f.flow_pool_name LIKE '%朱博士%'
        OR f.sku_id_name LIKE '%朱博士%'
        OR f.rule_name LIKE '%朱汉祺199%'
      )
      AND f.channel_name_2 = '抖音'
      THEN '朱博士-抖音199'
      WHEN f.third_department_name = '直播部'
      AND (
        f.sku_id_name LIKE '%朱博士99%'
        OR f.rule_name LIKE '%朱汉祺99%'
        OR f.rule_name LIKE '%朱博士%'
        OR f.flow_pool_name LIKE '%朱博士%'
        OR f.sku_id_name LIKE '%朱博士%'
        OR f.rule_name LIKE '%朱汉祺49%'
      )
      AND f.channel_name_2 = '视频号'
      THEN '朱博士-视频号49'
      WHEN (
        f.third_department_name = '直播部'
        AND (
          f.sku_id_name LIKE '%朱博士%' OR f.sku_id_name LIKE '%朱汉祺%'
        )
        AND f.rule_name LIKE '%9%'
        AND f.rule_name NOT LIKE '%29%'
        AND f.sku_id_name NOT LIKE '%急%'
        AND f.sku_id_name NOT LIKE '%礼盒29%'
      )
      OR (
        f.third_department_name = '直播部' AND f.sku_id_name LIKE '%朱博士9%'
      )
      THEN '朱博士9元'
      WHEN f.ad_account_name LIKE '%春春%' AND f.channel_name_1 = '信息流'
      THEN '信息流-陈瑞春'
      WHEN f.channel_name_1 = '信息流'
      AND f.channel_name_2 = 'B站'
      AND f.third_department_name NOT LIKE '%投放%'
      AND f.ad_account_name LIKE '%私信%'
      THEN 'B站信息流-私信'
      WHEN f.channel_name_1 = '信息流'
      AND f.channel_name_2 = 'B站'
      AND (
        f.page_id_name LIKE '%0元物化%'
      )
      THEN 'B站信息流-曹忆'
      WHEN f.channel_name_1 = '信息流'
      AND f.channel_name_2 = 'B站'
      AND (
        f.page_id_name LIKE '%赵星义%'
      )
      THEN 'B站信息流-赵星义'
      WHEN f.channel_name_1 = '信息流'
      AND f.channel_name_2 = 'B站'
      AND (
        f.page_id_name LIKE '%亚飞%'
        OR f.source_put_plan_name LIKE '%亚飞%'
        OR f.page_id_name LIKE '%初中-0元%'
      )
      THEN 'B站信息流-亚飞'
      WHEN (
        f.flow_pool_name LIKE '%朱博士%'
        OR f.flow_pool_name LIKE '%双博士%'
        OR f.flow_pool_name LIKE '%教育规划%'
      )
      AND f.third_department_name <> '线上商务部'
      AND f.period_name NOT LIKE '%多学科拓展%'
      AND f.rule_name NOT LIKE '%张杰%'
      AND f.sku_id_name NOT LIKE '%马凯鹏IP%'
      AND f.third_department_name = '直播部'
      THEN '朱博士29'
      WHEN f.put_plan_name LIKE '%朱博士说教育%'
      AND f.period_name NOT LIKE '%多学科拓展%'
      AND f.flow_pool_name NOT LIKE '%高分讲堂%'
      AND f.flow_pool_name NOT LIKE '%总裁%'
      AND f.third_department_name = '直播部'
      THEN '朱博士29'
      WHEN (
        f.flow_pool_name LIKE '%朱博士讲英语%'
        OR f.flow_pool_name LIKE '%朱博士英语%'
        OR f.flow_pool_name LIKE '%朱汉祺说英语%'
        OR f.flow_pool_name LIKE '%朱博士说英语%'
        OR f.flow_pool_name LIKE '%教育规划%'
        OR f.flow_pool_name LIKE '%双博士英语规划%'
        OR f.flow_pool_name LIKE '%朱博士满分英语%'
        OR f.flow_pool_name LIKE '%英语教父朱博士%'
        OR (
          f.flow_pool_name LIKE '%中考决胜天团%'
          AND f.lead_purchase_intention_level1_category_name = '规划系统'
        )
      )
      AND f.third_department_name = '直播部'
      AND f.period_name NOT LIKE '%多学科拓展%'
      AND f.sku_id_name NOT LIKE '%马凯鹏IP%'
      AND f.third_department_name = '直播部'
      THEN '朱博士29'
      WHEN (
        f.flow_pool_name LIKE '%汤哥%' OR f.flow_pool_name LIKE '%汤老师%'
      )
      AND f.period_name NOT LIKE '%多学科拓展%'
      AND f.third_department_name IN ('直播部', '新媒体内容运营部')
      THEN '汤老师'
      WHEN f.source_manager_name = '陈晓菁04'
      AND f.channel_provider_name NOT LIKE '%开拓%'
      AND f.put_plan_name NOT LIKE '%九学%'
      THEN '商务低价'
      WHEN (
        f.flow_pool_name LIKE '%孟帝%'
        OR f.flow_pool_name LIKE '%孟老师%'
        OR f.flow_pool_name LIKE '%中考数学冲刺%'
        OR f.flow_pool_name LIKE '%8升9数学%'
        OR f.flow_pool_name LIKE '%孟亚飞讲数学%'
        OR f.flow_pool_name LIKE '%中考冲刺%'
        OR f.flow_pool_name LIKE '%中考满分冲刺%'
        OR f.flow_pool_name LIKE '%押题王孟亚飞%'
        OR f.flow_pool_name LIKE '%中考数学大通关%'
        OR f.flow_pool_name LIKE '%中考数学规划%'
        OR f.flow_pool_name LIKE '%亚飞数学%'
        OR f.flow_pool_name LIKE '%孟帝数学%'
        OR f.flow_pool_name LIKE '%亚飞秒解思维%'
        OR f.flow_pool_name LIKE '%亚飞解题%'
      )
      AND f.period_name NOT LIKE '%多学科拓展%'
      AND f.channel_name_2 NOT LIKE '%KOL%'
      AND f.third_department_name = '直播部'
      AND f.channel_name_2 = '抖音'
      THEN '孟亚飞-1组-抖音'
      WHEN (
        f.flow_pool_name LIKE '%孟帝%'
        OR f.flow_pool_name LIKE '%孟老师%'
        OR f.flow_pool_name LIKE '%中考数学冲刺%'
        OR f.flow_pool_name LIKE '%8升9数学%'
        OR f.flow_pool_name LIKE '%孟亚飞讲数学%'
        OR f.flow_pool_name LIKE '%中考冲刺%'
        OR f.flow_pool_name LIKE '%中考满分冲刺%'
        OR f.flow_pool_name LIKE '%押题王孟亚飞%'
        OR f.flow_pool_name LIKE '%中考数学大通关%'
        OR f.flow_pool_name LIKE '%中考数学规划%'
        OR f.flow_pool_name LIKE '%亚飞数学%'
        OR f.flow_pool_name LIKE '%孟帝数学%'
      )
      AND f.period_name NOT LIKE '%多学科拓展%'
      AND f.channel_name_2 NOT LIKE '%KOL%'
      AND f.third_department_name = '直播部'
      AND f.channel_name_2 = '视频号'
      THEN '孟亚飞-1组-视频号'
      WHEN (
        f.flow_pool_name LIKE '%孟帝%'
        OR f.flow_pool_name LIKE '%孟老师%'
        OR f.flow_pool_name LIKE '%中考数学冲刺%'
        OR f.flow_pool_name LIKE '%8升9数学%'
        OR f.flow_pool_name LIKE '%孟亚飞讲数学%'
        OR f.flow_pool_name LIKE '%中考冲刺%'
        OR f.flow_pool_name LIKE '%中考满分冲刺%'
        OR f.flow_pool_name LIKE '%押题王孟亚飞%'
        OR f.flow_pool_name LIKE '%中考数学大通关%'
        OR f.flow_pool_name LIKE '%中考数学规划%'
        OR f.flow_pool_name LIKE '%亚飞数学%'
        OR f.flow_pool_name LIKE '%孟帝数学%'
      )
      AND f.period_name NOT LIKE '%多学科拓展%'
      AND f.channel_name_2 NOT LIKE '%KOL%'
      AND f.third_department_name = '直播部'
      AND f.channel_name_2 = 'B站'
      THEN '孟亚飞-1组-B站'
      WHEN (
        f.flow_pool_name LIKE '%孟帝%'
        OR f.flow_pool_name LIKE '%孟老师%'
        OR f.flow_pool_name LIKE '%中考数学冲刺%'
        OR f.flow_pool_name LIKE '%8升9数学%'
        OR f.flow_pool_name LIKE '%孟亚飞讲数学%'
        OR f.flow_pool_name LIKE '%中考冲刺%'
        OR f.flow_pool_name LIKE '%中考满分冲刺%'
        OR f.flow_pool_name LIKE '%押题王孟亚飞%'
        OR f.flow_pool_name LIKE '%中考数学大通关%'
        OR f.flow_pool_name LIKE '%中考数学规划%'
        OR f.flow_pool_name LIKE '%亚飞数学%'
        OR f.flow_pool_name LIKE '%孟帝数学%'
      )
      AND f.period_name NOT LIKE '%多学科拓展%'
      AND f.channel_name_2 NOT LIKE '%KOL%'
      AND f.third_department_name = '直播部'
      AND f.channel_name_2 NOT LIKE '%百度%'
      THEN '孟亚飞99-1组'
      WHEN (
        f.flow_pool_name LIKE '%孟帝%'
        OR f.flow_pool_name LIKE '%孟老师%'
        OR f.flow_pool_name LIKE '%中考数学冲刺%'
        OR f.flow_pool_name LIKE '%8升9数学%'
        OR f.flow_pool_name LIKE '%孟亚飞讲数学%'
        OR f.flow_pool_name LIKE '%中考冲刺%'
        OR f.flow_pool_name LIKE '%中考满分冲刺%'
        OR f.flow_pool_name LIKE '%押题王孟亚飞%'
        OR f.flow_pool_name LIKE '%中考数学大通关%'
        OR f.flow_pool_name LIKE '%中考数学规划%'
        OR f.flow_pool_name LIKE '%亚飞数学%'
      )
      AND f.period_name NOT LIKE '%多学科拓展%'
      AND f.channel_name_2 NOT LIKE '%KOL%'
      AND f.third_department_name = '直播部'
      AND f.channel_name_2 = '百度'
      THEN '孟亚飞-1组-百度'
      WHEN f.put_plan_name LIKE '%刘家晋讲图文%'
      OR f.put_plan_name LIKE '%孟帝数学%'
      AND f.third_department_name = '直播部'
      THEN '孟亚飞9元'
      WHEN f.flow_pool_name LIKE '%汐子%'
      AND f.period_name NOT LIKE '%多学科拓展%'
      AND f.sku_id_name LIKE '%亚飞%'
      AND f.third_department_name = '直播部'
      AND f.rule_name LIKE '%99%'
      THEN '孟亚飞99-1组'
      WHEN (
        f.flow_pool_name LIKE '%曹忆%'
        OR f.flow_pool_name LIKE '%dudu%'
        OR f.flow_pool_name LIKE '%中考决胜天团%'
        OR f.flow_pool_name LIKE '%具象思维%'
        OR f.flow_pool_name LIKE '%在逃发面馒头%'
        OR f.flow_pool_name LIKE '%库洛米%'
        AND f.lead_purchase_intention_level1_category_name <> '规划系统'
      )
      AND f.period_name NOT LIKE '%多学科拓展%'
      AND f.third_department_name IN ('直播部', '新媒体内容运营部')
      THEN '曹忆'
      WHEN (
        f.first_department_name = '市场部'
        AND f.channel_name_1 <> '站内获客'
        AND f.channel_name_2 <> 'APP'
      )
      AND NOT COALESCE(
        (
          (
            f.third_department_name = '私域运营部'
            AND f.source_manager_name IN (
              '陈雷19',
              '崔慧敏01',
              '侯佳林01',
              '郑天琪02',
              '杨彬屹',
              '曹义鹏',
              '王硕阳',
              '于超研',
              '岳一帆02',
              '田起帆',
              '王绍阳',
              '肖佳兴',
              '姚佳03',
              '秦金萍',
              '李冞萤',
              '李靖伟02'
            )
          )
          OR (
            f.flow_pool_name LIKE '%南通欣创%'
            OR f.flow_pool_name LIKE '%人人通科技%'
            OR f.flow_pool_name LIKE '%易而购%'
            OR f.flow_pool_name LIKE '%济南梦航%'
            OR f.flow_pool_name LIKE '%晨硕智学%'
            OR f.flow_pool_name LIKE '%兴尧文化%'
            OR f.flow_pool_name LIKE '%济南映像%'
            OR f.flow_pool_name LIKE '%山东简单%'
            OR f.flow_pool_name LIKE '%争鸣科技%'
          )
          OR (
            (
              f.flow_pool_name LIKE '%家校共育%'
              OR f.flow_pool_name LIKE '%保持热爱%'
              OR f.flow_pool_name LIKE '%青松%'
              OR f.flow_pool_name LIKE '%悟之道%'
            )
            AND f.put_plan_name NOT LIKE '%0元%'
          )
          OR (
            f.source_manager_name = '李宁24' AND f.put_plan_name LIKE '%0转低%'
          )
          OR (
            f.third_department_name = '私域运营部'
            AND f.flow_original_order_activity_price IN ('100.0', '900.0', '300.0')
          )
          OR (
            f.third_department_name = '私域运营部'
            AND f.flow_original_order_activity_price IN ('0.0')
            AND f.source_manager_name IN ('陈雷19', '崔慧敏01', '侯佳林01', '郑天琪02', '杨彬屹', '曹义鹏', '王硕阳', '于超研', '李靖伟02')
          )
          OR (
            f.flow_pool_name LIKE '公导私'
          )
          OR (
            f.flow_pool_name LIKE '%0转低转正%' OR f.channel_name_2 = '产研测试'
          )
        ),
        FALSE
      )
      THEN '集团私域'
      WHEN f.flow_pool_name LIKE '%未加好友%'
      THEN '市场私域未加好友'
      WHEN f.put_plan_name LIKE '%首期掉海%' AND f.flow_pool_name LIKE '%内部换量%'
      THEN '市场私域首期掉海'
      WHEN f.third_department_name = '私域运营部'
      AND f.rule_name NOT LIKE '%训练营%'
      AND NOT f.virtual_fifth_department_name IN ('罗江博团队')
      AND f.rule_name NOT LIKE '%复用%'
      AND f.rule_name NOT LIKE '%未加好友%'
      AND f.channel_name_2 <> '内部换量'
      THEN '市场私域低价单'
      WHEN f.third_department_name = '私域运营部'
      AND f.rule_name NOT LIKE '%训练营%'
      AND f.rule_name NOT LIKE '%复用%'
      AND f.rule_name NOT LIKE '%未加好友%'
      AND f.channel_name_2 <> '内部换量'
      AND f.flow_original_order_activity_price = '0.0'
      THEN '市场私域低价单'
      WHEN f.channel_name_2 IN ('APP', 'M站', 'PC') AND f.flow_pool_name NOT LIKE '%途途%'
      THEN 'APP'
      WHEN f.channel_name_2 IN ('小程序') AND f.flow_pool_name LIKE '%高途体验课%'
      THEN 'APP'
      WHEN f.channel_provider_name LIKE '%唐山TMK%'
      THEN '唐山TMK'
      WHEN f.source_manager_name IN ('高文羽')
      AND f.channel_provider_name NOT LIKE '%唐山TMK%'
      AND f.channel_provider_name NOT LIKE '%郑州%'
      THEN '人工外呼'
      WHEN f.source_manager_name IN ('高曼曼01') AND (f.channel_provider_name LIKE '%罗梅罗%' OR f.channel_provider_name LIKE '%智齿%' OR f.channel_provider_name LIKE '%星睿%' OR f.channel_provider_name LIKE '%一起学%') THEN '人工外呼'

WHEN f.source_manager_name = '冯银晨' AND f.channel_name_2 = '小红书'
      THEN '信息流-小红书'
      WHEN f.channel_name_1 = '信息流' AND f.channel_name_2 = 'B站' AND f.third_department_name NOT LIKE '%投放%' AND f.flow_original_order_activity_price NOT LIKE '%2980%' AND f.flow_original_order_activity_price NOT LIKE '%2990%' AND f.flow_original_order_activity_price NOT LIKE '%1980%' AND (f.flow_original_order_activity_price = '10' OR f.rule_name LIKE '%B站0.1%') AND f.rule_name NOT LIKE '%高二%' AND f.rule_name NOT LIKE '%高三%'
      THEN 'B站信息流-0.1元'
      WHEN f.channel_name_1 = '信息流'
      AND f.channel_name_2 = 'B站'
      AND f.third_department_name NOT LIKE '%投放%'
      AND (
        f.rule_name LIKE '%0904期-短期班-新高二-市场私域低价单%'
        OR f.flow_original_order_activity_price = '100'
        OR f.page_id_name LIKE '%1元%'
      )
      THEN 'B站信息流-朱汉祺-1元'
      WHEN f.channel_name_1 = '信息流'
      AND f.channel_name_2 = 'B站'
      AND f.third_department_name NOT LIKE '%投放%'
      AND f.page_id_name LIKE '%汤雪%'
      THEN 'B站信息流-汤学健'
      WHEN (
        f.channel_name_1 = '信息流'
        AND f.channel_name_2 <> 'B站'
        AND f.third_department_name NOT LIKE '%商务%'
        AND f.third_department_name NOT LIKE '%B站%'
        AND f.put_plan_name NOT LIKE '%初三0元%'
        AND f.put_plan_name NOT LIKE '%抖音私信%'
        AND f.put_plan_name NOT LIKE '%高中0元%'
        AND f.flow_original_order_activity_price NOT LIKE '%1990%'
      )
      OR (
        f.channel_name_2 = 'B站' AND f.third_department_name LIKE '%投放%'
      )
      THEN '信息流'
      WHEN f.channel_name_1 = '信息流'
      AND f.channel_name_2 = 'B站'
      AND f.third_department_name NOT LIKE '%投放%'
      AND (
        f.page_id_name LIKE '%郭艺%'
      )
      THEN 'B站信息流-郭艺'
      WHEN f.channel_name_1 = '信息流'
      AND f.channel_name_2 = 'B站'
      AND f.third_department_name NOT LIKE '%投放%'
      AND (
        f.page_id_name LIKE '%朱博士%'
      )
      THEN 'B站信息流-朱汉祺'
      WHEN f.channel_name_1 = '信息流'
      AND f.channel_name_2 = 'B站'
      AND f.third_department_name NOT LIKE '%投放%'
      AND f.rule_name LIKE '%朱汉祺%'
      AND f.flow_original_order_activity_price LIKE '%1980%'
      THEN 'B站信息流-朱汉祺'
      WHEN f.channel_name_1 = '信息流'
      AND f.channel_name_2 = 'B站'
      AND f.third_department_name NOT LIKE '%投放%'
      AND f.page_id_name LIKE '%肖晗%'
      THEN 'B站信息流'
      WHEN f.channel_name_1 = '信息流'
      AND f.channel_name_2 = 'B站'
      AND f.third_department_name NOT LIKE '%投放%'
      AND (
        f.page_id_name LIKE '%马凯鹏%' OR f.ad_account_name LIKE '%化学%'
      )
      THEN 'B站信息流-马凯鹏'
      WHEN f.channel_name_1 = '信息流'
      AND f.channel_name_2 = 'B站'
      AND f.third_department_name NOT LIKE '%投放%'
      AND (
        f.sku_id_name LIKE '%陈瑞春%' OR f.rule_name LIKE '%陈瑞春%'
      )
      AND (
        f.ad_account_name LIKE '%语文%'
        OR f.source_put_plan_name LIKE '%自然流%'
        OR f.page_id_name LIKE '%春春%'
      )
      THEN 'B站信息流-陈瑞春'
      WHEN f.channel_name_1 = '信息流'
      AND f.channel_name_2 = 'B站'
      AND f.third_department_name NOT LIKE '%投放%'
      AND (
        f.flow_original_order_activity_price LIKE '%2990%'
        OR f.sku_id_name LIKE '%帅师%'
        OR f.sku_id_name LIKE '%周帅%'
      )
      AND f.ad_account_name LIKE '%语文%'
      AND (
        f.flow_original_order_activity_price LIKE '%1980%'
        OR f.flow_original_order_activity_price LIKE '%2980%'
        OR f.flow_original_order_activity_price LIKE '%2990%'
      )
      THEN 'B站信息流-陈瑞春'
      WHEN f.channel_name_1 = '信息流'
      AND f.channel_name_2 = 'B站'
      AND f.third_department_name NOT LIKE '%投放%'
      AND (
        f.flow_original_order_activity_price LIKE '%2990%'
        OR f.sku_id_name LIKE '%帅师%'
        OR f.sku_id_name LIKE '%周帅%'
      )
      AND f.ad_account_name NOT LIKE '%语文%'
      THEN 'B站信息流-周帅'
      WHEN f.channel_name_1 = '信息流'
      AND f.channel_name_2 = 'B站'
      AND f.third_department_name NOT LIKE '%投放%'
      AND f.flow_order_price LIKE '%1980%'
      AND f.ad_account_name LIKE '%数学%'
      THEN 'B站信息流-周帅'
      WHEN f.channel_name_1 = '短直电商'
      AND f.channel_name_2 = 'B站'
      AND (
        f.third_department_name LIKE '%商务%' OR f.third_department_name LIKE '%B站%'
      )
      AND (
        f.flow_pool_name LIKE '%春春%' OR f.sku_id_name LIKE '%陈瑞春%'
      )
      THEN 'B站信息流-陈瑞春'
      WHEN f.channel_name_1 = '信息流'
      AND f.channel_name_2 = 'B站'
      AND f.third_department_name NOT LIKE '%投放%'
      AND f.rule_name LIKE '%陈瑞春%'
      AND f.flow_original_order_activity_price LIKE '%1980%'
      THEN 'B站信息流-陈瑞春'
      WHEN f.channel_name_1 = '短直电商'
      AND f.channel_name_2 = 'B站'
      AND (
        f.third_department_name LIKE '%商务%' OR f.third_department_name LIKE '%B站%'
      )
      AND (
        f.flow_pool_name LIKE '%朱博士%'
      )
      THEN 'B站信息流-朱汉祺'
      WHEN f.channel_name_1 = '信息流'
      AND f.channel_name_2 = 'B站'
      AND f.third_department_name NOT LIKE '%投放%'
      AND f.flow_original_order_activity_price NOT LIKE '%2980%'
      AND f.flow_original_order_activity_price NOT LIKE '%2990%'
      AND f.flow_original_order_activity_price NOT LIKE '%1980%'
      THEN 'B站信息流'
      WHEN f.flow_pool_name = '百度搜索引擎' OR f.channel_name_1 = '搜索营销'
      THEN '信息流搜索'
      WHEN f.flow_pool_name LIKE '%小红书班课%'
      THEN '小红书投放'
      WHEN f.third_department_name = '投放部'
      AND f.get_customer_way_name = '短视频信息流'
      AND f.flow_original_order_activity_price LIKE '%100%'
      THEN '信息流'
      WHEN f.put_plan_name LIKE '%福哥私域0元%'
      THEN 'KOC-下引0元'
      WHEN (f.put_plan_name LIKE '%福哥私域1元%' OR f.put_plan_name LIKE '%1元新计划%') AND f.source_manager_name IN ('孙晗01', '方俊结01', '刘亦鹏02', '何木玲', '杨梓月', '张可意03', '任颖迪', '曹蕊07', '曲默晗')
      THEN 'KOC-书商1元'
      WHEN (f.put_plan_name LIKE '%福哥私域5元%' OR f.put_plan_name LIKE '%5元%') AND f.source_manager_name IN ('孙晗01', '方俊结01', '刘亦鹏02', '何木玲', '杨梓月', '张可意03', '任颖迪', '曹蕊07', '曲默晗')
      THEN 'KOC-下引5元'
      WHEN f.flow_pool_name = '中考加油' AND f.sku_id_name LIKE '%孟帝%'
      THEN 'KOC-孟亚飞数学'
      WHEN f.flow_pool_name = '中考加油' AND f.sku_id_name LIKE '%帅师%'
      THEN 'KOC-周帅数学'
      WHEN f.source_manager_name IN ('孙晗01', '方俊结01', '刘亦鹏02', '何木玲', '杨梓月', '张可意03', '任颖迪', '曹蕊07', '曲默晗')
      AND (
        f.sku_id_name LIKE '%孟帝%'
        OR f.sku_id_name LIKE '%dudu%'
        OR f.sku_id_name LIKE '%市场初二%'
        OR f.rule_name LIKE '%亚飞%'
        OR f.sku_id_name LIKE '%初二高阳%'
        OR f.sku_id_name LIKE '%高阳初二%'
        OR f.sku_id_name LIKE '%精品初二%'
        OR f.rule_name LIKE '%初二%'
        OR f.sku_id_name LIKE '%菁英初三%'
        OR (
          f.virtual_second_department_name = '菁英班学部'
          AND f.lead_purchase_intention_level2_category_name = '初级'
          AND f.lead_create_time >= '2026-04-15 00:00:00'
        )
      )
      THEN 'KOC-孟亚飞数学'
      WHEN f.source_manager_name IN ('孙晗01', '方俊结01', '刘亦鹏02', '何木玲', '杨梓月', '张可意03', '任颖迪', '曹蕊07', '曲默晗')
      AND (
        f.sku_id_name LIKE '%帅师%'
        OR f.rule_name LIKE '%周帅%'
        OR f.sku_id_name LIKE '%9月升高三%'
        OR f.sku_id_name LIKE '%新高二%'
      )
      THEN 'KOC-周帅数学'
      WHEN f.source_manager_name IN ('孙晗01', '方俊结01', '刘亦鹏02', '何木玲', '杨梓月', '张可意03', '任颖迪', '曹蕊07', '曲默晗')
      AND (
        f.sku_id_name LIKE '%肖晗%' OR f.rule_name LIKE '%肖晗%'
      )
      THEN 'KOC-肖晗'
      WHEN f.source_manager_name IN ('孙晗01', '方俊结01', '刘亦鹏02', '何木玲', '杨梓月', '张可意03', '任颖迪', '曹蕊07', '曲默晗')
      AND f.period_name NOT LIKE '%多学科拓展%'
      AND f.sku_id_name NOT LIKE '%朱汉祺%'
      AND f.sku_id_name NOT LIKE '%朱博士%'
      AND f.sku_id_name NOT LIKE '%周帅%'
      AND f.sku_id_name NOT LIKE '%29元%'
      THEN 'KOC-5元纯课'
      WHEN f.source_manager_name IN ('孙晗01', '方俊结01', '刘亦鹏02', '何木玲', '杨梓月', '张可意03', '任颖迪', '曹蕊07', '曲默晗')
      AND f.sku_id_name LIKE '%周帅%'
      THEN 'KOC-周帅'
      WHEN f.third_department_name IN ('品牌效能部', 'KOC孵化部')
      AND f.channel_name_2 IN ('抖音', '视频号', '快手', 'KOL')
      THEN '自孵化KOC-5元纯课'
      WHEN f.third_department_name IN ('品牌效能部', 'KOC孵化部')
      AND f.channel_name_2 IN ('抖音', '视频号', '快手', 'KOL')
      AND (
        f.sku_id_name LIKE '%5元%'
        OR f.sku_id_name LIKE '%11元%'
        OR f.flow_original_order_activity_price LIKE '%1100%'
        OR f.flow_original_order_activity_price LIKE '%500%'
        OR f.flow_orders_income_amount LIKE '%1100%'
        OR f.flow_orders_income_amount LIKE '%500%'
      )
      THEN '自孵化KOC-5元纯课'
      WHEN f.source_manager_name IN (
        '包青青',
        '蔡瑞涵',
        '李文迁',
        '李佳馨44',
        '孙昊17',
        '王洁雅01',
        '王硕北',
        '朱文',
        '贾铭锐',
        '李壮壮04',
        '陈晓菁04',
        '赵艺雅',
        '李梦凡01'
      )
      AND (
        f.channel_name_2 LIKE '%社群%' OR f.channel_provider_name = '王老师公司'
      )
      THEN '进校社群'
      WHEN f.source_manager_name IN (
        '包青青',
        '蔡瑞涵',
        '李文迁',
        '李佳馨44',
        '孙昊17',
        '王洁雅01',
        '王硕北',
        '朱文',
        '贾铭锐',
        '李壮壮04',
        '陈晓菁04',
        '赵艺雅',
        '李梦凡01'
      )
      AND (
        f.channel_name_2 LIKE '%直推%'
        OR (
          f.put_plan_name LIKE '%良师益友%'
          OR f.put_plan_name LIKE '%弘诚1元%'
          OR f.channel_provider_name = '深圳市中鹏云创'
        )
      )
      THEN '进校直推'
      WHEN f.source_manager_name IN (
        '包青青',
        '蔡瑞涵',
        '李文迁',
        '李佳馨44',
        '孙昊17',
        '王洁雅01',
        '王硕北',
        '朱文',
        '贾铭锐',
        '李壮壮04',
        '陈晓菁04',
        '赵艺雅',
        '李梦凡01'
      )
      AND f.channel_name_2 LIKE '%TMK%'
      AND (
        f.page_id_name LIKE '%1元%' OR f.channel_provider_name LIKE '%禾顺云%'
      )
      THEN '进校TMK1元'
      WHEN f.source_manager_name IN (
        '包青青',
        '蔡瑞涵',
        '李文迁',
        '李佳馨44',
        '孙昊17',
        '王洁雅01',
        '王硕北',
        '朱文',
        '贾铭锐',
        '李壮壮04',
        '陈晓菁04',
        '赵艺雅',
        '李梦凡01'
      )
      AND f.channel_name_2 LIKE '%TMK%'
      AND f.page_id_name LIKE '%9元%'
      THEN '进校TMK9元'
      WHEN f.source_manager_name IN (
        '包青青',
        '蔡瑞涵',
        '李文迁',
        '李佳馨44',
        '孙昊17',
        '王洁雅01',
        '王硕北',
        '朱文',
        '贾铭锐',
        '李壮壮04',
        '陈晓菁04',
        '赵艺雅',
        '李梦凡01'
      )
      AND f.channel_name_2 LIKE '%书商%'
      THEN '进校书商'
      WHEN f.source_manager_name IN (
        '包青青',
        '蔡瑞涵',
        '李文迁',
        '李佳馨44',
        '孙昊17',
        '王洁雅01',
        '王硕北',
        '朱文',
        '贾铭锐',
        '李壮壮04',
        '陈晓菁04',
        '赵艺雅',
        '李梦凡01'
      )
      AND f.channel_name_2 LIKE '%综合%'
      AND f.put_plan_name LIKE '%18%'
      THEN '进校直播'
      WHEN f.source_manager_name IN (
        '包青青',
        '蔡瑞涵',
        '李文迁',
        '李佳馨44',
        '孙昊17',
        '王洁雅01',
        '王硕北',
        '朱文',
        '贾铭锐',
        '李壮壮04',
        '陈晓菁04',
        '赵艺雅',
        '李梦凡01'
      )
      AND f.channel_name_2 LIKE '%直播%'
      THEN '进校直播'
      WHEN f.source_manager_name IN (
        '包青青',
        '蔡瑞涵',
        '李文迁',
        '李佳馨44',
        '孙昊17',
        '王洁雅01',
        '王硕北',
        '朱文',
        '贾铭锐',
        '李壮壮04',
        '赵艺雅',
        '李梦凡01'
      )
      AND f.put_plan_name NOT LIKE '%0元%'
      AND f.flow_pool_name NOT LIKE '%家校共育%'
      AND f.flow_pool_name NOT LIKE '%保持热爱%'
      AND f.flow_pool_name NOT LIKE '%青松%'
      AND f.flow_pool_name NOT LIKE '%原子初三%'
      AND f.flow_pool_name NOT LIKE '%南通欣创%'
      AND f.flow_pool_name NOT LIKE '%悟之道%'
      AND f.flow_pool_name NOT LIKE '%济南梦航%'
      AND f.channel_name_3 <> '社群'
      AND f.put_plan_name NOT LIKE '%善悟%'
      AND f.put_plan_name NOT LIKE '%人人通%'
      AND f.put_plan_name NOT LIKE '%%济南格乐'
      AND f.flow_pool_name NOT LIKE '%晨硕智学%'
      AND f.flow_pool_name NOT LIKE '%兴尧文化%'
      AND f.flow_pool_name NOT LIKE '%济南映像%'
      AND f.flow_pool_name NOT LIKE '%山东简单%'
      AND f.flow_pool_name NOT LIKE '%争鸣科技%'
      THEN '商务低价'
      WHEN f.flow_pool_name LIKE '%南通欣创%'
      OR f.flow_pool_name LIKE '%人人通科技%'
      OR f.flow_pool_name LIKE '%易而购%'
      OR f.flow_pool_name LIKE '%济南梦航%'
      OR f.flow_pool_name LIKE '%晨硕智学%'
      OR f.flow_pool_name LIKE '%兴尧文化%'
      OR f.flow_pool_name LIKE '%济南映像%'
      OR f.flow_pool_name LIKE '%山东简单%'
      OR f.flow_pool_name LIKE '%争鸣科技%'
      THEN '进校私域合作'
      WHEN (
        f.flow_pool_name LIKE '%家校共育%'
        OR f.flow_pool_name LIKE '%保持热爱%'
        OR f.flow_pool_name LIKE '%青松%'
        OR f.flow_pool_name LIKE '%悟之道%'
      )
      AND f.put_plan_name NOT LIKE '%0元%'
      THEN '进校私域合作'
      WHEN f.source_manager_name = '李宁24' AND f.put_plan_name LIKE '%0转低%'
      THEN '进校私域合作'
      WHEN f.third_department_name = '私域运营部'
      AND f.flow_original_order_activity_price IN ('100.0', '900.0', '300.0')
      THEN '进校私域合作'
      WHEN f.third_department_name = '私域运营部'
      AND f.flow_original_order_activity_price IN ('0.0')
      AND f.source_manager_name IN ('陈雷19', '崔慧敏01', '侯佳林01', '郑天琪02', '杨彬屹', '曹义鹏', '王硕阳', '于超研', '李靖伟02')
      THEN '进校私域合作'
      WHEN f.third_department_name = '私域运营部'
      AND f.channel_name_1 = '市场私域'
      AND f.put_plan_name NOT LIKE '%公导私%'
      AND f.put_plan_name NOT LIKE '%公转私%'
      AND f.flow_original_order_activity_price = '0.0'
      AND f.rule_name NOT LIKE '%激活%'
      AND f.rule_name NOT LIKE '%咨询%'
      AND f.rule_name NOT LIKE '%训练营%'
      AND f.virtual_fifth_department_name NOT LIKE '%罗江博%'
      AND f.virtual_fifth_department_name NOT LIKE '%郑州学习顾问二部%'
      AND NOT f.source_manager_name IN ('陈雷19', '崔慧敏01', '侯佳林01', '郑天琪02', '杨彬屹', '曹义鹏', '王硕阳', '于超研')
      THEN '市场私域低价单'
      WHEN f.source_manager_name IN ('耿文超', '晋翠翠', '赵语诗', '王慧敏13', '于新茹', '梁超01', '刘晓20', '王玉120', '吕佳乐01')
      AND f.channel_provider_name LIKE '%格乐教育%'
      AND f.channel_name_2 LIKE '%直播%'
      THEN '创新社群'
      WHEN f.source_manager_name IN ('耿文超', '晋翠翠', '赵语诗', '王慧敏13', '于新茹', '梁超01', '刘晓20', '王玉120', '吕佳乐01')
      AND f.channel_name_2 LIKE '%社群%'
      THEN '创新社群'
      WHEN f.put_plan_name LIKE '%郑州寻岳%' THEN '创新社群'

WHEN f.source_manager_name IN ('耿文超', '晋翠翠', '赵语诗', '王慧敏13', '于新茹', '梁超01', '刘晓20', '王玉120', '吕佳乐01')
      AND (
        f.channel_name_2 LIKE '%直推%' OR f.put_plan_name LIKE '%直推%'
      )
      THEN '创新直推'
      WHEN f.source_manager_name IN ('耿文超', '晋翠翠', '赵语诗', '王慧敏13', '于新茹', '梁超01', '刘晓20', '王玉120', '吕佳乐01')
      AND (
        f.channel_name_2 LIKE '%书商%'
        OR f.put_plan_name LIKE '%书商%'
        OR f.page_id_name LIKE '%书商%'
      )
      THEN '创新书商'
      WHEN f.source_manager_name IN ('耿文超', '晋翠翠', '赵语诗', '王慧敏13', '于新茹', '梁超01', '刘晓20', '王玉120', '吕佳乐01')
      AND f.channel_name_2 LIKE '%TMK%'
      AND f.page_id_name LIKE '%1元%'
      THEN '创新TMK1元'
      WHEN f.source_manager_name IN ('耿文超', '晋翠翠', '赵语诗', '王慧敏13', '于新茹', '梁超01', '刘晓20', '王玉120', '吕佳乐01')
      AND f.channel_name_2 LIKE '%TMK%'
      AND f.page_id_name LIKE '%9元%'
      THEN '创新TMK9元'
      WHEN f.source_manager_name IN ('耿文超', '晋翠翠', '赵语诗', '王慧敏13', '于新茹', '梁超01', '刘晓20', '王玉120', '吕佳乐01')
      AND (
        f.channel_name_2 LIKE '%直播%' OR f.page_id_name LIKE '%进校%'
      )
      THEN '创新直播'
      WHEN f.source_manager_name IN ('耿文超', '晋翠翠', '赵语诗', '王慧敏13', '于新茹', '梁超01', '刘晓20', '王玉120', '吕佳乐01')
      AND f.channel_name_2 <> '公众号'
      AND f.channel_name_1 = '商务'
      AND f.flow_pool_name <> '高途云集图书专营店-自然流'
      AND f.flow_pool_name <> '高途旗舰店—线索—yuxinru'
      AND f.put_plan_name NOT LIKE '%社群%'
      AND f.put_plan_name NOT LIKE '%小红书班课%'
      AND f.put_plan_name NOT LIKE '%外部图书供量%'
      AND f.channel_second_provider_name NOT LIKE '%沃德丰店铺线索赠课%'
      AND f.channel_second_provider_name NOT LIKE '%智慧城-图书%'
      AND f.put_plan_name NOT LIKE '%育甲%'
      AND f.flow_pool_name NOT LIKE '%周长磊%'
      THEN '创新商务'
      WHEN f.source_manager_name IN ('高曼曼01', '杨思怡', '宋向函') AND f.sku_id_name LIKE '%帅师%'
      THEN '武汉KOC'
      WHEN f.source_manager_name IN ('高曼曼01', '杨思怡', '宋向函')
      THEN '图书KOC达人'
      WHEN f.flow_pool_name LIKE '%市场部-微信私域%'
      OR f.flow_pool_name LIKE '%市场部-规划报告%'
      OR f.flow_pool_name LIKE '%规划报告%'
      OR f.flow_pool_name LIKE '%市场部-小红书%'
      OR f.flow_pool_name LIKE '%孟浩宇%'
      THEN '市场私域低价单'
      WHEN f.rule_name LIKE '%一元表单%' AND f.third_department_name = '私域运营部' THEN '市场私域低价单'

WHEN f.flow_pool_name LIKE '公导私'
      THEN '进校私域合作'
      WHEN (
        (
          f.flow_pool_name LIKE '%增长组%'
          OR f.channel_name_3 = '公众号'
          OR f.second_department_name = '微信生态部'
        )
        AND f.channel_name_2 <> 'APP'
      )
      AND NOT COALESCE(
        (
          (
            f.third_department_name = '私域运营部'
            AND f.source_manager_name IN (
              '陈雷19',
              '崔慧敏01',
              '侯佳林01',
              '郑天琪02',
              '杨彬屹',
              '曹义鹏',
              '王硕阳',
              '于超研',
              '岳一帆02',
              '田起帆',
              '王绍阳',
              '肖佳兴',
              '姚佳03',
              '秦金萍',
              '李冞萤',
              '李靖伟02'
            )
          )
          OR (
            f.flow_pool_name LIKE '%南通欣创%'
            OR f.flow_pool_name LIKE '%人人通科技%'
            OR f.flow_pool_name LIKE '%易而购%'
            OR f.flow_pool_name LIKE '%济南梦航%'
            OR f.flow_pool_name LIKE '%晨硕智学%'
            OR f.flow_pool_name LIKE '%兴尧文化%'
            OR f.flow_pool_name LIKE '%济南映像%'
            OR f.flow_pool_name LIKE '%山东简单%'
            OR f.flow_pool_name LIKE '%争鸣科技%'
          )
          OR (
            (
              f.flow_pool_name LIKE '%家校共育%'
              OR f.flow_pool_name LIKE '%保持热爱%'
              OR f.flow_pool_name LIKE '%青松%'
              OR f.flow_pool_name LIKE '%悟之道%'
            )
            AND f.put_plan_name NOT LIKE '%0元%'
          )
          OR (
            f.source_manager_name = '李宁24' AND f.put_plan_name LIKE '%0转低%'
          )
          OR (
            f.third_department_name = '私域运营部'
            AND f.flow_original_order_activity_price IN ('100.0', '900.0', '300.0')
          )
          OR (
            f.third_department_name = '私域运营部'
            AND f.flow_original_order_activity_price IN ('0.0')
            AND f.source_manager_name IN ('陈雷19', '崔慧敏01', '侯佳林01', '郑天琪02', '杨彬屹', '曹义鹏', '王硕阳', '于超研', '李靖伟02')
          )
          OR (
            f.flow_pool_name LIKE '公导私'
          )
          OR (
            f.flow_pool_name LIKE '%0转低转正%' OR f.channel_name_2 = '产研测试'
          )
        ),
        FALSE
      )
      THEN '集团私域'
      WHEN f.put_plan_name LIKE '%星耀%'
      OR f.put_plan_name LIKE '%物理展博%'
      OR f.put_plan_name LIKE '%物理谢丽荣%'
      OR f.put_plan_name LIKE '%牟恩伯%'
      OR f.put_plan_name LIKE '%王赞%'
      OR f.put_plan_name LIKE '%张磊老师高中数学%'
      OR f.put_plan_name LIKE '%雯姐高中物理大讲堂%'
      THEN '百度星耀'
      WHEN f.source_manager_name = '刘福云'
      AND (
        f.sku_id_name LIKE '%瑞春%' OR f.sku_id_name LIKE '%春春%'
      )
      THEN '陈瑞春'
      WHEN f.third_department_name = '直播部'
      AND f.sku_id_name LIKE '%周帅%'
      AND f.channel_name_2 IN ('百度', 'B站')
      THEN '周帅'
      WHEN f.third_department_name = '直播部'
      AND f.sku_id_name LIKE '%孟亚飞%'
      AND f.rule_name LIKE '%99%'
      THEN '孟亚飞99-1组'
      WHEN f.third_department_name = '直播部' AND f.sku_id_name LIKE '%朱汉祺%'
      THEN '朱博士99'
      WHEN f.flow_pool_name LIKE '%0转低转正%' OR f.channel_name_2 = '产研测试'
      THEN '进校私域合作'
      WHEN f.flow_pool_name LIKE '%天津智慧双子%'
      THEN '创新社群'
      WHEN f.third_department_name LIKE '%城市定制%'
      THEN '点睛卷'
      WHEN f.period_name LIKE '%多学科拓展%' AND f.third_department_name LIKE '%私域运营%'
      THEN '市场私域入群'
      WHEN f.put_plan_name LIKE '%赠课失败%' AND f.third_department_name = '线上商务部'
      THEN 'KOC赠课失败'
      WHEN f.flow_pool_name LIKE '%自然流%'
      AND f.source_manager_name IN ('孙晗01', '方俊结01', '刘亦鹏02', '何木玲', '杨梓月', '张可意03', '任颖迪', '曹蕊07', '曲默晗')
      AND f.sku_id_name LIKE '%周帅%'
      THEN 'KOC-周帅'
      WHEN f.flow_pool_name LIKE '%自然流%'
      AND f.source_manager_name IN ('孙晗01', '方俊结01', '刘亦鹏02', '何木玲', '杨梓月', '张可意03', '任颖迪', '曹蕊07', '曲默晗')
      AND f.sku_id_name LIKE '%肖晗%'
      THEN 'KOC-肖晗'
      WHEN f.flow_pool_name LIKE '%自然流%'
      AND f.source_manager_name IN ('孙晗01', '方俊结01', '刘亦鹏02', '何木玲', '杨梓月', '张可意03', '任颖迪', '曹蕊07', '曲默晗')
      AND f.sku_id_name LIKE '%朱汉祺%'
      AND f.flow_original_order_activity_price LIKE '%1100%'
      THEN 'KOC-5元朱汉祺'
      WHEN f.flow_pool_name LIKE '%自然流%' AND f.source_manager_name IN ('赵语诗', '崔文轩', '孙培尧')
      THEN '自孵化KOC-5元纯课'
      WHEN f.flow_pool_name LIKE '%自然流%'
      AND (
        f.sku_id_name LIKE '%朱博士%' OR f.sku_id_name LIKE '%朱汉祺%'
      )
      AND f.rule_name LIKE '%9%'
      AND f.rule_name NOT LIKE '%29%'
      AND f.third_department_name IN ('直播部', '新媒体内容运营部', '市场一组')
      THEN '朱博士99'
      WHEN f.flow_pool_name LIKE '%自然流%'
      AND f.sku_id_name LIKE '%朱博士%'
      AND f.third_department_name IN ('直播部', '新媒体内容运营部', '市场一组')
      THEN '朱博士99'
      WHEN f.flow_pool_name LIKE '%自然流%'
      AND f.sku_id_name LIKE '%亚飞%'
      AND f.rule_name LIKE '%99%'
      AND f.third_department_name IN ('直播部', '新媒体内容运营部', '市场一组')
      THEN '孟亚飞99-1组'
      WHEN f.flow_pool_name LIKE '%自然流%'
      AND f.sku_id_name LIKE '%亚飞%'
      AND f.third_department_name IN ('直播部', '新媒体内容运营部', '市场一组')
      THEN '孟亚飞9元'
      WHEN f.flow_pool_name LIKE '%自然流%' AND f.sku_id_name LIKE '%曹忆%'
      THEN '曹忆'
      WHEN f.flow_pool_name LIKE '%自然流%'
      AND f.rule_name LIKE '%朱博士%'
      AND f.third_department_name IN ('直播部', '新媒体内容运营部', '市场一组')
      THEN '朱博士99'
      WHEN f.flow_pool_name LIKE '%自然流%'
      AND f.source_manager_name LIKE '%邵万昕%'
      AND f.third_department_name IN ('直播部', '新媒体内容运营部', '市场一组')
      THEN '朱博士99'
      WHEN f.flow_pool_name LIKE '%自然流%'
      AND f.rule_name LIKE '%亚飞%'
      AND f.rule_name LIKE '%99%'
      THEN '孟亚飞99-1组'
      WHEN f.flow_pool_name LIKE '%自然流%' AND f.rule_name LIKE '%亚飞%'
      THEN '孟亚飞9元'
      WHEN f.flow_pool_name LIKE '%自然流%' AND f.rule_name LIKE '%郭艺%'
      THEN '郭艺'
      WHEN f.flow_pool_name LIKE '%自然流%' AND f.rule_name LIKE '%汤雪%'
      THEN '汤老师'
      WHEN f.flow_pool_name LIKE '%自然流%' AND f.rule_name LIKE '%曹忆%'
      THEN '曹忆'
      WHEN f.flow_pool_name LIKE '%途途教室%' OR f.first_department_name LIKE 'TUTU'
      THEN '途途APP'
      WHEN f.source_manager_name IN ('宋莹莹', '辛世如') AND f.channel_name_2 IN ('视频号')
      THEN '信息流-虚拟号挂车'
      WHEN f.rule_name LIKE '%训练营%' AND f.rule_name LIKE '%市场私域%'
      THEN '市场私域入群'
      WHEN f.channel_name_1 = '信息流'
      AND (
        f.put_plan_name LIKE '%抖音私信%'
        OR f.put_plan_name LIKE '%初三0元%'
        OR f.put_plan_name LIKE '%高中0元%'
      )
      THEN '信息流-抖音私信'
      WHEN f.rule_name LIKE '%途途私域%'
      OR (
        f.rule_name LIKE '%私域%' AND f.first_department_name = 'TT'
      )
      THEN '途途私域'
      WHEN f.second_department_name = '菁英班学部' AND f.channel_name_1 = '短直电商' THEN '菁英市场流量'

ELSE '其他未知流量'
    END AS channel_map_1,
    CASE
      WHEN f.rule_name LIKE '%高一%'
      THEN '高一'
      WHEN f.rule_name LIKE '%高二%'
      THEN '高二'
      WHEN f.rule_name LIKE '%高三%'
      THEN '高三'
      WHEN f.rule_name LIKE '%初二%'
      THEN '初二'
      WHEN f.rule_name LIKE '%初三%'
      THEN '初三'
      ELSE '未知'
    END AS grade_1
  FROM market_lead_scope AS f
), income_lead_channels AS (
  SELECT
    lead_id,
    employee_email_prefix,
    MIN(channel_map_1) AS channel_map_1
  FROM market_lead_channels
  GROUP BY
    lead_id,
    employee_email_prefix
  HAVING
    COUNT(DISTINCT channel_map_1) = 1
), financial_keys AS (
  SELECT DISTINCT
    user_id1,
    name,
    email_prefix,
    CAST(order_number AS VARCHAR) AS order_number_key
  FROM rd
), financial_advisors AS (
  SELECT DISTINCT
    name,
    email_prefix
  FROM rd
), grade_source_rows AS (
  SELECT
    rr.lead_id,
    rr.account_domain,
    CASE
      WHEN rr.rule_name LIKE '%高一%'
      THEN '高一'
      WHEN rr.rule_name LIKE '%高二%'
      THEN '高二'
      WHEN rr.rule_name LIKE '%高三%'
      THEN '高三'
      WHEN rr.rule_name LIKE '%初二%'
      THEN '初二'
      WHEN rr.rule_name LIKE '%初三%'
      THEN '初三'
      ELSE '未知'
    END AS grade_1
  FROM service_dw.dim_crm_assign_rule_lead_detail_hf AS rr
  WHERE
    dt = FORMAT_DATETIME(CURRENT_TIMESTAMP - INTERVAL '2' HOUR, 'YYYYMMdd')
    AND hour = FORMAT_DATETIME(CURRENT_TIMESTAMP - INTERVAL '3' HOUR, 'HH')
), grade_attributes AS (
  SELECT
    lead_id,
    account_domain,
    CASE WHEN COUNT(DISTINCT grade_1) = 1 THEN MIN(grade_1) ELSE '未知' END AS grade_1
  FROM grade_source_rows
  GROUP BY
    lead_id,
    account_domain
), source_attributes AS (
  SELECT
    u.original_order_user_number,
    u.performance_employee_email_name,
    u.order_number_key,
    u.qici,
    u.latest_qici,
    u.latest_order_qici,
    u.lead_id,
    a.email_prefix AS financial_email_prefix,
    COALESCE(c.channel_map_1, '其他未知流量') AS channel_1,
    COALESCE(g.grade_1, '未知') AS grade_1
  FROM n_uid AS u
  INNER JOIN financial_advisors AS a
    ON u.performance_employee_email_name = a.name
  LEFT JOIN income_lead_channels AS c
    ON u.lead_id = c.lead_id
    AND a.email_prefix = c.employee_email_prefix
    AND u.lead_id > 0
  LEFT JOIN grade_attributes AS g
    ON u.lead_id = g.lead_id AND a.email_prefix = g.account_domain AND u.lead_id > 0
), direct_order_dimensions AS (
  SELECT
    k.user_id1,
    k.name,
    k.email_prefix,
    k.order_number_key,
    1 AS has_source,
    CASE WHEN COUNT(DISTINCT s.channel_1) = 1 THEN MIN(s.channel_1) ELSE '其他未知流量' END AS channel_1,
    CASE WHEN COUNT(DISTINCT s.grade_1) = 1 THEN MIN(s.grade_1) ELSE '未知' END AS grade_1,
    COUNT(DISTINCT CONCAT(s.channel_1, '#', s.grade_1)) AS business_signatures,
    COUNT(*) AS source_rows
  FROM financial_keys AS k
  INNER JOIN source_attributes AS s
    ON k.user_id1 = s.original_order_user_number
    AND k.name = s.performance_employee_email_name
    AND k.email_prefix IS NOT DISTINCT FROM s.financial_email_prefix
    AND k.order_number_key = s.order_number_key
  WHERE
    s.qici IS NOT DISTINCT FROM s.latest_order_qici
  GROUP BY
    k.user_id1,
    k.name,
    k.email_prefix,
    k.order_number_key
), latest_advisor_dimensions AS (
  SELECT
    original_order_user_number AS user_id1,
    performance_employee_email_name AS name,
    financial_email_prefix AS email_prefix,
    1 AS has_source,
    CASE WHEN COUNT(DISTINCT channel_1) = 1 THEN MIN(channel_1) ELSE '其他未知流量' END AS channel_1,
    CASE WHEN COUNT(DISTINCT grade_1) = 1 THEN MIN(grade_1) ELSE '未知' END AS grade_1,
    COUNT(DISTINCT CONCAT(channel_1, '#', grade_1)) AS business_signatures,
    COUNT(*) AS source_rows
  FROM source_attributes
  WHERE
    qici IS NOT DISTINCT FROM latest_qici
  GROUP BY
    original_order_user_number,
    performance_employee_email_name,
    financial_email_prefix
), order_presence AS (
  SELECT
    order_number_key,
    1 AS has_order
  FROM n_uid
  WHERE
    NOT order_number_key IS NULL
  GROUP BY
    order_number_key
), resolved_financial_keys AS (
  SELECT
    k.user_id1,
    k.name,
    k.email_prefix,
    k.order_number_key,
    CASE
      WHEN d.has_source = 1
      THEN d.channel_1
      WHEN p.has_order = 1
      THEN '其他未知流量'
      ELSE COALESCE(l.channel_1, '其他未知流量')
    END AS channel_1,
    CASE
      WHEN d.has_source = 1
      THEN d.grade_1
      WHEN p.has_order = 1
      THEN '未知'
      ELSE COALESCE(l.grade_1, '未知')
    END AS grade_1,
    CASE
      WHEN d.has_source = 1 AND l.has_source = 1
      THEN 'direct_and_legacy'
      WHEN d.has_source = 1
      THEN 'direct_order_recovered'
      ELSE 'legacy_scope_retained'
    END AS eligibility_reason,
    CASE
      WHEN d.has_source = 1 AND d.business_signatures = 1
      THEN 'direct_order_unique'
      WHEN d.has_source = 1
      THEN 'direct_order_conflict'
      WHEN p.has_order = 1
      THEN 'order_user_or_advisor_conflict'
      WHEN l.business_signatures = 1
      THEN 'legacy_latest_unique'
      ELSE 'legacy_latest_conflict'
    END AS attribution_status
  FROM financial_keys AS k
  LEFT JOIN direct_order_dimensions AS d
    ON k.user_id1 = d.user_id1
    AND k.name = d.name
    AND k.email_prefix IS NOT DISTINCT FROM d.email_prefix
    AND k.order_number_key IS NOT DISTINCT FROM d.order_number_key
  LEFT JOIN latest_advisor_dimensions AS l
    ON k.user_id1 = l.user_id1
    AND k.name = l.name
    AND k.email_prefix IS NOT DISTINCT FROM l.email_prefix
  LEFT JOIN order_presence AS p
    ON k.order_number_key = p.order_number_key
  WHERE
    COALESCE(d.has_source, l.has_source, 0) = 1
), rule AS (
  SELECT
    rd.*,
    r.channel_1,
    r.grade_1
  FROM rd
  INNER JOIN resolved_financial_keys AS r
    ON rd.user_id1 = r.user_id1
    AND rd.name = r.name
    AND rd.email_prefix IS NOT DISTINCT FROM r.email_prefix
    AND CAST(rd.order_number AS VARCHAR) IS NOT DISTINCT FROM r.order_number_key
), base AS (
  SELECT
    rule.*,
    zx.xiaozu,
    zx.jingli
  FROM rule
  LEFT JOIN temp_table.lvshuai01_jiagou_zx AS zx
    ON zx.employee_email_name = rule.name
), geren AS (
  SELECT
    qici,
    channel_1,
    jingli,
    grade_1,
    SUM(CASE WHEN weekday_name = '周1' THEN name_total_price ELSE 0 END) AS gmv_1,
    SUM(CASE WHEN weekday_name = '周2' THEN name_total_price ELSE 0 END) AS gmv_2,
    SUM(CASE WHEN weekday_name = '周3' THEN name_total_price ELSE 0 END) AS gmv_3,
    SUM(CASE WHEN weekday_name = '周4' THEN name_total_price ELSE 0 END) AS gmv_4,
    SUM(CASE WHEN weekday_name = '周5' THEN name_total_price ELSE 0 END) AS gmv_5,
    SUM(CASE WHEN weekday_name = '周6' THEN name_total_price ELSE 0 END) AS gmv_6,
    SUM(CASE WHEN weekday_name = '周7' THEN name_total_price ELSE 0 END) AS gmv_7,
    SUM(name_total_price) AS gmv_t
  FROM base
  GROUP BY
    qici,
    channel_1,
    jingli,
    grade_1
), data AS (
  SELECT DISTINCT
    *
  FROM market_lead_channels
  WHERE
    valid_lead_count = 1
), leds AS (
  SELECT
    qici,
    channel_map_1,
    virtual_leader_email_name,
    grade_1,
    SUM(valid_lead_count) AS v_lead_c
  FROM data
  GROUP BY
    qici,
    channel_map_1,
    virtual_leader_email_name,
    grade_1
)
SELECT
  COALESCE(leds.qici, geren.qici) AS qici,
  COALESCE(leds.channel_map_1, geren.channel_1) AS channel_1,
  COALESCE(leds.virtual_leader_email_name, geren.jingli) AS jingli,
  COALESCE(leds.grade_1, geren.grade_1, '未知') AS grade,
  COALESCE(leds.v_lead_c, 0) AS v_lead_c,
  SUM(COALESCE(gmv_1, 0)) + SUM(COALESCE(gmv_7, 0)) + SUM(COALESCE(gmv_6, 0)) + SUM(COALESCE(gmv_5, 0)) + SUM(COALESCE(gmv_4, 0)) + SUM(COALESCE(gmv_3, 0)) + SUM(COALESCE(gmv_2, 0)) AS gmv_1_z,
  SUM(COALESCE(gmv_2, 0)) AS gmv_2_z,
  SUM(COALESCE(gmv_3, 0)) + SUM(COALESCE(gmv_2, 0)) AS gmv_3_z,
  SUM(COALESCE(gmv_4, 0)) + SUM(COALESCE(gmv_3, 0)) + SUM(COALESCE(gmv_2, 0)) AS gmv_4_z,
  SUM(COALESCE(gmv_5, 0)) + SUM(COALESCE(gmv_4, 0)) + SUM(COALESCE(gmv_3, 0)) + SUM(COALESCE(gmv_2, 0)) AS gmv_5_z,
  SUM(COALESCE(gmv_6, 0)) + SUM(COALESCE(gmv_5, 0)) + SUM(COALESCE(gmv_4, 0)) + SUM(COALESCE(gmv_3, 0)) + SUM(COALESCE(gmv_2, 0)) AS gmv_6_z,
  SUM(COALESCE(gmv_7, 0)) + SUM(COALESCE(gmv_6, 0)) + SUM(COALESCE(gmv_5, 0)) + SUM(COALESCE(gmv_4, 0)) + SUM(COALESCE(gmv_3, 0)) + SUM(COALESCE(gmv_2, 0)) AS gmv_7_z,
  SUM(COALESCE(gmv_t, 0)) AS gmv_t,
  SUM(gmv_1) AS gmv_1,
  SUM(gmv_2) AS gmv_2,
  SUM(gmv_3) AS gmv_3,
  SUM(gmv_4) AS gmv_4,
  SUM(gmv_5) AS gmv_5,
  SUM(gmv_6) AS gmv_6,
  SUM(gmv_7) AS gmv_7
FROM leds
FULL OUTER JOIN geren
  ON leds.qici = geren.qici
  AND leds.channel_map_1 = geren.channel_1
  AND leds.virtual_leader_email_name = geren.jingli
  AND leds.grade_1 = geren.grade_1
WHERE
  COALESCE(leds.qici, geren.qici) > '20260925期'
GROUP BY
  COALESCE(leds.qici, geren.qici),
  COALESCE(leds.channel_map_1, geren.channel_1),
  COALESCE(leds.virtual_leader_email_name, geren.jingli),
  COALESCE(leds.grade_1, geren.grade_1, '未知'),
  COALESCE(leds.v_lead_c, 0)
