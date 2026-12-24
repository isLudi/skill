"""Safe, actionable operator messages; never echo raw exceptions or row values."""

from __future__ import annotations

import math
import re
import subprocess
from typing import Any


STAGES = {"plan": "预检", "apply_local": "本地合并", "upload": "平台上传", "resolve_source": "识别附件",
          "queued_apply": "上传确认", "queued": "排队", "execute": "执行", "interrupted": "服务中断"}
FIELDS = {
    "qici": "期次", "month": "月份", "year": "年份", "goal": "目标值", "cost": "成本",
    "qudao": "渠道", "grade": "年级", "channel": "渠道分类", "channel_2": "二级渠道",
    "begin_time": "开课时间", "dow": "工作日", "ke_1": "课节数", "xuebu": "学部",
    "jingli": "经理", "dazu": "大组", "xiaozu": "小组", "name": "姓名", "emye_c": "人员标记",
    "employee_name": "人员姓名", "employee_email_name": "人员名称", "email_prefix": "邮箱前缀",
    "employee_email_prefix": "人员邮箱前缀", "leader_employee_email_name": "主管名称",
    "leader_email_prefix": "主管邮箱前缀", "xiaozu_z": "小组邮箱前缀",
    "dept_1": "一级部门", "dept_2": "二级部门", "department": "部门", "zaizhi": "在职状态",
    "group_id": "计划组ID", "group_name": "计划组名称",
}
MESSAGES = {
    "attachment": ("附件未识别", "回复的消息不是可识别的登记表附件。", "请直接回复对应的 Excel 文件发送“@管家 预检此表”；文件名需带登记表名称或维护名。"),
    "wrong_chat": ("来源群不匹配", "该附件不属于当前群的维护范围。", "请在附件所属部门的登记群内预检，勿跨群回复或转用其他群的任务ID。"),
    "authorization": ("操作权限不足", "当前操作人未获得本群的上传确认权限。", "请由本群已授权维护人确认上传，或联系管理员核对权限。"),
    "task_state": ("任务状态不允许确认", "任务不存在、属于其他群，或已不处于等待确认状态。", "先发送“@管家 状态 任务ID”查询；运行中请等待，已成功不要重复上传，已失败需按原因处理后重新预检。"),
    "production_disabled": ("服务尚未开放上传", "本群服务当前只允许预检，生产写入尚未启用。", "请联系本机维护人核对服务配置，确认开放后重新预检；反复确认旧任务不会启用上传。"),
    "source_scope": ("计划来源范围不匹配", "当前计划不属于本群已开放的登记表或来源范围。", "在正确的登记群回复最新附件重新预检；若仍提示此问题，请联系数据维护人核对登记范围。"),
    "login": ("平台登录异常", "平台登录已失效，或当前账号与登记账号不一致。", "请联系本机维护人恢复正确账号的登录，再重新预检；不要反复确认旧任务。"),
    "network": ("连接超时或中断", "读取群消息、附件或平台响应时连接未能完成。", "稍后重新发送预检指令；若持续失败，请联系本机维护人检查连接。"),
    "feishu_auth_timeout": ("飞书认证连接超时", "飞书认证时钟同步或认证密钥引用连接超时。", "稍后重新预检；若持续失败，请联系本机维护人检查飞书认证连接。"),
    "source_expired": ("来源附件过期", "附件已超出登记的有效期，或发送时间无法核验。", "请发送最新版本文件，再回复新附件重新预检。"),
    "row_count": ("来源行数异常", "附件行数超出该表允许的范围。", "检查是否发错表、漏了数据或多带了其他内容；累计表超限时联系数据维护人评审规则，更正后重新发送。"),
    "empty_source": ("附件没有有效数据", "当前工作表没有可读取的数据记录。", "检查是否选错工作表、只有表头或数据未保存，保存完整数据后重新发送。"),
    "relative_change": ("期次数据变化过大", "某期次的记录数与基线相比变化超过允许范围。", "检查是否漏行、重复或选错期次；若为业务调整，请联系数据维护人确认差异后重新预检。"),
    "required_blank": ("必要字段为空", "附件中存在必填字段或业务键空值。", "补齐对应字段的每条记录，检查合并单元格和公式空值，保存后重新发送文件。"),
    "duplicate_key": ("业务键重复", "附件或合并结果出现同一业务键的重复记录。", "核对同一期次、人员或课程等关键字段的重复行，确认应保留的记录后重新发送。"),
    "period_format": ("期次或日期格式错误", "期次、月份或开课时间不符合该表的格式要求。", "按该表要求填写期次和日期；例如八位期次为“20261218期”。修正后重新发送并预检。"),
    "group_period": ("计划组名称与期次不一致", "计划组名称中的期次前缀与该行 qici 字段不一致。", "核对 qici 和 group_name 中的期次前缀，确认两者一致后重新发送。"),
    "schema": ("表结构不匹配", "工作表或列名与登记表结构不一致。", "检查文件是否发错、工作表名称及表头是否正确；保留登记列名后重新发送。"),
    "source_history": ("历史期次差异待确认", "累计附件删除了历史期次，或改动了需要评审的历史范围。", "先保留历史数据，联系数据维护人确认本次应同步的期次，再重新预检。"),
    "target_drift": ("预检计划已过期", "预检后同一累计表被其他任务更新，旧计划不能继续使用。", "等待同表其他任务完成后重新预检，并使用新的任务ID确认上传；不要重复确认旧任务。"),
    "source_drift": ("来源文件已更新", "预检后来源附件或待上传文件出现了新版本。", "回复最新附件重新预检，再用新任务ID确认上传。"),
    "rule_drift": ("规则或配置已更新", "预检后维护规则、权限配置、基线或候选文件发生变化。", "重新预检并使用新的任务ID确认上传。"),
    "file_in_use": ("本地文件无法写入", "本地维护文件正在被占用，或无法完成备份和替换。", "请关闭正在打开该维护表的 Excel，再联系本机维护人核对回执后重新预检。"),
    "local_missing": ("本地维护文件缺失", "运行所需的维护文件或本地工件不可用。", "请联系本机维护人检查维护目录和备份，恢复文件后重新预检。"),
    "formula": ("公式或工作簿异常", "附件含无效公式、未完成重算或异常外部链接。", "使用 Excel 打开文件并完成计算，检查公式错误后保存，再发送新版本预检。"),
    "baseline": ("校验基线不可用", "缺少经过核验的历史基线，当前无法安全比较或合并。", "请联系数据维护人恢复并核对基线后重新预检，勿删除累计文件或重复上传。"),
    "upload_unverified": ("上传结果待核验", "上传过程未取得可确认的最终结果，可能已有表被平台接收。", "先联系数据维护人核对平台导入历史和本地回执；结果确认前不要重复上传。"),
    "upload_mismatch": ("平台导入核验异常", "已取得平台导入记录，但行数、目标校验或收尾步骤未能完成。", "停止重复上传，联系数据维护人核对平台导入记录和目标表。"),
    "platform_import": ("平台导入失败", "平台明确返回本次导入失败。", "联系数据维护人检查平台导入日志，修正问题并重新预检后再操作。"),
    "platform_mapping": ("平台字段映射校验失败", "平台映射页面未完整加载，或字段、目标表未通过一致性核验。", "请联系数据维护人核对页面和目标表映射；修复后重新预检再上传，勿反复确认旧任务。"),
    "data_validation": ("数据校验未通过", "附件或合并结果未通过登记的数据规则。", "联系数据维护人按错误编号核对具体检查项；修正文件后重新发送并预检。"),
    "field_value": ("字段值不合法", "字段中包含该表不允许的值。", "检查提示字段；工作日需为1至7、课节数需为1至6，其他字段按登记模板修正后重新发送。"),
    "prefix": ("邮箱前缀格式错误", "人员、主管或小组邮箱前缀未符合小写格式要求。", "核对提示字段中的邮箱前缀并改为小写，保存后重新发送。"),
    "nonnegative": ("数值不能为负", "成本或目标等数值字段出现负数或无效数值。", "核对提示字段的数值和单元格格式，修正后保存并重新发送。"),
    "system": ("服务执行异常", "本次执行未能完成，暂未取得可归类的原因。", "请联系本机维护人并提供任务ID和错误编号，勿连续重复提交。"),
}


