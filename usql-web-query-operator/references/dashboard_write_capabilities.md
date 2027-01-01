# P4A/P4B/P4C 看板写能力治理

P4A 只建立写能力证据和白名单，不把自然语言请求直接变成平台写入。P4B 管理既有对象的可补偿修改；P4C 管理只创建新资源且不自动删除的 Saga。机器注册表位于 `references/dashboard_write_capabilities.json`，Schema 位于相邻 JSON Schema 文件。

## 能力状态

| maturity | write_policy | 含义 |
|---|---|---|
| `verified` | `allowlisted` | 已有稳定 ID、真实写适配器、完整回读和测试，可由受控 Apply 使用 |
| `sandbox_verified` | `sandbox_only` | 真实沙箱已通过写入、漂移、回读和恢复，适配器只能由显式沙箱验证命令调用，不能进入生产 Apply |
| `partial` | `separate_confirmation` | 只验证了部分链路，必须走独立确认并如实记录未验证部分 |
| `observed` | `blocked` | Profile 能读取目标状态，但尚无经过验证的写接口 |
| `unverified` | `blocked` | 写请求、稳定身份或回读均未建立 |

默认策略始终是 `block_unverified`。一次沙箱探测不会自动修改或提升注册表。

通用 P4B `apply-dashboard-change` 仍只支持九类既有对象窄修改。`sync_existing_pivot_fields_from_same_model_source` 是独立注册的专用 draft 能力，仅可经 `sync-pivot-fields-draft` 和其独立 manifest/receipt 流程调用，不进入通用 ChangePlan Apply。透视表 `rebuild_pivot_unit_by_copy` 仍为 `sandbox_verified/sandbox_only`，不能进入生产 Apply。这不是开放式写权限：每类生产操作都受窄约束，必须绑定完整 Profile、精确 Hash、目标双读、写后回读、最终全量画像和恢复策略。

Registry 共 56 项，其中 46 项 `verified/allowlisted`、6 项 `blocked`、3 项 `sandbox_verified/sandbox_only`、1 项 `separate_confirmation`。比例字段配置和转化率分母调整目前只有沙箱证据，因此保持 sandbox-only。不得将沙箱证据自动提升为生产能力。`replace_pivot_measure_fields` 为 `unverified/blocked`，目前只有本地契约与测试证据。P4C 的十三项创建操作使用 `taitan_dashboard_build_v1`、`transaction_class=creation_saga` 和 `recovery_policy=creation_saga_no_auto_delete`。通用局部筛选器修改仅开放单个 `showName` 标签。泛化 `update_component_filter`、通用 P4B `bind_dataset`、模板克隆、移动文件夹和权限修改均阻断。既有草稿的 SQL 数据集无损切换通过独立专用能力 `rebind_dashboard_dataset_draft` 执行。详见 `references/dashboard_build_workflow.md` 与 `references/dashboard_dataset_rebind_workflow.md`。

`append_qingcheng_process_channel_tabs_draft` 经 Stage 5 独立审阅[沙箱 _06 证据](dashboard_qingcheng_process_channel_tabs_evidence_20261227.json)，已晋级为 `verified/allowlisted/full`。仅限[青橙过程数据渠道模块](dashboard_qingcheng_process_channel_tabs_workflow.md)的四张透视表、四页签布局和七个全局筛选器。六次正向写入和两次恢复均返回 HTTP 200，三类漂移探针均在写入前拦截，768 项合计全部一致，四项基线 Hash 精确复原。生产计划使用 `inspect-write-capabilities` 返回的当前注册表 Hash，草稿 Apply 仅允许三类已登记接口。创建资源保留，发布须独立确认并核验活动全量版本。

`rebuild_qingcheng_partner_filters_draft` 仅处理[青橙过程数据伙伴表](dashboard_partner_filters.md)已核对的四个旧筛选器。保留通用绑定限制，按固定看板、版本、组件、模型、原始配置和旧 ID 拒绝漂移。独立沙箱验证写入、取值、漂移拦截和恢复，生产发布单独核验全量活动版本。

