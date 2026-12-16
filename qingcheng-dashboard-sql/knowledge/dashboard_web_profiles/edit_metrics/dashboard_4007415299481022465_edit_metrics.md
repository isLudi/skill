# SEC线索析出及转化结果 编辑器组件与字段快照

> 来源：Taitan 看板编辑页只读 API。该快照用于组件、数据集、字段、公式和筛选器反查；未经业务契约确认，不把同名字段自动视为可编译指标。

## Snapshot

- dashboard_id: `dashboard_4007415299481022465`
- dashboard_name: `SEC线索析出及转化结果`
- domain: `qingcheng`
- captured_at: `2026-12-10 17:17:11`
- menu_status: `active`
- completeness: `complete`
- binding_validation: `complete`
- profile_sha256: `d447098e56cf28cb7f66e8b2e596e81dd7723f65dff5630ba17f5d0771d77e5c`
- loaded_url: `https://udata.baijia.com/taitan/?dashboardId=dashboard_4007415299481022465&htmlId=html_4204743216502714369`
- loaded_html_id: `html_4204743216502714369`
- config_html_id: `html_4204743252010201089`
- runtime_json: `..\runtime\usql-web-query-operator\qingcheng-profile-sync-20261210\dashboard_4007415299481022465_edit_profile.json`
- pivot_units / configured_fields / measures / custom_formulas: `3` / `59` / `40` / `17`

## P3 binding gate

| expected pivots | validated pivots | dataset refs | selected field refs | formula refs | component filter refs | errors |
|---:|---:|---:|---:|---:|---:|---:|
| 3 | 3 | 3 | 99 | 40 | 11 | 0 |

## Datasets

| model_id | model_name | subject_ids | data unit count |
|---|---|---|---:|
| `3180` | TMK线索转移明细 | 220027 | 3 |

## Components and layout

| title | component_id | unit_id | type | container / tab | layout | hidden / locked |
|---|---|---|---|---|---|---|
| 渠道线索析出及转化 | `node_0cdde77f54a706` | `unit_4156893687733006336` | u_pivot |  /  | x=0, y=76, w=20, h=40 | False / False |
| 容器组件 | `node_dockcviv8fo1` | `` | Page |  /  |  | False / False |
|  | `node_ocllzw8twf1` | `` | RootContentNew |  /  |  | False / False |
|  | `node_ocml27f2x72` | `unit_4007415323975757825` | u_material |  /  | x=0, y=0, w=20, h=4 | False / False |
| 文本框 | `node_ocml965uuw1` | `unit_4007415323975757834` | u_text |  /  | x=0, y=4, w=20, h=7 | False / False |
| 顾问-天级 | `node_ocms2tu9rm1` | `unit_4007416489719218176` | u_pivot |  /  | x=0, y=11, w=20, h=37 | False / False |
| 顾问-期次 | `node_ocmsoflms92` | `unit_4029376967326695427` | u_pivot |  /  | x=0, y=48, w=20, h=28 | False / False |

## Pivot units

### 顾问-天级

- unit_id: `unit_4007416489719218176`
- model: `3180` / TMK线索转移明细
- dimensions: TMK顾问 / `tmk_consultant_name`; 小组 / `xiaozu`
- measures: 线索量 / `v_lead`; 析出数 / `transfer_lead_count`; 析出率 / `线索析出率`; 接通率; 通时(min) / `call_duration`; 通次 / `zong_call_ci`; 外呼频次; 成交人头数 / `deal_lead_count`; 成交人头率; 成交订单数 / `deal_order_count`; 订单转化率; 营收 / `deal_amount`; 退费 / `refund_amount`; 净产出 / `net_amount`; 后转单效; 全量单效
- component: `node_ocms2tu9rm1` / `PivotTable`

### 顾问-期次

- unit_id: `unit_4029376967326695427`
- model: `3180` / TMK线索转移明细
- dimensions: 期次 / `qici`; 小组 / `xiaozu`; TMK顾问 / `tmk_consultant_name`
- measures: 线索量 / `v_lead`; 析出数 / `transfer_lead_count`; 析出率 / `线索析出率`; 接通率; 通时(min) / `call_duration`; 通次 / `zong_call_ci`; 外呼频次; 成交人头数 / `deal_lead_count`; 成交人头率; 成交订单数 / `deal_order_count`; 订单转化率; 营收 / `deal_amount`; 退费 / `refund_amount`; 净产出 / `net_amount`; 后转单效; 全量单效
- component: `node_ocmsoflms92` / `PivotTable`

