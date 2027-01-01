# 既有看板 SQL 数据集切换（Draft）

本专用能力为 `rebind_dashboard_dataset_draft`，用于在不丢失组件排版、样式、条件格式、计算列公式、全局筛选器与局部筛选器配置的前提下，将已登记域（`market_consultant` / `qingcheng`）或明确命名沙箱中既有草稿看板的 SQL 数据集（`modelType=2`）切换至目标 SQL 数据集。

通用 P4B `apply-dashboard-change` 的九类白名单及泛化 `bind_dataset` 均保持不变；数据集切换只能通过本专用三阶段命令及独立 Plan/Receipt 门禁执行，且只写草稿，不提供发布参数。

## 三阶段入口

1. `plan-dataset-rebind`（零写入）：
   - 读取实时草稿配置、全部目标数据组件、公共筛选关系、源 `subject` 字段树和计算列定义，并通过只读 `model/list` 与 `model/subject/detail` 校验目标 SQL 数据集身份及物理列目录。
   - 仅校验目标组件、其局部筛选器、受影响公共筛选器及传递依赖计算列实际引用的物理列：所有被引用物理列必须在目标数据集中存在且维度/指标类型兼容（未被引用的历史冗余列不阻断）。
   - 生成规范化 `DashboardDatasetRebindPlan` 和 `plan_sha256`，不调用任何写接口。
2. `verify-dataset-rebind-sandbox`（仅明确命名的沙箱）：
   - 要求 `--confirm-sandbox-write` 且看板名称包含 `P4A/sandbox/test/沙箱/测试` 标记。
   - 执行全量备份、零写入过期基线漂移拒绝校验、完整正向切换（`model/selected` → `model/subject/paramList` 类型复核 → 拓扑序计算列迁移 → 逐组件无损重绑 → 受影响全局筛选器重绑 → `dashboardHtmlJson` 局部筛选器 `filterConfigList` 同步）、完整编辑态画像回读、全组件实时 `/value/unit` 取数验证，再按逆序补偿恢复至基线并核验完整 Profile Hash 复原。
   - 始终输出 `registry_promoted=false`、`published=false`、`automatic_delete_attempted=false`；新建计算列保留并记录于 `retained_resources`。
3. `apply-dataset-rebind`（草稿写入，永不发布）：
   - 启动浏览器前即强制校验 `dashboard_write_capabilities.json` 中 `rebind_dashboard_dataset_draft` 为 `verified/allowlisted/full` 且绑定唯一适配器，并校验精确 `--plan-sha256` 及对应确认标志（`--sandbox` 配 `--confirm-sandbox-write`；正式草稿配 `--confirm-production-write` 及域注册校验）。
   - 持单看板互斥锁与单次尝试标记，执行前实时重算 Plan 要求零漂移，写前保存全量 `DashboardFullConfigBackup`，每步写前双读、写后精确回读，完成后验证完整编辑态画像、无关对象不变量、全组件实时 `/value/unit` 及正式版基线隔离。
   - 任一步骤失败时按逆序（schema → 全局筛选器 → 数据组件）仅从已观测精确状态补偿恢复，遇第三状态即停并如实列出 `retained_resources` / `orphaned_resources`，严禁自动删除。

## 无损映射范围

- **计算列**：按依赖图拓扑序迁移目标组件传递引用的全部自定义指标（`CUSTOMIZED_MEASURE`），保留原公式正文、`dependencyIndicators` 顺序与字符串 `paramId` 传输；目标 `subject` 已有完全等价同名公式时直接复用，表达式或依赖不一致时直接阻断。
- **数据组件（`u_pivot` / `card` / `u_bar` / `u_pie` / `u_line`）**：更新 `dashboardModel`（`applicationModelId`、`subjectId`）、`modelId`、`modelName`，并重映射全部五类字段组（`unitDimensionList`、`unitColumnDimensionList`、`unitMeasureList`、`unitAideMeasureList`、`unitFilterList`）、`uniqueKeyWithTimeStamp` 前缀、递归 `format.definition` 内 `functionParams[].label` 以及 `format.conditionFormat` 阈值规则 `paramId`，同时执行残余旧 ID 递归清零门禁。
- **全局筛选器（`public_filter_relation`）**：同步更新每个受影响叶子的 `relationUnit` 与 `format` 内 `filterUnitParamList`（全量切换原地更新，部分组件切换自动拆分保留未切换组件条目）及 `unitConfig.unitDimensionList`；清理 `preFilter*` 运行态键并在开启动态默认项时清空 `filterValue`。
- **草稿 Schema（`dashboardHtmlJson`）**：同步更新目标组件节点 `props.settings.filterConfigList` 内的 `fieldId` 与 `uniqueKeyWithTimeStamp`，严格保持布局坐标、Tab 插槽、主题、文本及无关组件不变。

