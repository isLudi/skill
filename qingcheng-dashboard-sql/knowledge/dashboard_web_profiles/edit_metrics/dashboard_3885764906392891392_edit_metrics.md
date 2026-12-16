# 转化数据看板 编辑器组件与字段快照

> 来源：Taitan 看板编辑页只读 API。该快照用于组件、数据集、字段、公式和筛选器反查；未经业务契约确认，不把同名字段自动视为可编译指标。

## Snapshot

- dashboard_id: `dashboard_3885764906392891392`
- dashboard_name: `转化数据看板`
- domain: `qingcheng`
- captured_at: `2026-12-06 14:19:31`
- active_published_version: `version_4198760105691889664`
- menu_status: `active`
- completeness: `complete`
- binding_validation: `complete`
- profile_sha256: `81940d5e7cd1d38d7518aca49a8e69f9543bf92b82379e1f37b6e3d4cdd20aef`
- loaded_url: `https://udata.baijia.com/taitan/?dashboardId=dashboard_3885764906392891392&htmlId=html_4198766142450556929`
- loaded_html_id: `html_4198766142450556929`
- config_html_id: `html_4198766193877864449`
- runtime_json: `..\runtime\usql-web-query-operator\qingcheng-profile-sync-20261206\dashboard_3885764906392891392_edit_profile.json`
- pivot_units / configured_fields / measures / custom_formulas: `10` / `266` / `235` / `132`

## P3 binding gate

| expected pivots | validated pivots | dataset refs | selected field refs | formula refs | component filter refs | errors |
|---:|---:|---:|---:|---:|---:|---:|
| 11 | 11 | 11 | 511 | 235 | 11 | 0 |

## Datasets

| model_id | model_name | subject_ids | data unit count |
|---|---|---|---:|
| `2460` | 转化数据 | 220105 | 11 |

## Components and layout

| title | component_id | unit_id | type | container / tab | layout | hidden / locked |
|---|---|---|---|---|---|---|
| 容器组件 | `node_dockcviv8fo1` | `` | Page |  /  |  | False / False |
|  | `node_ocllzw8twf1` | `` | RootContentNew |  /  |  | False / False |
| 标题图 | `node_ocmoqwto591` | `unit_3885765321595432960` | u_material |  /  | x=0, y=0, w=20, h=4 | False / False |
| 部门-总 | `node_ocmoqwto595` | `unit_3885799917415424001` | u_pivot |  / 758s | x=0, y=0, w=10, h=6 | False / False |
| 渠道-总 | `node_ocmoqwto596` | `unit_3885802565373767680` | u_pivot |  / e8at | x=0, y=0, w=10, h=6 | False / False |
|  | `node_ocmoqwto597` | `` | SingleTabs |  /  | x=0, y=22, w=20, h=32 | False / False |
| 一级渠道-年级 | `node_ocmoqwto59b` | `unit_3885804389298036736` | u_pivot |  / e8at | x=0, y=0, w=10, h=10 | False / False |
| 一级渠道-主管 | `node_ocmoqwto59c` | `unit_3885807778524864512` | u_pivot |  / 758s | x=0, y=0, w=10, h=10 | False / False |
| 一级渠道-年级_副本_副本 | `node_ocmoqwto59d` | `unit_3885809281027678208` | u_pivot |  / e8at | x=0, y=0, w=10, h=11 | False / False |
| 一级渠道 | `node_ocmoqwto59e` | `` | SingleTabs |  /  | x=0, y=54, w=20, h=51 | False / False |
| 二级渠道-年级 | `node_ocmoqwto59h` | `unit_3885812440113995776` | u_pivot |  / 758s | x=0, y=0, w=10, h=11 | False / False |
| 二级渠道-主管 | `node_ocmoqwto59i` | `unit_3885812858531909632` | u_pivot |  / a5io | x=0, y=0, w=10, h=11 | False / False |
| 伙伴数据 | `node_ocmoqwto59j` | `unit_3885813531449008129` | u_pivot |  /  | x=0, y=143, w=20, h=54 | False / False |
| 二级渠道 | `node_ocmoqwto59l` | `` | SingleTabs |  /  | x=0, y=105, w=20, h=38 | False / False |
| 指标卡组 | `node_ocmoqwto59p` | `unit_3885824427184324609` | card |  /  | x=0, y=11, w=20, h=11 | False / False |
| 全局筛选器 | `node_ocmoqwto59q` | `public_filter_relation_3885825940437295104` | public_filter_relation |  /  | x=0, y=4, w=20, h=7 | False / False |
| 渠道-大组 | `node_ocmpl68wj33` | `unit_3916477914471084040` | u_pivot |  / h15o | x=0, y=0, w=10, h=5 | False / False |
| APP渠道 | `node_ocmwinlb532` | `unit_4169552851811827723` | u_pivot |  / jj2x | x=0, y=0, w=10, h=11 | False / False |

