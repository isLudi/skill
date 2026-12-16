# 青橙运营侧看板 编辑器组件与字段快照

> 来源：Taitan 看板编辑页只读 API。该快照用于组件、数据集、字段、公式和筛选器反查；未经业务契约确认，不把同名字段自动视为可编译指标。

## Snapshot

- dashboard_id: `dashboard_4019042032853901313`
- dashboard_name: `青橙运营侧看板`
- domain: `qingcheng`
- captured_at: `2026-12-06 14:19:18`
- active_published_version: `version_4198730613436911617`
- menu_status: `active`
- completeness: `complete`
- binding_validation: `complete`
- profile_sha256: `e1b450c637ce332d26b79fe6238c9517f1704d2dd99895e9838a6275dfc8eb94`
- loaded_url: `https://udata.baijia.com/taitan/?dashboardId=dashboard_4019042032853901313&htmlId=html_4198765847543070721`
- loaded_html_id: `html_4198765847543070721`
- config_html_id: `html_4198765901196607489`
- runtime_json: `..\runtime\usql-web-query-operator\qingcheng-profile-sync-20261206\dashboard_4019042032853901313_edit_profile.json`
- pivot_units / configured_fields / measures / custom_formulas: `19` / `474` / `399` / `272`

## P3 binding gate

| expected pivots | validated pivots | dataset refs | selected field refs | formula refs | component filter refs | errors |
|---:|---:|---:|---:|---:|---:|---:|
| 19 | 19 | 19 | 930 | 399 | 9 | 0 |

## Datasets

| model_id | model_name | subject_ids | data unit count |
|---|---|---|---:|
| `2064` | 青橙-过程数据 | 220102 | 9 |
| `2460` | 转化数据 | 220103 | 10 |

## Components and layout

| title | component_id | unit_id | type | container / tab | layout | hidden / locked |
|---|---|---|---|---|---|---|
| 容器组件 | `node_dockcviv8fo1` | `` | Page |  /  |  | False / False |
|  | `node_ocllzw8twf1` | `` | RootContentNew |  /  |  | False / False |
| 全局筛选器 | `node_ocml27f2x71` | `public_filter_relation_4019042056526553091` | public_filter_relation |  /  | x=0, y=11, w=20, h=5 | False / False |
| 标题图 | `node_ocml27f2x72` | `unit_4019042056526553088` | u_material |  /  | x=0, y=0, w=20, h=4 | False / False |
| 分团队过程数据 | `node_ocml28zcv28` | `` | SingleTabs |  /  | x=0, y=16, w=20, h=32 | False / False |
| 分渠道过程数据 | `node_ocml28zcv2f` | `` | SingleTabs |  /  | x=0, y=48, w=20, h=36 | False / False |
| 文本框 | `node_ocml965uuw1` | `unit_4019042056543330308` | u_text |  /  | x=0, y=4, w=20, h=7 | False / False |
| 分渠道-私域 | `node_ocmrn7r2a23` | `unit_4019042056543330313` | u_pivot |  / 2mql | x=0, y=0, w=10, h=7 | False / False |
| 部门 | `node_ocmseenu7f1i` | `unit_4019366832708866049` | u_pivot |  / ffmz | x=0, y=0, w=10, h=7 | False / False |
| 分团队-部门 | `node_ocmseenu7f4` | `unit_4019042056543330316` | u_pivot |  / 2mql | x=0, y=0, w=10, h=6 | False / False |
| 小组 | `node_ocmseenu7fd` | `unit_4019293188301139968` | u_pivot |  / 1mzl | x=0, y=0, w=10, h=6 | False / False |
| 分团队转化数据 | `node_ocmsem5jse1` | `` | SingleTabs |  /  | x=0, y=89, w=20, h=36 | False / False |
| 私域 | `node_ocmsem5jse6` | `unit_4019379753810636801` | u_pivot |  / 8igk | x=0, y=0, w=10, h=7 | False / False |
| 团队顾问 | `node_ocmsem5jse7` | `unit_4019383514155167745` | u_pivot |  / kkk7 | x=0, y=0, w=10, h=6 | False / False |
| 年级 | `node_ocmsem5jse9` | `unit_4019391769390014465` | u_pivot |  / 4zw4 | x=0, y=0, w=10, h=7 | False / False |
| 公域 | `node_ocmsengva61` | `unit_4019413773031190528` | u_pivot |  / b8fr | x=0, y=0, w=10, h=6 | False / False |
| 图书 | `node_ocmsengva62` | `unit_4019414176620449792` | u_pivot |  / 7w0p | x=0, y=0, w=10, h=6 | False / False |
| 分渠道转化数据 | `node_ocmsengva63` | `` | SingleTabs |  /  | x=0, y=125, w=20, h=36 | False / False |
| 抖音 | `node_ocmsengva68` | `unit_4019414443730329601` | u_pivot |  / 39u8 | x=0, y=0, w=10, h=6 | False / False |
| 分团队-小组 | `node_ocmseoswis2` | `unit_4019522046457061386` | u_pivot |  / al0s | x=0, y=0, w=10, h=6 | False / False |
| 分团队-顾问 | `node_ocmseoswis3` | `unit_4019522994834432007` | u_pivot |  / 6eiu | x=0, y=0, w=10, h=6 | False / False |
| 分团队-年级 | `node_ocmseoswis4` | `unit_4019525382466785289` | u_pivot |  / hqd2 | x=0, y=0, w=10, h=6 | False / False |
| 分渠道-公域 | `node_ocmseoswis5` | `unit_4019535982580654082` | u_pivot |  / hqd2 | x=0, y=0, w=10, h=7 | False / False |
| 分渠道-app | `node_ocmseoswis8` | `unit_4019537115816660995` | u_pivot |  / jt5i | x=0, y=0, w=10, h=7 | False / False |
| 全局筛选器 | `node_ocmseoswisa` | `public_filter_relation_4019550535730110464` | public_filter_relation |  /  | x=0, y=84, w=20, h=5 | False / False |
| 分渠道-抖音 | `node_ocmsft3bg51` | `unit_4020643086500487181` | u_pivot |  / 4g8u | x=0, y=0, w=10, h=6 | False / False |
| 分渠道汇总 | `node_ocmslf3yk11` | `unit_4026277129521852418` | u_pivot |  / kut2 | x=0, y=0, w=10, h=6 | False / False |
| 转化渠道汇总 | `node_ocmslf3yk14` | `unit_4026286046721392643` | u_pivot |  / cq7m | x=0, y=0, w=10, h=6 | False / False |
| 分课程转化数据 | `node_qccourse_e8b91448bb52fa1f` | `unit_4198716353776390145` | u_pivot |  /  | x=0, y=161, w=20, h=36 | False / False |