def _number(value: Any) -> float | int | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= 10_000_000 and math.isfinite(value):
        return value
    return None


def _issue(rule: dict[str, Any], family_id: Any = None) -> dict[str, Any]:
    kinds = {
        "source_max_age": "source_expired", "source_time_parse": "source_expired", "source_time_in_future": "source_expired",
        "source_row_count": "row_count", "nonempty_source": "empty_source",
        "source_relative_change": "relative_change", "relative_change_baseline_missing": "baseline",
        "required_column_null_rate": "required_blank", "required_nonblank": "required_blank", "nonblank_key": "required_blank",
        "unique_key": "duplicate_key", "slice_format": "period_format", "datetime_format": "period_format", "month_format": "period_format",
        "formula_count_max": "formula", "lowercase_ascii_prefix": "prefix",
        "allowed_values": "field_value", "disallow_values": "field_value", "required_value": "field_value", "missing_columns": "schema",
        "nonnegative": "nonnegative", "numeric_nonnegative": "nonnegative", "group_name_qici_prefix": "group_period",
    }
    info: dict[str, Any] = {"kind": kinds.get(str(rule.get("rule")), "data_validation")}
    if isinstance(family_id, str):
        info["family_id"] = family_id
    for key in ("count", "source_count", "baseline_count", "relative_change", "max_ratio", "min", "max"):
        if _number(rule.get(key)) is not None:
            info[key] = rule[key]
    if _number(rule.get("row_count")) is not None:
        info["actual"] = rule["row_count"]
    if _number(rule.get("null_count")) is not None:
        info["count"] = rule["null_count"]
    if isinstance(rule.get("column"), str) and rule["column"] in FIELDS:
        info["column"] = rule["column"]
    if isinstance(rule.get("columns"), list):
        info["columns"] = [value for value in rule["columns"] if isinstance(value, str) and value in FIELDS][:8]
    row_numbers = [rule.get("row")]
    if isinstance(rule.get("rows"), list):
        row_numbers.extend(rule["rows"])
    examples = rule.get("examples") or []
    for example in examples if isinstance(examples, list) else []:
        if isinstance(example, dict):
            row_numbers.append(example.get("row"))
            if isinstance(example.get("rows"), list):
                row_numbers.extend(example["rows"])
    safe_rows = sorted({value for value in row_numbers if isinstance(value, int) and not isinstance(value, bool) and 2 <= value <= 10_000_000})[:5]
    if safe_rows:
        info["rows"] = safe_rows
    if re.fullmatch(r"(?:\d{4}|\d{8})期", str(rule.get("slice") or "")):
        info["slice"] = rule["slice"]
    return info


