---
name: market-consultant-dashboard-sql
description: Resolve 市场顾问部 metrics and contracts; generate, review or repair governed SQL and dashboard designs. Use for explicit market_consultant requests or its registered artifacts, including authorized knowledge maintenance; do not infer another department's semantics.
---

# 市场顾问部 SQL 与契约

本 Skill 负责 `market_consultant` 业务语义、QuerySpec / QueryPlan、SQL 和看板设计。执行、下载、平台修改交给 `usql-web-query-operator`；本 Skill 不操作浏览器或 Excel。`馒头_订单明细_支付时间` 与 `馒头_订单明细_流水时间` 已登记为本域，无需重复询问领域。

## 全局 SQL 书写规范

新写、修改或修复 SQL 时，必须统一整理最终稿全文。临时查询、Skill 中维护的 SQL 和模板、线上生产候选稿与提交稿均适用。只在授权范围内修改工作副本，原始快照和线上基线保持原样。

- **空白与缩进** 每层缩进 4 个半角空格。全文不留空行、纯空白行或行尾空格，CTE 之间和 `UNION ALL` 前后也不例外。不用 Tab 或连续空格对齐列名。
- **命名与缩写** SQL 关键字大写，内置函数名小写。新建 CTE 和别名用含义明确的 `lower_snake_case`，表和列的别名显式写 `AS`。同一概念统一缩写，计数用 `_cnt`，金额用 `_amt`，避免 `a`、`b`、`t1` 等无意义别名。
- **子句与列表** 同层子句、各个 `JOIN` 和 `UNION ALL` 分行对齐。`SELECT`、`GROUP BY`、`ORDER BY` 的列表另起一行，缩进一级，每项一行，逗号放在前一项末尾。同行逗号后和二元运算符两侧各留一个空格。
- **条件与分支** `ON` 在对应的 `JOIN` 下缩进一级。`WHERE` 和 `ON` 后接首个条件，后续逻辑连接词 `AND`、`OR` 换行放在行首并缩进一级，混用时按原逻辑加括号分组。`CASE` 与 `END` 对齐，每个 `WHEN … THEN …` 和 `ELSE` 分行缩进一级。
- **括号** 函数名紧接左括号，如 `count(*)`。`AS (`、`IN (`、`OVER (` 等关键字与左括号之间留一个空格，括号内侧不留空格。跨行时左括号放在起始行末尾，内容缩进一级，右括号另起一行与起始行对齐。

```sql
WITH orders (user_id, status, order_amt) AS (
    VALUES
        (1, 'paid', 100),
        (1, 'pending', 50)
)
SELECT
    ord.user_id,
    count(*) AS order_cnt,
    sum(ord.order_amt) AS total_amt
FROM orders AS ord
WHERE ord.status IN ('paid', 'pending')
    AND ord.order_amt > 0
GROUP BY
    ord.user_id
```

在交付、保存或生成 SQL 哈希和执行计划前检查排版。纯排版须保留已有标识符、输出列顺序、字符串、注释和模板占位符，用同一方言对比修改前后的语法树，确认语义不变。

## 既有生产数据集修改前置要求