## Pivot units

### 分团队-部门

- unit_id: `unit_4019042056543330316`
- model: `2064` / 青橙-过程数据
- dimensions: 期次 / `qici`; 部门 / `dept_2`
- measures: 线索量 / `v_lead`; 好友率; APP率; 等待时长; 8min人数 / `is_long_call`; 8min; 24h首call; 48h首call; 首call; 24h沟通; 48h沟通; 沟通率; 外呼时长; 外呼频次; 总通时 / `call_duration`; 首节到课; 首节有效; 14天首call; 14天沟通
- component: `node_ocmseenu7f4` / `PivotTable`

### 分团队-小组

- unit_id: `unit_4019522046457061386`
- model: `2064` / 青橙-过程数据
- dimensions: 期次 / `qici`; 部门 / `dept_2`; 小组 / `xiaozu`
- measures: 线索量 / `v_lead`; 好友率; APP率; 等待时长; 8min人数 / `is_long_call`; 8min; 24h首call; 48h首call; 首call; 24h沟通; 48h沟通; 沟通率; 外呼时长; 外呼频次; 总通时 / `call_duration`; 首节到课; 首节有效; 14天首call; 14天沟通
- component: `node_ocmseoswis2` / `PivotTable`

### 分团队-顾问

- unit_id: `unit_4019522994834432007`
- model: `2064` / 青橙-过程数据
- dimensions: 期次 / `qici`; 部门 / `dept_2`; 小组 / `xiaozu`; 顾问 / `employee_email_name`
- measures: 线索量 / `v_lead`; 好友率; APP率; 等待时长; 8min人数 / `is_long_call`; 8min; 24h首call; 48h首call; 首call; 24h沟通; 48h沟通; 沟通率; 外呼时长; 外呼频次; 总通时 / `call_duration`; 首节到课; 首节有效; 14天首call; 14天沟通
- component: `node_ocmseoswis3` / `PivotTable`

### 分团队-年级

- unit_id: `unit_4019525382466785289`
- model: `2064` / 青橙-过程数据
- dimensions: 期次 / `qici`; 年级 / `grade_1`
- measures: 线索量 / `v_lead`; 好友率; APP率; 等待时长; 8min人数 / `is_long_call`; 8min; 24h首call; 48h首call; 首call; 24h沟通; 48h沟通; 沟通率; 外呼时长; 外呼频次; 总通时 / `call_duration`; 首节到课; 首节有效; 14天首call; 14天沟通
- component: `node_ocmseoswis4` / `PivotTable`

### 分渠道汇总

- unit_id: `unit_4026277129521852418`
- model: `2064` / 青橙-过程数据
- dimensions: 期次 / `qici`; 一级渠道 / `channel_map_1`; 二级渠道 / `channel_map_2`; 年级 / `grade_1`
- measures: 线索量 / `v_lead`; 好友率; APP率; 等待时长; 8min人数 / `is_long_call`; 8min; 24h首call; 48h首call; 首call; 24h沟通; 48h沟通; 沟通率; 外呼时长; 外呼频次; 总通时 / `call_duration`; 首节到课; 首节有效; 14天首call; 14天沟通
- component: `node_ocmslf3yk11` / `PivotTable`

### 分渠道-私域

- unit_id: `unit_4019042056543330313`
- model: `2064` / 青橙-过程数据
- dimensions: 期次 / `qici`; 年级 / `grade_1`; 部门 / `dept_2`; channel_map_1; xiaozu
- measures: 线索量 / `v_lead`; 好友率; APP率; 等待时长; 8min人数 / `is_long_call`; 8min; 24h首call; 48h首call; 首call; 24h沟通; 48h沟通; 沟通率; 外呼时长; 外呼频次; 总通时 / `call_duration`; 首节到课; 首节有效; 14天首call; 14天沟通
- component: `node_ocmrn7r2a23` / `PivotTable`

### 分渠道-公域

