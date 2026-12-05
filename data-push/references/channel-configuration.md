# 本地部门与渠道配置

本文件只描述 `execution_surface=local` 的 Python/Windows 配置。当前配置样本：[自孵化KOC-5元纯课](../config/departments/market_consultant/self_incubated_koc_5.json)。这是本地执行面的唯一事实来源，不在 Skill 正文、入口脚本或旧兼容 JSON 再保存第二份同值配置。妙搭部署身份与 runtime 绑定读 [妙搭部署配置](deployment-configuration.md)；不能把本地 JSON 整体复制成云端环境变量。

## 注册和命名

- domain使用稳定英文ID：`market_consultant`、`qingcheng`。中文展示名不作key。
- channel_id使用snake_case，主业务渠道名称保存在 `channel`；同一群同一口径的有序逻辑渠道可登记 `channels`，其中首项必须等于 `channel`，逐项生成消息及独立回执。原始渠道合并到一条消息时，由所属 policy 固定其精确来源列表，不能把来源列表直接当作多条消息。
- `config/channels.json` 的key是 `domain/channel_id`；值为config目录内的相对路径。
- `scripts/channels/<domain>/<channel_id>.py` 只调用 `cli.main(bound_channel="domain/channel_id")`，不接受跳转到其他部门/渠道的参数。
- 部门业务Skill登记用于语义路由；登记部门不代表已有可执行渠道。
- 这些 key 不包含执行面，是因为 `channels.json` 当前只登记本地渠道；妙搭使用 `domain/miaoda/deployment_id` 的独立 key。

## 配置字段

| 字段 | 用途 / 约束 |
|---|---|
| schema_version | 当前为1；不默默接受未知版本 |
| domain, channel_id, channel, adapter | 精确身份与已实现的adapter；domain不能互相补齐 |
| source | 原始链接/表ID/报告profile等；当前市场配置的source_url只为旧格式兼容，raw_source_url用于当前模式；`channel_match` 必须声明 `field=渠道`、`case_sensitive=true`，精确模式声明与 `channels` 同序的规范值映射，包含模式声明非空 `keyword`。`supervisor_private_app_sync`、`supervisor_yafei_grade_9` 和 `app_grade_9` 可用 `casefold_channels=["app"]` 对 APP 精确值忽略大小写；集团私域及其他渠道仍区分大小写 |
| sender | identity、name、open_id；机器人/用户不可在失败时自动切换 |
| targets | 目标列表：id、chat_id、display_name、enabled；ID唯一、群ID不重复，display_name可变 |
| report | 部门adapter支持的策略参数；当前市场使用period_rule、星期数组、excluded_grades、minimum_post_leads |
| schedule | enabled、first_send_at、timezone、hours、windows_task_name、stagger_order、prepare/send/deadline分钟和retry_minutes |
| upstream | 该渠道自己的证据绑定；当前市场为精确Tiangong任务/版本/执行文件/源码Hash，不用于青橙猜测 |
| base_identity | Base只读身份，与sender分开 |
| state_dir | 渠道独占目录，不同渠道不能相同或父子交叠；原主群历史路径保留 |

市场常规v1错峰调度现仅保留两个高阳团队：13:20、17:20，`stagger_order=1,2`，每2分钟重试至:50。`market-grade-bundle-v2`另有已实现的独立14:00/19:00日历、对应13:00/17:00上游槽位和多图消息协议。同期对比适配器已退役，其配置和17:50任务已删除。两种现行调度由各自适配器校验，不能将新bundle套入v1错峰编号。日历仍为自然周周五期次、周一至周四过程、周五至周日转化。`windows_task_name`必须唯一；不得仅改JSON声明未实现规则。

2026-10-30陈瑞春IP恢复使用 `market-chenruichun-daily-v1`，独立14/19点与13/17点上游映射；复用有序图像投递机制但保留其原始包含匹配、顾问粒度、>5门槛、原指标列和总计。原13:23/17:23/21:23日程不恢复。

## 一渠道多群

仅在用户授权新增目标后向targets添加一个新元素，例如：

```json
{"id":"second_team","chat_id":"oc_exact_verified_id","display_name":"展示名","enabled":true}
```