## Pivot units

### 渠道-总

- unit_id: `unit_3885802565373767680`
- model: `2460` / 转化数据
- dimensions: 渠道 / `channel_1`
- measures: 线索量 / `v_lead`; 当期人头转化数 / `p_pay_user`; 当期人头转化率; 综合人头转化数 / `pay_user`; 综合人头转化率; 当期订单转化数 / `p_pay_sub`; 当期订单转化率; 综合订单转化数 / `pay_sub`; 综合订单转化率; 当期单效; 综合单效; 当期营收 / `p_income`; 往期营收; 综合营收 / `income`; 退费人数 / `refund_user`; 退费金额 / `refund`; 退费率; 净产出 / `promit`; 人效; 联报率; 客单价; 破蛋率; 平均成交周期(天)
- component: `node_ocmoqwto596` / `PivotTable`

### 部门-总

- unit_id: `unit_3885799917415424001`
- model: `2460` / 转化数据
- dimensions: 部门 / `dept_2`
- measures: 线索量 / `v_lead`; 当期人头转化数 / `p_pay_user`; 当期人头转化率; 综合人头转化数 / `pay_user`; 综合人头转化率; 当期订单转化数 / `p_pay_sub`; 当期订单转化率; 综合订单转化数 / `pay_sub`; 综合订单转化率; 当期单效; 综合单效; 当期营收 / `p_income`; 往期营收; 综合营收 / `income`; 退费人数 / `refund_user`; 退费金额 / `refund`; 退费率; 净产出 / `promit`; 人效; 联报率; 客单价; 破蛋率; 平均成交周期(天)
- component: `node_ocmoqwto595` / `PivotTable`

### 渠道-大组

- unit_id: `unit_3916477914471084040`
- model: `2460` / 转化数据
- dimensions: 大组 / `dazu`
- measures: 线索量 / `v_lead`; 当期人头转化数 / `p_pay_user`; 当期人头转化率; 综合人头转化数 / `pay_user`; 综合人头转化率; 当期订单转化数 / `p_pay_sub`; 当期订单转化率; 综合订单转化数 / `pay_sub`; 综合订单转化率; 当期单效; 综合单效; 当期营收 / `p_income`; 往期营收; 综合营收 / `income`; 退费人数 / `refund_user`; 退费金额 / `refund`; 退费率; 净产出 / `promit`; 人效; 联报率; 客单价; 破蛋率; 平均成交周期(天)
- component: `node_ocmpl68wj33` / `PivotTable`

### 一级渠道-年级

- unit_id: `unit_3885804389298036736`
- model: `2460` / 转化数据
- dimensions: 一级渠道 / `channel_1`; 年级 / `grade_1`
- measures: 线索量 / `v_lead`; 当期人头转化数 / `p_pay_user`; 当期人头转化率; 综合人头转化数 / `pay_user`; 综合人头转化率; 当期订单转化数 / `p_pay_sub`; 当期订单转化率; 综合订单转化数 / `pay_sub`; 综合订单转化率; 当期单效; 综合单效; 当期营收 / `p_income`; 往期营收; 综合营收 / `income`; 退费人数 / `refund_user`; 退费金额 / `refund`; 退费率; 净产出 / `promit`; 人效; 联报率; 客单价; 破蛋率; 平均成交周期(天)
- component: `node_ocmoqwto59b` / `PivotTable`

