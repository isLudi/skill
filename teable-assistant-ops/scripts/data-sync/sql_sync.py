#!/usr/bin/env python3
"""
sql_sync.py — SQL 同步全链路

子命令：
  enabled   查询 SQL 同步灰度开关
  validate  本地静态校验 SQL（不发请求）
  preview   调后端预览（160s 超时，写状态机，支持缓存复用）
  draft     生成 SQL 草稿 + confirm_token
  create    令牌 + sqlHash 双重校验后建单
  progress  轮询进度（终态 done exit 0，failed exit 1）
"""

import argparse
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.request
from typing import Optional

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)
import interaction as ui

# 新脚本使用系统 CA 验证。若沙箱内网需要自签名 CA，请在 SSL_CERT_FILE 中指定 bundle 路径。
_SSL_CTX = ssl.create_default_context()

# 允许的动态参数格式（逐字枚举，不接受其他写法）
VALID_DYNAMIC_PARAMS = [
    "${sysday - 1}",
    "${syshour - 1, date}",
    "${syshour - 1}",
]

# TABLE 模式判定：结构化检测函数中使用，不在此定义关键词列表


def _teable_request(path: str, body: Optional[dict] = None, method: str = "GET",
                    timeout: int = 30) -> dict:
    endpoint = os.environ.get("TEABLE_ENDPOINT") or ""
    token = os.environ.get("TEABLE_TOKEN") or ""
    if not token or not endpoint:
        try:
            with open(os.path.join(os.path.expanduser("~"), ".teable", "cli", "config.json"),
                      encoding="utf-8") as _f:
                _cfg = json.load(_f)
            if isinstance(_cfg, dict):
                token = token or str(((_cfg.get("oauth") or {}).get("accessToken")) or "")
                endpoint = endpoint or str(_cfg.get("endpoint") or "")
        except (OSError, ValueError):
            pass
    if not endpoint or not token:
        raise RuntimeError("未取到 teable 接入信息（TEABLE_ENDPOINT/TEABLE_TOKEN/CLI OAuth）。")
    url = endpoint.rstrip("/") + path
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json")
    req.add_header("Authorization", f"Bearer {token}")
    traffic_env = os.environ.get("TEABLE_TRAFFIC_ENV")
    if traffic_env:
        req.add_header("traffic-env", traffic_env)
    opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=_SSL_CTX))
    try:
        with opener.open(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code} {e.reason}: {raw[:300]}")
    except Exception as e:
        raise RuntimeError(f"请求失败 [{method} {url}]: {e}")


def _unwrap(resp: dict) -> dict:
    code = resp.get("code", resp.get("status"))
    if (isinstance(resp.get("status"), int) and resp["status"] >= 400) or code not in (200, 0, "200", "0", "success", None):
        msg = resp.get("message") or resp.get("msg") or str(resp)
        raise RuntimeError(f"接口错误 (code={code}): {msg}")
    return resp.get("data", resp)


def _load_harness():
    import importlib.util as _ilu
    _p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "harness_state.py")
    spec = _ilu.spec_from_file_location("harness_state", _p)
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _resolve_base_id() -> str:
    """复用状态底座的三级解析，不依赖 sync_plan 或环境变量注入。"""
    return _load_harness().resolve_base_context()[0]


def _check_sql_enabled(base_id: str, hs) -> None:
    """仅明确的 bool True 放行；False 为门禁，查询失败或无效响应为运行期错误。"""
    if not base_id:
        hs.harness_block("无法识别当前多维表空间，不能校验 SQL 同步灰度开关。",
                         "python3 scripts/sync_plan.py context")
    try:
        data = _unwrap(_teable_request(f"/api/sql-sync/enabled?baseId={base_id}"))
        enabled = data.get("enabled") if isinstance(data, dict) else None
        if enabled is not True and enabled is not False:
            raise RuntimeError("响应缺少合法的 boolean enabled")
    except Exception as exc:
        print(f"❌ 错误：SQL 同步灰度查询失败，请重试：{exc}", file=sys.stderr)
        sys.exit(1)
    if enabled is False:
        hs.harness_block(
            "当前空间未开放 SQL 同步灰度，不能使用 SQL 同步。",
            "python3 scripts/sync_plan.py recommend"
        )


