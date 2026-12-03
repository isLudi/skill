# 数据中心数据集源 SQL（市场顾问部）

## 1. 来源与范围

- 最近同步计划日期：2026-12-01
- 来源页面：https://uanalysis.baijia.com/data-center/data-set
- 同步范围：市场顾问部目录下从 `(内部渠道)外呼过程数据` 开始到末尾的 SQL 数据集。
- canonical SQL 使用稳定文件名；更新时间与 SHA-256 由 `semantic/current_model_bindings.json` 记录。
- 更新必须执行 `dry-run -> expected plan hash -> atomic apply -> full validation`，旧日期文件不得进入活跃知识库。

## 2. 当前数据集清单

| 序号 | 数据集名称 | 数据集 ID | model_id | subjectId | 数据源 ID | 所属路径 | canonical SQL | SQL SHA-256 | 行数 |
|---:|---|---|---|---|---|---|---|---|---:|
| 1 | `(内部渠道)外呼过程数据` | `menu_set_3730730014856388608` | `2054` | `2044` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/(内部渠道)外呼过程数据 | [data_center_market_2054.sql](../../resources/raw_sql/data_center_market_2054.sql) | `9a3bb7c88ffeadbd853ab1b1b3fd931941fff4232e9f74581c47fe8f74c2ada9` | 2229 |
| 2 | `(内部)到课衰减情况` | `menu_set_3748378950886789121` | `2132` | `2121` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/(内部)到课衰减情况 | [data_center_market_2132.sql](../../resources/raw_sql/data_center_market_2132.sql) | `666cfe739ee7b582198faf8ae1a698a324c904714812f7078bda07047f0c8b2c` | 1902 |
| 3 | `转化数据_市场顾问` | `menu_set_3767103007846227968` | `2253` | `2242` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/转化数据_市场顾问 | [data_center_market_2253.sql](../../resources/raw_sql/data_center_market_2253.sql) | `0020e38fab78c51c8bd59a29d929bcf44ed138d99eb834690b15658ebe149aa8` | 1921 |
| 4 | `运营侧个人数据` | `menu_set_3790459879440003073` | `2293` | `2282` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/运营侧个人数据 | [data_center_market_2293.sql](../../resources/raw_sql/data_center_market_2293.sql) | `90d604f96f76f295f3d17933648a09e374c8c23874964ff85de8c27c67afd4fb` | 2836 |
| 5 | `进量节奏` | `menu_set_3791960320014991360` | `2307` | `2296` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/进量节奏 | [data_center_market_2307.sql](../../resources/raw_sql/data_center_market_2307.sql) | `eba6a6cacfbe92bd33eda80fb40773bda281e10db1a510bd44229bd8f75d5c7d` | 125 |
| 6 | `分二级部门转化` | `menu_set_3793241904433971200` | `2310` | `2299` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/分二级部门转化 | [data_center_market_2310.sql](../../resources/raw_sql/data_center_market_2310.sql) | `8f6b15755cd014e2b16fb7c4e0d2d61ef6083d9c16f5395177e9797a909d6640` | 1855 |
| 7 | `分析--分周期转化` | `menu_set_3803169871873413121` | `2344` | `2334` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/分析--分周期转化 | [data_center_market_2344.sql](../../resources/raw_sql/data_center_market_2344.sql) | `549bcb6a172a1aab8dd0eb8decfe7fb40941fe612bd36dac69e2d96eb02c2c8b` | 4522 |
| 8 | `进量测试(市场渠道)` | `menu_set_3803433852106686465` | `2345` | `2335` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/进量测试(市场渠道) | [data_center_market_2345.sql](../../resources/raw_sql/data_center_market_2345.sql) | `4737d9b7af013caf4020f035e6fbfda4604067d172716b133464b4430871ed04` | 2159 |
| 9 | `退费_科目_产品` | `menu_set_3804597496486080513` | `2349` | `2339` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/退费_科目_产品 | [data_center_market_2349.sql](../../resources/raw_sql/data_center_market_2349.sql) | `c2c6f99d2e3dc8119960cb3644d8d12dd5e5d02c9062527f9bc5f838b4863a39` | 704 |
| 10 | `多科用户退费占比` | `menu_set_3804644399882543105` | `2350` | `2340` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/多科用户退费占比 | [data_center_market_2350.sql](../../resources/raw_sql/data_center_market_2350.sql) | `5563191c85a82e561d7f1d37bea94166683dbbe1618d6331807bd9ad1d95b700` | 461 |
| 11 | `退费原因分析` | `menu_set_3804680191438585856` | `2353` | `2343` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/退费原因分析 | [data_center_market_2353.sql](../../resources/raw_sql/data_center_market_2353.sql) | `b2fb8c34fa9e337e033a2982a7fa0fc323b5e3497d1558edfd1242edf8f5ec51` | 501 |
| 12 | `评优看板` | `menu_set_3822395827668975617` | `2421` | `2411` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/评优看板 | [data_center_market_2421.sql](../../resources/raw_sql/data_center_market_2421.sql) | `471fd728d79a236439592034ac09f1867c3c27690a72f6bef0dbc326203cec78` | 215 |
| 13 | `每日转化情况` | `menu_set_3823450751436996609` | `2423` | `2413` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/每日转化情况 | [data_center_market_2423.sql](../../resources/raw_sql/data_center_market_2423.sql) | `54a78624bf554fb06955519eceab97fabc949ba8440d48c51807bfcb2254a271` | 590 |
| 14 | `每日转化数据表` | `menu_set_3823600047361425408` | `2424` | `2414` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/每日转化数据表 | [data_center_market_2424.sql](../../resources/raw_sql/data_center_market_2424.sql) | `7d46bfd1121dc7f2e4222540b1ff5da13758399a2c9f717055c26b4e993c823b` | 2482 |
| 15 | `前期用户画像` | `menu_set_3833908289888309248` | `2461` | `2451` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/前期用户画像 | [data_center_market_2461.sql](../../resources/raw_sql/data_center_market_2461.sql) | `6ac6ab97ffd02be1b0d1c14ec051425d8cdcbc750bf30b4964544adbf688753b` | 2039 |
| 16 | `抖音私信- 分时间段` | `menu_set_3861038899901222912` | `2623` | `2613` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/抖音私信- 分时间段 | [data_center_market_2623.sql](../../resources/raw_sql/data_center_market_2623.sql) | `daaea1e409871d45b6f8eac699421d04fd26b6cbd618e41ff3d5eb9b89c3655d` | 2018 |
| 17 | `月度评优` | `menu_set_3862900336085241857` | `2632` | `2622` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/月度评优 | [data_center_market_2632.sql](../../resources/raw_sql/data_center_market_2632.sql) | `f8ba7cebf9b148a343fdb23a50a3d8bb92994ef4d09cd54b0318a7540eeed7a1` | 299 |
| 18 | `每日转化数据表测试` | `menu_set_3864063308345716737` | `2634` | `2624` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/每日转化数据表测试 | [data_center_market_2634.sql](../../resources/raw_sql/data_center_market_2634.sql) | `dbe2f15d8cf39d7a737bb7876f357273de8567721586988ddbf1bae743237111` | 2284 |
| 19 | `季度评优` | `menu_set_3865803192573276160` | `2643` | `2633` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/季度评优 | [data_center_market_2643.sql](../../resources/raw_sql/data_center_market_2643.sql) | `d229d4bb5c5dc2b005d9f98b4fd7b611417875dcf448999a6bd1bc6549941d84` | 310 |
| 20 | `半年度评优` | `menu_set_3865812647888924673` | `2644` | `2634` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/半年度评优 | [data_center_market_2644.sql](../../resources/raw_sql/data_center_market_2644.sql) | `9b36adcf143ac63a5b5ac930b481551d199454a848143f93a4cade3afe28b181` | 325 |
| 21 | `前期流量画像-城市` | `menu_set_3874131548178558976` | `2683` | `2673` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/前期流量画像-城市 | [data_center_market_2683.sql](../../resources/raw_sql/data_center_market_2683.sql) | `b33b401664202054395b002f083fae7ed21ebfa8c4e3c559802652224c7f9269` | 2105 |
| 22 | `新人过程转化数据` | `menu_set_3874438523397902337` | `2688` | `2678` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/新人过程转化数据 | [data_center_market_2688.sql](../../resources/raw_sql/data_center_market_2688.sql) | `5d864370b35fc6e1e83267c403b2d20944361d70b70d40a3fdc8c105f8e8abb9` | 2108 |
| 23 | `暑期激励看板` | `menu_set_3881609454571925504` | `2727` | `2717` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/暑期激励看板 | [data_center_market_2727.sql](../../resources/raw_sql/data_center_market_2727.sql) | `14a762724327bdacab047eb4dee237f8c9a68b898d97b7bb82e810e087c6cbe3` | 405 |
| 24 | `转化各学部同比` | `menu_set_3885929973588549633` | `2742` | `2732` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/转化各学部同比 | [data_center_market_2742.sql](../../resources/raw_sql/data_center_market_2742.sql) | `10486ae2bf3cf5c724c0bde3cdc03aa668e382cc84f371a18c458e12a1492abd` | 183 |
| 25 | `暑期激励v2` | `menu_set_3890437045159682049` | `2751` | `2741` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/暑期激励v2 | [data_center_market_2751.sql](../../resources/raw_sql/data_center_market_2751.sql) | `6ecb76d4c3325e89d5e6589b507249acc9dc4a40a0d11735bfd489580765edcd` | 1944 |
| 26 | `用户成单画像` | `menu_set_3893424081230045185` | `2774` | `2764` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/用户成单画像 | [data_center_market_2774.sql](../../resources/raw_sql/data_center_market_2774.sql) | `b8d66cf11f4ff2f4e1685cec8a3541e36909c7f0ceef0d9b048f21ef7ce4138e` | 2123 |
| 27 | `成单用户画像整体数据` | `menu_set_3901633051635220480` | `2809` | `2799` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/成单用户画像整体数据 | [data_center_market_2809.sql](../../resources/raw_sql/data_center_market_2809.sql) | `ba914452d4447019c1959f849618abc6d7ef6b30a210527fb4acf975d2266acf` | 2076 |
| 28 | `用户画像成单用户城市标签` | `menu_set_3901731394904186880` | `2812` | `2802` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/用户画像成单用户城市标签 | [data_center_market_2812.sql](../../resources/raw_sql/data_center_market_2812.sql) | `8d95751e4b247599e693d6909e24a5074e68e5b6055bf2f5ea61832e74009a8d` | 1808 |
| 29 | `市场渠道用户成单分析` | `menu_set_3911759458547912705` | `2836` | `2824` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/市场渠道用户成单分析 | [data_center_market_2836.sql](../../resources/raw_sql/data_center_market_2836.sql) | `1c51a86ead997ec072788fe26e6b699b6f5fe599ea7aadec96e79e898e180546` | 1925 |
| 30 | `暑期激励v3-月份` | `menu_set_3913265094620393472` | `2842` | `2830` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/暑期激励v3-月份 | [data_center_market_2842.sql](../../resources/raw_sql/data_center_market_2842.sql) | `9755ca500c958effe63f421b8887472879ab361f588d5c641652a62c0d8f90e6` | 1933 |
| 31 | `评优看板测试渠道` | `menu_set_3921966160156524545` | `2856` | `2844` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/评优看板测试渠道 | [data_center_market_2856.sql](../../resources/raw_sql/data_center_market_2856.sql) | `957794a35477d58016dffee4c594cce79bf8eaa4f41584ad186b8fea478c7521` | 1 |
| 32 | `市场渠道用户成单分析2` | `menu_set_3932546397269991424` | `2883` | `2871` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/市场渠道用户成单分析2 | [data_center_market_2883.sql](../../resources/raw_sql/data_center_market_2883.sql) | `e21cb3a69a045ec7615e26a7fec696484e062b4643db5a68309453e5396a7fc6` | 1990 |
| 33 | `市场渠道用户成单分析3` | `menu_set_3933555512801468416` | `2885` | `2873` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/市场渠道用户成单分析3 | [data_center_market_2885.sql](../../resources/raw_sql/data_center_market_2885.sql) | `b61a97e25b4b48adcd06d93fc2cbc587237a9287121fb38835f46f48d839f942` | 1927 |
| 34 | `退费整体数据` | `menu_set_3933610975748915200` | `2886` | `2874` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/退费整体数据 | [data_center_market_2886.sql](../../resources/raw_sql/data_center_market_2886.sql) | `3b8e50893659027b8ff6d8f71a81e5cb475b3b18b35cd86d3f82b4cc53bb035c` | 1824 |
| 35 | `多科用户退费` | `menu_set_3935191825064992768` | `2890` | `2878` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/多科用户退费 | [data_center_market_2890.sql](../../resources/raw_sql/data_center_market_2890.sql) | `9a06ba27a03bf58e4af0796de0190d71557f8206412c50f00f63ba33a306bcf8` | 1847 |
| 36 | `新老人转化对比` | `menu_set_3975633867349405696` | `3039` | `3027` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/新老人转化对比 | [data_center_market_3039.sql](../../resources/raw_sql/data_center_market_3039.sql) | `7faba10cd386efdc0d1a5bc91f43781021f37ba72fcfb0dde01d80d50c5a89e8` | 2507 |
| 37 | `市场顾问-AI外呼` | `menu_set_4166857762944110593` | `3669` | `3655` | `menu_source_817034371567951872` | 通用/SQL数据集/H业务线/市场部/市场顾问部/市场顾问部/市场顾问-AI外呼 | [data_center_market_3669.sql](../../resources/raw_sql/data_center_market_3669.sql) | `9d30cb6bf4174f09569df786be85f4483b146a9792c26ddf6ef5399bc2311454` | 187 |

## 3. 维护说明

- 默认命令只生成同步计划；Apply 必须携带完全匹配的 `--expected-plan-sha256`。
- 同一 model_id 只能覆盖稳定 canonical 文件，不能创建日期后缀副本。
- 模型替换涉及业务用途变化时，先更新 `semantic_slots` 的 current model 和看板证据，再 Apply。
- 青橙与市场顾问 current-model registry 相互隔离，不得跨域引用。


## 1204当前生产消费者观察（2026-12-01）

当前主目录34个数据集，本轮22个共享CASE及4个专用CASE SQL更新、3669维表SQL刷新，27个目标均取得更新后的新SUCCESS，字段、部门、NULL范围及原调度保持。当前27个目标均有效，无续期操作；7个无归因SQL及已退役历史目录保持原状。2054保留20260925期起点、2026-09-21扫描下限和实时36字段；2344保留19字段及每处2条退款覆盖。