### 一级渠道-主管

- unit_id: `unit_3885807778524864512`
- model: `2460` / 转化数据
- dimensions: 一级渠道 / `channel_1`; 主管 / `xiaozu`
- measures: 线索量 / `v_lead`; 当期人头转化数 / `p_pay_user`; 当期人头转化率; 综合人头转化数 / `pay_user`; 综合人头转化率; 当期订单转化数 / `p_pay_sub`; 当期订单转化率; 综合订单转化数 / `pay_sub`; 综合订单转化率; 当期单效; 综合单效; 当期营收 / `p_income`; 往期营收; 综合营收 / `income`; 退费人数 / `refund_user`; 退费金额 / `refund`; 退费率; 净产出 / `promit`; 人效; 联报率; 客单价; 破蛋率; 平均成交周期(天)
- component: `node_ocmoqwto59c` / `PivotTable`

### 一级渠道-年级_副本_副本

- unit_id: `unit_3885809281027678208`
- model: `2460` / 转化数据
- dimensions: 二级渠道 / `channel_map_2`; 部门 / `dept_2`; channel_map_2
- measures: 线索量 / `v_lead`; 当期人头转化数 / `p_pay_user`; 当期人头转化率; 综合人头转化数 / `pay_user`; 综合人头转化率; 当期订单转化数 / `p_pay_sub`; 当期订单转化率; 综合订单转化数 / `pay_sub`; 综合订单转化率; 当期单效; 综合单效; 当期营收 / `p_income`; 往期营收; 综合营收 / `income`; 退费人数 / `refund_user`; 退费金额 / `refund`; 退费率; 净产出 / `promit`; 人效; 联报率; 客单价; 破蛋率; 平均成交周期(天)
- component: `node_ocmoqwto59d` / `PivotTable`

### 二级渠道-年级

- unit_id: `unit_3885812440113995776`
- model: `2460` / 转化数据
- dimensions: 二级渠道 / `channel_map_2`; 年级 / `grade_1`; channel_map_2
- measures: 线索量 / `v_lead`; 当期人头转化数 / `p_pay_user`; 当期人头转化率; 综合人头转化数 / `pay_user`; 综合人头转化率; 当期订单转化数 / `p_pay_sub`; 当期订单转化率; 综合订单转化数 / `pay_sub`; 综合订单转化率; 当期单效; 综合单效; 当期营收 / `p_income`; 往期营收; 综合营收 / `income`; 退费人数 / `refund_user`; 退费金额 / `refund`; 退费率; 净产出 / `promit`; 人效; 联报率; 客单价; 破蛋率; 平均成交周期(天)
- component: `node_ocmoqwto59h` / `PivotTable`

### 二级渠道-主管

- unit_id: `unit_3885812858531909632`
- model: `2460` / 转化数据
- dimensions: 二级渠道 / `channel_map_2`; 主管 / `xiaozu`; channel_map_2
- measures: 线索量 / `v_lead`; 当期人头转化数 / `p_pay_user`; 当期人头转化率; 综合人头转化数 / `pay_user`; 综合人头转化率; 当期订单转化数 / `p_pay_sub`; 当期订单转化率; 综合订单转化数 / `pay_sub`; 综合订单转化率; 当期单效; 综合单效; 当期营收 / `p_income`; 往期营收; 综合营收 / `income`; 退费人数 / `refund_user`; 退费金额 / `refund`; 退费率; 净产出 / `promit`; 人效; 联报率; 客单价; 破蛋率; 平均成交周期(天)
- component: `node_ocmoqwto59i` / `PivotTable`

### APP渠道

- unit_id: `unit_4169552851811827723`
- model: `2460` / 转化数据
- dimensions: 二级渠道 / `channel_map_2`; 部门 / `dept_2`; 分配规则 / `rule_name`; channel_map_2; rule_name; dept_2
- measures: 线索量 / `v_lead`; 当期人头转化数 / `p_pay_user`; 当期人头转化率; 综合人头转化数 / `pay_user`; 综合人头转化率; 当期订单转化数 / `p_pay_sub`; 当期订单转化率; 综合订单转化数 / `pay_sub`; 综合订单转化率; 当期单效; 综合单效; 当期营收 / `p_income`; 往期营收; 综合营收 / `income`; 退费人数 / `refund_user`; 退费金额 / `refund`; 退费率; 净产出 / `promit`; 人效; 联报率; 客单价; 破蛋率; 平均成交周期(天)
- component: `node_ocmwinlb532` / `PivotTable`