### 渠道线索析出及转化

- unit_id: `unit_4156893687733006336`
- model: `3180` / TMK线索转移明细
- dimensions: 一级渠道 / `channel_map_1`; 二级渠道 / `channel_map_2`; 年级 / `lead_grade`
- measures: 线索量 / `v_lead`; 析出数 / `lead_count`; 析出率 / `线索析出率`; 营收 / `deal_amount`; 退费 / `refund_amount`; 净产出 / `net_amount`; 全量单效; 后转单效
- component: `node_0cdde77f54a706` / `PivotTable`

## Measures and formulas

| show_name | business_name / field_id | group / role | formula | unit / format | dependencies | units |
|---|---|---|---|---|---|---|
| 全量单效 | 全量单效<br>`customized_1051182318489505792` | measure / custom_measure | sum(${net_amount}) / nullif(sum(${v_lead}),0) |  | [{"paramId": "9180129541187589", "orgParamType": 1, "needBoundaryValue": false}, {"paramId": "9270340098484224", "orgParamType": 1, "needBoundaryValue": false}] | 顾问-天级, 顾问-期次, 渠道线索析出及转化 |
| 净产出 | net_amount<br>`9180129541187589` | measure / measure | sum(9180129541187589) |  | [] | 顾问-天级, 顾问-期次, 渠道线索析出及转化 |
| 后转单效 | 后转单效<br>`customized_1051182318598557696` | measure / custom_measure | ifnull(sum(${net_amount}) / sum(${transfer_lead_count}), 0) |  | [{"paramId": "9180129541187589", "orgParamType": 1, "needBoundaryValue": false}, {"paramId": "9270340098484225", "orgParamType": 1, "needBoundaryValue": false}] | 顾问-天级, 顾问-期次, 渠道线索析出及转化 |
| 外呼频次 | 外呼频次<br>`customized_1051182318703415297` | measure / custom_measure | sum(${zong_call_ci}) / nullif(sum(${v_lead}),0) |  | [{"paramId": "9270340098484228", "orgParamType": 1, "needBoundaryValue": false}, {"paramId": "9270340098484224", "orgParamType": 1, "needBoundaryValue": false}] | 顾问-天级, 顾问-期次 |
| 成交人头数 | deal_lead_count<br>`9226395758585856` | measure / measure | sum(9226395758585856) |  | [] | 顾问-天级, 顾问-期次 |
| 成交人头率 | 成交人头率<br>`customized_1051182318812467201` | measure / custom_measure | ifnull(sum(${deal_lead_count}) / sum(${v_lead}), 0) |  | [{"paramId": "9226395758585856", "orgParamType": 1, "needBoundaryValue": false}, {"paramId": "9270340098484224", "orgParamType": 1, "needBoundaryValue": false}] | 顾问-天级, 顾问-期次 |
| 成交订单数 | deal_order_count<br>`9270340098484230` | measure / measure | sum(9270340098484230) |  | [] | 顾问-天级, 顾问-期次 |
| 接通率 | 接通率<br>`customized_1051182318917324800` | measure / custom_measure | ifnull(sum(${is_connected_lead}) / sum(${v_lead}), 0) |  | [{"paramId": "9270340098484226", "orgParamType": 1, "needBoundaryValue": false}, {"paramId": "9270340098484224", "orgParamType": 1, "needBoundaryValue": false}] | 顾问-天级, 顾问-期次 |
| 析出数 | lead_count<br>`9180129541187586` | measure / measure | sum(9180129541187586) |  | [] | 渠道线索析出及转化 |
| 析出数 | transfer_lead_count<br>`9270340098484225` | measure / measure | sum(9270340098484225) |  | [] | 顾问-天级, 顾问-期次 |
| 析出率 | 线索析出率<br>`customized_1051182319022182401` | measure / custom_measure | ifnull(sum(${transfer_lead_count}) / sum(${v_lead}), 0) |  | [{"paramId": "9270340098484225", "orgParamType": 1, "needBoundaryValue": false}, {"paramId": "9270340098484224", "orgParamType": 1, "needBoundaryValue": false}] | 顾问-天级, 顾问-期次, 渠道线索析出及转化 |
| 线索量 | v_lead<br>`9270340098484224` | measure / measure | sum(9270340098484224) |  | [] | 顾问-天级, 顾问-期次, 渠道线索析出及转化 |
| 营收 | deal_amount<br>`9180129541187587` | measure / measure | sum(9180129541187587) |  | [] | 顾问-天级, 顾问-期次, 渠道线索析出及转化 |
| 订单转化率 | 订单转化率<br>`customized_1051182319127040000` | measure / custom_measure | ifnull(sum(${deal_order_count}) / sum(${v_lead}), 0) |  | [{"paramId": "9270340098484230", "orgParamType": 1, "needBoundaryValue": false}, {"paramId": "9270340098484224", "orgParamType": 1, "needBoundaryValue": false}] | 顾问-天级, 顾问-期次 |
| 退费 | refund_amount<br>`9180129541187588` | measure / measure | sum(9180129541187588) |  | [] | 顾问-天级, 顾问-期次, 渠道线索析出及转化 |
| 通时(min) | call_duration<br>`9270340098484227` | measure / measure | sum(9270340098484227) |  | [] | 顾问-天级, 顾问-期次 |
| 通次 | zong_call_ci<br>`9270340098484228` | measure / measure | sum(9270340098484228) |  | [] | 顾问-天级, 顾问-期次 |

