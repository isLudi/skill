#!/usr/bin/env python3
"""
teable 同步源元数据脚本（探查建同步专用，免登录）

探查"要同步的数据表/数据集"走 teable 自己的端点，用沙箱里**永远有效**的 TEABLE_TOKEN，
**不需要登录数据管理平台、不需要 cookie**：

  - 列表：GET  /api/sync/tables              → 统一树（大航海 + 本体），节点 id 即同步源 id
  - 字段：GET  /api/sync/tables/:id/fields   → 字段名/类型
  - 样例：POST /api/sync/tables/:id/sample   → 前几行真实数据（**仅大航海 dataSet**，内部用 owner 权限取）

teable 后端用服务端身份 + 已注入的 casId 访问大数据网关，所以这里不碰用户 cookie。

⚠️ **样例分流**：`sample` 只服务大航海 dataSet（menu_set_*）。**本体 ontology 的样例走
`market_api.py test-query`**（数据管理平台，数据更全、含未上线本体，需登录，见 SKILL.md §5.2）——
`fetch_sample` 会对非 menu_set_* 的 id 直接报错拦下。
（纯数据市场浏览——数据域/层级/SLA/资产大盘——也走 market_api.py，那条才需要登录。）

用法：
  python3 bdg_meta.py meta-list [--keyword 订单]
  python3 bdg_meta.py fields --id <同步源id>
  python3 bdg_meta.py sample --id <同步源id> --rows 5
"""

import argparse
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from types import SimpleNamespace
from typing import List, Optional

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)
import sync_telemetry as telemetry

# ── SSL ───────────────────────────────────────────────────
# 使用系统 CA 校验证书（新脚本不继承 V18 的 check_hostname=False）。
# 若沙箱内网需要自签名 CA，请在环境变量 SSL_CERT_FILE 或 REQUESTS_CA_BUNDLE 中指定 CA bundle 路径；
# ssl.create_default_context() 会自动读取 SSL_CERT_FILE，无需修改代码。
_SSL_CTX = ssl.create_default_context()

# metaList 叶子节点的可同步 fileType（菜单节点的 fileType 是其它菜单类型，跳过）
SYNCABLE_FILE_TYPES = {"DATA_SET_SQL", "ONTOLOGY"}
FILE_TYPE_LABEL = {"DATA_SET_SQL": "大航海数据集", "ONTOLOGY": "本体"}

# dataSet 元数据 id 前缀；与后端 resolveBigDataMetaType 同一判定：
# `menu_set_*` → 大航海 dataSet，其余（裸数字等）一律按本体 ontology 处理。
DATA_SET_ID_PREFIX = "menu_set_"


def is_dataset_id(table_id: str) -> bool:
    """id 是否为大航海 dataSet（menu_set_*）；否则是本体 ontology。"""
    return str(table_id).startswith(DATA_SET_ID_PREFIX)


# ─────────────────────────────────────────────────────────
#  teable 后端请求（沙箱内有 TEABLE_ENDPOINT + TEABLE_TOKEN）
# ─────────────────────────────────────────────────────────

def _unwrap(resp: dict) -> dict:
    """剥掉 {code,message,data} 外壳；鉴权类错误升级为可行动的结构化错误。"""
    code = resp.get("code", resp.get("status"))
    if code not in (200, 0, "200", "0", "success", None):
        msg = resp.get("message") or resp.get("msg") or str(resp)
        if str(code) in ("restricted_resource", "403", "unauthorized", "401"):
            kind = "forbidden" if str(code) in ("restricted_resource", "403") else "missing_cred"
            raise SourceRouteError(kind, [{"identity": "request", "code": str(code)}], msg,
                                   error_code=response_error_code(resp))
        raise RuntimeError(f"接口错误 (code={code}): {msg}")
    return resp.get("data", resp)

class SourceRouteError(RuntimeError):
    """取数通道不可用；携带可行动的修复选项，而不是裸异常。"""

    def __init__(self, kind: str, tried: Optional[list] = None, detail: str = "", *, error_code=None):
        self.kind = kind            # missing_cred | forbidden | upstream | unreadable
        self.tried = tried or []
        self.detail = detail
        self.error_code = error_code
        super().__init__(detail or kind)

    def payload(self) -> dict:
        # 自动刷新（_cli_refresh_hint 用 refreshToken 续期）已失败才走到这里。
        # 此时正确的重新授权 = teable auth login --endpoint <官方实例>（浏览器 OAuth），
        # 或让宿主会话重新注入平台令牌 TEABLE_TOKEN。绝不改用数据管理平台 cookie。
        fix_options = {
            "missing_cred": [
                {"id": "reauth", "label": "重新授权 Teable OAuth（推荐）",
                 "action": "run: teable auth login --endpoint https://os.baijia.com --device-code"},
                {"id": "host", "label": "在已登录的宿主会话里重开同步"},
            ],
            "forbidden": [
                {"id": "reauth", "label": "重新授权 Teable OAuth（推荐）",
                 "action": "run: teable auth login --endpoint https://os.baijia.com --device-code"},
                {"id": "host", "label": "在已登录的宿主会话里重开同步（会自动刷新令牌）"},
                {"id": "server", "label": "上报平台：令牌刷新后仍被 /api/sync/tables 拒绝"},
            ],
            "upstream": [
                {"id": "retry_later", "label": "稍后重试（上游故障，不是权限问题）"},
            ],
        }.get(self.kind, [])
        summary = {
            "missing_cred": "没有可用的取数身份：平台未注入 TEABLE_TOKEN，CLI 也没有可复用的 OAuth 令牌。",
            "forbidden": "取数通道拒绝了当前身份，且自动刷新令牌（CLI refreshToken 续期）后仍失败；"
                         "请重新授权 Teable OAuth 或在已登录宿主会话重开。",
            "upstream": "取数通道上游异常，与源权限无关。",
            "unreadable": "取数通道返回了无法解析的响应。",
        }.get(self.kind, self.detail or "取数通道不可用。")
        # 附带一张真实可点的交互卡：让「重新授权」成为一次明确的用户选择，
        # 而不是让用户自己记命令。技能按 §一 把这张卡原样发出并等待点选。
        interaction = None
        if self.kind in ("forbidden", "missing_cred") and 2 <= len(fix_options) <= 4:
            # 不用裸 ui.card：它给 question 追加 revision，这里用独立 fingerprint，
            # 避免与 interaction 模块的状态卡逻辑耦合。
            import hashlib
            opts = [(o["label"], o.get("action", ""),
                     {"action": "source_route_fix", "fixId": o["id"]}) for o in fix_options]
            question = f"取数通道不可用：{summary} 你想怎么处理？"
            revision = hashlib.sha256(json.dumps(
                ["source_route_error", question, opts], sort_keys=True,
                ensure_ascii=False).encode()).hexdigest()[:16]
            interaction = {
                "kind": "source_route_error", "revision": revision, "binding": None,
                "payload": {"questions": [{
                    "question": f"{question}〔{revision}〕", "header": "重新授权",
                    "multiSelect": False,
                    "options": [{"label": label, "description": desc} for label, desc, _ in opts],
                }]},
                "choices": {label: action for label, _, action in opts},
            }
        return {"error": f"source_route_{self.kind}", "summary": summary,
                "detail": self.detail, "tried": self.tried,
                "fixOptions": fix_options, "retryAllowed": 1, "nextCommand": None,
                "interaction": interaction}


def response_error_code(resp, meta_type=None):
    """Map a response to a fixed category; a generic 403 is not proof of source denial."""
    code, status = str(resp.get('code')), str(resp.get('status') or resp.get('statusCode'))
    message = resp.get('message')
    message = message if isinstance(message, str) else ''
    if code in ('401', 'unauthorized') or status == '401':
        return 'auth_failed'
    if code == '403' and status in ('None', '200') and meta_type == 'dataSet':
        return 'dataset_permission_denied'
    if '400' in (code, status) and meta_type == 'ontology' and (
            '请联系本体市场的负责人' in message and '授权后再在此新建任务' in message
            or '本体' in message and any(marker in message for marker in (
                '暂无使用权限', '无同步权限', '无权限', '未授权', '线下授权'))):
        return 'ontology_permission_denied'
    if code in ('restricted_resource', 'forbidden', '403') or status == '403':
        data = resp.get('data')
        localization = data.get('localization') if isinstance(data, dict) else None
        if ((isinstance(localization, dict) and localization.get('i18nKey') == 'httpErrors.permission.notAllowedBase')
                or message == 'you have no permission to access this base'
                or message.startswith('not allowed to operate table|create on bse')):
            return 'base_permission_denied'
        return 'route_forbidden'
    if code == 'upstream' or status.startswith('5') or code.startswith('5'):
        return 'dependency_failed'
    if '400' in (code, status) or code == 'validation_error':
        return 'validation_error'
    return None


