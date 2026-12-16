# 青橙运营侧分课程透视表与接量人力

本专用能力为 `append_qingcheng_ops_course_pivot_draft`，Stage 5 审阅真实 Stage 4 Round 2/3 证据后晋级为 `verified/allowlisted/full`。生产适配器仅处理下列固定范围；每次 Apply、Publish 仍须独立授权及精确 Hash 门禁。Stage 3B 离线测试不作为真实写入证据，沙箱命令不自动晋级注册表。通用 P4B 九类操作白名单不变。

## 固定范围与阶段

生产目标固定为 `qingcheng`、`lvshuai01`、`dashboard_4019042032853901313`（青橙运营侧看板）、模型 2460、草稿 subject 219969、公共筛选关系 `public_filter_relation_4019550535730110464`、基准表 `unit_4026286046721392643`。全部物理字段 ID 和计算列 ID 都按字符串传输；尤其不得将 `9928018101037056` 至 `9928018101037062` 转为 JavaScript 数值。

1. `plan-qingcheng-course-pivot` 严格只读，双读完整草稿画像并核对唯一全量线上版本。确认 40 个物理字段的 ID/类型、草稿与线上语义一致且 subject/公式隔离、9 张旧表消费者、4 叶子原有目标列表，以及底部 `y=161` 和同名组件不存在。输出 `QingchengOpsCoursePivotPlan` 和排除自身 Hash 字段的规范化 `plan_sha256`。
2. `apply-qingcheng-course-pivot` 要求精确 Plan Hash、生产草稿确认及专属 `verified/allowlisted/full` capability。使用持久单次尝试记录、看板锁和不可覆盖的完整备份；写前实时重算 Plan 必须零漂移。命令只写草稿。
3. `publish-qingcheng-course-pivot` 要求独立发布确认、版本说明、同一 Plan 和成功 Apply 回执的精确 Hash。双读草稿并锁定当前编辑器加载的 `htmlId`，确认原线上版本未漂移，只发出一次发布请求。随后定位唯一新全量版本，完整回读公式、18 列透视表、公共筛选目标和线上真实值。不确定的发布结果不得自动重试。

Apply 的事务顺序为：将共享「接量人力」改为 `count(DISTINCT ${receiving_advisor_period_key})`，精确创建或复用「班课退费率」「一对一客单价」，经 `config/update/unit` 在原 subject 创建原生 `u_pivot`，在顶层 `RootContentNew` 底部追加 `x=0,w=20,h=36` 节点，再向四个叶子的目标数组末尾追加新 unit。每个叶子同步 `relationUnit.dashboardUnitList`、`relationUnit.filterUnitParamList[0].unitIdList`、`format.dashboardUnitList`，以及存在时的 `format.filterUnitParamList[0].unitIdList`；本次真实沙箱四处均存在，全部精确回读并恢复。人效共享公式名和定义保持原样，只有新表实例显示为「综合人效」。所有无关节点、Tab、页面设置、筛选默认值及旧表配置均保留。

新表固定为 4 个行维度、14 个指标，无列维度和局部筛选器。依次展示期次、一级渠道、二级渠道、年级，以及班课营收、班课退费、班课净收、班课退费率、一对一营收、一对一退费、一对一报名人数、一对一客单价、总营收、总退费、总净收、退费率、综合人效、综合单效。依赖顺序、别名和数值格式均须精确回读。

真实取值检查完整分页，拒绝空结果、重复行、未知分页状态及非数值单元格。无筛选及四个公共筛选器各检查一次；检查班课净收、班课退费率和一对一净收客单价，并核对新旧表六项共享指标的服务端合计。行维度一致时还要求逐行一致。各筛选条件通过包含该维度的既有基准表验证，不以请求成功代替生效证明。Plan 中验证值来自真实基准表，运行工件留在 runtime；脱敏证据只保留 Hash、计数和校验结论。

`/value/filter` 用于读取精确叶子的可选值；优先由包含筛选维度的基准表逐行见证，无法直接见证时才结合候选值和共享合计变化核验。`value/unit` 分页 `totalData` 及共享合计比较采用绝对容差 `1e-6`：允许 `1e-9` 级浮点微抖动，`0.01` 的偏差仍阻断；字段、行粒度和分页完整性检查保持严格。

## Stage 4 真实实证

原件位于私有 runtime 的 `qingcheng-course-pivot/stage4_2b_direct_02/sandbox-evidence.json` 与 `stage4_2b_direct_03/sandbox-evidence.json`，[仓库脱敏摘要](dashboard_qingcheng_ops_course_pivot_evidence_20261206.json) 绑定原件文件 SHA-256、内嵌证据 Hash 及对应 Plan/Receipt Hash。

两轮均绑定未发布的 `dashboard_4198547732085280769`（`青橙分课程P4C沙箱_Stage4_20261206_01`）、独立 subject 220080、基准表 `unit_4198549966575570945` 和四叶子关系 `public_filter_relation_4198565369704026113`。subject 与生产 219969 隔离。

- Round 2：真实更新接量人力并新建 `customized_1049642556193136640`（班课退费率）与 `customized_1049642572902981632`（一对一客单价），三次公式请求均 200；随后 `config/save/unit` 返回真实 404，自动恢复原接量公式。受保护 Hash 恢复为 `3d9f2fc0206d64d2d739538c154e3e40c8be1d86cddf27e2e0daef15f6deea10`；两项新公式保留，未知结果的 unit 也列入孤立资源。此轮 `ok=false`，只证明真实公式创建与故障补偿。
- Round 3：`ok=true`，复用上述两项公式，经 `config/update/unit` 创建 `unit_4198573086854287361` 并挂载到底部、关联全部筛选目标。7 条写入观测为 4 条正向和 3 条恢复；5 条已记录 HTTP 状态的请求均为 200，两条筛选关系观测未记录 HTTP 状态，由精确阶段回读证明。完整编辑态画像通过；5 项取值核验如下。