`align_qingcheng_conversion_tabs_draft` 经人工核对[独立沙箱证据](dashboard_qingcheng_conversion_tabs_sandbox_evidence.json)后登记为 `verified/allowlisted/full`。仅限[青橙转化看板渠道四页签](dashboard_qingcheng_conversion_tabs.md)的草稿，依赖 `update_component_fields`、`update_tab_label` 和 `update_layout`。四张透视表默认收起，七个全局筛选器关联四表。沙箱六次写入、六次逆序补偿均返回 HTTP 200，漂移拦截和完整画像恢复通过。生产计划使用 `inspect-write-capabilities` 返回的当前注册表 Hash，发布另行确认。

`append_new_dataset_pivots_to_draft` 复用已有生产创建、计算列和草稿保存接口，仅允许给青橙已有草稿追加使用新数据集的行透视表。新模型只随新单元创建绑定，旧单元不可写。具体约束和验收见[草稿追加流程](dashboard_change_workflow.md#在已有青橙看板中追加使用新数据集的透视表)。

`sync_existing_pivot_fields_from_same_model_source` 仅允许一个既有透视表在 draft 中从同模型来源同步已审阅字段、公式引用及受限格式/组件样式。此为独立于通用 P4B `ChangePlan` 的专用能力：入口 `sync-pivot-fields-draft` 必须同时提供 `--confirm-production-write` 和目标清单的规范化 `--manifest-sha256`；执行前重新校验 capability registry、完整目标 Profile Hash、来源/目标单元投影 Hash 和（如涉及样式）来源/目标样式 Hash。写入前保存目标完整备份；写后完整回读并验证稳定 unit ID。失败时补偿恢复；新建公式不会自动删除，失败回执必须列出可能孤立的公式和人工清理要求。只写 draft，不提供发布参数；发布仍须走独立工作流和确认。

`rebind_period_and_date_dimensions_draft` 通过专用 `plan-period-date-rebind` / `apply-period-date-rebind` 执行。市场顾问部实测覆盖共享期次筛选器、透视表和折线图日期字段、三期筛选取值、完整画像及反向恢复。适配器仅写既有草稿，固定同一模型和 subject，保留其余组件、指标公式、布局及发布版本。此能力不扩大通用 P4B operation 白名单。

`configure_pivot_ratio_fields_draft` 通过 `plan-pivot-ratio-draft` / `apply-pivot-ratio-draft` 配置市场顾问部一张既有行透视表。它使用看板 subject 的已验证物理数值字段创建或复用固定比例公式，支持精确列 ID 的插入、移除引用、末尾排序，以及从既有百分比列继承的表头样式。验证覆盖真实沙箱写入、列顺序、三期取值及原 Profile 恢复。当前注册为 `sandbox_verified/sandbox_only`，生产 Apply 明确阻断；正式草稿支持需另行授权并取得独立验证证据。该操作保持其他透视表、筛选器、布局和已发布配置。计算列资源的创建必须按 subject/name/依赖回读，失败或沙箱恢复时列出保留的资源。

`change_draft_conversion_ratio_denominators` 通过 `plan-conversion-ratio-draft` / `apply-conversion-ratio-draft` 修改已验证的草稿转化率分母。修改前核实所有共享该公式的行透视表、同模型物理字段和发布版独立的公式引用。只允许把退后线索总量分母换为对应达标占比的分子，保留原转化分子、公式 ID、各占比以及零分母行为。保存前核对转化率和占比，保存后再次核对完整草稿和发布版。当前注册为 `sandbox_verified/sandbox_only`，生产 Apply 明确阻断。通用 `update_formula` 的约束保持原样。

`replace_pivot_measure_fields` 只接受稳定 component/unit/model 身份、完整且精确的前后有序指标 ID 列表，以及同模型既有正确单元中的完整字段模板。它仅允许新增与重排，不允许删除、重复、跨模型字段、公式/筛选/维度/格式联动；既有字段 payload 原样保留，异常时恢复完整原始 unit。上述行为当前仅由本地测试证明，不能用于正式看板或作为平台写入成功证据。

`append_market_outbound_2h_draft` 是独立窄范围正式草稿能力，只向已登记的市场顾问总体外呼表追加一个2h外呼比率。它复用既有写接口与恢复机制，并额外绑定精确看板、模型、subject、物理分子、三种既有分母、列位置和百分比样式；通用比例字段操作仍保持 sandbox-only。

`group_appended_pivots_in_tabs_draft` 仅对已有青橙草稿中同次追加的三张透视表做布局调整。核对原始单元、当前网格和原生选项卡参考，独立校验过滤结果并保留完整恢复能力。此入口不改变通用布局或 P4C 双插槽规则。详见[三页签容器](dashboard_change_workflow.md#将三张已追加的青橙透视表放入同一容器)。

`align_qingcheng_sec_columns_draft` 仅对青橙 SEC 看板 3180 的四个已登记单元按固定字段清单更新。核对成功抽取、隔离主题、公式依赖与字段顺序，限新增一个年级筛选器，保存后核验逐行结果与发布版本。通用字段替换、筛选器重绑、任意公式及发布均未开放。详见[SEC字段对齐](dashboard_change_workflow.md#青橙-sec-字段对齐)。

`append_market_channel_tabs_draft` 仅允许向运营侧看板的指定容器追加两张本地化透视表，核验原有筛选器的所有目标及实际取值。详见[分渠道页签流程](dashboard_change_workflow.md#运营侧分渠道转化的两个本地化页签)。

`group_sec_daily_advisor_supervisor_draft` 仅在青橙 SEC 逐日原位保留顾问表并创建一张同模型主管表，按日期、主管核对所有可加总字段与比率，保留其他组件。详见[逐日双页签](dashboard_change_workflow.md#青橙-sec-逐日双页签)。

`append_market_pace_rates_draft` 仅新增进量分析透视表的两列百分比。它复用已验证的物理字段比率和原位保存机制，按独立的原分配日结果核对。详见[进量分析流程](dashboard_change_workflow.md#运营侧原分配日透视表的外呼与双沟率)。

`append_market_outbound_stages_draft` 仅给 2054 外呼看板的三张透视表增加指定服务阶段比率。三张表共用公式，逐表核验，异常时按相反顺序恢复。详见[阶段比率流程](dashboard_change_workflow.md#2054-外呼过程看板服务阶段比率)。

`align_sec_process_display_draft` 只允许在青橙 SEC 草稿的八张指定透视表中设置数字精度和下载按钮，并按明确表头选取潜客过程三表的现有指标。禁止修改公式、权限、其他组件或发布。详见[SEC 展示调整](dashboard_change_workflow.md#青橙-sec-过程表和数字展示)。

<code>align_qingcheng_sec_call_metrics</code> 仅用于青橙 SEC 看板的两个既有通话计算列。固定草稿主题、公式 ID、三个使用方及全链路参照值，保留原有顺序及样式。需对比两期明细、合计及已发布版本，单独确认发布。详见[SEC 过程通话指标](dashboard_change_workflow.md#青橙-sec-过程通话指标)。

`update_qingcheng_ops_advisor_rate`、`align_qingcheng_sec_3791_call_rate` 和 `rename_qingcheng_order_rate_titles` 使用已有验证证据支持的公式、单元及草稿保存接口，按 [青橙出单率与 SEC 接通率专用流程](dashboard_qingcheng_rates_workflow.md) 绑定精确看板、模型、subject、公式和全部引用。前两项动态解析物理字段的有序依赖，第三项只写显示标签。新增事务具备完整只读 Plan、单板互斥、草稿全量回读及逆序补偿测试，以及独立发布和活动版本核验入口。此次登记的证据为复用的已验证接口、只读画像核对和离线测试，具体目标的在线 Apply 和 Publish 尚未执行。

## 青橙运营侧分课程透视表

`append_qingcheng_ops_course_pivot_draft` 经 Stage 5 审阅真实 Stage 4 Round 2/3 证据，晋级为 `verified/allowlisted/full`。仅允许专用适配器处理 `qingcheng`、`lvshuai01`、`dashboard_4019042032853901313`、模型 2460、草稿 subject 219969：切换既有接量人力公式，创建或精确复用两项课程公式，追加固定 18 列透视表，并同步四叶子各四处目标数组。通用 P4B 九类白名单与其余 37 项 capability 状态不变。

[脱敏证据](dashboard_qingcheng_ops_course_pivot_evidence_20261206.json) 保留两轮原件及 Plan/Receipt Hash。Round 2 覆盖两项公式真实创建、unit 请求 404 后接量公式恢复；Round 3 覆盖 7 条写入观测（4 条正向、3 条恢复）、5 项真实取值/筛选核验、零写入漂移拒绝及受保护基线 Hash 复原。两条筛选关系观测未记录 HTTP 状态，其成功依据为事务逐阶段精确回读；不补造 200 状态。

Plan、草稿 Apply 和 Publish 保持独立授权、精确 Hash、实时漂移检查和单次尝试；本次晋级不代表生产已 Apply 或发布。新增公式与已解绑 unit 不自动删除，回执列出孤立资源。沙箱命令始终 `registry_promoted=false`，不能自动晋级。入口及恢复约束见[专用流程](dashboard_qingcheng_course_pivot_workflow.md)。

## 既有看板 SQL 数据集切换

专用操作 `retire_qingcheng_ops_public_tabs_draft` 仅处理《青橙运营侧看板》两处已审阅的公域页签、内含透视表与共享范围。保留两侧容器和所有其余页签，按原始成员、字段、版本及权限核验，支持逆序恢复。操作只解除看板引用，不调用对象删除或发布接口。详见[操作范围](dashboard_dataset_rebind_workflow.md)和[沙箱验证](dashboard_qingcheng_ops_public_tabs_evidence_20261227.json)。

`rebind_dashboard_dataset_draft` 经审阅 2026-12-06 真实沙箱正反向实证晋级为 `verified/allowlisted/full`，仅允许通过专用 `plan-dataset-rebind`、`verify-dataset-rebind-sandbox` 和 `apply-dataset-rebind` 执行，不扩大通用 P4B 九类白名单，通用 `bind_dataset` 继续阻断。切换流程严格校对被引用的全部物理列兼容性、拓扑序迁移自定义指标（等价复用、冲突阻断）、无损重映射组件五类字段组/公式定义/条件格式/局部筛选器、受影响全局筛选器关系及 `dashboardHtmlJson` 局部筛选 `filterConfigList`，写后核验完整画像、无关对象不变量、全组件实时 `/value/unit` 与正式版基线隔离，失败时按逆序补偿恢复并保留新建计算列。详见[数据集切换流程](dashboard_dataset_rebind_workflow.md)与[脱敏证据](dashboard_dataset_rebind_evidence_20261206.json)。

<code>align_qingcheng_sec_process_period</code> 仅调整 SEC 潜客过程三表的接通率分母并将三个局部期次合成一个公共期次，固定核对三条关联、两期数据、其余字段和发布版隔离。参见[共享期次流程](dashboard_change_workflow.md#青橙-sec-过程三表共享期次)。

## 离线检查

```powershell
D:\anaconda3\python.exe scripts\read_dashboard.py inspect-write-capabilities
```

该命令验证 Registry Schema、Registry Hash、operation 唯一性、allowlist 约束以及所有代码/测试证据的 SHA-256，不启动浏览器。

## 沙箱手工抓证据

只有用户明确指定测试看板、确认允许测试写入且浏览器可见时，才运行：

```powershell
D:\anaconda3\python.exe scripts\read_dashboard.py capture-write-evidence `
  --operation update_layout `
  --sandbox-dashboard-id dashboard_123 `
  --expected-dashboard-name "P4A测试沙箱" `
  --domain market_consultant `
  --confirm-sandbox-write `
  --headed
```

命令先读取完整 draft Profile，再给出有限时间执行一个人工动作，记录非 GET 请求的 host、URL path、payload 大小和字段路径，不保存 payload 值。结束后再次读取 Profile，并生成带 Hash 的 `DashboardWriteProbe`。

安全边界：

- 只允许已登记的草稿候选操作。
- dashboard ID 必须为 `dashboard_*`，实时名称必须与 `--expected-dashboard-name` 完全一致并包含 P4A/测试/沙箱标记，且当前身份必须有明确编辑权限。
- `publish_dashboard`、`update_permissions`、创建/移动看板和删除操作不能使用该命令。
- 捕获窗口内主动阻断 publish、delete、permission 和 auth 写请求。
- Probe 只保存到 runtime，不进入业务 Skill 知识库。
- Probe 成功只代表“获得候选接口证据”，不代表接口已验证，也不会改变 Apply allowlist。

## 自动可逆适配器验证

已建立候选接口和稳定目标后，使用独立 manifest 运行正式适配器：

```powershell
D:\anaconda3\python.exe scripts\read_dashboard.py verify-sandbox-write-adapters `
  --target-manifest C:\runtime\sandbox-adapter-manifest.json `
  --sandbox-dashboard-id dashboard_123 `
  --expected-dashboard-name "P4A测试沙箱" `
  --domain market_consultant `
  --confirm-sandbox-write
```

命令先按固定顺序逐项执行单动作写入、目标态回读、恢复前漂移校验、目标字段恢复和恢复回读；随后再执行九操作连续 Apply、逆序恢复，最后重新生成完整 DashboardProfile，并要求最终 Profile Hash 与 manifest 基线完全一致。2026-07-20 的青橙 P4C 沙箱验证覆盖九项操作，verification SHA-256 为 `ccc9bbccc7d6cad3d26ecfae93c1691ddc19256d2a274fcb8db68d26b3762231`，最终 Profile Hash 精确恢复为 `64856e0fdd685f9c8ffe1027c5fc8985dd2d87c3e82fa97e063a9d0d046f750e`。原始验证 bundle 留在 runtime；仓库只保留不含 payload 值的脱敏证据摘要。

当前 P4B 适配器边界：

- 布局：生产只允许已有稳定 node 的 `x/y/w/h`，同容器/Tab 且不得引入越界或新碰撞；不创建、删除或跨容器移动。
- 组件字段：生产只允许已有 unit 中一个稳定 field ID 的 `showName`/`display_name` 更新，不增删/排序字段，不变更业务字段名、公式、筛选器绑定或数据集。
- 局部筛选器标签：只允许稳定 `unit_id + field_id` 对应 `unitFilterList.showName`；条件、值、增删和绑定仍走 blocked 的泛化 `update_component_filter`。
- 组件标题：只允许一个稳定组件的非空标题；数据组件同时保持 schema `componentName` 与 unit `unitName` 一致，部分写失败必须补偿恢复。
- 公共筛选器标题：只允许稳定 `relation_id + filter_id + field_id` 的叶子 `unitName`；字段、目标组件、值和默认项不随标题修改。
- Tab 标签：只允许稳定 `component_id + slot_key + slot_id` 的一个非空标签；插槽增删、排序、成员、容器配置和样式均不开放。
- 公式：生产只允许已有、组件内、非共享公式的表达式更新，依赖必须不变；不创建、删除或扩大影响组件。
- 公共筛选器动态默认项：稳定 `relation_id + filter_id + field_id`，权威动态字段精确回读；恢复时允许平台重新派生 `filterValue/preFilter*`，最终完整 Profile 仍必须回到基线。
- 主题：P4B 对既有看板只允许根 `#RRGGBB` 背景色；既有组件 style identity、完整调色板和组件级样式仍未开放。P4C 的新组件样式是独立 capability，只接受高级证据中固定的 Page/Pivot/Text/SingleTabs 投影，不能反向扩大 P4B。

## 能力晋级条件

一个 operation 从 `blocked` 或 `sandbox_only` 晋级到 `allowlisted` 前必须同时具备：

1. 明确的稳定目标 ID 与域/看板边界。
2. 至少一次真实沙箱请求证据和前后 Profile。
3. 请求 Schema、payload 最小化和敏感字段检查。
4. 写前即时回读与漂移检查。
5. 写后完整回读，可证明目标状态精确一致。
6. 幂等或明确的补偿/恢复方案；多操作必须验证正向顺序、反向恢复顺序和完整 Profile Hash 复原。
7. 正向、反向、漂移、跨域和错误 payload 测试。
8. 接入共享 Profile/DesignSpec/Diff/ChangePlan 和生产 ApplyReceipt；若 operation 属于明确独立工作流，Registry 必须绑定唯一专用 adapter、typed manifest 的精确 Hash 与独立确认，并要求完整 Profile、目标回读、补偿策略和专属 Receipt。沙箱命令本身不能作为生产入口。
9. 更新 Registry evidence SHA、重新计算 Registry Hash，并通过完整 Text2SQL stack。

Chrome 插件只用于需要现有登录态的人工动作、页面观察和视觉确认。正式自动 Apply 必须回到 operator 的已验证适配器。

## P4C 取证与晋级差异

P4C 创建不能用 P4B 的逆序恢复假装事务。使用 `capture-dashboard-build-evidence` 取得文件夹级创建请求或明确沙箱看板内的单 operation 证据，再用 `verify-sandbox-dashboard-build` 离线验证脱敏 manifest。创建过程中产生的新 dashboard、formula、unit 或 relation 在失败后保留，由 `DashboardBuildReceipt` 列入 `orphaned_resources` 和 `manual_cleanup_required`；operator 禁止自动 delete。

2026-07-18 的基础生产晋级证据保存在 `references/dashboard_build_evidence_20260718.json`，聚合证据 SHA-256 为 `7eaf0c07395f8271c30da9dd04d3b1de78c2714583a4a2725e4d34f4bd422e3c`，覆盖最初八项 operation。高级证据保存在 `references/dashboard_build_advanced_evidence_20260718.json`，SHA-256 为 `bd245dc59c78d7f628a7add3242bdd9e403e303411012597b058a2b3b77644e3`，增加五项 production capability，并用最终真实草稿证明 11 个指标实例全部重命名、2 个创建时局部筛选器、2 个全局筛选器/8 条目标边、双插槽内 2 个透视表、受限富文本、页面/透视表/Tab 样式、7 个 `value/unit` shape 和 2 个明确筛选断言。基础与高级证据的合并 manifest 已由 `verify-sandbox-dashboard-build` 通过 13/13 完整性校验，manifest/verification 文件 SHA-256 分别为 `56119e70b4c31a3750ebb6398731c9ea0cc35cd85ba2409cd6c436598526028e` 和 `3cfe7c85ee22b9a68ef7a0f4cab5be91ba88086bba77f920a7fafba3c4690ceb`。最终 Receipt 为成功态、0 orphan、未发布。Registry 的代码、测试、证据和自身 Hash 仍由 `inspect-write-capabilities` 每次执行时重新校验。

创建 capability 晋级还必须证明：

1. 新资源由 build ID 和逻辑 ID 稳定定位，exact match 可幂等复用，冲突状态停止。
2. 新 unit 的 dataset binding 和 local filter 只能作为同一创建请求的一部分；不得放宽既有 `bind_dataset`、`update_component_filter`。
3. `card/u_pivot/u_bar/u_pie`、subject 级计算列、公共筛选器关系、dashboardHtml、全量指标别名、Page/Pivot/Text/SingleTabs 样式、双插槽关系和富文本均有真实请求证据、完整 Profile/取值回读、故障注入和不可变代码/测试/evidence Hash。
4. `apply-dashboard-build` 的生产 adapter registry 明确提供实现，且所有所需 operation 同时为 `verified/allowlisted`。
5. 发布继续使用 `separate_publish`，不得包含在创建 Apply 中。


## 青橙顾问破蛋率专用维护

`update_qingcheng_shared_advisor_rate` 由独立 `plan-qingcheng-advisor-rate`、`apply-qingcheng-advisor-rate` 和 `publish-qingcheng-advisor-rate` 三阶段处理。仅绑定已登记青橙转化看板、2460、同一草稿subject、既有破蛋率公式及全部共享透视表。固定公式使用顾问账号键和正营收账号键去重；非负营收由业务确认，退费另列，负营收诊断触发空值并阻止验收。依赖列表必须与公式变量首次出现顺序一致，不能排序或按集合重建。保留所有表格DTO、schema、其他公式、样式、筛选和排序。每一阶段保留精确Hash、完整画像、身份、锁和单次尝试回执；草稿失败且无第三状态时恢复原配置。发布需独立 `--confirm-publish` 及成功ApplyReceipt Hash，发布后读取真正线上单元的公式和数据；不把草稿回读当线上证明。缺少正式版本ID接口时保留fully_verified=false，同时独立记录功能回读。

`capture-write-evidence` 可选 `--formula-probe-plan` 与 `--formula-probe-plan-sha256` 执行一次受控沙箱事务。只允许本次成功BuildPlan/Receipt证明在隔离subject新建的公式，绑定完整Profile和物理字段，写入候选、读取值、恢复原公式并核对全量画像。可按Hash中立刷新同次创建的单元；不得测试继承的正式公式，不得创建、发布、删除或改权限，也不会自动提升生产白名单。发现第三状态停止恢复并保留回执。探测原始值仅存runtime，只有经过单独审阅的脱敏证据进入能力注册。

发布成功但后置回读中断时，`verify-qingcheng-advisor-rate` 只读恢复验证，必须已有成功发布确认；不会重发发布请求。
