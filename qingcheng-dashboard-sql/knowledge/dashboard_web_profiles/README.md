# Web BI 看板结构快照

本目录存放通过 `usql-web-query-operator/scripts/read_dashboard.py` 从自助 BI 页面抽取的看板结构摘要。

- 只保存页面结构、组件单元、筛选器、字段/指标、刷新任务 ID 和行数/序列计数。
- 不保存查询结果明细行，不替代 `knowledge/dashboards/*.md` 中的 SQL 业务口径。
- 当用户问题涉及“页面上有哪些筛选器/组件/字段/下载按钮/刷新任务”时，先读本目录；当问题涉及 SQL 口径、表、join、指标公式时，再读 dashboards/metrics/tables。

## 已入库快照

下表的状态仅表示结构采集结果。页面渲染和刷新以各快照为准；刷新为 `unknown` 时，行数 0 不代表业务数据为空。

| 文件夹 | 看板 | 文件 | dashboard_id | 状态 |
|---|---|---|---|---|
| 青橙播报 | 转化-抖音私信-主管 | `dashboard_3916517219847778305_web_profile.md` | `dashboard_3916517219847778305` | ✅ 成功 |
| 青橙播报 | 转化-抖音私信-伙伴 | `dashboard_3916483456733192193_web_profile.md` | `dashboard_3916483456733192193` | ✅ 成功 |
| 青橙播报 | 转化-本地化-伙伴 | `dashboard_4093073387444727808_web_profile.md` | `dashboard_4093073387444727808` | ✅ 成功 |
| 青橙播报 | 转化-私域-主管 | `dashboard_3916532003721617409_web_profile.md` | `dashboard_3916532003721617409` | ✅ 成功 |
| 青橙播报 | 转化-私域-伙伴 | `dashboard_3916532959832903681_web_profile.md` | `dashboard_3916532959832903681` | ✅ 成功 |
| 青橙项目部 | SEC线索析出及转化结果 | `dashboard_4007415299481022465_web_profile.md` | `dashboard_4007415299481022465` | ✅ 成功 |
| 青橙项目部 | TMK渠道线索析出及转化结果看板 | `dashboard_4018019033706541056_web_profile.md` | `dashboard_4018019033706541056` | ✅ 成功 |
| 青橙项目部 | 个人转化完成度-青橙 | `qingcheng_personal_conversion_web_profile.md` | `dashboard_3873038327756636161` | ✅ 成功 |
| 青橙项目部 | 团队转化完成度-青橙 | `qingcheng_team_conversion_completion_web_profile.md` | `dashboard_3872626876332130305` | ✅ 成功 |
| 青橙项目部 | 完成度文字播报_青 | `qingcheng_completion_broadcast_text_web_profile.md` | `dashboard_3893277592797257728` | ✅ 成功 |
| 青橙项目部 | 转化数据看板 | `qingcheng_conversion_dashboard_web_profile.md` | `dashboard_3885764906392891392` | ✅ 成功 |
| 青橙项目部 | 转化看板 | `dashboard_4198885347401601024_web_profile.md` | `dashboard_4198885347401601024` | ✅ 成功 |
| 青橙项目部 | 过程数据 | `dashboard_4198763863865757697_web_profile.md` | `dashboard_4198763863865757697` | ✅ 成功 |
| 青橙项目部 | 过程数据报表-青橙 | `qingcheng_process_data_report_web_profile.md` | `dashboard_3733927793301065728` | ✅ 成功 |
| 青橙项目部 | 青橙-全年级营收看板 | `qingcheng_full_grade_revenue_dashboard_web_profile.md` | `dashboard_3865509979877412864` | ✅ 成功 |
| 青橙项目部 | 青橙-渠道过程数据-天 | `qingcheng_channel_process_daily_web_profile.md` | `dashboard_3910621974690701312` | ✅ 成功 |
| 青橙项目部 | 青橙渠道分周期转化 | `qingcheng_dousi_conversion_web_profile.md` | `dashboard_3884629814875697153` | ✅ 成功 |
| 青橙项目部 | 青橙用户退费画像 | `dashboard_4020796953570476033_web_profile.md` | `dashboard_4020796953570476033` | ✅ 成功 |
| 青橙项目部 | 青橙运营侧看板 | `dashboard_4019042032853901313_web_profile.md` | `dashboard_4019042032853901313` | ✅ 成功 |
| 青橙项目部 | 青橙项目部 | `home_4205085454915649536_web_profile.md` | `home_4205085454915649536` | ✅ 成功 |
| 青橙项目部 | 青橙项目部-全域产品数据看板 | `qingcheng_all_product_dashboard_web_profile.md` | `dashboard_3852445620602875904` | ✅ 成功 |
| 青橙项目部 | 青橙项目部_行课报表 | `qingcheng_attendance_report_web_profile.md` | `dashboard_3765824192103694336` | ✅ 成功 |