def _text_kind(text: str) -> str:
    value = text.casefold()
    patterns = [
        ("target_drift", ["target workbook drifted", "target changed after", "applied workbook drifted", "local target drifted", "applied target hash mismatch"]),
        ("source_drift", ["source changed", "source message changed", "newer source", "source file changed", "input file sha-256 changed", "source attachment drifted", "downloaded source drifted", "archive child changed", "archive folder identity changed", "archive source bundle set changed"]),
        ("rule_drift", ["registry drift", "registry changed", "baseline drift", "baseline state drifted", "staged workbook drifted", "artifact hash mismatch", "expected plan_sha256", "expected receipt_sha256", "plan hash", "receipt hash", "sha256 mismatch", "sha-256 mismatch"]),
        ("source_expired", ["quality gate expired", "source_max_age"]),
        ("wrong_chat", ["outside the configured chat", "outside its registered chat", "chat mismatch"]),
        ("file_in_use", ["permissionerror", "atomic workbook replacement failed", "winerror 32", "winerror 33", "being used by another"]),
        ("authorization", ["approver for this chat", "permission denied", "forbidden", "missing scope", "insufficient_scope"]),
        ("feishu_auth_timeout", ["failed to synchronize dpop clock", "failed to persist dpop key reference"]),
        ("attachment", ["not a recognized registered source", "指令必须回复", "no matching source message", "expected one replied-to"]),
        ("baseline", ["source baseline", "source-baseline", "baseline state", "baseline is missing"]),
        ("local_missing", ["target workbook does not exist", "target workbook not found", "target workbook missing", "no such file or directory"]),
        ("source_history", ["removed registered slices", "unreviewed historical", "changed too many slices"]),
        ("login", ["login failed", "login required", "login page", "requires manual verification", "not authenticated", "logged-in identity", "refresh login", "account does not match", "identity lookup", "cas_auth_required", "usql credentials", "credentials section"]),
        ("platform_mapping", ["field mapping"]),
        ("schema", ["missing required column", "missing column", "missing source column", "schema mismatch", "unknown column", "worksheet", "sheet not found", "sheet does not exist", "header"]),
        ("formula", ["recalculation", "external link", "formula"]),
        ("duplicate_key", ["duplicate key", "unique_key"]),
        ("period_format", ["slice_format", "datetime_format", "invalid period", "invalid date", "invalid qici", "dated period", "mmdd period", "qici format"]),
        ("required_blank", ["required_nonblank", "nonblank_key", "cannot fill required source column"]),
        ("upload_mismatch", ["import history row count", "reuse import request was not uniquely verified"]),
        ("platform_import", ["temporary table import failed"]),
        ("network", ["timeout", "timed out", "context deadline exceeded", "connection reset", "connection aborted", "connection attempt failed because", "established connection failed because", "protocol_error", "transport:", "network"]),
        ("data_validation", ["validation failed", "validation regressed", "quality gate blocked"]),
    ]
    if re.search(r"\bsheet\b.*\bnot found\b", value):
        return "schema"
    return next((kind for kind, needles in patterns if any(needle in value for needle in needles)), "system")


