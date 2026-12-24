# 数据中心数据集源 SQL（青橙项目部）

## 1. 来源与范围

- 最近同步计划日期：2026-12-18
- 来源页面：https://uanalysis.baijia.com/data-center/data-set
- 同步范围：青橙项目部目录下的全部 SQL 数据集。
- canonical SQL 使用稳定文件名；更新时间与 SHA-256 由 `semantic/current_model_bindings.json` 记录。
- 更新必须执行 `dry-run -> expected plan hash -> atomic apply -> full validation`，旧日期文件不得进入活跃知识库。

## 2. 当前数据集清单

| 序号 | 数据集名称 | 数据集 ID | model_id | subjectId | 数据源 ID | 所属路径 | canonical SQL | SQL SHA-256 | 行数 |
|---:|---|---|---|---|---|---|---|---|---:|
| 1 | `青橙-过程数据` | `menu_set_3733940369833271296` | `2064` | `2054` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/青橙项目部/青橙-过程数据 | [data_center_qingcheng_2064.sql](../../resources/raw_sql/data_center_qingcheng_2064.sql) | `c333f813bc2082e5ba7f117daa74559aeb1fe6bda0cef018b6ecebc5f344bd25` | 1048 |
| 2 | `青橙到课` | `menu_set_3765823085331369984` | `2244` | `2233` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/青橙项目部/青橙到课 | [data_center_qingcheng_2244.sql](../../resources/raw_sql/data_center_qingcheng_2244.sql) | `9ac8bdca07071b1a2727122dcb9bbe9370f13abff72f565237e4e994d6814dfc` | 188 |
| 3 | `转化数据` | `menu_set_3833505841890963456` | `2460` | `2450` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/青橙项目部/转化数据 | [data_center_qingcheng_2460.sql](../../resources/raw_sql/data_center_qingcheng_2460.sql) | `70b40dd69bc9ab06fbb04e7f569e44a10fb86a8dc840cf8f1175c4018cb99c15` | 1533 |
| 4 | `年季月营收情况` | `menu_set_3852443821873790977` | `2576` | `2566` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/青橙项目部/年季月营收情况 | [data_center_qingcheng_2576.sql](../../resources/raw_sql/data_center_qingcheng_2576.sql) | `8a54cb00f21a64ad71b11da05e2fd3baa8140e65cec3c7976401f7addb206e11` | 172 |
| 5 | `团队完成度【月】` | `menu_set_3872620822275268609` | `2677` | `2667` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/青橙项目部/团队完成度【月】 | [data_center_qingcheng_2677.sql](../../resources/raw_sql/data_center_qingcheng_2677.sql) | `c28c303c0f30309e4f2091bc87895c4f39e487f91af045661c82511f8dcb5e34` | 859 |
| 6 | `团队完成度【期】` | `menu_set_3873036408401260544` | `2680` | `2670` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/青橙项目部/团队完成度【期】 | [data_center_qingcheng_2680.sql](../../resources/raw_sql/data_center_qingcheng_2680.sql) | `f9f287757bb778b1d932ed8c2caaab19340e7a2cfe8fea2ce6852a35427719ab` | 859 |
| 7 | `抖私-转化` | `menu_set_3884599059235647488` | `2740` | `2730` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/青橙项目部/抖私-转化 | [data_center_qingcheng_2740.sql](../../resources/raw_sql/data_center_qingcheng_2740.sql) | `94d9398f45ae3c85893898e8f39140296b24d847bf32634ff16dcadfb06d0aeb` | 966 |
| 8 | `青橙个人转化` | `menu_set_3893030630962376704` | `2769` | `2759` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/青橙项目部/青橙个人转化 | [data_center_qingcheng_2769.sql](../../resources/raw_sql/data_center_qingcheng_2769.sql) | `7abb5d9bfe8c499eb80c8dda02c6a58328b9e267a267d2b6f21afcc2c57f2554` | 866 |
| 9 | `转化-宽表-市场渠道` | `menu_set_3910768114507018240` | `2834` | `2822` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/青橙项目部/转化-宽表-市场渠道 | [data_center_qingcheng_2834.sql](../../resources/raw_sql/data_center_qingcheng_2834.sql) | `c33f3e09b5865daed5ce0623b3454764ca4572b1c13519d328f96953efac07f9` | 347 |
| 10 | `TMK线索转移明细` | `menu_set_4006225706505322496` | `3180` | `3168` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/青橙项目部/TMK线索转移明细 | [data_center_qingcheng_3180.sql](../../resources/raw_sql/data_center_qingcheng_3180.sql) | `8c9e72ec9de135597ed67eff76a37eab70e74d842c92b254eb78b377f006f73e` | 1257 |
| 11 | `青橙退费率` | `menu_set_4020793803259944960` | `3226` | `3214` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/青橙项目部/青橙退费率 | [data_center_qingcheng_3226.sql](../../resources/raw_sql/data_center_qingcheng_3226.sql) | `a6b570df7032931def2db4bee82f3b74e674a48e7e8f9512074dd123e95a9eda` | 901 |
| 12 | `青橙分年级科目产品` | `menu_set_4020830593003642880` | `3227` | `3215` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/青橙项目部/青橙分年级科目产品 | [data_center_qingcheng_3227.sql](../../resources/raw_sql/data_center_qingcheng_3227.sql) | `8d4acd4eb7732f2b5b386c2a0406e26c416cfde672e32afaafbaaff66c5567c4` | 498 |
| 13 | `青橙退费原因` | `menu_set_4023513186437709824` | `3240` | `3228` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/青橙项目部/青橙退费原因 | [data_center_qingcheng_3240.sql](../../resources/raw_sql/data_center_qingcheng_3240.sql) | `34a99e4fbac7ca43bdbd2a9e54f0ca2a0a65118c15dadfd4663553a17ba6de98` | 492 |
| 14 | `青橙退费整体数据` | `menu_set_4023645146585849856` | `3264` | `3252` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/青橙项目部/青橙退费整体数据 | [data_center_qingcheng_3264.sql](../../resources/raw_sql/data_center_qingcheng_3264.sql) | `0f5245b24920b1c905069ec0ab14d9530ba7dc9cf46a4894582819808cdb64f3` | 801 |
| 15 | `转化数据_归因3A沙箱_20261206` | `menu_set_4198457325499232257` | `3761` | `3747` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/青橙项目部/转化数据_归因3A沙箱_20261206 | [data_center_qingcheng_3761.sql](../../resources/raw_sql/data_center_qingcheng_3761.sql) | `374e95313ebf99b16313b71d91c14c429cf700482360c4a72c75befa21ddb5dc` | 1552 |
| 16 | `普通线索过程数据_班课归因` | `menu_set_4200228415302991873` | `3764` | `3750` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/青橙项目部/普通线索过程数据_班课归因 | [data_center_qingcheng_3764.sql](../../resources/raw_sql/data_center_qingcheng_3764.sql) | `aa04620359a557c9c6102c49e3a3c86b6733f423e956829c36763207f8d38395` | 1032 |
| 17 | `青橙-过程数据-SEC` | `menu_set_4211738866366287872` | `3791` | `3777` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/青橙项目部/青橙-过程数据-SEC | [data_center_qingcheng_3791.sql](../../resources/raw_sql/data_center_qingcheng_3791.sql) | `2f2f02ccfe0ecc9e43e205f0e76da12121897cbb372d34252cc38a20771072e2` | 595 |

## 3. 维护说明

- 默认命令只生成同步计划；Apply 必须携带完全匹配的 `--expected-plan-sha256`。
- 同一 model_id 只能覆盖稳定 canonical 文件，不能创建日期后缀副本。
- 模型替换涉及业务用途变化时，先更新 `semantic_slots` 的 current model 和看板证据，再 Apply。
- 青橙与市场顾问 current-model registry 相互隔离，不得跨域引用。