每次调试、修复、优化或改写既有 Data Center 数据集 SQL，必须先由 `usql-web-query-operator` 从线上目标数据集读取最新已保存的完整 SQL 并落到本次任务本地工作目录，再以该版本为基线修改。此要求也适用于同一任务的后续修改轮次和仅生成待提交候选 SQL。不得从本 Skill 的 `resources/raw_sql/`、canonical SQL、历史快照、上次任务文件或记忆直接起稿；这些资料只用于业务语义参考。线上读取失败、正文不完整或目标身份不明确时，停止该修改链路，不得回退本地旧版。完整步骤见 [查询约束：生产数据集 SQL 修改流程](references/query_governance.md#生产数据集-sql-修改流程)。

## 按任务读取

临时表的当前维护名及历史名称映射见 [临时表维护迁移](knowledge/temp_table_maintenance.md)。生成新 SQL 使用已核实新名；历史/线上 SQL 快照保持原文，不把知识迁移当作生产消费者已切换的证明。

先用 `metadata.json` 确认领域，再按问题定位 `semantic/generated/contract_index.json` 中的 ID / 别名。读取命中的 `semantic/contracts/*.json` 及其 `source_path`，核对状态、哈希、范围和粒度。需要候选实体时查 `semantic/domain_manifest.json`；没有命中或发现冲突时，才扩展到 `references/decision_tree.md`、相关反向索引、表或历史 SQL。已有充分证据时停止扩大阅读，不重复遍历整套目录。

| 任务 | 读取内容 |
|---|---|
| 生成、修复、审核生产 SQL / QueryPlan | [查询约束](references/query_governance.md)、命中的 contract 与源文档；只执行适用规则 |
| 新增 SQL、修改 SQL 或判断验证范围 | [SQL 质量验证](references/sql_quality.md) |
| 调试、修复或替换既有生产数据集 SQL | 先执行 [生产数据集 SQL 修改流程](references/query_governance.md#生产数据集-sql-修改流程)，再进入 SQL 质量验证与 operator Replacement Plan |
| 看板设计、diff、dry-run、字段反查 | [看板设计工作流](knowledge/sql_patterns/dashboard_design_change_workflow.md)；实际能力以 operator registry 为准 |
| 知识入库、contract、schema / canonical SQL / Web profile 同步 | [知识维护](references/knowledge_maintenance.md)；需明确维护授权 |
| 执行、权限或平台错误 | 交给 operator 的对应操作 reference；失败回到原 QuerySpec，不切换领域 |
| 将已确认的数据按渠道推送到群、图片/文案、@提醒与本地调度 | 交给 [data-push](../data-push/SKILL.md) 的 `market_consultant` 渠道适配器；本域继续负责指标语义，不借用青橙规则 |

已登记的期次转化预览通过 `scripts/text2sql.py prepare-report --report period_conversion_preview` 准备 SQL 和 QueryPlan，参数为固定快照日期、小时、实际观测的完整 `period_name`。见[登记报告](references/fixed_query_recipes.json)。

## 必要边界

- 域未知时不套用本域语义；不同部门同名指标不能互相补齐。跨部门比较分别构造 QuerySpec，再在兼容粒度聚合。
- QuerySpec 明确 intent、metrics、dimensions、filters、business_scope、time_range、计算/输出粒度、candidate_tables、join_path、evidence 与 unresolved_slots。证据只来自本域或共享中性物理 schema。
- 只有源哈希有效的 confirmed contracts 可进入生产 QueryPlan。required unresolved / pending / ambiguous 槽位不得手工删除或标成 executable。confirmed 不代表可以自动编译，后者还需 `automatic_compile=true` 与当前编译器支持。
- 通过 `scripts/text2sql.py` 构造并校验 QuerySpec/QueryPlan；复杂 SQL 按已确认语义和源 SQL 审阅，不能伪装成单表自动编译。SQL 经 AST 与 `scripts/validate_sql_rules.py` 校验后，operator 才能接收精确 Hash 匹配的 executable Plan。
- 默认目标为 Presto。公司平台的三参数 `date_add` 解析有差异，使用 interval 日期偏移。物理表使用完整库名，保留每个物理扫描必要的 `dt` / `hour`、业务范围和探索 limit；不编造缺失字段或范围值。
- 保留计算粒度与输出粒度、Join 基数、去重、NULL 和分子/分母语义；优化不得靠删行、改变业务范围或粒度提速。
- QueryPlan、设计工件、Probe 或本地验证都不构成执行、下载、生产修改、发布或知识写回授权。看板 Apply / Publish 由 operator 的独立阶段完成。

## 交付与维护

按用户问题简洁说明关键口径、具体时间/分区/范围、执行状态和未决风险；附 SQL/Plan/证据路径，需要时列出 Query ID。完整字段、lineage、contracts 和验证证据留在工件中，不要求每次回复展开固定长清单。静态验证与实际查询结果分开报告。

读取和写入使用 UTF-8；发现乱码先重读，不据此推断业务。维护检查按 [仓库验证规则](../references/maintenance-verification.md) 选择，不重复运行已被成功完整检查覆盖的子集。机器可执行契约、知识 Hash 与生产门禁保持有效。