def classify_failure(error: BaseException | str, stage: str) -> list[dict[str, Any]]:
    payload = getattr(error, "payload", {})
    if not isinstance(payload, dict):
        payload = {}
    failure = payload.get("failure") or {}
    if not isinstance(failure, dict):
        failure = {}
    details = payload.get("error_details") or {}
    details = details if isinstance(details, dict) else {}
    write_stage = failure.get("write_stage") or details.get("write_stage")
    write_stage = write_stage if isinstance(write_stage, str) else None
    if stage == "upload" and write_stage in {"import_requested", "import_history_observed"}:
        if write_stage == "import_requested" and _text_kind(str(failure.get("message") or error)) == "platform_import":
            return [{"kind": "platform_import"}]
        return [{"kind": "upload_unverified" if write_stage == "import_requested" else "upload_mismatch"}]
    issues: list[dict[str, Any]] = []
    blockers = payload.get("blockers") or []
    for blocker in blockers if isinstance(blockers, list) else []:
        if not isinstance(blocker, dict):
            continue
        quality = blocker.get("source_quality") or {}
        quality = quality if isinstance(quality, dict) else {}
        quality_issues = quality.get("issues") or []
        validation_issues = blocker.get("validation_issues") or []
        rules = (quality_issues if isinstance(quality_issues, list) else []) + (validation_issues if isinstance(validation_issues, list) else [])
        rules = [rule for rule in rules if isinstance(rule, dict) and rule.get("severity") not in ("warning", "info")]
        for rule in rules:
            if isinstance(rule, dict):
                issues.append(_issue(rule, blocker.get("family_id")))
        if not rules:
            issues.append({"kind": _text_kind(str(blocker.get("message") or "")),
                           "family_id": blocker.get("family_id") if isinstance(blocker.get("family_id"), str) else None})
    if not issues:
        text = str(failure.get("message") or error)
        kind = "file_in_use" if isinstance(error, PermissionError) else "network" if isinstance(error, subprocess.TimeoutExpired) else _text_kind(text)
        if stage == "upload" and write_stage != "before_import" and kind in {"system", "network", "feishu_auth_timeout"}:
            kind = "upload_unverified"
        info = {"kind": kind}
        if isinstance(failure.get("family_id"), str):
            info["family_id"] = failure["family_id"]
        issues.append(info)
    unique = []
    seen = set()
    for issue in issues:
        key = (issue.get("kind"), issue.get("family_id"), issue.get("column"), issue.get("slice"))
        if key not in seen:
            unique.append(issue)
            seen.add(key)
    return unique[:3]