## 青橙运营侧看板的班课归因切换

仅当明确要求为《青橙运营侧看板》切换班课归因、使用渠道大类和渠道时，在同一专用入口的 selection 中指定 `rebind_profile` 为 `qingcheng_ops_class_attribution`。本次明确移除公域、按信息流下的抖音私信筛选，因此将 `channel_tab_policy` 设为 `remove_public_and_filter_douyin_by_channel`。保持原有能力、Hash、草稿确认、写前备份和恢复要求。该选项只接受青橙域、看板 `dashboard_4019042032853901313`、登记所有者、完整一组原始透视表、实时源 subject 和以下固定组合。

| 原模型 | 目标模型 | 目标目录 key | 目标维度 | 共享范围 |
|---|---|---|---|---|
| 青橙-过程数据 2064 | 普通线索过程数据_班课归因 3764 | 3750 | channel_map_1、channel_map_2 | 期次、小组、年级、学部由各 9 表改为各 8 表 |
| 转化数据 2460 | 普通线索转化数据_班课归因 3761 | 3747 | channel_map_1、channel_map_2 | 期次、小组、年级、大组由各 10 表改为各 9 表 |

沿用已成功的 2460 → 3761 回执，先完成转化侧保留表格的局部控件，再单独移除两处公域页签，按最新完整草稿为 2064 → 3764 的八张保留表重新生成计划。选择完整的 `target_unit_ids`、`target_model_id`、`target_model_list_key` 和本组一个有效的 `qici` 公共筛选取值。逐表使用所属组的期次控件验证实际列 ID、列名、顺序和期次。每组四个控件的两份目标数组、字段来源及模型绑定必须一致。

只允许 2460 的维度 `channel_1`（408280）转至 3761 的 `channel_map_1`（717733）。必须复核源和目标的名称、ID、类型及公式依赖，其他物理列仍须同名。同步三张表的两个维度表头、分课程转化数据下拉框的可见标签、嵌套筛选树和按字段 ID 保存的列宽。保留显示状态、全选设置、配色和原有公式。两处抖音私信按 `channel_map_1=信息流` 与 `channel_map_2=抖音私信` 同时命中，继续与交互式小组取交集。私域、APP 的固定条件不变。无筛选和期次读数只能证明对应请求，固定渠道须另按原保存条件传入 `filterList` 复核。此配置不开放通用改名映射、改筛选条件、跨看板重绑或发布。

### 独立取值对象与组合关系

原生下拉控件有自己的维度配置，组合关系另存模型、subject 和有序子控件 ID。仅更新透视表和页面里的字段会使下拉候选值仍引用旧维度。上述专用配置还会检查原控件在页面与表格中的唯一性、字段类型、可见状态、固定选择、关系及目标列表。按审阅后的配置为目标模型分配取值控件和 AND 组，逐个回读，随后同步父表与页面的 `filterUnitId` 和 `parentFilterId`，清除旧的候选缓存。组合对象可能使用 `unit_` 前缀，须回读真实 `unitType`、模型和子对象列表。保存后逐个调用 `value/filter` 校验候选项，失败时按原事务逆序恢复，不删除已分配的资源。