### 伙伴数据

- unit_id: `unit_3885813531449008129`
- model: `2460` / 转化数据
- dimensions: 伙伴 / `employee_email_name`; 小组 / `xiaozu`; 渠道 / `channel_map_2`; 年级 / `grade_1`; grade_1; channel_map_2; xiaozu; employee_email_name; rule_name
- measures: 线索量 / `v_lead`; 当期人头转化数 / `p_pay_user`; 当期人头转化率; 综合人头转化数 / `pay_user`; 综合人头转化率; 当期订单转化数 / `p_pay_sub`; 当期订单转化率; 综合订单转化数 / `pay_sub`; 综合订单转化率; 当期单效; 综合单效; 当期营收 / `p_income`; 往期营收; 综合营收 / `income`; 退费人数 / `refund_user`; 退费金额 / `refund`; 退费率; 净产出 / `promit`; 人效; 联报率; 客单价; 平均成交周期(天)
- component: `node_ocmoqwto59j` / `PivotTable`

## Configured field meanings

| show_name | business_name / field_id | role / group | formula | description | dependencies | pivot_units |
|---|---|---|---|---|---|---|
| 人效 | 人效<br>`customized_1049690030455848960` | custom_measure / measure | ifnull(sum(${promit})/${接量人力},0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052039"}, {"needBoundaryValue": false, "orgParamType": 4, "paramId": "customized_1049690030363574272"}] | 渠道-总, 部门-总, 渠道-大组, 一级渠道-年级, 一级渠道-主管, 一级渠道-年级_副本_副本, 二级渠道-年级, 二级渠道-主管, APP渠道, 伙伴数据 |
| 客单价 | 客单价<br>`customized_1049690030644592641` | custom_measure / measure | ifnull(sum(${promit})/sum(${pay_user}),0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052039"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052033"}] | 渠道-总, 部门-总, 渠道-大组, 一级渠道-年级, 一级渠道-主管, 一级渠道-年级_副本_副本, 二级渠道-年级, 二级渠道-主管, APP渠道, 伙伴数据 |
| 平均成交周期(天) | 平均成交周期(天)<br>`customized_1049690030741061632` | custom_measure / measure | ifnull(sum(${sc})/sum(${pay_user}),0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052043"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052033"}] | 渠道-总, 部门-总, 渠道-大组, 一级渠道-年级, 一级渠道-主管, 一级渠道-年级_副本_副本, 二级渠道-年级, 二级渠道-主管, APP渠道, 伙伴数据 |
| 当期人头转化率 | 当期人头转化率<br>`customized_1049690030837530625` | custom_measure / measure | ifnull(sum(${p_pay_user})/sum(${v_lead}),0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052034"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052032"}] | 渠道-总, 部门-总, 渠道-大组, 一级渠道-年级, 一级渠道-主管, 一级渠道-年级_副本_副本, 二级渠道-年级, 二级渠道-主管, APP渠道, 伙伴数据 |
| 当期单效 | 当期单效<br>`customized_1049690030933999616` | custom_measure / measure | ifnull(sum(${p_income})/sum(${v_lead}),0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052040"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052032"}] | 渠道-总, 部门-总, 渠道-大组, 一级渠道-年级, 一级渠道-主管, 一级渠道-年级_副本_副本, 二级渠道-年级, 二级渠道-主管, APP渠道, 伙伴数据 |
| 当期订单转化率 | 当期订单转化率<br>`customized_1049690031026274304` | custom_measure / measure | ifnull(sum(${p_pay_sub})/sum(${v_lead}),0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052036"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052032"}] | 渠道-总, 部门-总, 渠道-大组, 一级渠道-年级, 一级渠道-主管, 一级渠道-年级_副本_副本, 二级渠道-年级, 二级渠道-主管, APP渠道, 伙伴数据 |
| 往期营收 | 往期营收<br>`customized_1049690031122743297` | custom_measure / measure | sum(${income})-sum(${p_income}) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052037"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052040"}] | 渠道-总, 部门-总, 渠道-大组, 一级渠道-年级, 一级渠道-主管, 一级渠道-年级_副本_副本, 二级渠道-年级, 二级渠道-主管, APP渠道, 伙伴数据 |
| 破蛋率 | 破蛋率<br>`customized_1049690031219212288` | custom_measure / measure | if(sum(${advisor_negative_income_rows})>0,null,ifnull(1.0*count(DISTINCT ${advisor_positive_revenue_key})/nullif(count(DISTINCT ${advisor_identity_key}),0),0)) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "9853622645581824"}, {"needBoundaryValue": false, "orgParamType": 2, "paramId": "664154"}, {"needBoundaryValue": false, "orgParamType": 2, "paramId": "664153"}] | 渠道-总, 部门-总, 渠道-大组, 一级渠道-年级, 一级渠道-主管, 一级渠道-年级_副本_副本, 二级渠道-年级, 二级渠道-主管, APP渠道 |
| 综合人头转化率 | 综合人头转化率<br>`customized_1049690031315681281` | custom_measure / measure | ifnull(sum(${pay_user})/sum(${v_lead}),0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052033"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052032"}] | 渠道-总, 部门-总, 渠道-大组, 一级渠道-年级, 一级渠道-主管, 一级渠道-年级_副本_副本, 二级渠道-年级, 二级渠道-主管, APP渠道, 伙伴数据 |
| 综合单效 | 综合单效<br>`customized_1049690031407955969` | custom_measure / measure | ifnull(sum(${promit})/sum(${v_lead}),0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052039"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052032"}] | 渠道-总, 部门-总, 渠道-大组, 一级渠道-年级, 一级渠道-主管, 一级渠道-年级_副本_副本, 二级渠道-年级, 二级渠道-主管, APP渠道, 伙伴数据 |
| 综合订单转化率 | 综合订单转化率<br>`customized_1049690031500230657` | custom_measure / measure | ifnull(sum(${pay_sub})/sum(${v_lead}),0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052035"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052032"}] | 渠道-总, 部门-总, 渠道-大组, 一级渠道-年级, 一级渠道-主管, 一级渠道-年级_副本_副本, 二级渠道-年级, 二级渠道-主管, APP渠道, 伙伴数据 |
| 联报率 | 联报率<br>`customized_1049690031596699648` | custom_measure / measure | ifnull(sum(${pay_sub})/sum(${pay_user}),0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052035"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052033"}] | 渠道-总, 部门-总, 渠道-大组, 一级渠道-年级, 一级渠道-主管, 一级渠道-年级_副本_副本, 二级渠道-年级, 二级渠道-主管, APP渠道, 伙伴数据 |
| 退费率 | 退费率<br>`customized_1049690031785443329` | custom_measure / measure | ifnull(sum(${refund})/sum(${income}),0) |  | [{"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052038"}, {"needBoundaryValue": false, "orgParamType": 1, "paramId": "8626071195052037"}] | 渠道-总, 部门-总, 渠道-大组, 一级渠道-年级, 一级渠道-主管, 一级渠道-年级_副本_副本, 二级渠道-年级, 二级渠道-主管, APP渠道, 伙伴数据 |
| channel_map_2 | channel_map_2<br>`374753` | dimension / filter |  |  | [] | 一级渠道-年级_副本_副本, 二级渠道-年级, 二级渠道-主管, APP渠道, 伙伴数据 |
| dept_2 | dept_2<br>`408282` | dimension / filter |  |  | [] | APP渠道 |
| employee_email_name | employee_email_name<br>`408278` | dimension / filter |  |  | [] | 伙伴数据 |
| grade_1 | grade_1<br>`408277` | dimension / filter |  |  | [] | 伙伴数据 |
| rule_name | rule_name<br>`657857` | dimension / filter |  |  | [] | APP渠道, 伙伴数据 |
| xiaozu | xiaozu<br>`388420` | dimension / filter |  |  | [] | 伙伴数据 |
| 一级渠道 | channel_1<br>`408280` | dimension / row_dimension |  |  | [] | 一级渠道-年级, 一级渠道-主管 |
| 主管 | xiaozu<br>`388420` | dimension / row_dimension |  |  | [] | 一级渠道-主管, 二级渠道-主管 |
| 二级渠道 | channel_map_2<br>`374753` | dimension / row_dimension |  |  | [] | 一级渠道-年级_副本_副本, 二级渠道-年级, 二级渠道-主管, APP渠道 |
| 伙伴 | employee_email_name<br>`408278` | dimension / row_dimension |  |  | [] | 伙伴数据 |
| 分配规则 | rule_name<br>`657857` | dimension / row_dimension |  |  | [] | APP渠道 |
| 大组 | dazu<br>`439812` | dimension / row_dimension |  |  | [] | 渠道-大组 |
| 小组 | xiaozu<br>`388420` | dimension / row_dimension |  |  | [] | 伙伴数据 |
| 年级 | grade_1<br>`408277` | dimension / row_dimension |  |  | [] | 一级渠道-年级, 二级渠道-年级, 伙伴数据 |
| 渠道 | channel_map_2<br>`374753` | dimension / row_dimension |  |  | [] | 伙伴数据 |
| 渠道 | channel_1<br>`408280` | dimension / row_dimension |  |  | [] | 渠道-总 |
| 部门 | dept_2<br>`408282` | dimension / row_dimension |  |  | [] | 部门-总, 一级渠道-年级_副本_副本, APP渠道 |
| 净产出 | promit<br>`8626071195052039` | measure / measure | sum(8626071195052039) |  | [] | 渠道-总, 部门-总, 渠道-大组, 一级渠道-年级, 一级渠道-主管, 一级渠道-年级_副本_副本, 二级渠道-年级, 二级渠道-主管, APP渠道, 伙伴数据 |
| 当期人头转化数 | p_pay_user<br>`8626071195052034` | measure / measure | sum(8626071195052034) |  | [] | 渠道-总, 部门-总, 渠道-大组, 一级渠道-年级, 一级渠道-主管, 一级渠道-年级_副本_副本, 二级渠道-年级, 二级渠道-主管, APP渠道, 伙伴数据 |
| 当期营收 | p_income<br>`8626071195052040` | measure / measure | sum(8626071195052040) |  | [] | 渠道-总, 部门-总, 渠道-大组, 一级渠道-年级, 一级渠道-主管, 一级渠道-年级_副本_副本, 二级渠道-年级, 二级渠道-主管, APP渠道, 伙伴数据 |
| 当期订单转化数 | p_pay_sub<br>`8626071195052036` | measure / measure | sum(8626071195052036) |  | [] | 渠道-总, 部门-总, 渠道-大组, 一级渠道-年级, 一级渠道-主管, 一级渠道-年级_副本_副本, 二级渠道-年级, 二级渠道-主管, APP渠道, 伙伴数据 |
| 线索量 | v_lead<br>`8626071195052032` | measure / measure | sum(8626071195052032) |  | [] | 渠道-总, 部门-总, 渠道-大组, 一级渠道-年级, 一级渠道-主管, 一级渠道-年级_副本_副本, 二级渠道-年级, 二级渠道-主管, APP渠道, 伙伴数据 |
| 综合人头转化数 | pay_user<br>`8626071195052033` | measure / measure | sum(8626071195052033) |  | [] | 渠道-总, 部门-总, 渠道-大组, 一级渠道-年级, 一级渠道-主管, 一级渠道-年级_副本_副本, 二级渠道-年级, 二级渠道-主管, APP渠道, 伙伴数据 |
| 综合营收 | income<br>`8626071195052037` | measure / measure | sum(8626071195052037) |  | [] | 渠道-总, 部门-总, 渠道-大组, 一级渠道-年级, 一级渠道-主管, 一级渠道-年级_副本_副本, 二级渠道-年级, 二级渠道-主管, APP渠道, 伙伴数据 |
| 综合订单转化数 | pay_sub<br>`8626071195052035` | measure / measure | sum(8626071195052035) |  | [] | 渠道-总, 部门-总, 渠道-大组, 一级渠道-年级, 一级渠道-主管, 一级渠道-年级_副本_副本, 二级渠道-年级, 二级渠道-主管, APP渠道, 伙伴数据 |
| 退费人数 | refund_user<br>`8626071195052041` | measure / measure | sum(8626071195052041) |  | [] | 渠道-总, 部门-总, 渠道-大组, 一级渠道-年级, 一级渠道-主管, 一级渠道-年级_副本_副本, 二级渠道-年级, 二级渠道-主管, APP渠道, 伙伴数据 |
| 退费金额 | refund<br>`8626071195052038` | measure / measure | sum(8626071195052038) |  | [] | 渠道-总, 部门-总, 渠道-大组, 一级渠道-年级, 一级渠道-主管, 一级渠道-年级_副本_副本, 二级渠道-年级, 二级渠道-主管, APP渠道, 伙伴数据 |