## Filters

### Public filters

| filter_id | relation_id | field_id | show_name | condition / default | linked units |
|---|---|---|---|---|---|
|  |  |  |  |  |  |

### Component filters

| unit_id | node_type | field_id / filter_unit_id | business_name | condition / relation | filter_type |
|---|---|---|---|---|---|
| `unit_4007416489719218176` | leaf | `548794` | assign_day |  | ["detailFilter"] |
| `unit_4007416489719218176` | leaf | `557980` | xiaozu | in | ["detailFilter"] |
| `unit_4007416489719218176` | leaf | `548795` | tmk_consultant_name | in | ["detailFilter"] |
| `unit_4029376967326695427` | leaf | `548793` | qici | in | ["detailFilter"] |
| `unit_4029376967326695427` | leaf | `557980` | xiaozu | in | ["detailFilter"] |
| `unit_4029376967326695427` | leaf | `548795` | tmk_consultant_name | in | ["detailFilter"] |
| `unit_4156893687733006336` | leaf | `548793` | qici | in | ["detailFilter"] |
| `unit_4156893687733006336` | leaf | `557980` | xiaozu | in | ["detailFilter"] |
| `unit_4156893687733006336` | leaf | `548796` | lead_grade | in | ["detailFilter"] |
| `unit_4156893687733006336` | leaf | `558019` | channel_map_1 | in | ["detailFilter"] |
| `unit_4156893687733006336` | leaf | `558020` | channel_map_2 | in | ["detailFilter"] |

## Text units

- `unit_4007415323975757834` (dashboard_html.richTextFormat.textBoxConfig.textContent): 1.最新数据来自两小时前；点击表头指标单元格可进行升降序选择；点击表头维度单元格可进行展开收起选择 / 2.指标说明：首次承接日期 = 转移线索后正常线索首次承接日
- `unit_4007415323975757834` (dashboard_html.richTextFormat.textBoxConfig.tempTextContent): 1.最新数据来自两小时前；点击表头指标单元格可进行升降序选择；点击表头维度单元格可进行展开收起选择；最细筛选节点为顾问 / 2.指标说明：首次承接 = 从分配到首call的总时间间隔/线索数 (平均一个用户多久才被首call); 8min人数 = 通话时长>8min的用户数 (只要有一通电话>8min就算这个用户达标)

## Boundary

- 本文件是前端配置证据，不单独授权 SQL 编译、看板 Apply 或 Publish。
- 同名字段必须回到本业务域的 confirmed contract、权威 SQL 和 grain/range/join 证据后才能进入确定性编译。
- `incomplete` 快照不得进入 P3 design/apply 链路；`paused` 看板可用于历史反查，但默认不作为新设计目标。