- unit_id: `unit_4019535982580654082`
- model: `2064` / 青橙-过程数据
- dimensions: 期次 / `qici`; 年级 / `grade_1`; 部门 / `dept_2`; channel_map_1; xiaozu
- measures: 线索量 / `v_lead`; 好友率; APP率; 等待时长; 8min人数 / `is_long_call`; 8min; 24h首call; 48h首call; 首call; 24h沟通; 48h沟通; 沟通率; 外呼时长; 外呼频次; 总通时 / `call_duration`; 首节到课; 首节有效; 14天首call; 14天沟通
- component: `node_ocmseoswis5` / `PivotTable`

### 分渠道-app

- unit_id: `unit_4019537115816660995`
- model: `2064` / 青橙-过程数据
- dimensions: 期次 / `qici`; 年级 / `grade_1`; 部门 / `dept_2`; channel_map_1; xiaozu
- measures: 线索量 / `v_lead`; 好友率; APP率; 等待时长; 8min人数 / `is_long_call`; 8min; 24h首call; 48h首call; 首call; 24h沟通; 48h沟通; 沟通率; 外呼时长; 外呼频次; 总通时 / `call_duration`; 首节到课; 首节有效; 14天首call; 14天沟通
- component: `node_ocmseoswis8` / `PivotTable`

### 分渠道-抖音

- unit_id: `unit_4020643086500487181`
- model: `2064` / 青橙-过程数据
- dimensions: 期次 / `qici`; 年级 / `grade_1`; 部门 / `dept_2`; channel_map_1; xiaozu
- measures: 线索量 / `v_lead`; 好友率; APP率; 等待时长; 8min人数 / `is_long_call`; 8min; 24h首call; 48h首call; 首call; 24h沟通; 48h沟通; 沟通率; 外呼时长; 外呼频次; 总通时 / `call_duration`; 首节到课; 首节有效; 14天首call; 14天沟通
- component: `node_ocmsft3bg51` / `PivotTable`

### 部门

- unit_id: `unit_4019366832708866049`
- model: `2460` / 转化数据
- dimensions: 期次 / `qici`; 部门 / `dept_2`
- measures: 线索量 / `v_lead`; 当期人头转化 / `p_pay_user`; 当期人头转化率; 综合人头转化 / `pay_user`; 综合人头转化率; 当期订单转化 / `p_pay_sub`; 当期订单转化率; 综合订单转化 / `pay_sub`; 综合订单转化率; 当期单效; 综合单效; 当期营收 / `p_income`; 往期营收; 综合营收 / `income`; 退费人数 / `refund_user`; 退费金额 / `refund`; 退费率; 净产出 / `promit`; ROI; 人效; 联报率; 客单价; 破蛋率; 成交周期
- component: `node_ocmseenu7f1i` / `PivotTable`

### 小组

- unit_id: `unit_4019293188301139968`
- model: `2460` / 转化数据
- dimensions: 期次 / `qici`; 部门 / `dept_2`; 小组 / `xiaozu`
- measures: 线索量 / `v_lead`; 当期人头转化 / `p_pay_user`; 当期人头转化率; 综合人头转化 / `pay_user`; 综合人头转化率; 当期订单转化 / `p_pay_sub`; 当期订单转化率; 综合订单转化 / `pay_sub`; 综合订单转化率; 当期单效; 综合单效; 当期营收 / `p_income`; 往期营收; 综合营收 / `income`; 退费人数 / `refund_user`; 退费金额 / `refund`; 退费率; 净产出 / `promit`; ROI; 人效; 联报率; 客单价; 破蛋率; 成交周期
- component: `node_ocmseenu7fd` / `PivotTable`

### 团队顾问

- unit_id: `unit_4019383514155167745`
- model: `2460` / 转化数据
- dimensions: 期次 / `qici`; 部门 / `dept_2`; 小组 / `xiaozu`; 顾问 / `employee_email_name`
- measures: 线索量 / `v_lead`; 当期人头转化 / `p_pay_user`; 当期人头转化率; 综合人头转化 / `pay_user`; 综合人头转化率; 当期订单转化 / `p_pay_sub`; 当期订单转化率; 综合订单转化 / `pay_sub`; 综合订单转化率; 当期单效; 综合单效; 当期营收 / `p_income`; 往期营收; 综合营收 / `income`; 退费人数 / `refund_user`; 退费金额 / `refund`; 退费率; 净产出 / `promit`; ROI; 人效; 联报率; 客单价; 破蛋率; 成交周期
- component: `node_ocmsem5jse7` / `PivotTable`

### 年级

- unit_id: `unit_4019391769390014465`
- model: `2460` / 转化数据
- dimensions: 期次 / `qici`; 年级 / `grade_1`
- measures: 线索量 / `v_lead`; 当期人头转化 / `p_pay_user`; 当期人头转化率; 综合人头转化 / `pay_user`; 综合人头转化率; 当期订单转化 / `p_pay_sub`; 当期订单转化率; 综合订单转化 / `pay_sub`; 综合订单转化率; 当期单效; 综合单效; 当期营收 / `p_income`; 往期营收; 综合营收 / `income`; 退费人数 / `refund_user`; 退费金额 / `refund`; 退费率; 净产出 / `promit`; ROI; 人效; 联报率; 客单价; 破蛋率; 成交周期
- component: `node_ocmsem5jse9` / `PivotTable`

### 转化渠道汇总