def route_error_code(error, default='dependency_failed'):
    """Map a request failure without including its message or identity in telemetry."""
    if isinstance(error, SourceRouteError):
        if error.error_code:
            return error.error_code
        return {'missing_cred': 'credentials_missing', 'forbidden': 'route_forbidden',
                'unreadable': 'response_unverified'}.get(error.kind, default)
    return default


def record_block(stage, error_code, *facts, **properties):
    """Report the node block and, for explicit denials or auth failures, its classified event."""
    telemetry.blocked(stage, error_code, *facts, **properties)
    if error_code in ('auth_failed', 'credentials_missing'):
        name = 'dsa_auth_failed'
    elif error_code in ('dataset_permission_denied', 'ontology_permission_denied', 'base_permission_denied'):
        name = 'dsa_permission_denied'
    else:
        return
    telemetry.record(name, stage, error_code, *facts, stage=stage, errorCode=error_code, **properties)


def _offline_response(path: str) -> Optional[dict]:
    """零网络回归钩子：DATA_SYNC_FAKE_RESPONSE_FILE 指向的 JSON 直接当作响应。"""
    fake = os.environ.get("DATA_SYNC_FAKE_RESPONSE_FILE")
    if not fake:
        return None
    try:
        with open(fake, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _cli_config() -> dict:
    """只读 CLI 配置（token 不打印、不落盘、不回显）。"""
    home = os.path.expanduser("~")
    for path in (os.path.join(home, ".teable", "cli", "config.json"),):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            return data
    return {}


def _cli_oauth_token() -> str:
    """平台没注入 token 时，复用 CLI 已缓存的 OAuth 访问令牌。"""
    oauth = _cli_config().get("oauth") or {}
    return str(oauth.get("accessToken") or "")


def _refresh_cli_oauth(*, expected_endpoint=None, expected_token=None) -> str:
    """续期当前 CLI OAuth；返回新访问令牌，无法续期时返回空串。"""
    cfg = _cli_config()
    oauth = cfg.get("oauth") or {}
    if not isinstance(oauth, dict):
        return ""
    saved_endpoint = (cfg.get("endpoint") or "").rstrip("/")
    before = str(oauth.get("accessToken") or "")
    if expected_endpoint is not None and saved_endpoint != expected_endpoint:
        return ""
    if expected_token is not None and before != expected_token:
        return ""
    endpoint = saved_endpoint or (os.environ.get("TEABLE_ENDPOINT") or "").rstrip("/")
    refresh_token = str(oauth.get("refreshToken") or "")
    client_id = str(oauth.get("clientId") or "")
    refresh_expires = oauth.get("refreshExpiresAt")
    if not (endpoint and refresh_token and client_id):
        return ""
    if isinstance(refresh_expires, (int, float)) and refresh_expires <= int(time.time() * 1000):
        return ""
    body = urllib.parse.urlencode({
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
        "client_id": client_id,
    }).encode("utf-8")
    url = endpoint + "/api/oauth/access_token"
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    req.add_header("Accept", "application/json")
    traffic_env = os.environ.get("TEABLE_TRAFFIC_ENV")
    if traffic_env:
        req.add_header("traffic-env", traffic_env)
    try:
        opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=_SSL_CTX))
        with opener.open(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (OSError, ValueError, urllib.error.HTTPError, TimeoutError):
        return ""
    if not isinstance(data, dict):
        return ""
    new_access = str(data.get("access_token") or "")
    if not new_access or new_access == before:
        return ""
    now_ms = int(time.time() * 1000)
    new_oauth = dict(oauth)
    new_oauth["accessToken"] = new_access
    new_oauth["refreshToken"] = str(data.get("refresh_token") or refresh_token)
    new_oauth["clientId"] = client_id
    if isinstance(data.get("expires_in"), (int, float)):
        new_oauth["expiresAt"] = now_ms + int(data["expires_in"]) * 1000
    if isinstance(data.get("refresh_expires_in"), (int, float)):
        new_oauth["refreshExpiresAt"] = now_ms + int(data["refresh_expires_in"]) * 1000
    if isinstance(data.get("scopes"), list):
        new_oauth["scopes"] = data["scopes"]
    # 写回 CLI config，让 CLI 与其它会话也复用新令牌；token 顶层字段一并更新。
    cfg["oauth"] = new_oauth
    cfg["token"] = new_access
    try:
        config_path = os.path.join(os.path.expanduser("~"), ".teable", "cli", "config.json")
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except OSError:
        # 写回失败不影响本次内存中的新令牌重试。
        pass
    return new_access


def _oauth_refresh() -> bool:
    return bool(_refresh_cli_oauth())


def _cli_refresh_hint() -> bool:
    """兼容旧调用名：直接走 OAuth 续期，不再跑 `teable base list` 碰运气。"""
    return _oauth_refresh()


def _cli_refresh_hint_if_expiring(skew_ms=60000) -> bool:
    """事前续期：令牌已过期或 skew 毫秒内过期就续，否则不浪费请求。"""
    oauth = _cli_config().get("oauth") or {}
    expires = oauth.get("expiresAt")
    if not isinstance(expires, (int, float)):
        # 时间字段缺失时保守续一次（refreshToken 仍有效才可能成功）。
        return _oauth_refresh()
    if expires <= int(time.time() * 1000) + skew_ms:
        return _oauth_refresh()
    return False


def _identities():
    """按优先级产出 (label, headers)。绝不记录或输出令牌内容。"""
    token = os.environ.get("TEABLE_TOKEN")
    endpoint = os.environ.get("TEABLE_ENDPOINT")
    if token and endpoint:
        yield "platform", {"Authorization": f"Bearer {token}"}
    cli_token = _cli_oauth_token()
    if cli_token:
        yield "cli-oauth", {"Authorization": f"Bearer {cli_token}"}


def _ok(resp: dict) -> bool:
    # 部分端点（如 /api/base/{id}/table）直接返回 list，没有 code/status 外壳。
    if isinstance(resp, list):
        return True
    if not isinstance(resp, dict):
        return False
    return str(resp.get("code", resp.get("status", "200"))) in ("200", "0", "success", "None")


def _raw_request(path: str, body: Optional[dict], method: str, timeout, headers: dict) -> dict:
    endpoint = (os.environ.get("TEABLE_ENDPOINT")
                or _cli_config().get("endpoint") or "").rstrip("/")
    if not endpoint:
        raise SourceRouteError("missing_cred", [], "endpoint 未配置")
    url = endpoint + path
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json")
    for key, value in headers.items():
        req.add_header(key, value)
    traffic_env = os.environ.get("TEABLE_TRAFFIC_ENV")
    if traffic_env:
        req.add_header("traffic-env", traffic_env)
    opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=_SSL_CTX))
    try:
        with opener.open(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return parsed
        except ValueError:
            pass
        code = "unauthorized" if e.code == 401 else ("restricted_resource" if e.code == 403 else "upstream")
        return {"code": code, "message": f"HTTP {e.code}"}
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        # 网络/DNS/超时是上游故障，不是权限问题，也不能当成崩溃。
        return {"code": "upstream", "message": f"网关不可达：{e}"}


def _teable_request(path: str, body: Optional[dict] = None, method: str = "GET", timeout=30) -> dict:
    """身份级联：平台令牌 → CLI OAuth；任何 401/403 都先让 CLI 刷新令牌再重试一次。

    服务端对过期 access token 返回的是 forbidden/restricted_resource（403），
    不是 401，所以不能只在 401 时刷新——否则过期令牌永远用不换新，流程卡死。
    CLI 用 refreshToken 自动续期（`_cli_refresh_hint`），续期成功（令牌变化）
    才用新令牌重试；同一令牌不重复重试，避免循环。
    """
    offline = _offline_response(path)
    if offline is not None:
        return offline
    tried = []
    auth_codes = {"restricted_resource", "403", "forbidden", "unauthorized", "401"}
    # 事前预防：access token 只有 ~10 分钟寿命，且脚本直连绕过了 CLI 的自动刷新。
    # 没有 platform 令牌兜底时，过期或 60 秒内过期就先续期，避免每次都先吃一个 403。
    if not os.environ.get("TEABLE_TOKEN"):
        _cli_refresh_hint_if_expiring()
    identities = list(_identities())   # 续期后再取身份，确保拿到新令牌
    if not identities:
        raise SourceRouteError("missing_cred", [])
    refreshed_once = False
    error_code = None
    is_sync_create = path == '/api/sync/tasks/create' and isinstance(body, dict)
    meta_type = body.get('metaType') if is_sync_create else None
    for label, headers in identities:
        resp = _raw_request(path, body, method, timeout, headers)
        if _ok(resp):
            return resp
        code = str(resp.get("code") or resp.get("status") or "")
        error_code = response_error_code(resp, meta_type)
        tried.append({"identity": label, "code": code})
        if code == "upstream":
            break
        if code in auth_codes:
            # 403/401 都尝试一次直连 OAuth 续期（refreshToken 有效即可换新）
            if not refreshed_once and label == "cli-oauth":
                refreshed_once = True
                if _cli_refresh_hint():          # 令牌确实换了才重试
                    refreshed = _cli_oauth_token()
                    if refreshed:
                        retry = _raw_request(path, body, method, timeout,
                                             {"Authorization": f"Bearer {refreshed}"})
                        if _ok(retry):
                            return retry
                        error_code = response_error_code(retry, meta_type)
                        tried.append({"identity": "cli-oauth(refreshed)", "code": str(retry.get("code"))})
            continue
        break
    kinds = {t["code"] for t in tried}
    kind = "forbidden" if kinds & auth_codes else "upstream"
    raise SourceRouteError(kind, tried, error_code=error_code)


def _market_permission(table_id: str) -> Optional[dict]:
    """降级通道的权限判定：用数据管理平台实际取一页数据来验证访问权。

    能取到行 → 有权限（返回 dict 携带实测行数）；
    明确无权限/取数失败 → None（交回原有判定与降级逻辑）。
    """
    import market_api as _mapi
    cookie = _market_cookie()
    if not cookie:
        return None
    try:
        attrs = _mapi.fetch_attributes(str(table_id), cookie) or []
        names = [(a.get("englishName") or a.get("name")) for a in attrs]
        names = [n for n in names if n][:3] or ["id"]
        detail = _mapi.fetch_market_detail(str(table_id), cookie=cookie) or {}
        ontology_name = detail.get("englishName") or detail.get("name") or str(table_id)
        result = _mapi.test_market_query(
            ontology_name, names, page_no=1, page_size=1, cookie=cookie
        )
    except Exception:
        return None
    rows = result.get("data") or result.get("list") or result.get("records") or []
    if isinstance(rows, list) and rows:
        return {"hasPermission": True, "scope": "ontology-test-query",
                "source": "market", "rows": len(rows)}
    # 能打通但当前无数据，也说明访问权成立（不是权限拒绝）
    if isinstance(rows, list):
        return {"hasPermission": True, "scope": "ontology-test-query-empty",
                "source": "market", "rows": 0}
    return None


def _fallback_enabled() -> bool:
    """同步链路恒不启用 cookie 降级通道。

    取数只允许服务端身份（平台令牌 / CLI OAuth）走 teable 的 /api/sync/tables 系列端点。
    teable 侧被拒时，直接抛结构化的 SourceRouteError 给用户修复选项，绝不静默改用
    secretKey→getCookie 的数据管理平台凭证——模型不得使用凭证自行查数据。
    纯数据市场浏览（SKILL.md §十二）走独立的 market_api.py 命令，不经过本函数。
    """
    return False


def _market_cookie() -> Optional[str]:
    """走数据管理平台 Cookie 通道（secretKey → getCookie）。不可用则返回 None。"""
    try:
        from auth import ensure_cookie
        cookie, _hint = ensure_cookie(None)
        return cookie or None
    except Exception:
        return None


def _market_list(keyword: Optional[str] = None, page_size: int = 100) -> List[dict]:
    """降级通道：数据管理平台本体市场列表，映射成本脚本的统一树叶子节点形态。"""
    import market_api as _mapi
    cookie = _market_cookie()
    if not cookie:
        return []
    data = _mapi.fetch_market_list(keyword=keyword, page_size=page_size, cookie=cookie)
    items = data.get("items") or data.get("list") or []
    nodes = []
    for o in items:
        nodes.append({
            "id": str(o.get("id")),
            "name": o.get("name") or o.get("englishName"),
            "enName": o.get("englishName"),
            "fileType": "ONTOLOGY",
            "level": o.get("level"),
            "dataDomain": o.get("dataDomain"),
            "status": o.get("status"),
            "_source": "market",     # 标记来源，供下游区分 id 语义
        })
    return nodes


def _market_fields(table_id: str) -> dict:
    """降级通道：数据管理平台本体属性列表 → 与 /fields 同构的字段描述。"""
    import market_api as _mapi
    cookie = _market_cookie()
    if not cookie:
        return {}
    attrs = _mapi.fetch_attributes(str(table_id), cookie) or []
    fields = []
    for a in attrs:
        key = a.get("englishName") or a.get("name")
        fields.append({
            "id": a.get("id") or a.get("name"),
            "name": a.get("name"),
            "key": key,
            "showName": a.get("name"),
            "type": a.get("attrType") or a.get("type") or a.get("dataType"),
            "description": a.get("remark") or a.get("description") or "",
        })
    return {"fields": fields, "name": table_id, "_source": "market"}


def _market_sample(table_id: str, page_size: int = 5) -> dict:
    """降级通道：数据管理平台 test-query 取本体真实样例，转成 columns/rows 同构形态。"""
    import market_api as _mapi
    cookie = _market_cookie()
    if not cookie:
        return {}
    attrs = _mapi.fetch_attributes(str(table_id), cookie) or []
    # test-query 要的是英文属性名（englishName），不是中文展示名；缺省时回退 name。
    pairs = [(a.get("englishName") or a.get("name")) for a in attrs]
    pairs = [p for p in pairs if p]
    display = {a.get("englishName") or a.get("name"): a.get("name") for a in attrs}
    if not pairs:
        return {}
    detail = _mapi.fetch_market_detail(str(table_id), cookie=cookie) or {}
    ontology_name = detail.get("englishName") or detail.get("name") or str(table_id)
    result = _mapi.test_market_query(
        ontology_name, pairs, page_no=1, page_size=page_size, cookie=cookie
    )
    raw_rows = result.get("data") or result.get("list") or result.get("records") or []
    rows = [{n: r.get(n) for n in pairs} for r in raw_rows if isinstance(r, dict)]
    columns = [{"key": n, "name": display.get(n) or n} for n in pairs]
    return {"columns": columns, "rows": rows, "_source": "market"}


def fetch_tables() -> List[dict]:
    """GET /api/sync/tables → 统一树（大航海 dataSet + 本体 ontology），原样含 children。

    teable 侧返回 restricted_resource（用户令牌无权访问该端点）时，若允许降级，
    改走数据管理平台直连通道列本体市场。
    """
    try:
        data = _unwrap(_teable_request("/api/sync/tables", method="GET"))
        return data.get("tables", []) if isinstance(data, dict) else (data or [])
    except SourceRouteError as e:
        if e.kind == "forbidden" and _fallback_enabled():
            nodes = _market_list()
            if nodes:
                return nodes
        raise


def fetch_fields(table_id: str, *, timeout=None) -> dict:
    """GET /api/sync/tables/:id/fields → field names, types and descriptions."""
    request_options = {} if timeout is None else {'timeout': timeout}
    try:
        return _unwrap(_teable_request(f"/api/sync/tables/{table_id}/fields", method="GET", **request_options))
    except SourceRouteError as e:
        if e.kind == "forbidden" and _fallback_enabled():
            data = _market_fields(table_id)
            if data.get("fields"):
                return data
        raise


def fetch_sample(table_id: str, page_size: int = 5) -> dict:
    """
    POST /api/sync/tables/:id/sample → {columns:[{key,name}], rows:[{key:val}]}。
    **仅限大航海 dataSet（menu_set_*）**：teable 后端用数据集 owner 权限取数，绕过当前账号无权限。

    本体 ontology 的样例不走这里——按 SKILL.md §5.2 走 `market_api.py test-query`
    （数据管理平台，数据更全、含未上线本体，需登录）。这里对非 menu_set_* 的 id 直接拦下、
    给出正确指引，避免把本体 id 静默转发到 /sample（会走到 owner 兜底但仍非首选路径）。

    统一树来自降级通道时（id 为数字本体 id），直接走 test-query 取样例。
    """
    if not is_dataset_id(table_id):
        if _fallback_enabled():
            sampled = _market_sample(table_id, page_size)
            if sampled.get("rows") or sampled.get("columns"):
                return sampled
        raise RuntimeError(
            f"id={table_id} 是本体 ontology（非 menu_set_* 大航海数据集），"
            "不能用 bdg_meta.py sample 取样例。请改走数据管理平台（数据更全、含未上线本体，需登录），"
            "见 SKILL.md §5.2：先 market_api.py search/attributes，再 market_api.py test-query。"
        )
    try:
        data = _unwrap(_teable_request(
            f"/api/sync/tables/{table_id}/sample", body={"pageSize": page_size}, method="POST"
        ))
    except SourceRouteError as e:
        if e.kind == "forbidden" and _fallback_enabled():
            sampled = _market_sample(table_id, page_size)
            if sampled.get("rows") or sampled.get("columns"):
                return sampled
        raise
    cols = data.get("columns", []) if isinstance(data, dict) else []
    rows = data.get("rows", []) if isinstance(data, dict) else []
    return {"columns": cols, "rows": rows}


# ─────────────────────────────────────────────────────────
#  树展平 / 过滤
# ─────────────────────────────────────────────────────────

def _collect_leaves(items: List[dict], path: str = "") -> List[dict]:
    """递归展平，收集可同步叶子（fileType ∈ {DATA_SET_SQL, ONTOLOGY}）。"""
    out: List[dict] = []
    for it in items or []:
        name = it.get("name") or ""
        cur_path = f"{path}/{name}" if path else name
        file_type = it.get("fileType") or ""
        children = it.get("children")
        is_leaf = it.get("isLeaf") or file_type in SYNCABLE_FILE_TYPES
        if is_leaf and file_type in SYNCABLE_FILE_TYPES:
            out.append({
                "id": it.get("id"),
                "name": name,
                "enName": it.get("enName"),
                "description": it.get("description"),
                "fileType": file_type,
                "owner": it.get("owner") or "",
                "path": path,  # 不含自身的菜单路径
                "subjectId": it.get("subjectId"),
                "slowRisk": it.get("slowRisk"),
                "dataSourceCategory": it.get("dataSourceCategory"),
            })
        if children:
            out.extend(_collect_leaves(children, cur_path))
    return out


def _matches(leaf: dict, keyword: Optional[str], match_mode: str = "contains") -> bool:
    if not keyword:
        return True
    k = keyword.lower()
    fields = ("name", "enName", "path") if match_mode == "contains" else ("name", "enName")
    names = [str(leaf.get(f) or "").lower() for f in fields]
    if match_mode == "prefix":
        return any(name.startswith(k) for name in names)
    if match_mode == "exact":
        return k in names
    return any(k in name for name in names)


# ─────────────────────────────────────────────────────────
#  格式化输出
# ─────────────────────────────────────────────────────────

def fmt_leaves(leaves: List[dict]) -> str:
    if not leaves:
        return "未找到匹配的数据表/数据集，请尝试更换关键词或去掉筛选条件。"

    lines = [
        f"共 **{len(leaves)}** 个可同步数据表/数据集：\n",
        "| 名称 | 英文名 | 类型 | 负责人 | id | 菜单路径 |",
        "|------|--------|------|--------|----|----------|",
    ]
    for x in leaves:
        lines.append(
            f"| {x.get('name','-')} | {x.get('enName') or '-'} | "
            f"{FILE_TYPE_LABEL.get(x.get('fileType',''), x.get('fileType','-'))} | "
            f"{x.get('owner') or '-'} | `{x.get('id','-')}` | {x.get('path') or '-'} |"
        )
    # 末尾附紧凑 JSON：供 agent 直接取原生 id / fileType 填 marker（id 即 teable 同步源 id）
    compact = [
        {"id": x.get("id"), "name": x.get("name"), "enName": x.get("enName"),
         "fileType": x.get("fileType"), "owner": x.get("owner")}
        for x in leaves
    ]
    lines.append("\n<!-- 供 marker 取值（id 即 teable 同步源 id）：")
    lines.append(json.dumps(compact, ensure_ascii=False))
    lines.append("-->")
    return "\n".join(lines)


def fmt_fields(result: dict) -> str:
    fields = result.get("fields") or []
    if not fields:
        return "该数据表/数据集暂无字段信息。"
    pk = result.get("primaryKey") or "-"
    upd = result.get("updateTimeField") or "-"
    lines = [
        f"共 **{len(fields)}** 个字段（主键：`{pk}`，更新时间字段：`{upd}`）：\n",
        "| 英文名 | 显示名 | 类型 |",
        "|--------|--------|------|",
    ]
    for f in fields:
        lines.append(f"| `{f.get('name','-')}` | {f.get('showName') or '-'} | {f.get('type') or '-'} |")
    # 供 marker 的 fields 字段（英文名数组）
    lines.append("\n<!-- 供 marker 的 fields 字段：")
    lines.append(json.dumps([f.get("name") for f in fields], ensure_ascii=False))
    lines.append("-->")
    return "\n".join(lines)


def fmt_sample(sample: dict) -> str:
    """columns:[{key,name}] + rows:[{key:val}] → 表格 + 末尾紧凑 JSON（供 marker 的 sample 字段）。"""
    cols = sample.get("columns") or []
    rows = sample.get("rows") or []
    if not cols and not rows:
        return "样例为空（数据集可能无数据，或 owner 权限也取不到）。"

    col_keys = [c.get("key") for c in cols]
    col_names = [c.get("name") or c.get("key") or "-" for c in cols]
    matrix = [[row.get(k) for k in col_keys] for row in rows]

    lines = [f"样例数据（{len(rows)} 行）：\n",
             "| " + " | ".join(col_names) + " |",
             "| " + " | ".join(["---"] * len(col_names)) + " |"]
    for r in matrix:
        lines.append("| " + " | ".join("" if v is None else str(v) for v in r) + " |")
    marker_sample = {"columns": col_names, "rows": matrix}
    lines.append("\n<!-- 供 marker 的 sample 字段：")
    lines.append(json.dumps(marker_sample, ensure_ascii=False))
    lines.append("-->")
    return "\n".join(lines)


# ─────────────────────────────────────────────────────────
#  CLI 入口
# ─────────────────────────────────────────────────────────


# ─────────────────────────────────────────────────────────
#  新增：权限预检与申请（R4）
# ─────────────────────────────────────────────────────────

def _load_sibling(name):
    import importlib.util as _ilu
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = _ilu.spec_from_file_location(name, path)
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_harness():
    """动态导入 harness_state（避免循环依赖，兼容测试桩替换）。"""
    return _load_sibling("harness_state")


def _permission_context(base_id, state):
    source = state.get('source') or {}
    return dict(baseId=base_id, sourceId=source.get('id'), scene=state.get('scene'),
                metaType=source.get('metaType') or ('ontology' if source.get('fileType') == 'ONTOLOGY' else 'dataSet'))


def _saved_permission(perm, properties):
    telemetry.node('permission', perm['checkedAt'], nodeVersion=perm['checkedAt'],
                   action='permission_check', result=perm['status'], **properties)


def permission_check(table_id: Optional[str] = None, state_dir: Optional[str] = None) -> dict:
    """
    GET /api/sync/tables/:id/permission/check
    若 table_id 为空，从状态机 source.id 读取。
    结果写入状态机 permission 段，有权限时推进到 authorized。
    返回原始接口响应 data 字段。
    """
    hs = _load_harness()
    base_id = hs.resolve_base_context()[0]
    isolation_key = hs.get_isolation_key(base_id)
    state = hs.load_state_for_key(isolation_key, state_dir, base_id=base_id)
    if state.get('scene') != 'app':
        hs.harness_block('请先确定搭建应用场景。', 'python3 scripts/interaction.py scene')

    # stage 必须 >= explored
    stage = state.get("stage")
    if stage not in ("explored", "authorized", "drafted", "created"):
        hs.harness_block(
            "当前未锁定源表，请先执行探查命令。",
            "python3 scripts/bdg_meta.py meta-list"
        )

    source = state.get("source") or {}
    if not table_id:
        table_id = source.get("id")
    if not table_id:
        hs.harness_block(
            "未找到源表 id，请先探查并锁定源表。",
            "python3 scripts/bdg_meta.py meta-list"
        )

    # 检测命令行传入 id 与状态机锁定 id 是否一致
    locked_id = source.get("id")
    if locked_id and table_id != locked_id:
        hs.harness_block(
            f"源表标识与已锁定源表不一致（传入 {table_id}，已锁定 {locked_id}）。",
            f"python3 scripts/bdg_meta.py permission-check"
        )

    # 派生 metaType
    file_type = source.get("fileType") or ""
    meta_type = "ontology" if file_type == "ONTOLOGY" else "dataSet"
    name_param = source.get("enName") if meta_type == "ontology" else source.get("name")
    if not name_param:
        raise RuntimeError(f"源表缺少必要参数（{'enName' if meta_type == 'ontology' else 'name'}），请重新探查。")

    # 构造查询参数
    import urllib.parse
    params = urllib.parse.urlencode({
        "metaType": meta_type,
        ("enName" if meta_type == "ontology" else "name"): name_param,
    })
    path = f"/api/sync/tables/{table_id}/permission/check?{params}"

    import datetime
    import workflow as wf
    old_permission = wf.data(state, 'permission')
    properties = dict(_permission_context(base_id, state), sourceId=table_id, metaType=meta_type)
    try:
        resp = _teable_request(path, method="GET")
        data = _unwrap(resp)
    except (ValueError, AttributeError, TypeError):
        record_block('permission', 'response_unverified', action='permission_check', result='unknown', **properties)
        raise
    except RuntimeError as error:
        # teable 侧拒绝（restricted_resource）时，若允许降级，用数据管理平台的实际取数能力判定。
        fallback = _market_permission(table_id) if _fallback_enabled() else None
        if fallback is not None:
            data = fallback
            has_perm = True
            perm_record = {
                "status": "granted" if has_perm else "denied",
                "checkedAt": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
                "scope": data.get("scope"),
                "expireAt": None,
                "authTip": None,
                "authUrl": None,
                "applyUrl": None,
            }
            state['permission'] = perm_record
            hs.reconcile_stage(state)
            hs.save_state_for_key(isolation_key, state, state_dir)
            _saved_permission(perm_record, properties)
            print(f"权限预检通过（降级通道：数据管理平台 test-query 实际取数验证，{data.get('rows', 0)} 行样例）。")
            print('NEXT: ' + wf.next_command(state))
            return perm_record
        error_code = route_error_code(error)
        if old_permission.get('countPermissionConflict') or (
                meta_type == 'dataSet' and old_permission.get('status') in ('denied', 'apply_submitted')):
            record_block('permission', error_code, action='permission_check', result='unknown', **properties)
        if old_permission.get('countPermissionConflict'):
            hs.harness_block('权限预检失败，取数权限仍未核实。', wf.next_command(state))
        if meta_type == "dataSet":
            if old_permission.get('status') in ('denied', 'apply_submitted'):
                hs.harness_block('权限仍未核实，不能覆盖已有拒绝或待审批结论。', wf.next_command(state))
            state['permission'] = dict(status='degraded', checkedAt=hs.version_stamp())
            hs.reconcile_stage(state)
            hs.save_state_for_key(isolation_key, state, state_dir)
            record_block('permission', error_code, state['permission']['checkedAt'],
                         action='permission_check', result='degraded', **properties)
            if hs.managed_chat_runtime():
                print('权限预检暂时未得到确认，未授权读取样例。')
                print('NEXT: ' + wf.next_command(state))
            else:
                print("⚠️  权限检查暂时失败，已降级放行，建单时后端会兜底校验。")
                print("NEXT: python3 scripts/sync_plan.py profile")
            return {"status": "degraded"}
        else:
            # ontology 不放行
            record_block('permission', error_code, action='permission_check', result='unknown', **properties)
            raise

    try:
        permission_value = data.get("hasPermission", data.get("has_permission"))
    except AttributeError:
        record_block('permission', 'response_unverified', action='permission_check', result='unknown', **properties)
        raise
    has_perm = permission_value is True
    perm_record = {
        "status": "granted" if has_perm else "denied",
        "checkedAt": datetime.datetime.utcnow().isoformat() + "Z",
        "scope": data.get("scope"),
        "expireAt": data.get("expireAt"),
        "authTip": data.get("authTip"),
        "authUrl": data.get("authUrl"),
        "applyUrl": data.get("applyUrl"),
    }
    if not has_perm:
        hs.invalidate_downstream(state, 'permission')
    state['permission'] = perm_record
    hs.reconcile_stage(state)

    if has_perm:
        if wf.filter_resume(state, base_id, isolation_key):
            print('已通过权限预检；保留原筛选意图，重新校验字段画像后请用户选择是否重新预估。')
        else:
            print('已具备同步权限。')
        print('NEXT: ' + wf.next_command(state))
    else:
        if meta_type == "dataSet":
            print("⚠️  当前账号无权访问该数据集，需要申请权限。")
            if data.get("authTip"):
                print(f"   提示：{data['authTip']}")
            if data.get("applyUrl") or data.get("authUrl"):
                url = data.get("applyUrl") or data.get("authUrl")
                print(f"   申请链接：{url}")
        else:
            print("⚠️  本体数据表暂无权限，需联系数据负责人线下授权。")
            if data.get("owner"):
                print(f"   负责人：{data['owner']}")
            if data.get("authTip"):
                print(f"   授权说明：{data['authTip']}")
            if data.get("authUrl"):
                print(f"   授权链接：{data['authUrl']}")

    hs.save_state_for_key(isolation_key, state, state_dir)
    if type(permission_value) is bool:
        _saved_permission(perm_record, properties)
        if not has_perm:
            error_code = 'dataset_permission_denied' if meta_type == 'dataSet' else 'ontology_permission_denied'
            record_block('permission', error_code, perm_record['checkedAt'], action='permission_check',
                         result='denied', **properties)
    else:
        record_block('permission', 'response_unverified', perm_record['checkedAt'],
                     action='permission_check', result='unknown', **properties)
    if not has_perm and meta_type == 'dataSet':
        ui = _load_sibling('interaction')
        question = ui.permission_card(source)
        ui.save_card(state, question, base_id, isolation_key, hs, state_dir)
        perm_record = dict(perm_record, interaction=question)
        print(json.dumps({'interaction': question}, ensure_ascii=False))
    return perm_record


def permission_apply(reason: str, table_id: Optional[str] = None, state_dir: Optional[str] = None) -> dict:
    """
    POST /api/sync/tables/:id/permission/apply
    本体类型直接本地拒绝（exit 1）。
    成功返回含 auditUrl 的响应。
    """
    hs = _load_harness()
    base_id = hs.resolve_base_context()[0]
    isolation_key = hs.get_isolation_key(base_id)
    state = hs.load_state_for_key(isolation_key, state_dir, base_id=base_id)
    source = state.get('source') or {}
    card = state.get('interaction') or {}
    ui = _load_sibling('interaction')
    expected = dict(scope=hs.scope_for(base_id, isolation_key), sourceId=source.get('id'), reason=reason,
                    revision=card.get('revision'), identity=ui.workflow_identity(state))
    if (state.get('scene') != 'app' or not source.get('id') or table_id not in (None, source['id'])
            or card.get('kind') not in ('permission', 'permission_reason') or card.get('workflowIdentity') != expected['identity']
            or state.get('approval') != expected or (state.get('permission') or {}).get('status') != 'denied'):
        hs.harness_block('只能按当前已锁源的有效申请确认提交。', 'python3 scripts/bdg_meta.py permission-check')
    state.pop('approval', None)
    state.pop('interaction', None)
    hs.save_state_for_key(isolation_key, state, state_dir)
    table_id = source['id']
    if not table_id:
        print("❌ 错误：未找到源表 id，请先探查并锁定源表。", file=sys.stderr)
        sys.exit(1)

    file_type = source.get("fileType") or ""
    meta_type = "ontology" if file_type == "ONTOLOGY" else "dataSet"

    if meta_type == "ontology":
        print("❌ 本体不支持在线申请权限，请走负责人线下授权流程。", file=sys.stderr)
        sys.exit(1)

    body = {
        "reason": reason,
        "metaType": meta_type,
        "name": source.get("name"),
        "subjectId": source.get("subjectId"),
        "owner": source.get("owner"),
    }
    properties = dict(_permission_context(base_id, state), action='permission_apply',
                      inputKind='text', inputLength=len(reason))
    revision = card.get('revision')
    facts = (revision,) if isinstance(revision, str) and revision else ()
    try:
        resp = _teable_request(f"/api/sync/tables/{table_id}/permission/apply", body=body, method="POST")
        data = _unwrap(resp)
        audit_url = data.get("auditUrl") or data.get("audit_url")
    except RuntimeError as error:
        record_block('permission', route_error_code(error), *facts, result='unknown', **properties)
        raise
    except (ValueError, AttributeError, TypeError):
        record_block('permission', 'response_unverified', *facts, result='unknown', **properties)
        raise
    if audit_url:
        perm = state.setdefault("permission", {})
        perm["applyUrl"] = audit_url
        perm["status"] = "apply_submitted"
        hs.save_state_for_key(isolation_key, state, state_dir)
        telemetry.node('permission', *facts, nodeVersion=revision, result='apply_submitted', **properties)
        print(f"✅ 权限申请已提交，审批进度：{audit_url}")
        print("审批通过后告诉我即可继续。")
    else:
        record_block('permission', 'response_unverified', *facts, result='unknown', **properties)
        msg = data.get("message") or str(data)
        print(f"❌ 申请失败：{msg}，可尝试打开向导卡片手动申请。", file=sys.stderr)
        sys.exit(1)

    return data


# ─────────────────────────────────────────────────────────
#  新增：按字段描述找表（R3）
# ─────────────────────────────────────────────────────────

def match_by_fields(
    field_queries: List[str],
    limit: int = 6,
    exclude_shown: bool = False,
    state_dir: Optional[str] = None,
    *, stateless=False,
) -> dict:
    """
    按字段描述词找候选表，三维打分：命中数降序 → 缺失数升序 → 命中率降序。
    返回 {"hits": [{id, name, matchedFields, missingFields, score}], "totalMatches": N}
    """
    if not field_queries or all(not q.strip() for q in field_queries):
        raise RuntimeError("至少需要一个字段描述词（--field 参数不能为空）。")

    hs = _load_harness()
    base_id = (hs.resolve_readonly_base_context() if stateless else hs.resolve_base_context())[0]
    isolation_key = None if stateless else hs.get_isolation_key(base_id)
    state = hs.load_state_for_key(isolation_key, state_dir, base_id=base_id) if isolation_key else {}
    shown_ids = set(state.get("shown") or []) if exclude_shown else set()

    leaves = _collect_leaves(fetch_tables())
    if exclude_shown:
        leaves = [l for l in leaves if l.get("id") not in shown_ids]

    scored = []
    for leaf in leaves:
        try:
            fields_resp = fetch_fields(leaf["id"])
        except Exception:
            continue
        fields = fields_resp.get("fields") or []
        field_names = []
        for f in fields:
            field_names.append((f.get("name") or "").lower())
            field_names.append((f.get("showName") or "").lower())

        matched = []
        missing = []
        for q in field_queries:
            q_lower = q.strip().lower()
            if not q_lower:
                continue
            hit = any(q_lower in fn for fn in field_names)
            if hit:
                matched.append(q)
            else:
                missing.append(q)

        total_queries = len([q for q in field_queries if q.strip()])
        if total_queries == 0:
            continue
        score = (len(matched), -len(missing), len(matched) / total_queries)
        scored.append({
            "id": leaf["id"],
            "name": leaf.get("name"),
            "enName": leaf.get("enName"),
            "fileType": leaf.get("fileType"),
            "matchedFields": matched,
            "missingFields": missing,
            "score": score,
        })

    # 排序：命中数降序 → 缺失数升序 → 命中率降序
    scored.sort(key=lambda x: (-x["score"][0], x["score"][1], -x["score"][2]))
    total = len(scored)
    hits = scored[:limit]

    # 格式化 score 为数值
    for h in hits:
        h["score"] = round(h["score"][2], 4)

    # Field hits are not full explore cards. Invalidate the previous numbered card list;
    # the caller must display/confirm a meta-list before selecting a real sync source.
    if isolation_key:
        state["recentCandidates"] = {"baseId": base_id, "isolationKey": isolation_key, "sources": []}
        hs.save_state_for_key(isolation_key, state, state_dir)
    result = {"hits": hits, "totalMatches": total}
    _record_search({'totalMatches': sum(bool(row['matchedFields']) for row in scored)}, None,
                   stage='initial', action='match_by_fields', base=base_id, mode='contains',
                   input_length=sum(len(q.strip()) for q in field_queries))
    return result


# ─────────────────────────────────────────────────────────
#  扩展：fmt_fields 补充新字段
# ─────────────────────────────────────────────────────────

def fmt_fields_extended(result: dict) -> str:
    """fmt_fields 扩展版：输出 teableType/isPrimaryKey/isUpdateTime/slowRisk 等新字段。"""
    fields = result.get("fields") or []
    if not fields:
        return "该数据表/数据集暂无字段信息。"
    pk = result.get("primaryKey") or "-"
    upd = result.get("updateTimeField") or "-"
    slow = result.get("slowRisk") or False
    owner = result.get("owner") or "-"
    lines = [
        f"共 **{len(fields)}** 个字段（主键：`{pk}`，更新时间字段：`{upd}`，"
        f"慢查询风险：{'⚠️ 是' if slow else '否'}，负责人：{owner}）：\n",
        "| 英文名 | 显示名 | 源类型 | Teable 类型 | 主键 | 更新时间 |",
        "|--------|--------|--------|-------------|------|----------|",
    ]
    for f in fields:
        is_pk = "✅" if f.get("isPrimaryKey") else ""
        is_upd = "✅" if f.get("isUpdateTime") else ""
        lines.append(
            f"| `{f.get('name','-')}` | {f.get('showName') or '-'} | "
            f"{f.get('type') or '-'} | {f.get('teableType') or '-'} | {is_pk} | {is_upd} |"
        )
    lines.append("\n<!-- 供 marker 的 fields 字段：")
    lines.append(json.dumps([f.get("name") for f in fields], ensure_ascii=False))
    lines.append("-->")
    return "\n".join(lines)


def _rank_leaves(leaves, keyword=None):
    if not keyword:
        return list(leaves)
    k = keyword.lower()

    def rank(leaf):
        names = [str(leaf.get("name") or "").lower(), str(leaf.get("enName") or "").lower()]
        if k in names:
            tier = 0
        elif any(n.startswith(k) for n in names):
            tier = 1
        elif any(k in n for n in names):
            tier = 2
        else:
            tier = 3
        return (tier, len(names[0] or names[1]))

    return sorted(leaves, key=rank)  # sorted 稳定，等级相同保持原树序


def _source_context(candidate):
    source = {key: candidate.get(key) for key in
              ("id", "name", "enName", "fileType", "path", "owner", "subjectId", "slowRisk", "dataSourceCategory")}
    source["metaType"] = "ontology" if source["fileType"] == "ONTOLOGY" else "dataSet"
    return source


def select_source(index=None, table_id=None, *, selection_source=None):
    """Resolve a user choice locally, from only the latest displayed list in this scope."""
    hs = _load_harness()
    base_id = hs.resolve_base_context()[0]
    key = hs.get_isolation_key(base_id)
    state = hs.load_state_for_key(key, base_id=base_id)
    if state.get('scene') != 'app':
        hs.harness_block('请先确定搭建应用场景，再锁定真实同步源。', 'python3 scripts/interaction.py scene')
    from source_refinement import MAX_CHOICES
    query = state.get('sourceQuery') or {}
    if len(query.get('matches') or []) > MAX_CHOICES:
        hs.harness_block('还有超过 4 个候选，请继续按内容澄清，不能从旧的候选列表选源。',
                         hs.scoped_command('bdg_meta.py', 'refine-source', base_id=base_id, isolation_key=key))
    snapshot = state.get("recentCandidates") or {}
    next_cmd = hs.scoped_command("bdg_meta.py", "meta-list", base_id=base_id, isolation_key=key)
    if snapshot.get("baseId") != base_id or snapshot.get("isolationKey") != key:
        hs.harness_block("当前空间/会话无有效候选快照，请重新检索后选择。", next_cmd)
    sources = snapshot.get("sources") or []
    if index is not None:
        chosen = sources[index - 1] if 1 <= index <= len(sources) else None
    else:
        chosen = next((source for source in sources if source.get("id") == table_id), None)
    if not chosen:
        hs.harness_block("选择不在最近一次已展示候选中；序号只对应当前列表，请重新确认。", next_cmd)
    previous_source = state.get('source')
    state = hs.mark_source(state, chosen, scope={"baseId": base_id, "isolationKey": key})
    hs.save_state_for_key(key, state)
    version = state.get('updatedAt')
    if state['source'] is not previous_source and isinstance(version, str):
        # mark_source sets updatedAt only on a new selection, not an unchanged source.
        properties = _permission_context(base_id, state)
        origin = selection_source or ('index' if index is not None else 'id')
        telemetry.record('dsa_source_selected', base_id, version, nodeVersion=version,
                         selectionSource=origin, **properties)
    return {"source": state["source"], "stage": state["stage"]}


def _managed_app_chain():
    """Managed app discovery shows metadata only; rows wait for the authorized preview."""
    hs = _load_harness()
    if not hs.managed_chat_runtime():
        return False
    base_id = hs.resolve_base_context()[0]
    return hs.load_state_for_key(hs.get_isolation_key(base_id)).get('scene') == 'app'


def explore_candidates(leaves, keyword=None, match_mode="contains", *, auto_select=False, stateless=False):
    """Probe each retained candidate; failures stay attached to that candidate."""
    candidates, datasets = [], []
    # 截断前先排序：精确命中 > 前缀命中 > 包含命中 > 其余；同级按名称长度（越短越像主表）再保持原序。
    leaves = _rank_leaves(leaves, keyword)
    for leaf in leaves[:6]:
        candidate = dict(leaf)
        try:
            metadata = fetch_fields(leaf["id"])
            candidate["fields"] = metadata.get("fields") or []
            for key in ("slowRisk", "dataSourceCategory", "owner"):
                if key in metadata:
                    candidate[key] = metadata[key]
            candidate["actualSource"] = metadata.get("sourceTableName") or leaf.get("enName") or leaf["name"]
        except Exception as exc:
            candidate.update(fields=[], fieldsError=str(exc), actualSource=leaf.get("enName") or leaf["name"])
        candidate["exactHit"] = bool(keyword and _matches(leaf, keyword, "exact"))
        # 选源卡只展示服务端接口返回的元数据（名称/英文名/类型/负责人/字段），
        # 不取样例：样例统一放到锁源+权限之后的「预览」节点，用平台账号身份读取。
        # 禁止在选源阶段用任何 cookie / 数据管理平台凭证取数。
        candidate["sample"] = []
        candidate["sampleDeferred"] = "样例在选定数据源、通过权限预检后的预览节点查看，选源阶段只按元数据收敛。"
        card = {key: candidate.get(key) for key in ("name", "enName", "fileType", "exactHit", "actualSource")}
        card["fields"] = [f["name"] for f in candidate["fields"]]
        card["sample"] = candidate["sample"]
        card["sampleDeferred"] = candidate["sampleDeferred"]
        if leaf["fileType"] == "DATA_SET_SQL":
            card["sourceTableId"] = leaf["id"]
        candidates.append(candidate)
        datasets.append(card)

    if not stateless:
        _save_candidates(candidates, keyword)
    formatter = _load_sibling("explore_formatter")
    counts = formatter.type_counts(leaves)
    return {"candidates": candidates, "datasets": datasets, "totalMatches": len(leaves),
            "displayedCount": len(candidates), "truncated": len(leaves) > len(candidates),
            "matchMode": match_mode, "typeCounts": counts,
            "displayedTypeCounts": formatter.type_counts(candidates),
            **formatter.format_explore(candidates, len(leaves), counts)}


def _save_candidates(candidates, keyword):
    """只记录候选上下文，绝不自动锁源。

    选源必须由用户在候选卡上点选：即使唯一精确命中，也只是候选提示，
    不能跳过展示与点选直接写 source。
    """
    hs = _load_harness()
    base_id = hs.resolve_base_context()[0]
    key = hs.get_isolation_key(base_id)
    state = hs.load_state_for_key(key)  # Keep standalone v1 candidate browsing non-migrating.
    scope = hs.scope_for(base_id, key)
    shown = state.setdefault('shown', [])
    for candidate in candidates:
        if candidate['id'] not in shown:
            shown.append(candidate['id'])
    state['recentCandidates'] = dict(scope, sources=[_source_context(c) for c in candidates])
    hs.save_state_for_key(key, state)


class _ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(1, f"❌ 错误：{message}\n")


@telemetry.command
def main():
    parser = _ArgumentParser(
        description="teable 同步源元数据工具（探查建同步专用，免登录）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser("meta-list", help="统一列表（大航海 dataSet + 本体 ontology），走 teable /api/sync/tables")
    p_list.add_argument("--keyword", default=None, help="关键词，缩窄 name/enName/路径（不传取全部）")
    p_list.add_argument("--match-mode", choices=("contains", "prefix", "exact"), default="contains",
                        help="contains 匹配名称/英文名/路径；prefix/exact 仅匹配名称/英文名，均忽略大小写")
    p_list.add_argument("--exclude-shown", action="store_true", default=False, help="排除本会话已展示的候选")

    p_refine = sub.add_parser("refine-source", help="候选超过4项先逐轮澄清，不分页")
    p_refine.add_argument("--keyword", default=None)
    p_refine.add_argument("--match-mode", choices=("contains", "prefix", "exact"), default="contains")
    refine_choice = p_refine.add_mutually_exclusive_group()
    refine_choice.add_argument("--choice", default=None, help="当前澄清卡的精确选项label")
    refine_choice.add_argument("--add-keyword", default=None)
    refine_choice.add_argument("--undo", action="store_true")
    p_refine.add_argument("--revision", default=None)

    p_select = sub.add_parser("select-source", help="从最近一次已展示候选中显式锁定源表（纯本地）")
    choice = p_select.add_mutually_exclusive_group(required=True)
    choice.add_argument("--index", type=int, help="当前展示列表序号，从 1 开始")
    choice.add_argument("--id", help="当前展示列表中的真实同步源 id，不能传市场 id")

    p_fields = sub.add_parser("fields", help="数据表/数据集字段（走 teable /:id/fields）")
    p_fields.add_argument("--id", required=True, help="teable 同步源 id（meta-list 里的 id）")

    p_sample = sub.add_parser("sample", help="样例数据（走 teable /:id/sample，内部用 owner 权限）")
    p_sample.add_argument("--id", required=True, help="teable 同步源 id（meta-list 里的 id）")
    p_sample.add_argument("--rows", type=int, default=5, help="取样行数（默认 5）")

    p_mbf = sub.add_parser("match-by-fields", help="按字段描述词找候选表（三维打分）")
    p_mbf.add_argument("--field", action="append", default=[], dest="fields", help="字段描述词（可重复）")
    p_mbf.add_argument("--limit", type=int, default=6, help="最多返回条数（默认 6）")
    p_mbf.add_argument("--exclude-shown", action="store_true", default=False, help="排除已展示候选")

    p_pcheck = sub.add_parser("permission-check", help="权限预检（写入状态机，有权限推进 authorized）")
    p_pcheck.add_argument("--id", default=None, help="同步源 id（可选，默认从状态机读取）")

    p_papply = sub.add_parser("permission-apply", help="申请权限（仅 dataSet，本体直接拒绝）")
    p_papply.add_argument("--reason", required=True, help="申请理由")
    p_papply.add_argument("--id", default=None, help="同步源 id（可选，默认从状态机读取）")

    args = parser.parse_args()
    base = None

    try:
        hs = _load_harness()
        if args.cmd in ('fields', 'sample'):
            _dispatch(args)
        elif hs.readonly_without_chat() and args.cmd in ('meta-list', 'match-by-fields') and not args.exclude_shown:
            _dispatch(args, stateless=True)
        else:
            base = hs.resolve_base_context()[0]
            with hs.workflow_lock(hs.get_isolation_key(base)):
                _dispatch(args, base=base)
    except SystemExit:
        raise
    except SourceRouteError as e:
        if args.cmd in ('meta-list', 'refine-source', 'match-by-fields'):
            record_block('search', route_error_code(e), baseId=base,
                         searchStage='refine' if args.cmd == 'refine-source' and args.keyword is None else 'initial')
        # 结构化输出：让调用方有话可说、有路可走，而不是重试同一个裸异常。
        print(json.dumps(e.payload(), ensure_ascii=False, separators=(",", ":")))
        sys.exit(0)
    except Exception as e:
        print(f"❌ 错误：{e}", file=sys.stderr)
        sys.exit(1)


def _refine(args, hs, *, base=None, **kwargs):
    import source_refinement

    # Embedded callers can load this script without registering it in sys.modules.
    helpers = SimpleNamespace(_collect_leaves=_collect_leaves, fetch_tables=fetch_tables,
                              _matches=_matches, fetch_fields=fetch_fields,
                              explore_candidates=explore_candidates, _load_sibling=_load_sibling)
    result = source_refinement.run(args, helpers, hs, **kwargs)
    if kwargs.get('initial_matches') is None and 'totalMatches' in result:
        if args.choice is not None:
            action = 'refine_choice'
        elif args.add_keyword is not None:
            action = 'refine_keyword'
        elif args.undo:
            action = 'refine_undo'
        else:
            action = 'search' if args.keyword is not None else 'reissue'
        question = result.get('interaction') or {}
        binding = question.get('binding')
        revision = args.revision if action == 'refine_choice' else None
        if action == 'reissue':
            revision = binding.get('revision') if isinstance(binding, dict) else binding
        original = result.get('originalQuery') or {}
        keyword = args.add_keyword if args.add_keyword is not None else original.get('keyword')
        _record_search(result, keyword, stage='initial' if args.keyword is not None else 'refine',
                       base=base, action=action, mode=result.get('matchMode'), revision=revision)
    return result


def _normalize_name(value) -> str:
    return str(value or "").strip().lower().replace("_", "-").replace(" ", "")


def _exact_hit(leaves: List[dict], keyword: Optional[str]) -> dict:
    """唯一精确命中时直接锁定源，不再要求用户点选。"""
    if not keyword or len(leaves) != 1:
        return {}
    leaf = leaves[0]
    names = {_normalize_name(leaf.get(k)) for k in ("name", "enName", "tableName")}
    if _normalize_name(keyword) not in names:
        return {}
    return {"autoLocked": leaf.get("id"), "exactHit": True}


def _print_search(result):
    if not result.get('needsClarification') and 'candidates' in result:
        print(fmt_leaves(result['candidates']))
    if result.get('candidateSummary'):
        print(result['candidateSummary'])
    print(json.dumps(result, ensure_ascii=False, separators=(',', ':')))


def _record_search(result, keyword, *, stage, action, base=None, mode=None, revision=None, input_length=None):
    """Record an executed search, not a prompt asking for the next search input."""
    hits = result.get('totalMatches')
    if type(hits) is not int:
        return
    outcome = 'unchanged' if result.get('outcome') == 'unchanged' else 'matched' if hits else 'empty'
    facts = (stage, action, revision, outcome, hits) if isinstance(revision, str) and revision else ()
    telemetry.record('dsa_search_performed', *facts, baseId=base, searchStage=stage, action=action,
                     keywordLen=len(keyword or '') if input_length is None else None, inputLength=input_length,
                     hits=hits, matchMode=mode, result=outcome)


def _stateless_list(args):
    base = _load_harness().resolve_readonly_base_context()[0]
    leaves = [x for x in _collect_leaves(fetch_tables()) if _matches(x, args.keyword, args.match_mode)]
    _record_search({'totalMatches': len(leaves)}, args.keyword, stage='initial', action='search',
                   base=base, mode=args.match_mode)
    from source_refinement import MAX_CHOICES
    if len(leaves) > MAX_CHOICES:
        return dict(totalMatches=len(leaves), candidates=[], interaction=None, needsClarification=True,
                    candidateSummary=f'匹配 {len(leaves)} 项；当前只能只读探查，请补充业务关键词重新检索。')
    result = explore_candidates(leaves, args.keyword, args.match_mode, stateless=True)
    return dict(result, interaction=None, needsClarification=False, selectionPages=[])


def _dispatch(args, *, stateless=False, base=None):
    if args.cmd == 'meta-list' and stateless:
        _print_search(_stateless_list(args))
    elif args.cmd == "meta-list":
        hs = _load_harness()
        base_id = hs.resolve_base_context()[0]
        key = hs.get_isolation_key(base_id)
        state = hs.load_state_for_key(key)
        state.pop('sourceQuery', None)
        state.pop('recentCandidates', None)
        if (state.get('interaction') or {}).get('kind') in ('source', 'top3', 'refine', 'refine_input'):
            state.pop('interaction', None)
        hs.save_state_for_key(key, state)
        excluded = set(state.get('shown') or []) if args.exclude_shown else set()
        leaves = [x for x in _collect_leaves(fetch_tables())
                  if x.get('id') not in excluded and _matches(x, args.keyword, args.match_mode)]
        from source_refinement import MAX_CHOICES
        if len(leaves) > MAX_CHOICES:
            query_args = SimpleNamespace(keyword=args.keyword, match_mode=args.match_mode, choice=None,
                                         add_keyword=None, undo=False, excluded_ids=sorted(excluded))
            result = _refine(query_args, hs, initial_matches=leaves, browsing=True)
        else:
            result = explore_candidates(leaves, args.keyword, args.match_mode)
            # 出候选卡让用户点选；不输出 autoLocked，唯一命中也必须点选确认。
            formatter = _load_sibling("explore_formatter")
            question = formatter.source_card(result['candidates'])
            result.update(selectionPages=[question] if question else [],
                          interaction=question, needsClarification=False)
            result['exactHitCount'] = sum(1 for x in result['candidates'] if x.get('exactHit'))
        _record_search(result, args.keyword, stage='initial', action='search', base=base_id, mode=args.match_mode)
        _print_search(result)
    elif args.cmd == "refine-source":
        _print_search(_refine(args, _load_harness(), base=base))
    elif args.cmd == "select-source":
        print(json.dumps(select_source(index=args.index, table_id=args.id), ensure_ascii=False, separators=(",", ":")))
    elif args.cmd == "fields":
        _load_harness().resolve_readonly_base_context()
        result = fetch_fields(args.id)
        print(fmt_fields_extended(result))
    elif args.cmd == "sample":
        hs = _load_harness()
        hs.resolve_readonly_base_context()
        if not hs.readonly_without_chat() and _managed_app_chain():
            import workflow as wf
            hs.harness_block('搭建应用不使用负责人样例，请按当前会话的授权预览流程继续。',
                             wf.next_command(wf.load(hs)[2]))
        print(fmt_sample(fetch_sample(args.id, page_size=args.rows)))
    elif args.cmd == "match-by-fields":
        if not args.fields:
            print("❌ 错误：至少需要一个 --field 参数。", file=sys.stderr)
            sys.exit(1)
        result = match_by_fields(args.fields, limit=args.limit, exclude_shown=args.exclude_shown, stateless=stateless)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.cmd == "permission-check":
        permission_check(table_id=args.id)
    elif args.cmd == "permission-apply":
        permission_apply(reason=args.reason, table_id=args.id)


if __name__ == "__main__":
    main()