# ─────────────────────────────────────────────────────────
#  enabled
# ─────────────────────────────────────────────────────────

def cmd_enabled(base_id: str):
    resp = _teable_request(f"/api/sql-sync/enabled?baseId={base_id}")
    data = _unwrap(resp)
    print(json.dumps({
        "enabled": data.get("enabled"),
        "rollbackEnabled": data.get("rollbackEnabled"),
    }, ensure_ascii=False))


# ─────────────────────────────────────────────────────────
#  validate（本地静态）
# ─────────────────────────────────────────────────────────

def _check_is_table_mode(sql_stripped: str) -> tuple:
    """
    判断 SQL 是否符合严格 TABLE 模式。

    TABLE 模式需同时满足（取自 plan R8 TABLE判定条件）：
    - 单条 SELECT
    - 列名逐项直接来自源表（无 *、无 AS 别名、无函数/表达式）
    - FROM 只有一个「库名.表名」源（无 JOIN、无子查询、无 CTE、无 UNION）
    - 无 GROUP BY / HAVING / ORDER BY / LIMIT / DISTINCT
    - WHERE 仅由「字段 = 字面量」以 AND 连接（无 >、<>、BETWEEN、IN、子查询）
    - 无 ${} 外部动态参数（TABLE 模式的参数通过 --params-json 分离传递，
      SQL 文本中出现 ${} 表示语句含未处理占位符，落 SQL 模式）

    返回 (is_table: bool, advisories: list[str])
    advisories 为建议性提示（exit 0），不是硬约束。
    """
    s = sql_stripped.upper()
    advisories = []

    # SELECT * → 不是 TABLE 模式
    if re.search(r"SELECT\s+\*", s, re.IGNORECASE):
        advisories.append("TABLE 模式不允许 SELECT *，请逐列名列出")
        return False, advisories

    # 复杂子句
    for kw, msg in [
        (r"\bJOIN\b", "TABLE 模式不支持多表关联（JOIN）"),
        (r"\bUNION\b", "TABLE 模式不支持 UNION"),
        (r"\bGROUP\s+BY\b", "TABLE 模式不支持 GROUP BY"),
        (r"\bHAVING\b", "TABLE 模式不支持 HAVING"),
        (r"\bORDER\s+BY\b", "TABLE 模式不支持 ORDER BY"),
        (r"\bLIMIT\b", "TABLE 模式不支持 LIMIT"),
        (r"\bDISTINCT\b", "TABLE 模式不支持 DISTINCT"),
        (r"\bWITH\b", "TABLE 模式不支持 CTE（WITH）"),
    ]:
        if re.search(kw, s):
            advisories.append(msg)
            return False, advisories

    # 子查询
    if re.search(r"SELECT\b.*\bSELECT\b", s, re.DOTALL):
        advisories.append("TABLE 模式不支持子查询")
        return False, advisories

    # 别名 AS
    # 允许 "FROM db.table AS alias" 形式不算列别名；列别名才不允许
    # 检测列列表中有没有 AS（排除 FROM 子句后的 AS）
    select_body = re.match(r"SELECT\s+(.*?)\s+FROM\b", sql_stripped, re.IGNORECASE | re.DOTALL)
    if select_body:
        col_part = select_body.group(1)
        if re.search(r"\bAS\b", col_part, re.IGNORECASE):
            advisories.append("TABLE 模式不允许列别名（AS）")
            return False, advisories
        # 函数/表达式：列部分含括号
        if re.search(r"\(", col_part):
            advisories.append("TABLE 模式不允许函数或表达式列")
            return False, advisories
        # 四则运算符在列部分
        if re.search(r"[+\-*/]", col_part):
            advisories.append("TABLE 模式不允许列表达式（+/-/*//）")
            return False, advisories

    # WHERE 中非等值过滤
    where_match = re.search(r"\bWHERE\b(.*?)(?:\bGROUP\b|\bHAVING\b|\bORDER\b|\bLIMIT\b|$)",
                            sql_stripped, re.IGNORECASE | re.DOTALL)
    if where_match:
        where_body = where_match.group(1)
        for op, op_msg in [
            (r"<>|!=", "TABLE 模式 WHERE 不支持不等于（<>/!=）"),
            (r"\bBETWEEN\b", "TABLE 模式 WHERE 不支持 BETWEEN"),
            (r"\bIN\s*\(", "TABLE 模式 WHERE 不支持 IN"),
            (r"[<>](?!=)", "TABLE 模式 WHERE 不支持大于/小于比较"),
        ]:
            if re.search(op, where_body, re.IGNORECASE):
                advisories.append(op_msg)
                return False, advisories

    identifier = r"`?[A-Za-z_][A-Za-z0-9_]*`?"
    column = identifier + r"(?:\." + identifier + r")?"
    literal = r"(?:'(?:[^']|'')*'|-?\d+(?:\.\d+)?|NULL|TRUE|FALSE)"
    pattern = (r"SELECT\s+" + column + r"(?:\s*,\s*" + column + r")*\s+FROM\s+" +
               identifier + r"\." + identifier + r"(?:\s+WHERE\s+" + column + r"\s*=\s*" + literal +
               r"(?:\s+AND\s+" + column + r"\s*=\s*" + literal + r")*)?\s*;?")
    if not re.fullmatch(pattern, sql_stripped, re.IGNORECASE):
        return False, ["复杂查询需走 SQL 模式；TABLE 仅支持具名列、单表和等值 WHERE"]
    return True, []