def render_issue(info: dict[str, Any]) -> tuple[str, str, str]:
    kind = info.get("kind") if isinstance(info.get("kind"), str) and info["kind"] in MESSAGES else "system"
    category, reason, action = MESSAGES[kind]
    if kind == "row_count" and all(_number(info.get(k)) is not None for k in ("actual", "min", "max")):
        reason = f"附件共有 {info['actual']} 行，允许范围为 {info['min']}–{info['max']} 行。"
    elif kind == "relative_change" and all(_number(info.get(k)) is not None for k in ("source_count", "baseline_count", "relative_change", "max_ratio")):
        reason = f"本期 {info['source_count']} 行，基线 {info['baseline_count']} 行，变化 {info['relative_change']:.1%}，超过 {info['max_ratio']:.1%}。"
    elif kind == "field_value":
        reason = {"dow": "工作日必须为1至7。", "ke_1": "课节数必须为1至6。",
                  "dazu": "大组字段包含不允许的占位值。"}.get(info.get("column"), reason) if isinstance(info.get("column"), str) else reason
        action = "按提示字段及登记模板的允许值修正，保存后重新发送文件。"
    details = []
    if isinstance(info.get("column"), str) and info["column"] in FIELDS:
        details.append(f"字段：{info['column']}（{FIELDS[info['column']]}）")
    columns = info.get("columns") or []
    if isinstance(columns, list):
        labels = [f"{value}（{FIELDS[value]}）" for value in columns if isinstance(value, str) and value in FIELDS][:8]
        if labels:
            details.append("字段：" + "、".join(labels))
    if re.fullmatch(r"(?:\d{4}|\d{8})期", str(info.get("slice") or "")):
        details.append(f"期次：{info['slice']}")
    if _number(info.get("count")) is not None:
        details.append(f"涉及数量：{info['count']}")
    row_numbers = info.get("rows") or []
    if isinstance(row_numbers, list):
        safe_rows = [value for value in row_numbers if isinstance(value, int) and not isinstance(value, bool) and 2 <= value <= 10_000_000][:5]
        if safe_rows:
            details.append("参考Excel行号：" + "、".join(map(str, safe_rows)))
    if details:
        reason += " " + "；".join(details) + "。"
    return category, reason, action


def format_failure_notice(reference: str, stage: str, issues: list[dict[str, Any]], error_code: str,
                          family_names: dict[str, str] | None = None, *, accepted: bool = True,
                          succeeded_count: int = 0) -> str:
    lines = [f"任务失败：{reference}" if accepted else "上传未受理" if stage == "upload" else "预检未受理", f"阶段：{STAGES.get(stage, '执行')}"]
    if isinstance(succeeded_count, int) and not isinstance(succeeded_count, bool) and 0 < succeeded_count <= 11:
        lines.append(f"本批已有 {succeeded_count} 张表成功，请勿整批重复上传。")
    for info in (issues or [{"kind": "system"}])[:3]:
        category, reason, action = render_issue(info)
        name = (family_names or {}).get(info.get("family_id")) if isinstance(info.get("family_id"), str) else None
        if name:
            lines.append(f"表格：{name}")
        lines.extend([f"分类：{category}", f"原因：{reason}", f"处理：{action}"])
    lines.append(f"错误编号：{error_code}")
    return "\n".join(lines)
