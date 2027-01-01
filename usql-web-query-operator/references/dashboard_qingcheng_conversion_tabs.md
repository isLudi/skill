# 青橙转化看板渠道四页签

`align_qingcheng_conversion_tabs_draft` 仅适用于青橙项目部「转化看板」`dashboard_4198885347401601024`，模型 `3761`，草稿 subject `225950`。生产计划读取「过程数据」`dashboard_4198763863865757697` 的模型 `3764`，逐页核对维度和排序。转化看板沿用自身的字段 ID、指标和公式。

生产基线为活动全量版本 `version_4227911839396737024`，其 `schema_sha256` 为 `a3602480c6bae7d1bfd4036894ad7022cd8b6649c3e18a882bf4296a9a6c9642`。草稿与活动版的布局、语义或取值基线不一致时停止。

## 页签和筛选器

上方容器标题为「渠道」，四个组件隐藏标题。第一维均为渠道大类 `717733 channel_map_1`，四张透视表均按线索量降序排列。

| 原页签 | 新页签 | 内部 `unitName` | 第二维字段 | 第二维显示名 |
|---|---|---|---|---|
| 渠道 | 整体 | 渠道-整体 | `694582 dept_2` | 部门 |
| 部门 | 年级 | 渠道-年级 | `694576 grade_1` | 年级 |
| 大组 | 小组 | 渠道-主管 | `694583 xiaozu` | 小组 |
| APP | 地区 | 地区 | `714366 leads_ip_province` | 省份 |

方案 1 将四张上方透视表统一设为默认收起 `isOpen=0`。模型 3761 中有 `dept_2 IS NULL` 的记录。整体页签默认展开时，Taitan 在渠道大类下生成空部门行键，服务端出现行键碰撞。收起后首屏按渠道大类展示，第二维仍保留在配置中。

原「渠道-APP」单元复用为「地区」，清空 APP 固定条件。移除 APP 和私域页签，解绑「渠道-私域」单元及三个局部筛选器。平台缺少已验证的删除接口，回执在 `detached_resources` 列出解绑对象，策略为 `detached_only_no_verified_delete_api`。

七个全局筛选器为期次、渠道、年级、学部、大组、省份和渠道大类。核对 28 处目标数组、上方四表的 28 条关联及全看板的 49 条关联。指标卡、主管和顾问保留原有绑定。

## 独立沙箱证据

[脱敏证据](dashboard_qingcheng_conversion_tabs_sandbox_evidence.json)记录了未发布的 v4 沙箱 `dashboard_4229364500721577985`，模型 `3761`，独立 subject `226123`。四个单元、公共筛选关系和布局共六次正向写入，随后逆序恢复六次。十二次均返回 HTTP 200，逐步回读一致。漂移测试在写入前拒绝变更，恢复后的完整画像 Hash 与基线一致。

沙箱验收覆盖七个单选、多选、组合、空结果和重置。地区表检出八行非 APP 数据，恢复后原 APP 表回到一行。三个未完成的历史沙箱按 `no_auto_delete` 保留，ID 见证据文件。

沙箱回执绑定当时的 `registry_sha256`。注册表变更后，重新演练须使用当前注册表下的构建回执和计划。生产计划独立生成，使用生产目标的身份和基线。

## 七个命令

在 Skills 仓库根目录使用 `scripts/read_dashboard.py`。以下 PowerShell 示例按阶段单独执行，替换尖括号中的参数。每次使用仓库外的新输出路径。Hash 取自对应 JSON 内的字段，使用完整值。运行前用 `inspect-write-capabilities` 核对当前注册表。

```powershell
$cli = 'usql-web-query-operator/scripts/read_dashboard.py'
$root = Join-Path (Resolve-Path '..\runtime\usql-web-query-operator').Path 'qingcheng-conversion-tabs'
$domain = @('--domain','qingcheng')
```

### 沙箱构建、计划和验收

构建须使用含「沙箱」或「测试」的专用新名称。构建和验收均要求可见浏览器及 `--confirm-sandbox-write`。计划只读，校验构建回执、独立资源、空发布版本列表及完整基线。验收须取得 `sandbox_verified_restored`，核对 `drift_rejected_without_write`、`restored_profile_sha256` 和 `published=false`。

```powershell
$name = '青橙转化模块对齐验证沙箱_<唯一后缀>'
D:\anaconda3\python.exe $cli bootstrap-qingcheng-conversion-tabs-sandbox @domain --expected-dashboard-name $name --headed --confirm-sandbox-write --output "$root\bootstrap.json"

$sb = @('--dashboard-id','<构建回执 dashboard_id>','--expected-dashboard-name',$name)
$proof = @('--bootstrap-receipt',"$root\bootstrap.json",'--bootstrap-receipt-sha256','<bootstrap_receipt_sha256>')
D:\anaconda3\python.exe $cli plan-qingcheng-conversion-tabs-sandbox @domain @sb @proof --output "$root\sandbox-plan.json"

$sbPlan = @('--plan',"$root\sandbox-plan.json",'--plan-sha256','<沙箱 plan_sha256>')
D:\anaconda3\python.exe $cli verify-qingcheng-conversion-tabs-sandbox @domain @sb @proof @sbPlan --headed --confirm-sandbox-write --output "$root\sandbox-verify.json"
```

### 生产计划和草稿 Apply

草稿能力要求 `verified/allowlisted/full`，同时校验 `update_component_fields`、`update_tab_label` 和 `update_layout`。计划核对参考看板和生产基线。Apply 绑定已审核的生产计划与 `--confirm-production-write`，重新生成计划并逐项比对。漂移时停止写入。

```powershell
$prod = @('--dashboard-id','dashboard_4198885347401601024','--expected-dashboard-name','转化看板')
D:\anaconda3\python.exe $cli plan-qingcheng-conversion-tabs @domain @prod --output "$root\prod-plan.json"

$plan = @('--plan',"$root\prod-plan.json",'--plan-sha256','<生产 plan_sha256>')
D:\anaconda3\python.exe $cli apply-qingcheng-conversion-tabs @domain @prod @plan --confirm-production-write --output "$root\apply.json"
```

Apply 先备份，再依次写四个单元、筛选关系和布局，每步回读。失败时仅对已确认状态逆序补偿。恢复中发现漂移时停止，保留原始日志供核查。成功须有 `draft_verified`、`published_unchanged=true` 和 `published=false`，并核对全量配置、指标、筛选取值和活动版基线。

### 独立发布和正式版核验

发布须另行授权并提供 `--confirm-publish`。发布和只读核验都绑定原生产计划、成功的草稿回执和当前注册表 Hash。保留对应计划目录中的原始 `apply.json` 与 `publication.json` 日志。

```powershell
$release = @('--apply-receipt',"$root\apply.json",'--receipt-sha256','<草稿 receipt_sha256>','--release-registry-sha256','<当前 registry_sha256>')
D:\anaconda3\python.exe $cli publish-qingcheng-conversion-tabs @domain @prod @plan @release --confirm-publish --output "$root\publish.json"
D:\anaconda3\python.exe $cli verify-qingcheng-conversion-tabs @domain @prod @plan @release --output "$root\verify.json"
```

只有新的活动全量版本通过语义和取值核对，且回执为 `published_verified`、`fully_verified=true`，才算发布验收完成。遇到 `publish_requested_unverified` 时使用只读核验命令检查原发布日志，避免重复发布。
