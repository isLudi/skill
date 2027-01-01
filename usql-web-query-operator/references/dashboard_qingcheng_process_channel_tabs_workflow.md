# 青橙过程数据渠道模块

专用入口只处理青橙项目部「过程数据」看板。生产目标为 `dashboard_4198763863865757697`，所有者 `lvshuai01`，模型 `3764`，草稿 subject `225961`。Stage 5 独立审阅[沙箱 _06 证据](dashboard_qingcheng_process_channel_tabs_evidence_20261227.json)后，`append_qingcheng_process_channel_tabs_draft` 已晋级为 `verified/allowlisted/full`。生产 Apply 仅限草稿，发布须独立确认。

## 固定设计

在根网格 `node_ocllzw8twf1` 的渠道大类下方插入「渠道」SingleTabs。左侧显示页签，四边 20px，标题下间距 14。容器位于 x=0、y=63，宽 20、高 44、minH=5、static=false。伙伴数据从 y=63 移至 107，后续节点同移 44。四个独立 JSSlot 各挂一张透视表。

| 页签 | 单元名称 | 行维度 | 渠道排序 | 高度 | 分页 | 默认展开 |
|---|---|---|---|---:|---:|---|
| 整体 | 渠道细分-整体 | 渠道、部门 695199 | 升序 | 8 | 50 | 是 |
| 年级 | 渠道细分-年级 | 渠道、年级 695197 | 无 | 8 | 50 | 否 |
| 小组 | 渠道细分-小组 | 渠道、小组 695200 | 升序 | 19 | 100 | 否 |
| 地区 | 渠道细分-地区 | 渠道、省份 714349 | 升序 | 8 | 100 | 否 |

渠道使用 `channel_map_2 / 695196`。部门取 `dept_2`，学部筛选器取 `department / 695198`。四表继承渠道-整体的 24 项指标、数值格式、线索量降序、下载、合计、角表头和正文。目录名「14天沟通率」对应展示名「14天接通率」，字段 ID 为 `customized_1057020365863518208`。统一标准宽度、10px 窄边距和表头内边距 `[4, 6, 4, 6]`。

七个全局筛选器依次为期次、渠道、年级、学部、省份、渠道大类、大组。每个叶子的 `relationUnit` 与 `format` 均须有 `dashboardUnitList` 和唯一参数的 `unitIdList`。28 个数组按整体、年级、小组、地区追加四个 ID。校验原有五项顺序、动态期次、默认值、模型、父子关系和伙伴表五个局部控件。

## 工件与命令

从 Skills 仓库根目录使用 PowerShell。输出放入专用 runtime，逐次使用新路径。可显式指定 `--state-path`、`--env-file`、`--artifacts-dir`、`--browser-channel`、`--executable-path` 与 `--headed`。默认使用 msedge 和 operator 的独立登录态。

```powershell
$cli = 'usql-web-query-operator/scripts/read_dashboard.py'
$root = 'C:\Users\lvshuai01\.codex\runtime\usql-web-query-operator\qingcheng-process-channel-tabs'
$prod = @('--domain','qingcheng','--dashboard-id','dashboard_4198763863865757697','--expected-dashboard-name','过程数据')
& 'D:\anaconda3\python.exe' -B $cli plan-qingcheng-process-channel-tabs @prod --output "$root\prod-plan.json"
```

只读 Plan 绑定配置、目录、所有者、编辑权限、八个单元、五个控件、62 个字段和 20 个自定义公式。比对唯一活动全量版本 `version_4228081331304189953`、消费端布局和指定版本的编辑配置。公式按模型与目录名配对，校验表达式、依赖和引用。保留原始、规范化、画像及快照 Hash。草稿与线上存在差异时，逐路径记录在 `differences`，状态为 `blocked`。生产写入还须满足能力门禁和双读重建的完整 Plan 一致性。

### 闸门 2 沙箱

使用固定目录「通用/H业务线/市场部/市场顾问部/青橙项目部」和唯一名称。先运行只读预案，核对目录快照、源配置、差异及样本。仅在审核通过后使用预案的 `plan_sha256` 启动有界面演练。

```powershell
$sb = @('--domain','qingcheng','--bootstrap-in-folder-id','menu_dashboard_3733927286941265921','--bootstrap-dashboard-name','青橙过程数据渠道模块P4C沙箱_20261227_01')
& 'D:\anaconda3\python.exe' -B $cli plan-qingcheng-process-channel-tabs --sandbox @sb --output "$root\bootstrap-plan.json"
$reviewed = '<已审核的 plan_sha256>'
& 'D:\anaconda3\python.exe' -B $cli verify-qingcheng-process-channel-tabs-sandbox @sb --plan "$root\bootstrap-plan.json" --plan-sha256 $reviewed --headed --browser-channel msedge --confirm-sandbox-write --output "$root\sandbox-receipt.json"
```