- unit_id: `unit_4026286046721392643`
- model: `2460` / 转化数据
- dimensions: 期次 / `qici`; 一级渠道 / `channel_1`; 二级渠道 / `channel_map_2`; 年级 / `grade_1`
- measures: 线索量 / `v_lead`; 当期人头转化 / `p_pay_user`; 当期人头转化率; 综合人头转化 / `pay_user`; 综合人头转化率; 当期订单转化 / `p_pay_sub`; 当期订单转化率; 综合订单转化 / `pay_sub`; 综合订单转化率; 当期单效; 综合单效; 当期营收 / `p_income`; 往期营收; 综合营收 / `income`; 退费人数 / `refund_user`; 退费金额 / `refund`; 退费率; 净产出 / `promit`; ROI; 人效; 联报率; 客单价; 破蛋率; 成交周期
- component: `node_ocmslf3yk14` / `PivotTable`

### 私域

- unit_id: `unit_4019379753810636801`
- model: `2460` / 转化数据
- dimensions: 期次 / `qici`; 年级 / `grade_1`; 部门 / `dept_2`; channel_1; xiaozu
- measures: 线索量 / `v_lead`; 当期人头转化 / `p_pay_user`; 当期人头转化率; 综合人头转化 / `pay_user`; 综合人头转化率; 当期订单转化 / `p_pay_sub`; 当期订单转化率; 综合订单转化 / `pay_sub`; 综合订单转化率; 当期单效; 综合单效; 当期营收 / `p_income`; 往期营收; 综合营收 / `income`; 退费人数 / `refund_user`; 退费金额 / `refund`; 退费率; 净产出 / `promit`; ROI; 人效; 联报率; 客单价; 破蛋率; 成交周期
- component: `node_ocmsem5jse6` / `PivotTable`

### 公域

- unit_id: `unit_4019413773031190528`
- model: `2460` / 转化数据
- dimensions: 期次 / `qici`; 年级 / `grade_1`; 部门 / `dept_2`; channel_1; xiaozu
- measures: 线索量 / `v_lead`; 当期人头转化 / `p_pay_user`; 当期人头转化率; 综合人头转化 / `pay_user`; 综合人头转化率; 当期订单转化 / `p_pay_sub`; 当期订单转化率; 综合订单转化 / `pay_sub`; 综合订单转化率; 当期单效; 综合单效; 当期营收 / `p_income`; 往期营收; 综合营收 / `income`; 退费人数 / `refund_user`; 退费金额 / `refund`; 退费率; 净产出 / `promit`; ROI; 人效; 联报率; 客单价; 破蛋率; 成交周期
- component: `node_ocmsengva61` / `PivotTable`

### 图书

- unit_id: `unit_4019414176620449792`
- model: `2460` / 转化数据
- dimensions: 期次 / `qici`; 年级 / `grade_1`; 部门 / `dept_2`; channel_1; xiaozu
- measures: 线索量 / `v_lead`; 当期人头转化 / `p_pay_user`; 当期人头转化率; 综合人头转化 / `pay_user`; 综合人头转化率; 当期订单转化 / `p_pay_sub`; 当期订单转化率; 综合订单转化 / `pay_sub`; 综合订单转化率; 当期单效; 综合单效; 当期营收 / `p_income`; 往期营收; 综合营收 / `income`; 退费人数 / `refund_user`; 退费金额 / `refund`; 退费率; 净产出 / `promit`; ROI; 人效; 联报率; 客单价; 破蛋率; 成交周期
- component: `node_ocmsengva62` / `PivotTable`

### 抖音

- unit_id: `unit_4019414443730329601`
- model: `2460` / 转化数据
- dimensions: 期次 / `qici`; 年级 / `grade_1`; 部门 / `dept_2`; channel_1; xiaozu
- measures: 线索量 / `v_lead`; 当期人头转化 / `p_pay_user`; 当期人头转化率; 综合人头转化 / `pay_user`; 综合人头转化率; 当期订单转化 / `p_pay_sub`; 当期订单转化率; 综合订单转化 / `pay_sub`; 综合订单转化率; 当期单效; 综合单效; 当期营收 / `p_income`; 往期营收; 综合营收 / `income`; 退费人数 / `refund_user`; 退费金额 / `refund`; 退费率; 净产出 / `promit`; ROI; 人效; 联报率; 客单价; 破蛋率; 成交周期
- component: `node_ocmsengva68` / `PivotTable`

### 分课程转化数据

- unit_id: `unit_4198716353776390145`
- model: `2460` / 转化数据
- dimensions: 期次 / `qici`; 一级渠道 / `channel_1`; 二级渠道 / `channel_map_2`; 年级 / `grade_1`; channel_map_2
- measures: 线索量 / `v_lead`; 班课营收 / `class_income`; 班课退费 / `class_refund`; 班课净收 / `class_promit`; 班课退费率; 一对一营收 / `one_on_one_income`; 一对一退费 / `one_on_one_refund`; 一对一报名人数 / `one_on_one_pay_user`; 一对一客单价; 总营收 / `income`; 总退费 / `refund`; 总净收 / `promit`
- component: `node_qccourse_e8b91448bb52fa1f` / `PivotTable`

## Configured field meanings