| case | 行数 | 算术及六项共享合计 | 筛选见证 |
|---|---:|---|---|
| `unfiltered` | 346 | 通过 | 不适用，原件为 `false` |
| `qici` | 15 | 通过 | 通过 |
| `xiaozu` | 13 | 通过 | 通过 |
| `grade_1` | 3 | 通过 | 通过 |
| `dazu` | 218 | 通过 | 通过 |

Round 3 的 `same_grain_rows_equal` 五项均为 `null`，不能宣称逐行同粒度一致。漂移探针 `live_read_vs_stale_in_memory_baseline` 被拒绝，`write_calls=0`。逆序恢复公共筛选关系、dashboardHtml、接量公式后，`baseline_sha256 == restored_protected_sha256 == 0562baa475b734a1948031abda922bc6e599fca2f65d2777aeccda8d4cea7ff9`，`restored_profile_sha256 == 485e54ce72c5dc22a1ffe95cfb565f143ecf4dd1ee6542354ab0c28452689e7c`。已解绑的新 unit 保留为孤立资源；两轮均未发布、未自动删除、未自动晋级。

## 沙箱实测入口

以下示例供取得独立沙箱写入授权后运行；Stage 5 仅在本地审阅原件，不重跑远端。将状态文件和运行目录替换为当前账号的专用 runtime 路径。每次使用新的输出路径；bootstrap 名称须唯一。

```powershell
& 'D:\anaconda3\python.exe' usql-web-query-operator/scripts/read_dashboard.py verify-qingcheng-course-pivot-sandbox `
  --domain qingcheng --headed --confirm-sandbox-write `
  --bootstrap-in-folder-id menu_dashboard_3733927286941265921 `
  --bootstrap-dashboard-name '青橙分课程P4C沙箱_Stage4_20261206_01' `
  --state-path 'C:\runtime\qingcheng-course-pivot\owner-state.json' `
  --artifacts-dir 'C:\runtime\qingcheng-course-pivot\stage4_01' `
  --output 'C:\runtime\qingcheng-course-pivot\stage4_01\sandbox-evidence.json'
```

bootstrap 仅在已核验的青橙目录创建未发布看板：2A `P4C看板构建沙箱`（`menu_dashboard_3994311069518958593`）及 2B 目录（`menu_dashboard_3733927286941265921`）；本次 Round 2/3 沙箱位于用户授权的 2B 目录。复用已验证 P4C 适配器分配独立 subject。基准包含一张透视表、legacy 接量人力、人效、退费率、综合单效和一组四叶子筛选器。基准表额外展示小组、大组，以便独立见证四种真实筛选条件；新表仍固定为 18 列。bootstrap 过程及失败均保存持久回执并列出保留资源，不自动删除。

也可直接使用已有干净沙箱：

```powershell
& 'D:\anaconda3\python.exe' usql-web-query-operator/scripts/read_dashboard.py verify-qingcheng-course-pivot-sandbox `
  --domain qingcheng --headed --confirm-sandbox-write `
  --sandbox-dashboard-id dashboard_REPLACE_WITH_DIGITS `
  --expected-dashboard-name '青橙分课程P4C沙箱_已准备基准' `
  --state-path 'C:\runtime\qingcheng-course-pivot\owner-state.json' `
  --artifacts-dir 'C:\runtime\qingcheng-course-pivot\stage4_02' `
  --output 'C:\runtime\qingcheng-course-pivot\stage4_02\sandbox-evidence.json'
```

直接模式要求实时名称精确匹配且含「沙箱」「测试」「P4B」或「P4C」，subject 与生产隔离，恰有一张模型 2460 基准表及一组四叶子全局筛选器。两个模式都执行正向写入、精确回读、真实值和筛选校验、以真实状态对照过期内存基线的零写入拒绝检查，再逆序恢复。该拒绝检查明确记录为 `live_read_vs_stale_in_memory_baseline`，不冒充第三方真实编辑；第三状态拒绝恢复由离线故障注入覆盖。

## 恢复与证据边界

恢复顺序固定为公共筛选目标、dashboardHtml、原接量公式。每步前双读，只有实时状态与本次已观测的精确状态相符时才允许恢复；第三状态或无法回读时停止。恢复后要求全部既有单元、布局、筛选和原有公式的规范化 Hash 回到基线。

新建公式和已解绑的新 unit 保留在 `retained_resources` / `orphaned_resources`，始终 `automatic_delete_attempted=false`。因为保留的计算列仍在字段树中，恢复后的完整 Profile Hash 可以不同；回执单独证明排除本次已知保留列后的 `restored_protected_sha256` 与基线一致，并要求完整画像无错误。只排除平台生成的 html/version、查询 task 和字段实例时间戳等非语义标识。

沙箱输出为 `QingchengOpsCoursePivotSandboxEvidence`，包含真实写入观测摘要、取值校验、恢复 Hash 和保留资源，不含 Cookie、Token、原始结果值、页面内容或完整配置。完整备份、Plan 和事务回执位于私有 runtime。命令永不修改能力注册表，始终 `registry_promoted=false`；其输出中的 `unverified/blocked` 是未作晋级声明，不能覆盖 Stage 5 审阅后注册表的当前状态。离线测试或编造的结果不能作为晋级证据。