### Dataset-level shared dependency formulas (2460)

| formula_name | draft_field_id | formula | dependencies | consumed_via |
|---|---|---|---|---|
| 接量人力 | `customized_1049690030363574272` | `count(DISTINCT ${receiving_advisor_period_key})` | `[{"needBoundaryValue": false, "orgParamType": 2, "paramId": "694539"}]` | `人效` (`ifnull(sum(${promit})/${接量人力},0)`) |

## Filters

### Public filters

| filter_id | relation_id | field_id | show_name | condition / default | linked units |
|---|---|---|---|---|---|
| `public_filter_3885825940437295106` | `public_filter_relation_3885825940437295104` | `408276` | qici | in / 1 | 11 |
| `public_filter_3893071470464278529` | `public_filter_relation_3885825940437295104` | `408280` | channel_1 | in /  | 11 |
| `public_filter_3893071470464278531` | `public_filter_relation_3885825940437295104` | `408277` | grade_1 | in /  | 11 |
| `public_filter_3893072013679071233` | `public_filter_relation_3885825940437295104` | `408282` | dept_2 | in /  | 11 |
| `public_filter_3893393842294693889` | `public_filter_relation_3885825940437295104` | `439812` | dazu | in /  | 11 |
| `public_filter_4169555764388241410` | `public_filter_relation_3885825940437295104` | `657857` | rule_name | in /  | 11 |