def _validate_sql_local(sql: str, source_mode: Optional[str] = None,
                        params_json: Optional[str] = None) -> dict:
    """
    本地静态校验 SQL。

    返回：
      {
        "ok": bool,            # 无硬约束违规 = True
        "advisories": [...],   # 模式建议性提示（exit 0，仅说明建议 SQL 模式）
        "violations": [...],   # 硬约束违规（exit 1，非法动态参数等）
        "suggested_source_mode": "TABLE" | "SQL"
      }

    退出码语义（由 cmd_validate 实现）：
      - violations 非空 → exit 1（硬约束，必须修改）
      - ok=True 或 只有 advisories → exit 0（仅建议）
    """
    sql_stripped = sql.strip()
    advisories = []
    violations = []

    # G27: SQL 长度与空值校验
    if not sql_stripped:
        violations.append("SQL 不能为空")
    elif len(sql.encode("utf-8")) > 65536:
        violations.append("SQL 超过 65536 字节上限")

    placeholder_re = re.compile(r"\$\{[^}]+\}")
    placeholders = placeholder_re.findall(sql_stripped)

    # 推断 TABLE 还是 SQL
    is_table, table_advisories = _check_is_table_mode(sql_stripped)

    if source_mode == "TABLE":
        # 用户强制指定 TABLE 模式：违反 TABLE 约束的都算 advisory（建议改 SQL），
        # 但动态参数格式非法是硬约束
        if not is_table:
            advisories.extend(table_advisories if table_advisories else ["该语句不满足 TABLE 模式约束，建议改用 SQL 模式"])
        suggested = "TABLE"
    elif source_mode == "SQL":
        # SQL 模式：${} 外部参数不被允许（硬约束）
        if placeholders:
            violations.append("SQL 模式不支持 ${...} 外部参数，请改用引擎内置日期函数")
        suggested = "SQL"
    else:
        # 自动推断
        if is_table:
            suggested = "TABLE"
        else:
            suggested = "SQL"
            advisories.extend(table_advisories)

    if suggested == "SQL" and placeholders and source_mode is None:
        advisories.append("复杂查询需走 SQL 模式；SQL 模式不支持 ${...} 外部参数，请改用引擎内置日期函数（DATE_FORMAT 等）")

    # 动态参数格式校验（仅 TABLE 模式或自动推断为 TABLE 时检查）
    if source_mode in ("TABLE", None) and suggested == "TABLE" and params_json:
        try:
            params = json.loads(params_json)
            for p in params:
                val = p.get("paramValue", "")
                allowed_pairs = {("yyyyMMdd", "${sysday - 1}"),
                                 ("yyyyMMdd", "${syshour - 1, date}"), ("HH", "${syshour - 1}")}
                if (p.get("paramType"), val) not in allowed_pairs:
                    violations.append(
                        f"非法动态参数 paramValue={val!r}，仅允许：yyyyMMdd + ${{sysday - 1}} / yyyyMMdd + ${{syshour - 1, date}} / HH + ${{syshour - 1}}"
                    )
        except (json.JSONDecodeError, TypeError) as e:
            violations.append(f"params-json 解析失败：{e}")

    # SQL 模式：${} 外部参数不被允许（硬约束）
    if source_mode == "SQL" and params_json:
        try:
            params = json.loads(params_json)
            if params:
                violations.append("SQL 模式不支持 ${...} 外部参数（params），请改用引擎内置日期函数")
        except (json.JSONDecodeError, TypeError) as e:
            violations.append(f"params-json 解析失败：{e}")

    # G18: paramName 合法性（仅 TABLE 模式）
    if source_mode in ("TABLE", None) and suggested == "TABLE" and params_json:
        try:
            params = json.loads(params_json)
            seen_names = set()
            if len(params) > 20:
                violations.append(f"动态参数最多 20 个，当前 {len(params)} 个")
            for p in params:
                pname = p.get("paramName", "")
                if not re.match(r"^\$\{[A-Za-z_][A-Za-z0-9_]*\}$", pname):
                    violations.append(f"paramName={pname!r} 格式非法，须形如 ${{name}}")
                if pname in seen_names:
                    violations.append(f"paramName={pname!r} 重复")
                seen_names.add(pname)
        except (json.JSONDecodeError, TypeError):
            pass  # already reported in paramValue check

    # 未加引号的占位符检查
    unquoted = re.findall(r'(?<!\')(\$\{[^}]+\})(?!\')', sql_stripped)
    if unquoted:
        for p in unquoted:
            violations.append(f"{p!r} 需要加引号：'{p}'")

    ok = len(violations) == 0
    return {
        "ok": ok,
        "advisories": advisories,
        "violations": violations,
        "suggested_source_mode": suggested,
    }