转化侧早先已成功切换且取值对象仍在引用旧字段时，可在原 selection 加 `complete_native_controls`，提供 runtime 相对路径 `plan`、`receipt` 和相应 `plan_sha256`、`receipt_sha256`。只接受相同看板、原始 2460 到 3761 切换、成功未发布回执、完整草稿 Hash 与发布基线一致的情形。重新生成并审阅该阶段计划，按新 Hash 应用。仅修改保留的私域、APP、抖音私信和分课程表的本地控件，不重复切换模型、创建计算列或修改公共筛选。后续验证同时使用切换回执和控件回执。

2026-12-27 的[沙箱验证记录](dashboard_qingcheng_ops_native_filters_evidence_20261227.json)包含原始编号解析失败和后续独立复核。仅在用户明确授权指定未发布沙箱后，通过 `plan-dataset-rebind --sandbox` 与 `verify-dataset-rebind-sandbox --confirm-sandbox-write` 进行限定验证。取证仅证明该场景的请求、读取、漂移拒绝和恢复行为，不改变写权限。通用筛选条件修改仍然阻断。

### 两处公域页签与共享关联

仅在用户明确要求时进入独立操作 `retire_qingcheng_ops_public_tabs_draft`。使用 `plan-dataset-rebind` 与 `apply-dataset-rebind` 的专用分支，selection 限 `rebind_profile=qingcheng_ops_public_tabs`、青橙域、登记的看板 ID、名称和所有者。Apply 独立校验该专用能力、精确 Plan Hash、确认标志、实时草稿和全量发布基线，不能用通用调整标签或布局的权限代替。

仅移除分渠道过程数据的 `hqd2` 和分渠道转化数据的 `b8fr`，以及每个公共筛选器两份配置中的四处目标引用。保留原容器、其余页签顺序、样式和指标。验证 17 张表、68 个关联及实际期次和抖音筛选结果。失败时从可证明的当前状态恢复原页面、原关联与完整画像。不得物理删除对象或随草稿发布。[沙箱实证](dashboard_qingcheng_ops_public_tabs_evidence_20261227.json)只证明试验中的正向、反向写入和取值，不能替代正式操作的授权。

公域页签沙箱记录中的 `tested_adapter_sha256` 对应当时的脚本，和当前注册表绑定的 `ops_channel_tabs.py` 源码 Hash 不同。该记录只覆盖沙箱中的单个容器和共享筛选器。当前双容器流程按本地测试与实际执行前的基线核对判断，不将历史沙箱结果当作当前脚本的线上验收。

## 2026-12-06 真实沙箱实证

[脱敏证据](dashboard_dataset_rebind_evidence_20261206.json) 记录了青橙归因沙箱看板 `dashboard_4198763863865757697`（`过程数据报表-青橙_归因沙箱`）由 `2064`（`subject 220106`）切换至 `3760`（`青橙-过程数据_归因3A沙箱_20261206`，`key=3746`，`subject 220107`）再逆序恢复的全流程：

- **Plan**：`plan_sha256=9aeadcab55d3ee2284fd393ec819364492470f0974bc68363a02a7c506f413a9`（0 次写入）。
- **写入观测**：共 38 次 HTTP 200 请求（`model/selected` 1 次、`model/customized/column/saveAndUpdate` 20 次、`config/update/unit` 正向 6 次 + 恢复 6 次、`config/update/public/relation/unit` 正向 1 次 + 恢复 1 次、`config/save/dashboardHtml` 正向 1 次 + 恢复 2 次）。
- **取值核验**：全部 6 张重绑透视表执行无筛选 + `qici=20260925期` 共 12 项实时 `/value/unit` 查询，12/12 返回 `data_ready` 且列数完整（26–27 列）。
- **漂移与恢复**：过期基线探针 `live_read_vs_stale_in_memory_baseline` 零写入拒绝；逆序恢复后完整编辑态画像精确复原至基线 Hash `3143f2ee9d6db44de3951217d26a7b1c66dafa6f6b7e63baaeb234332f2e6296`；新建的 20 条计算列保留在目标 `subject 220107`，`automatic_delete_attempted=false`、`published=false`、`registry_promoted=false`。