| show_name | business_name / field_id | role / group | formula | description | dependencies | pivot_units |
|---|---|---|---|---|---|---|
| 14天沟通 | 14天沟通率<br>`customized_1049682658570604545` | custom_measure / measure | ifnull(sum(${first_call_connected_cnt_14d}) / sum(${v_lead_14d_denominator}), 0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "9122868592863233"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "9122868592863234"}] | 分团队-部门, 分团队-小组, 分团队-顾问, 分团队-年级, 分渠道汇总, 分渠道-私域, 分渠道-公域, 分渠道-app, 分渠道-抖音 |
| 14天首call | 14天首call率<br>`customized_1049682658679656449` | custom_measure / measure | ifnull(sum(${first_call_cnt_14d}) / sum(${v_lead_14d_denominator}), 0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "9122868592863232"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "9122868592863234"}] | 分团队-部门, 分团队-小组, 分团队-顾问, 分团队-年级, 分渠道汇总, 分渠道-私域, 分渠道-公域, 分渠道-app, 分渠道-抖音 |
| 24h沟通 | 24h沟通率<br>`customized_1049682658801291264` | custom_measure / measure | sum(${first_call_connected_in_24h})/sum(${v_lead}) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8116514943100934"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8376585136465920"}] | 分团队-部门, 分团队-小组, 分团队-顾问, 分团队-年级, 分渠道汇总, 分渠道-私域, 分渠道-公域, 分渠道-app, 分渠道-抖音 |
| 24h首call | 24h触达率<br>`customized_1049682658918731776` | custom_measure / measure | sum(${first_call_in_24h})/sum(${v_lead}) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8116514943100931"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8376585136465920"}] | 分团队-部门, 分团队-小组, 分团队-顾问, 分团队-年级, 分渠道汇总, 分渠道-私域, 分渠道-公域, 分渠道-app, 分渠道-抖音 |
| 48h沟通 | 48h沟通率<br>`customized_1049682659036172288` | custom_measure / measure | sum(${first_call_connected_in_48h})/sum(${v_lead}) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8116514943100935"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8376585136465920"}] | 分团队-部门, 分团队-小组, 分团队-顾问, 分团队-年级, 分渠道汇总, 分渠道-私域, 分渠道-公域, 分渠道-app, 分渠道-抖音 |
| 48h首call | 48h触达率<br>`customized_1049682659145224192` | custom_measure / measure | sum(${first_call_in_48h})/sum(${v_lead}) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8116514943100932"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8376585136465920"}] | 分团队-部门, 分团队-小组, 分团队-顾问, 分团队-年级, 分渠道汇总, 分渠道-私域, 分渠道-公域, 分渠道-app, 分渠道-抖音 |
| 8min | 8min<br>`customized_1049682659254276096` | custom_measure / measure | sum(${is_long_call})/sum(${v_lead}) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8190136223229952"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8376585136465920"}] | 分团队-部门, 分团队-小组, 分团队-顾问, 分团队-年级, 分渠道汇总, 分渠道-私域, 分渠道-公域, 分渠道-app, 分渠道-抖音 |
| APP率 | APP率<br>`customized_1049682659367522305` | custom_measure / measure | sum(${is_app_denglu})/sum(${v_lead}) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8149654467340288"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8376585136465920"}] | 分团队-部门, 分团队-小组, 分团队-顾问, 分团队-年级, 分渠道汇总, 分渠道-私域, 分渠道-公域, 分渠道-app, 分渠道-抖音 |
| ROI | ROI<br>`customized_1049682663410831361` | custom_measure / measure | ifnull (sum(${promit})/${线索成本},0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052039"}, {"needBoundaryValue": false, "orgParamType": 4, "paramId": "customized_1049682663301779457"}] | 部门, 小组, 团队顾问, 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音 |
| 一对一客单价 | 一对一客单价<br>`customized_1049682663519883265` | custom_measure / measure | ifnull(sum(${one_on_one_promit})/sum(${one_on_one_pay_user}),0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "9928018101037061"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "9928018101037062"}] | 分课程转化数据 |
| 人效 | 人效<br>`customized_1049682663737987073` | custom_measure / measure | ifnull(sum(${promit})/${接量人力},0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052039"}, {"needBoundaryValue": false, "orgParamType": 4, "paramId": "customized_1049682663628935169"}] | 部门, 小组, 团队顾问, 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音 |
| 外呼时长 | 线索外呼时长<br>`customized_1049682659807924224` | custom_measure / measure | sum(${call_duration})/sum(${v_lead}) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8116514943100937"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8376585136465920"}] | 分团队-部门, 分团队-小组, 分团队-顾问, 分团队-年级, 分渠道汇总, 分渠道-私域, 分渠道-公域, 分渠道-app, 分渠道-抖音 |
| 外呼频次 | 线索外呼频次<br>`customized_1049682659921170433` | custom_measure / measure | sum(${zong_call_ci})/sum(${v_lead}) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8116514943100938"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8376585136465920"}] | 分团队-部门, 分团队-小组, 分团队-顾问, 分团队-年级, 分渠道汇总, 分渠道-私域, 分渠道-公域, 分渠道-app, 分渠道-抖音 |
| 好友率 | 好友率<br>`customized_1049682659476574209` | custom_measure / measure | sum(${is_friend_lead})/sum(${v_lead}) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8183691126073344"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8376585136465920"}] | 分团队-部门, 分团队-小组, 分团队-顾问, 分团队-年级, 分渠道汇总, 分渠道-私域, 分渠道-公域, 分渠道-app, 分渠道-抖音 |
| 客单价 | 客单价<br>`customized_1049682663847038977` | custom_measure / measure | ifnull(sum(${promit})/sum(${pay_user}),0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052039"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052033"}] | 部门, 小组, 团队顾问, 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音 |
| 当期人头转化率 | 当期人头转化率<br>`customized_1049682663956090881` | custom_measure / measure | ifnull(sum(${p_pay_user})/sum(${v_lead}),0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052034"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052032"}] | 部门, 小组, 团队顾问, 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音 |
| 当期单效 | 当期单效<br>`customized_1049682664065142785` | custom_measure / measure | ifnull(sum(${p_income})/sum(${v_lead}),0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052040"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052032"}] | 部门, 小组, 团队顾问, 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音 |
| 当期订单转化率 | 当期订单转化率<br>`customized_1049682664174194689` | custom_measure / measure | ifnull(sum(${p_pay_sub})/sum(${v_lead}),0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052036"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052032"}] | 部门, 小组, 团队顾问, 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音 |
| 往期营收 | 往期营收<br>`customized_1049682664279052288` | custom_measure / measure | sum(${income})-sum(${p_income}) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052037"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052040"}] | 部门, 小组, 团队顾问, 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音 |
| 成交周期 | 成交周期<br>`customized_1049682664392298497` | custom_measure / measure | ifnull(sum(${sc})/sum(${pay_user}),0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052043"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052033"}] | 部门, 小组, 团队顾问, 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音 |
| 沟通率 | 沟通率<br>`customized_1049682659585626113` | custom_measure / measure | sum(${first_call_connected_cnt})/sum(${v_lead}) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8116514943100936"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8376585136465920"}] | 分团队-部门, 分团队-小组, 分团队-顾问, 分团队-年级, 分渠道汇总, 分渠道-私域, 分渠道-公域, 分渠道-app, 分渠道-抖音 |
| 班课退费率 | 班课退费率<br>`customized_1049682664501350401` | custom_measure / measure | ifnull(sum(${class_refund})/sum(${class_income}),0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "9928018101037057"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "9928018101037056"}] | 分课程转化数据 |
| 破蛋率 | 破蛋率<br>`customized_1049682664610402305` | custom_measure / measure | ifnull(sum(${podan})/sum(${v_lead}),0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052042"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052032"}] | 部门, 小组, 团队顾问, 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音 |
| 等待时长 | 用户平均等待时长<br>`customized_1049682659694678017` | custom_measure / measure | sum(${first_call_time_diff_hour})/sum(${v_lead}) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8116514943100930"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8376585136465920"}] | 分团队-部门, 分团队-小组, 分团队-顾问, 分团队-年级, 分渠道汇总, 分渠道-私域, 分渠道-公域, 分渠道-app, 分渠道-抖音 |
| 综合人头转化率 | 综合人头转化率<br>`customized_1049682664719454209` | custom_measure / measure | ifnull(sum(${pay_user})/sum(${v_lead}),0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052033"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052032"}] | 部门, 小组, 团队顾问, 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音 |
| 综合单效 | 综合单效<br>`customized_1049682664824311808` | custom_measure / measure | ifnull(sum(${promit})/sum(${v_lead}),0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052039"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052032"}] | 部门, 小组, 团队顾问, 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音 |
| 综合订单转化率 | 综合订单转化率<br>`customized_1049682664933363712` | custom_measure / measure | ifnull(sum(${pay_sub})/sum(${v_lead}),0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052035"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052032"}] | 部门, 小组, 团队顾问, 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音 |
| 联报率 | 联报率<br>`customized_1049682665042415616` | custom_measure / measure | ifnull(sum(${pay_sub})/sum(${pay_user}),0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052035"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052033"}] | 部门, 小组, 团队顾问, 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音 |
| 退费率 | 退费率<br>`customized_1049682665260519424` | custom_measure / measure | ifnull(sum(${refund})/sum(${income}),0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052038"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052037"}] | 部门, 小组, 团队顾问, 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音 |
| 首call | 触达率<br>`customized_1049682660030222337` | custom_measure / measure | sum(${first_call_cnt})/sum(${v_lead}) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8116514943100933"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8376585136465920"}] | 分团队-部门, 分团队-小组, 分团队-顾问, 分团队-年级, 分渠道汇总, 分渠道-私域, 分渠道-公域, 分渠道-app, 分渠道-抖音 |
| 首节到课 | 首节到课<br>`customized_1049682660311240704` | custom_measure / measure | sum(${daoke1})/sum(${v_lead}) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8376585136465921"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8376585136465920"}] | 分团队-部门, 分团队-小组, 分团队-顾问, 分团队-年级, 分渠道汇总, 分渠道-私域, 分渠道-公域, 分渠道-app, 分渠道-抖音 |
| 首节有效 | 首节有效<br>`customized_1049682660424486913` | custom_measure / measure | sum(${valid_daoke_1})/sum(${v_lead}) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8183652594509825"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8376585136465920"}] | 分团队-部门, 分团队-小组, 分团队-顾问, 分团队-年级, 分渠道汇总, 分渠道-私域, 分渠道-公域, 分渠道-app, 分渠道-抖音 |
| channel_1 | channel_1<br>`408280` | dimension / filter |  |  | [] | 私域, 公域, 图书, 抖音 |
| channel_map_1 | channel_map_1<br>`275417` | dimension / filter |  |  | [] | 分渠道-私域, 分渠道-公域, 分渠道-app, 分渠道-抖音 |
| channel_map_2 | channel_map_2<br>`374753` | dimension / filter |  |  | [] | 分课程转化数据 |
| xiaozu | xiaozu<br>`275420` | dimension / filter |  |  | [] | 分渠道-私域, 分渠道-公域, 分渠道-app, 分渠道-抖音 |
| xiaozu | xiaozu<br>`388420` | dimension / filter |  |  | [] | 私域, 公域, 图书, 抖音 |
| 一级渠道 | channel_map_1<br>`275417` | dimension / row_dimension |  |  | [] | 分渠道汇总 |
| 一级渠道 | channel_1<br>`408280` | dimension / row_dimension |  |  | [] | 转化渠道汇总, 分课程转化数据 |
| 二级渠道 | channel_map_2<br>`281834` | dimension / row_dimension |  |  | [] | 分渠道汇总 |
| 二级渠道 | channel_map_2<br>`374753` | dimension / row_dimension |  |  | [] | 转化渠道汇总, 分课程转化数据 |
| 小组 | xiaozu<br>`275420` | dimension / row_dimension |  |  | [] | 分团队-小组, 分团队-顾问 |
| 小组 | xiaozu<br>`388420` | dimension / row_dimension |  |  | [] | 小组, 团队顾问 |
| 年级 | grade_1<br>`275418` | dimension / row_dimension |  |  | [] | 分团队-年级, 分渠道汇总, 分渠道-私域, 分渠道-公域, 分渠道-app, 分渠道-抖音 |
| 年级 | grade_1<br>`408277` | dimension / row_dimension |  |  | [] | 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音, 分课程转化数据 |
| 期次 | qici<br>`275415` | dimension / row_dimension |  |  | [] | 分团队-部门, 分团队-小组, 分团队-顾问, 分团队-年级, 分渠道汇总, 分渠道-私域, 分渠道-公域, 分渠道-app, 分渠道-抖音 |
| 期次 | qici<br>`408276` | dimension / row_dimension |  |  | [] | 部门, 小组, 团队顾问, 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音, 分课程转化数据 |
| 部门 | dept_2<br>`300907` | dimension / row_dimension |  |  | [] | 分团队-部门, 分团队-小组, 分团队-顾问, 分渠道-私域, 分渠道-公域, 分渠道-app, 分渠道-抖音 |
| 部门 | dept_2<br>`408282` | dimension / row_dimension |  |  | [] | 部门, 小组, 团队顾问, 私域, 公域, 图书, 抖音 |
| 顾问 | employee_email_name<br>`275421` | dimension / row_dimension |  |  | [] | 分团队-顾问 |
| 顾问 | employee_email_name<br>`408278` | dimension / row_dimension |  |  | [] | 团队顾问 |
| 8min人数 | is_long_call<br>`8190136223229952` | measure / measure | sum(8190136223229952) |  | [] | 分团队-部门, 分团队-小组, 分团队-顾问, 分团队-年级, 分渠道汇总, 分渠道-私域, 分渠道-公域, 分渠道-app, 分渠道-抖音 |
| 一对一报名人数 | one_on_one_pay_user<br>`9928018101037062` | measure / measure | sum(9928018101037062) |  | [] | 分课程转化数据 |
| 一对一营收 | one_on_one_income<br>`9928018101037059` | measure / measure | sum(9928018101037059) |  | [] | 分课程转化数据 |
| 一对一退费 | one_on_one_refund<br>`9928018101037060` | measure / measure | sum(9928018101037060) |  | [] | 分课程转化数据 |
| 净产出 | promit<br>`8626071195052039` | measure / measure | sum(8626071195052039) |  | [] | 部门, 小组, 团队顾问, 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音 |
| 当期人头转化 | p_pay_user<br>`8626071195052034` | measure / measure | sum(8626071195052034) |  | [] | 部门, 小组, 团队顾问, 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音 |
| 当期营收 | p_income<br>`8626071195052040` | measure / measure | sum(8626071195052040) |  | [] | 部门, 小组, 团队顾问, 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音 |
| 当期订单转化 | p_pay_sub<br>`8626071195052036` | measure / measure | sum(8626071195052036) |  | [] | 部门, 小组, 团队顾问, 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音 |
| 总净收 | promit<br>`8626071195052039` | measure / measure | sum(8626071195052039) |  | [] | 分课程转化数据 |
| 总营收 | income<br>`8626071195052037` | measure / measure | sum(8626071195052037) |  | [] | 分课程转化数据 |
| 总退费 | refund<br>`8626071195052038` | measure / measure | sum(8626071195052038) |  | [] | 分课程转化数据 |
| 总通时 | call_duration<br>`8116514943100937` | measure / measure | sum(8116514943100937) |  | [] | 分团队-部门, 分团队-小组, 分团队-顾问, 分团队-年级, 分渠道汇总, 分渠道-私域, 分渠道-公域, 分渠道-app, 分渠道-抖音 |
| 班课净收 | class_promit<br>`9928018101037058` | measure / measure | sum(9928018101037058) |  | [] | 分课程转化数据 |
| 班课营收 | class_income<br>`9928018101037056` | measure / measure | sum(9928018101037056) |  | [] | 分课程转化数据 |
| 班课退费 | class_refund<br>`9928018101037057` | measure / measure | sum(9928018101037057) |  | [] | 分课程转化数据 |
| 线索量 | v_lead<br>`8376585136465920` | measure / measure | sum(8376585136465920) |  | [] | 分团队-部门, 分团队-小组, 分团队-顾问, 分团队-年级, 分渠道汇总, 分渠道-私域, 分渠道-公域, 分渠道-app, 分渠道-抖音 |
| 线索量 | v_lead<br>`8626071195052032` | measure / measure | sum(8626071195052032) |  | [] | 部门, 小组, 团队顾问, 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音, 分课程转化数据 |
| 综合人头转化 | pay_user<br>`8626071195052033` | measure / measure | sum(8626071195052033) |  | [] | 部门, 小组, 团队顾问, 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音 |
| 综合营收 | income<br>`8626071195052037` | measure / measure | sum(8626071195052037) |  | [] | 部门, 小组, 团队顾问, 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音 |
| 综合订单转化 | pay_sub<br>`8626071195052035` | measure / measure | sum(8626071195052035) |  | [] | 部门, 小组, 团队顾问, 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音 |
| 退费人数 | refund_user<br>`8626071195052041` | measure / measure | sum(8626071195052041) |  | [] | 部门, 小组, 团队顾问, 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音 |
| 退费金额 | refund<br>`8626071195052038` | measure / measure | sum(8626071195052038) |  | [] | 部门, 小组, 团队顾问, 年级, 转化渠道汇总, 私域, 公域, 图书, 抖音 |

