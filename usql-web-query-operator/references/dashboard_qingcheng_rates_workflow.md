# 青橙看板出单率与 SEC 接通率

这三项专用能力限于下面登记的青橙看板。每次选择一张看板，使用现有的公式保存、透视表更新和草稿保存接口完成独立事务。目标、写接口和证据由 [dashboard_write_capabilities.json](dashboard_write_capabilities.json) 校验。

| 命令后缀 / 目标 | 看板 ID | 模型 / draft subject | 计算列 ID | 变更范围 |
|---|---|---|---|---|
| `qingcheng-ops-advisor-rate` | `dashboard_4019042032853901313` | 2460 / 221356 | `customized_1051261872728870913` | 出单率公式、自定义指标名称及部门、小组、团队顾问、年级、转化渠道汇总、私域、公域、图书、抖音共九表列名 |
| `qingcheng-sec-3791-call-rate` | `dashboard_4007415299481022465` | 3791 / 223791 | `customized_1054043170159878145` | 一级渠道整体、二级渠道整体、伙伴数据共三表的共享接通率公式 |
| `qingcheng-order-rate-titles --target conversion` | `dashboard_3885764906392891392` | 2460 / 220105 | `customized_1049690031219212288` | 九个透视表的既有列显示名 |
| `qingcheng-order-rate-titles --target team_completion` | `dashboard_3872626876332130305` | 2680 / 204423；2677 / 204422 | `customized_1028247710998163456`；`customized_1028247707055517696` | 期、月各三个透视表的既有列显示名 |

四个看板的负责人为 `lvshuai01`。适配器逐一核对已登记的 component ID、unit ID、模型、subject、公式及其全部共享引用。运营侧新表达式为

```sql
if(sum(${advisor_negative_income_rows})>0,null,ifnull(1.0*count(DISTINCT ${advisor_positive_revenue_key})/nullif(count(DISTINCT ${advisor_identity_key}),0),0))
```

SEC 3791 将 `ifnull(sum(${call_status})/sum(${zong_call_ci}),0)` 改为 `ifnull(sum(${call_status})/sum(${v_lead}),0)`。当前画像的内部计算列名为“沟通率”，三个透视表的显示名为“接通率”，两者按原值保留。两项公式迁移均从对应模型的实时 subject 字段树解析唯一物理 ID、数据类型和表达式依赖顺序。

两张仅调整标题的看板只改目标 measure 的 `showName` 以及原位置 `fieldMeasureNameSortList` 中对应的一项。保留计算列表达式、内部名称、依赖顺序及“破蛋人数”等其他指标。团队完成度的期、月公式均须为 `ifnull(sum(${podan_4})/sum(${emye_c}),0)`。

2026-12-17 的转化数据看板实时只读画像已确认：九个目标透视表统一绑定 `customized_1049690031219212288`（subject `220105`，表达式为已批准的新顾问出单率口径）。适配器现已按该实时身份登记并校验。

## 命令与授权

对每个后缀依次使用 `plan-…`、`apply-…`、`publish-…` 和 `verify-…`。四类命令共同要求 `--dashboard-id`、`--expected-dashboard-name`、`--domain qingcheng`、`--output`。标题命令还必须传入 `--target conversion|team_completion`，每次只选择其中之一。通用浏览器参数和运行工件目录以 CLI `--help` 为准。

| 阶段 | 另需参数 | 完成条件 |
|---|---|---|
| Plan | 可选 `--period 20261218期`，团队月表可选 `--month 202612` | 完整只读草稿与已发布版本回读，物理字段、共享引用和前后投影通过检查，生成 Plan SHA-256 和 registry SHA-256 |
| Draft Apply | `--plan`、`--plan-sha256`、`--confirm-production-write` | 取得单板互斥锁，重建相同 Plan，逐项双读并写入草稿，完整目标投影和发布版基线回读通过，生成 `saved_draft_verified` 回执 |
| Publish | `--plan`、`--plan-sha256`、`--apply-receipt`、`--receipt-sha256`、`--release-registry-sha256`、`--confirm-publish`、`--version-description` | 独立确认，对原始成功草稿回执和现行配置再次核验，提交一次发布请求并核验新活动版本 |
| Verify | `--plan`、`--plan-sha256`、`--apply-receipt`、`--receipt-sha256`、`--release-registry-sha256` | 从本次发布 journal 核对受理回执，完整读取实际活动版本和每张目标透视表的原生取值 |