def schedule_window(unit, now=None):
    import datetime as dt
    zone = dt.timezone(dt.timedelta(hours=8))
    now = now or dt.datetime.now(zone)
    now = now.astimezone(zone)
    if unit not in ("day", "hour"):
        raise ValueError("调度周期只允许 day / hour")
    if unit == "day":
        low = (now + dt.timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        default = low + dt.timedelta(hours=2)
    else:
        candidate = now + dt.timedelta(minutes=5)
        low = candidate.replace(minute=0, second=0, microsecond=0)
        if low < candidate:
            low += dt.timedelta(hours=1)
        default = low
    high = (now + dt.timedelta(days=30)).replace(second=0, microsecond=0)
    return low, high, default


def validate_first_run(unit, value=None, now=None):
    import datetime as dt
    low, high, default = schedule_window(unit, now)
    value = dt.datetime.fromisoformat(value) if value else default
    if value.tzinfo is None or value.second or value.microsecond or not low <= value <= high:
        raise ValueError(f"首次调度时间需在 {low.isoformat()} 至 {high.isoformat()}（北京时间）之间")
    return value


def cmd_validate(args):
    result = _validate_sql_local(args.sql, args.source_mode, args.params_json)
    if result["ok"] and not result.get("advisories"):
        print(f"✅ SQL 校验通过（建议 sourceMode: {result['suggested_source_mode']}）")
    elif result.get("advisories"):
        print(f"⚠️  SQL 建议改用 {result['suggested_source_mode']} 模式：")
        for a in result["advisories"]:
            print(f"  - {a}")
    if result.get("violations"):
        print(f"❌ SQL 存在硬约束违规：")
        for v in result["violations"]:
            print(f"  - {v}")
    print(json.dumps(result, ensure_ascii=False))
    # 仅硬约束 violations 才 exit 1；advisory 类 exit 0
    if result.get("violations"):
        sys.exit(1)


# ─────────────────────────────────────────────────────────
#  preview
# ─────────────────────────────────────────────────────────

def _resolve_source_mode(sql: str, source_mode: Optional[str], params_json: Optional[str]) -> str:
    """显式传入优先；未传时按本地结构判定（单表等值 -> TABLE，其余 -> SQL），
    与后端「缺省 TABLE」不冲突，也不会把复杂查询误发成 TABLE。"""
    if source_mode:
        return source_mode
    return _validate_sql_local(sql, None, params_json)["suggested_source_mode"]


def _preview_identity(sql: str, source_mode: str, params: list, base_id: str) -> str:
    """预览身份：原始 SQL + sourceMode + params(排序) + baseId。
    preview 写入、draft 与 create 核对都用同一函数；与后端 sqlHash 无关。"""
    import hashlib
    try:
        params = sorted(params or [], key=lambda p: (p.get("paramName", ""), p.get("paramType", ""),
                                                      p.get("paramValue", "")))
    except (TypeError, AttributeError):
        params = [str(params)]
    # 不改写 SQL：字面量内部空白有语义，格式变化也保守要求重新预览。
    raw = json.dumps({"sql": sql, "sourceMode": source_mode, "params": params,
                      "baseId": base_id}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _parse_params(params_json: Optional[str]) -> list:
    try:
        return json.loads(params_json) if params_json else []
    except (ValueError, TypeError):
        return [params_json]


def _preview_input_fingerprint(sql: str, source_mode: str, params_json: Optional[str],
                               base_id: str) -> str:
    return _preview_identity(sql, source_mode, _parse_params(params_json), base_id)


def _payload_identity(payload: dict) -> str:
    """磁盘草稿负载对应的预览身份（SQL 模式负载无 params 键，等价于空参数）。"""
    return _preview_identity(payload.get("sql") or "", payload.get("sourceMode") or "",
                             payload.get("params") or [], payload.get("baseId") or "")


def _reset_for_changed_preview(state: dict, hs, isolation_key: str) -> None:
    """已获权或 drafted 态预览输入变化：在发网络前回退 explored，清旧草稿与预览授权。
    这是「配置变更使旧状态失效」的专用路径，不放宽 advance_stage 的通用规则。"""
    state.pop("draft", None)
    state.pop("sql", None)
    state["stage"] = "explored"
    hs.save_state_for_key(isolation_key, state)


def _sql_unavailable(hs):
    hs.harness_block('分析场景本期未开放：对话内不能预览 SQL、生成草稿或建单。',
                     'python3 scripts/interaction.py analytics-placeholder')


def cmd_preview(args, hs, isolation_key: str, state: dict):
    _sql_unavailable(hs)


def _existing_table_names(base_id: str) -> Optional[dict]:
    """返回 {表名: tableId}；失败或响应形状无效返回 None，草稿/建单均停止。"""
    try:
        data = _unwrap(_teable_request(f"/api/base/{base_id}/table"))
        tables = data if isinstance(data, list) else data.get("tables")
        if not isinstance(tables, list) or any(
                not isinstance(t, dict) or not t.get("id") or not (t.get("name") or t.get("tableName"))
                for t in tables):
            return None
        return {(t.get("name") or t.get("tableName")): t["id"] for t in tables}
    except (RuntimeError, ValueError, TypeError, AttributeError):
        return None


def _recommend_target_names(sql: str, unit: str, subject: Optional[str], existing: Optional[dict]) -> list:
    """三推荐：业务名 / 业务名+调度后缀 / 源表英文名；并带同名检查。"""
    match = re.search(r"\bFROM\s+`?[A-Za-z_][\w]*`?\.`?([A-Za-z_][\w]*)`?", sql, re.IGNORECASE)
    en_name = match.group(1) if match else ""
    business = (subject or "").strip() or en_name
    suffix = "_每小时" if unit == "hour" else "_每日"
    names = []
    for name in (business, business + suffix if business else "", en_name):
        if name and name not in names:
            names.append(name)
    return [{"name": n, "exists": (n in existing) if existing is not None else None} for n in names]


def cmd_sql_draft(args, hs, isolation_key: str, state: dict):
    _sql_unavailable(hs)


def cmd_sql_create(token_arg: str, hs, isolation_key: str, state: dict):
    scope = hs.scope_for(_resolve_base_id(), isolation_key)
    state = hs.migrate_state_v1(state, scope)
    receipt = hs.historical_receipt(state, scope, token_arg, {'sql'})
    if receipt:
        hs.print_receipt(receipt)
        return
    _sql_unavailable(hs)


def cmd_progress(task_id: str, max_wait: int = 60, poll_interval_ms: int = None):
    if not 1 <= max_wait <= 180:
        print("❌ 错误：轮询总超时必须在 1–180 秒内。", file=sys.stderr)
        sys.exit(1)
    endpoint = (os.environ.get("TEABLE_ENDPOINT") or "").rstrip("/")
    hs = _load_harness()
    base_id = (os.environ.get("TEABLE_BASE_ID") or "").strip()
    if hs.managed_chat_runtime() and not hs.readonly_without_chat():
        base_id = hs.resolve_base_context()[0]
    has_context = base_id or os.environ.get('TEABLE_CHAT_ID')
    key = hs.get_isolation_key(base_id) if has_context and not hs.readonly_without_chat() else None
    history = hs.load_state_for_key(key, base_id=base_id).get('createdHistory', []) if key and base_id else []
    scope = hs.scope_for(base_id, key)
    link = next((row.get('tableUrl') for row in reversed(history)
                 if row.get('taskId') == task_id and row.get('scope') == scope and row.get('kind') == 'sql'), None)
    print(f"任务链接：{link or endpoint + '/base/' + base_id}；任务标识：{task_id}")
    # MED-7: 优先使用 --poll-interval-ms CLI 参数（毫秒转秒）；否则默认 10s
    poll_interval = poll_interval_ms / 1000.0 if isinstance(poll_interval_ms, (int, float)) and poll_interval_ms > 0 else 10.0
    start = time.time()
    stage = ""
    while True:
        try:
            resp = _teable_request(f"/api/sql-sync/tasks/{task_id}/progress")
            data = _unwrap(resp)
        except Exception as e:
            print(f"⚠️  查询进度失败：{e}，稍后重试…")
            time.sleep(poll_interval)
            if time.time() - start > max_wait:
                print("任务已创建成功，首次计算写入正在后台进行，完成后数据自动呈现；后台进行中，当前阶段：" + (stage or "未知"))
                sys.exit(0)
            continue

        interval_ms = data.get("writingPollIntervalMs")
        if isinstance(interval_ms, (int, float)) and interval_ms > 0:
            poll_interval = interval_ms / 1000.0
        elif isinstance(data.get("pollInterval"), (int, float)) and data["pollInterval"] > 0:
            # Preserve the earlier optional seconds hint; real API uses milliseconds.
            poll_interval = float(data["pollInterval"])

        stage = data.get("stage") or data.get("status") or ""
        if stage == "done":
            print(f"✅ 同步完成！")
            print(json.dumps(data, ensure_ascii=False))
            sys.exit(0)
        if stage == "failed":
            print(f"❌ 同步失败：{data.get('errorMsg') or data.get('error') or '未知错误'}", file=sys.stderr)
            print(json.dumps(data, ensure_ascii=False), file=sys.stderr)
            sys.exit(1)

        elapsed = time.time() - start
        if elapsed > max_wait:
            print("任务已创建成功，首次计算写入正在后台进行，完成后数据自动呈现；后台进行中，当前阶段：" + stage)
            sys.exit(0)

        print(f"  进行中…阶段：{stage}（已等待 {int(elapsed)}s）")
        time.sleep(poll_interval)


# ─────────────────────────────────────────────────────────
#  CLI 入口
# ─────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="SQL 同步工具")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("enabled", help="查询 SQL 同步灰度开关")

    p_val = sub.add_parser("validate", help="本地静态校验 SQL")
    p_val.add_argument("--sql", required=True)
    p_val.add_argument("--source-mode", default=None, dest="source_mode")
    p_val.add_argument("--params-json", default=None, dest="params_json")
    p_val.add_argument("--schedule-unit", default=None, dest="schedule_unit")
    p_val.add_argument("--first-run-time", default=None, dest="first_run_time")

    p_prev = sub.add_parser("preview", help="后端预览（160s 超时）")
    p_prev.add_argument("--sql", required=True)
    p_prev.add_argument("--source-mode", default=None, dest="source_mode")
    p_prev.add_argument("--params-json", default=None, dest="params_json")
    p_prev.add_argument("--sample-size", type=int, default=5, dest="sample_size")

    p_draft = sub.add_parser("draft", help="生成 SQL 草稿 + token")
    p_draft.add_argument("--sql", required=True)
    p_draft.add_argument("--target-name", required=True, dest="target_name")
    p_draft.add_argument("--source-mode", default=None, dest="source_mode")
    p_draft.add_argument("--params-json", default=None, dest="params_json")
    p_draft.add_argument("--schedule-unit", default=None, dest="schedule_unit")
    p_draft.add_argument("--first-run-time", default=None, dest="first_run_time")
    p_draft.add_argument("--subject", default=None, help="业务主题词，用于推荐表名")

    p_create = sub.add_parser("create", help="建单（仅 --token）")
    p_create.add_argument("--token", required=True)

    p_prog = sub.add_parser("progress", help="轮询进度")
    p_prog.add_argument("--task-id", required=True, dest="task_id")
    p_prog.add_argument("--max-wait-seconds", type=int, default=60, dest="max_wait")
    p_prog.add_argument("--poll-interval-ms", type=int, default=None, dest="poll_interval_ms")  # MED-7

    args, unknown = parser.parse_known_args()
    if unknown:
        print(f"❌ 错误：未知参数：{' '.join(unknown)}", file=sys.stderr)
        sys.exit(1)

    hs = _load_harness()

    try:
        if args.cmd == "enabled":
            cmd_enabled(hs.resolve_readonly_base_context()[0])
        elif args.cmd == "validate":
            cmd_validate(args)
        elif args.cmd == "preview":
            cmd_preview(args, hs, '', {})
        elif args.cmd == "draft":
            cmd_sql_draft(args, hs, '', {})
        elif args.cmd == "create":
            base_id = hs.resolve_base_context()[0]
            isolation_key = hs.get_isolation_key(base_id)
            state = hs.load_state_for_key(isolation_key, base_id=base_id)
            cmd_sql_create(args.token, hs, isolation_key, state)
        elif args.cmd == "progress":
            cmd_progress(args.task_id, args.max_wait,
                         poll_interval_ms=getattr(args, "poll_interval_ms", None))
    except SystemExit:
        raise
    except Exception as e:
        print(f"❌ 错误：{e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