### Dataset-level shared dependency formulas (2460)

| formula_name | draft_field_id | formula | dependencies | consumed_via |
|---|---|---|---|---|
| 接量人力 | `customized_1049682663628935169` | `count(DISTINCT ${receiving_advisor_period_key})` | `[{"needBoundaryValue": false, "orgParamType": 2, "paramId": "694539"}]` | `人效` (`ifnull(sum(${promit})/${接量人力},0)`) |

## Filters

### Public filters

| filter_id | relation_id | field_id | show_name | condition / default | linked units |
|---|---|---|---|---|---|
| `public_filter_4019042056526553089` | `public_filter_relation_4019042056526553091` | `275415` | qici | in /  | 9 |
| `public_filter_4019042056526553092` | `public_filter_relation_4019042056526553091` | `275420` | xiaozu | in /  | 9 |
| `public_filter_4019042056543330305` | `public_filter_relation_4019042056526553091` | `275418` | grade_1 | in /  | 9 |
| `public_filter_4019042056543330311` | `public_filter_relation_4019042056526553091` | `275419` | department | in /  | 9 |
| `public_filter_4019550535730110466` | `public_filter_relation_4019550535730110464` | `408276` | qici | in /  | 10 |
| `public_filter_4020483355593007106` | `public_filter_relation_4019550535730110464` | `388420` | xiaozu | in /  | 10 |
| `public_filter_4020486922581921793` | `public_filter_relation_4019550535730110464` | `408277` | grade_1 | in /  | 10 |
| `public_filter_4026291307349831681` | `public_filter_relation_4019550535730110464` | `439812` | dazu | in /  | 10 |