### Component filters

| unit_id | node_type | field_id / filter_unit_id | business_name | condition / relation | filter_type |
|---|---|---|---|---|---|
| `unit_3885809281027678208` | leaf | `374753` | channel_map_2 | in | ["detailFilter"] |
| `unit_3885812440113995776` | leaf | `374753` | channel_map_2 | in | ["detailFilter"] |
| `unit_3885812858531909632` | leaf | `374753` | channel_map_2 | in | ["detailFilter"] |
| `unit_3885813531449008129` | leaf | `408277` | grade_1 | in | ["detailFilter"] |
| `unit_3885813531449008129` | leaf | `374753` | channel_map_2 | in | ["detailFilter"] |
| `unit_3885813531449008129` | leaf | `388420` | xiaozu | in | ["detailFilter"] |
| `unit_3885813531449008129` | leaf | `408278` | employee_email_name | in | ["detailFilter"] |
| `unit_3885813531449008129` | leaf | `657857` | rule_name | in | ["detailFilter"] |
| `unit_4169552851811827723` | leaf | `374753` | channel_map_2 | in | ["detailFilter"] |
| `unit_4169552851811827723` | leaf | `657857` | rule_name | in | ["detailFilter"] |
| `unit_4169552851811827723` | leaf | `408282` | dept_2 | in | ["detailFilter"] |

## Text units

- 无文字组件内容。

## Boundary

- 本文件是前端配置证据，不单独授权 SQL 编译、看板 Apply 或 Publish。
- 同名字段必须回到本业务域的 confirmed contract、权威 SQL 和 grain/range/join 证据后才能进入确定性编译。
- `incomplete` 快照不得进入 P3 design/apply 链路；`paused` 看板可用于历史反查，但默认不作为新设计目标。