已有沙箱使用相同两条命令，替换 `$sb` 为以下参数组并另选输出路径。构建回执取首次演练的 `build_receipt_path`，需要与独占日志一致。预案和演练均须使用相同模式。

```powershell
$sb = @('--domain','qingcheng','--sandbox-dashboard-id','<实际沙箱ID>','--expected-dashboard-name','青橙过程数据渠道模块P4C沙箱_20261227_01','--build-receipt','<原始构建回执路径>')
```

构建先按目录和名称登记独占尝试，使用 P4C 创建未发布看板和独立 subject，核对物理字段，按依赖顺序构造公式并回读。五表、局部控件、公共关系和原布局按新身份映射。构建完成后进行同构比对并生成实际沙箱 Plan。构建请求单独记账。事务回执中 `registry_promoted=false`，保留资源、孤立资源、实际计划和脱敏证据路径供 Stage 5 复核。

### 事务与恢复

单板锁与其他草稿适配器共享。每个看板、Plan Hash 和阶段仅允许一次尝试。写前保存并回读完整基线，记录请求体 Hash、前态、预期后态和资源身份。四次创建单元后保存布局，再更新完整公共关系。每步核对旧组件及活动版本，检查原生绑定和分配单元。

沙箱成功后按筛选关系、布局顺序恢复，逆序回读脱离布局的四个单元。验收要求六次正向请求、两次恢复请求、三类漂移探针各零写入以及受保护配置和画像 Hash 复原。生产草稿失败时仅补偿已确认的步骤。遇到第三状态、未知 ID、回读失败或版本漂移时停止写入，保留原始日志和资源清单交人工核对。超时和未完成的尝试需先查原日志。

无筛选和七个单选用例分别读取整体基准和四张新表。每页 200 行，最多 100 页，要求明确结束且维度键唯一。四表共 768 项服务端合计比较，三项人数按整数，其他指标绝对误差上限为 0.000001。筛选后线索量须为无筛选的非空严格子集。渠道、年级、省份、渠道大类另核对可见维度行和对应既有表。 `witness()` 仅在 `format.isOpen == 0` 时允许折叠透视表的二级维度为汇总行空字符串 `""` 或 `selected`。展开态的所有维度和任意状态的一级维度均须严格满足 `== selected`。

沙箱 _06 使用 `--headed` 运行，布局、绑定、筛选与合计已通过程序化核验。生产草稿保存后、闸门 4 发布前，人工检查七个控件对四页签的联动、表头、横向滚动、分页及底部遮挡。若界面需要调整，重新审阅差异并生成 Plan。

### 生产草稿和发布

晋级后重新生成生产 Plan。以下命令分别需要独立的阶段授权。发布需要成功草稿回执、当前注册表 Hash 和明确版本说明。核对编辑器 htmlId、双读草稿并检查 `publishWarn` 后仅提交一次 `saveAndPublish`。发布受理后若活动版本尚未完整验证，状态为 `publish_requested_unverified`，可用只读 Verify 继续核验。仅新活动全量版本、版本说明、完整配置及八组取值全部通过时设置 `fully_verified=true`。

```powershell
$review = @('--plan',"$root\prod-plan.json",'--plan-sha256','<生产 Plan Hash>')
& 'D:\anaconda3\python.exe' -B $cli apply-qingcheng-process-channel-tabs @prod @review --confirm-production-write --output "$root\apply.json"
$release = @('--apply-receipt',"$root\apply.json",'--receipt-sha256','<Apply receipt_sha256>','--release-registry-sha256','<当前 registry_sha256>')
& 'D:\anaconda3\python.exe' -B $cli publish-qingcheng-process-channel-tabs @prod @review @release --version-description '<已审核的版本说明>' --confirm-publish --output "$root\publish.json"
& 'D:\anaconda3\python.exe' -B $cli verify-qingcheng-process-channel-tabs @prod @review @release --publish-receipt "$root\publish.json" --publish-receipt-sha256 '<publish_receipt_sha256>' --output "$root\verify.json"
```

发生错误时检查 `attempts` 下的原始日志、备份和资源清单。所有创建资源均保留。发布后的版本恢复需要独立授权。