### Component filters

| unit_id | node_type | field_id / filter_unit_id | business_name | condition / relation | filter_type |
|---|---|---|---|---|---|
| `unit_4019042056543330313` | group | `filter_relation_4019260151060152321` | 组合筛选 | and | channel_map_1(275417), xiaozu(275420) |
| `unit_4019379753810636801` | group | `filter_relation_4019423623941337088` | 组合筛选 | and | channel_1(408280), xiaozu(388420) |
| `unit_4019413773031190528` | group | `filter_relation_4019425643683037184` | 组合筛选 | and | channel_1(408280), xiaozu(388420) |
| `unit_4019414176620449792` | group | `filter_relation_4019426740574019584` | 组合筛选 | and | channel_1(408280), xiaozu(388420) |
| `unit_4019414443730329601` | group | `filter_relation_4019427620538634240` | 组合筛选 | and | channel_1(408280), xiaozu(388420) |
| `unit_4019535982580654082` | group | `filter_relation_4019535982580654092` | 组合筛选 | and | channel_map_1(275417), xiaozu(275420) |
| `unit_4019537115816660995` | group | `filter_relation_4019537115833438216` | 组合筛选 | and | channel_map_1(275417), xiaozu(275420) |
| `unit_4020643086500487181` | group | `filter_4020643086500487171` | 组合筛选 | and | channel_map_1(275417), xiaozu(275420) |
| `unit_4198716353776390145` | leaf | `374753` | channel_map_2 | in | ["detailFilter"] |

## Text units

- `unit_4019042056543330308` (dashboard_html.richTextFormat.textBoxConfig.textContent): 1.最新数据来自两小时前；点击表头指标单元格可进行升降序选择；点击表头维度单元格可进行展开收起选择； / 2.指标说明：与转化数据看板和过程数据报表-青橙均保持一致
- `unit_4019042056543330308` (dashboard_html.richTextFormat.textBoxConfig.tempTextContent): 1.最新数据来自两小时前；点击表头指标单元格可进行升降序选择；点击表头维度单元格可进行展开收起选择；最细筛选节点为顾问 / 2.指标说明：等待时长 = 从分配到首call的总时间间隔/线索数 (平均一个用户多久才被首call); 8min人数 = 通话时长>8min的用户数 (只要有一通电话>8min就算这个用户达标)

## Boundary

- 本文件是前端配置证据，不单独授权 SQL 编译、看板 Apply 或 Publish。
- 同名字段必须回到本业务域的 confirmed contract、权威 SQL 和 grain/range/join 证据后才能进入确定性编译。
- `incomplete` 快照不得进入 P3 design/apply 链路；`paused` 看板可用于历史反查，但默认不作为新设计目标。
