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

## 2026-12-06 真实沙箱实证

[脱敏证据](dashboard_dataset_rebind_evidence_20261206.json) 记录了青橙归因沙箱看板 `dashboard_4198763863865757697`（`过程数据报表-青橙_归因沙箱`）由 `2064`（`subject 220106`）切换至 `3760`（`青橙-过程数据_归因3A沙箱_20261206`，`key=3746`，`subject 220107`）再逆序恢复的全流程：

- **Plan**：`plan_sha256=9aeadcab55d3ee2284fd393ec819364492470f0974bc68363a02a7c506f413a9`（0 次写入）。
- **写入观测**：共 38 次 HTTP 200 请求（`model/selected` 1 次、`model/customized/column/saveAndUpdate` 20 次、`config/update/unit` 正向 6 次 + 恢复 6 次、`config/update/public/relation/unit` 正向 1 次 + 恢复 1 次、`config/save/dashboardHtml` 正向 1 次 + 恢复 2 次）。
- **取值核验**：全部 6 张重绑透视表执行无筛选 + `qici=20260925期` 共 12 项实时 `/value/unit` 查询，12/12 返回 `data_ready` 且列数完整（26–27 列）。
- **漂移与恢复**：过期基线探针 `live_read_vs_stale_in_memory_baseline` 零写入拒绝；逆序恢复后完整编辑态画像精确复原至基线 Hash `3143f2ee9d6db44de3951217d26a7b1c66dafa6f6b7e63baaeb234332f2e6296`；新建的 20 条计算列保留在目标 `subject 220107`，`automatic_delete_attempted=false`、`published=false`、`registry_promoted=false`。