下面是运营侧的命令用法，路径和 Hash 使用各阶段真实工件。只有获得对应阶段授权后才可执行该阶段。

```powershell
D:\anaconda3\python.exe scripts\read_dashboard.py plan-qingcheng-ops-advisor-rate --domain qingcheng --dashboard-id dashboard_4019042032853901313 --expected-dashboard-name "青橙运营侧看板" --period 20261218期 --output C:\runtime\ops-rate-plan.json
D:\anaconda3\python.exe scripts\read_dashboard.py apply-qingcheng-ops-advisor-rate --domain qingcheng --dashboard-id dashboard_4019042032853901313 --expected-dashboard-name "青橙运营侧看板" --plan C:\runtime\ops-rate-plan.json --plan-sha256 <PLAN_SHA256> --confirm-production-write --output C:\runtime\ops-rate-apply.json
D:\anaconda3\python.exe scripts\read_dashboard.py publish-qingcheng-ops-advisor-rate --domain qingcheng --dashboard-id dashboard_4019042032853901313 --expected-dashboard-name "青橙运营侧看板" --plan C:\runtime\ops-rate-plan.json --plan-sha256 <PLAN_SHA256> --apply-receipt C:\runtime\ops-rate-apply.json --receipt-sha256 <RECEIPT_SHA256> --release-registry-sha256 <REGISTRY_SHA256> --confirm-publish --version-description "运营侧出单率调整" --output C:\runtime\ops-rate-release.json
D:\anaconda3\python.exe scripts\read_dashboard.py verify-qingcheng-ops-advisor-rate --domain qingcheng --dashboard-id dashboard_4019042032853901313 --expected-dashboard-name "青橙运营侧看板" --plan C:\runtime\ops-rate-plan.json --plan-sha256 <PLAN_SHA256> --apply-receipt C:\runtime\ops-rate-apply.json --receipt-sha256 <RECEIPT_SHA256> --release-registry-sha256 <REGISTRY_SHA256> --output C:\runtime\ops-rate-verify.json
```

## 回读、恢复与发布验证

Plan 绑定全量配置、布局、组件、subject 字段树、自定义公式定义、规范化 Profile 和正式版 Hash。填入实际有数据的样本期或月可以限定原生取值检查；未填时沿用已配置的筛选值。取值检查逐个覆盖目标透视表，读取原生结果标题、准确指标 ID、最多一页样本和可用合计。带负营收保护的出单率允许返回 null，其非空值须位于 0 到 1。

Apply 在单板互斥范围内保存精确基线备份与尝试 journal。每次写入前重新核对草稿单元、布局、计算列及正式版版本，写后按完整 unit/公式投影核对。恢复时只补偿等于本次尝试的目标态，按相反顺序恢复，并重新保存、核对完整原始 Profile 和发布版。第三状态、无法确认的部分写入或恢复失败记录为人工审阅状态。每份 Plan 只允许一次 Apply 尝试。

若初始草稿已有与正式版不同的配置，Plan 标记 `publish_eligible=false`，草稿仍可按授权更新。发布阶段必须核对原始 Apply journal、同一 registry、成功草稿回执及完整当前草稿和正式版基线。发布后按活动版本 ID 读取独立线上配置、公式、字段树和原生取值，跨版本 subject 与自定义字段 ID 的平台生成部分按相同模型及唯一公式身份映射。新活动版本与批准投影精确匹配并通过目标取值核对时，回执为 `published_verified`。发布受理但线上未证实时，返回 `publish_requested_unverified`、`fully_verified=false`。使用 Verify 继续只读核验同次发布。

本次开发复用了已验证的窄写入接口、沙箱证据和既有生产适配器的保护机制。新增目标事务的本地单测、画像核对与具体看板的真实写入验收属于不同证据。此次仅完成本地开发和离线验证。
