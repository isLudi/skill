# 青橙过程数据伙伴表局部筛选器

专用操作 `rebuild_qingcheng_partner_filters_draft` 绑定青橙「过程数据」的 `dashboard_4198763863865757697`、伙伴表 `unit_4224989433841659906`、3764 模型和四个固定的旧控件。只给年级、小组、顾问、渠道分配新的取值控件，将透视表和页面对应的四个引用同步切到新 ID。表格字段、筛选条件、全局关系、展示、公式、布局和其他单元须保持原样。通用 `update_component_filter` 保持阻断。

所有命令传入 `--domain qingcheng --dashboard-id ... --expected-dashboard-name ... --output ...`，每次输出使用新路径。完整草稿和全量版本必须一致，固定的原始版本、字段树、节点、模型及所有者会在提交前再次检查。仅使用在本机验证过的注册表和证据。

1. `plan-partner-filters-sandbox` 与 `verify-partner-filters-sandbox` 仅支持独立的 `青橙伙伴筛选验证沙箱_20261225`，传原 `--build-plan` 与 `--build-receipt`。后者另传 `--plan --plan-sha256 --headed --confirm-sandbox-write`。按实测状态核对四个控件、单选组合及清空，逆序恢复并重读完整画像。保留已分配资源，不发布、不自行晋级。
2. `plan-partner-filters` 只读。核查计划及真实注册表，`apply-partner-filters` 另传 `--plan --plan-sha256 --confirm-production-write`。单看板写锁内校验身份、完整基线、注册表和每一步的状态。保存原件及单次尝试日志。发现第三方改动或结果不明时停止。可确认状态的失败只恢复本次布局和单元，恢复失败禁止发布。
3. `publish-partner-filters` 另需 `--plan --plan-sha256 --apply-receipt --receipt-sha256 --release-registry-sha256 --confirm-publish`。确认草稿验收通过且线上版本没有变化后单独发布一次。`verify-partner-filters` 使用相同的计划、回执和注册表哈希，不传发布确认，仅核验已确认受理的发布。核验包括全量活动版本、完整配置、四个独立控件的取值与当前期次透视结果。

新 ID 由平台分配。方案哈希绑定每个维度配置和旧控件，申请回执绑定已分配 ID 与实际写入投影。正式看板已修复或其他配置发生变化后，原方案不可复用。