示例ID不是可执行生产目标。先查真实群 ID 并核验机器人，再填写；原生 @ 只用于身份与群成员资格均已核验的人员。人员无法解析、不在群或成员查询失败时使用姓名文字，不能阻断消息。

- 不指定 `--target` 时处理全部enabled目标；指定时只能使用登记ID，可重复参数选择多个。
- 默认第一个目标沿用渠道state_dir；额外目标用 `state_dir/targets/<id>`。每目标图片、锁和台账互不影响。
- 群改名只更新display_name；不能更改chat_id来“修复”名字。
- 首个目标ID、排序和state_dir与历史状态有关，不可随手重排或复用。迁移状态路径须另行计划与验证，不清空台账。
- `schedule.enabled=false` 只关闭定时发送，不妨碍本地预览；`run --confirm-send` 不会把它改为true。
- 渠道读取先使用服务端过滤，再按 `source.channel_match` 在本地进行审阅过的精确或包含过滤；服务端过滤可能不区分大小写，`raw_read_audit` 必须记录服务端返回数、本地排除数和实际匹配渠道值。APP 大小写兼容例外在服务端只按期次过滤，本地按 `casefold()` 精确等于 `app`，完整读数与上游逐期渠道数都必须一致；不可用子串匹配混入其他 APP 渠道。
- 已审阅的合并例外：`supervisor_private_app_sync` 的 `人工外呼` 映射为 `["人工外呼","唐山TMK"]`。两来源分别做相同期次的精确读取，确认同版本后合并明细；源行数与上游两来源计数之和核验，任何一个为0不阻断，全部为0才跳过。分子分母、门槛、排序及提醒在合并后计算；单条逻辑消息仍与其他消息隔离。其他 policy 未声明的列表映射拒绝执行。
- 多渠道群先按上游双期清单核对本业务期次每个登记渠道的源行数：明确为0的渠道本轮跳过，其余渠道继续各自准备、验证与投递；不能让单一空渠道阻断其他渠道，也不能用Base空结果替代缺失的上游审计。所有被准备渠道仍须分别通过Base行数、同版本、分区、账号、门槛与幂等门禁。全部为0时不发送空消息；未登记或审计异常时失败关闭。
- 2026-12-03 已审阅的朱汉祺IP例外：保留 `supervisor_chenruichun` 入口身份，专用适配器接受 `channel_match={field:渠道,match_mode:contains_any,keywords:[朱博士,朱汉祺],case_sensitive:true}`，以OR匹配且每条记录只计一次，合并后应用顾问≥5门槛。该能力仅属此已登记适配器，不能直接套入其他适配器。当前群、字段与日历见[朱汉祺IP配置](departments/market_consultant/zhu_doctor_ip.md)。
- 添加第二个群不会创建第二个Windows任务；渠道入口负责展开目标，各目标在同一轮内独立等待和发送。

## 与妙搭部署的关系

妙搭记录可用 `source_channel_ref` 引用一个同部门本地渠道，供业务等价对照。该引用不授予发送或切换权限，也不继承本地群、机器人、Windows 任务、状态目录和启停；云端必须从自身部署和服务器固定配置独立核验这些资源。

## 部署验收

新增渠道或修改取数、子进程调用后，启用前按 [计划任务编码与结果恢复](operations.md#计划任务编码与结果恢复) 完成后台环境验收：

- 读回实际任务的执行文件、参数、工作目录、运行身份和登录方式；无发送探针使用相同启动方式，并在独立环境中移除父进程的编码变量，核验中文 JSON 解码和结果落盘。
- 验证查询成功而 stdout 丢失时能恢复原结果；未知结果保持阻断，不完整或过期数据不补零，单渠道异常不影响其他渠道和群。
- 在已授权的首个真实调度窗口核对逐渠道 push_log、发送回执及实际消息读回。分别记录「配置已部署」「后台探针通过」「首轮投递已验证」；未取得首轮回执时明确标为待验证。

## 兼容配置

`config/push_source.json` 和 `config/scheduled_push.json` 只含 `channel_ref / target_id`，旧命令用catalog展开。不要在指针文件添加同名业务字段试图覆盖；修改真正的渠道配置。

新增渠道默认 `schedule.enabled=false`，目标内容在预览和授权前不投递。不要从私聊测试推导群发或启动调度许可。
