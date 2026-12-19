#!/usr/bin/env python3
"""
数据管理平台 — 数据市场 API 脚本
API host follows BDG_ENV; production is the default.

认证模式（无状态）：
  - 有 secret_key → getCookie 接口直接换取接口 cookie
  - 无 secret_key → 自动生成认证链接，引导用户点击登录绑定后告知 agent，再调 getCookie

所有子命令均通过 --key 传入 SecretKey（无则自动生成引导认证）。

用法示例：
  python3 market_api.py search --keyword "用户" --key <secretKey>
  python3 market_api.py detail --id 123 --key <secretKey>
  python3 market_api.py attributes --id 123 --key <secretKey>
  python3 market_api.py test-query --name myontology --attrs "id,name" --key <secretKey>

注意：目前所有数据市场接口均需要登录 Cookie，请通过 --key 传入 SecretKey。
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
from typing import List, Optional

# ── 引入本地认证模块 ─────────────────────────────────────
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)
from auth import ensure_cookie  # noqa: E402

# ── SSL（跳过内网证书验证）────────────────────────────────
_SSL_CTX = ssl.create_default_context()
_SSL_CTX.check_hostname = False
_SSL_CTX.verify_mode = ssl.CERT_NONE

# 部署环境自适应：teable 注入 BDG_ENV(prod/test)，切换数据管理平台域名。
# prod 域名已与大数据团队 prod skill(data-manage-ontology-market) 核对一致。
_BDG_ENV = (os.environ.get("BDG_ENV") or "prod").strip().lower()
_DATA_MANAGE_HOST = "data-manage.baijia.com" if _BDG_ENV == "prod" else "test-data-manage.baijia.com"
BASE_URL = f"https://{_DATA_MANAGE_HOST}/data-management-platform"


def _require_cookie(secret_key: Optional[str], cookie: Optional[str] = None) -> str:
    """
    认证入口：优先使用直接传入的 cookie；否则用 secretKey 调 getCookie 换取 cookie。
    无 secretKey → 自动生成认证链接引导用户登录。
    失败 → 打印引导提示并退出。
    """
    resolved, hint = ensure_cookie(secret_key, cookie=cookie)
    if not resolved:
        print(hint, file=sys.stderr)
        sys.exit(1)
    return resolved


# ─────────────────────────────────────────────────────────
#  通用 HTTP 请求
# ─────────────────────────────────────────────────────────

def _request(
    path: str,
    method: str = "GET",
    params: Optional[dict] = None,
    body: Optional[dict] = None,
    cookie: Optional[str] = None,
) -> dict:
    url = BASE_URL + path
    if params:
        clean = {k: v for k, v in params.items() if v is not None}
        if clean:
            url += "?" + urllib.parse.urlencode(clean)

    data = json.dumps(body).encode("utf-8") if body else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json")
    req.add_header("User-Agent", "Mozilla/5.0 (compatible; DataManageBot/1.0)")
    if cookie:
        req.add_header("Cookie", cookie)

    opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=_SSL_CTX))
    try:
        with opener.open(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
            ct = resp.headers.get("Content-Type", "")
            if "text/html" in ct or raw.lstrip().startswith("<!"):
                raise RuntimeError(
                    "接口返回了 HTML 页面（SSO 登录跳转），当前请求需要有效的登录 Cookie。"
                    "请通过 --key 传入 SecretKey 后重试。"
                )
            return json.loads(raw)
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        if "text/html" in e.headers.get("Content-Type", "") or raw.lstrip().startswith("<!"):
            raise RuntimeError(
                f"HTTP {e.code}：接口返回 HTML 登录页，请通过 --key 传入 SecretKey 后重试。"
            )
        try:
            return json.loads(raw)
        except Exception:
            raise RuntimeError(f"HTTP {e.code} {e.reason}: {raw[:300]}")
    except RuntimeError:
        raise
    except Exception as e:
        raise RuntimeError(f"请求失败 [{method} {url}]: {e}")


def _check_result(resp: dict):
    code = resp.get("code", resp.get("status"))
    if code not in (200, 0, "200", "0", "success", None) and resp.get("errorCode", -1) != 0:
        msg = resp.get("message") or resp.get("msg") or str(resp)
        raise RuntimeError(f"接口错误 (code={code}): {msg}")
    return resp.get("data", resp)


# ─────────────────────────────────────────────────────────
#  数据市场接口
# ─────────────────────────────────────────────────────────

def fetch_market_list(keyword=None, level=None, data_domain=None,
                      delivery_type=None, descend=True, page_no=1, page_size=20,
                      cookie=None) -> dict:
    """GET /api/open/v1/market/ontologies — 需登录"""
    params = {"keyword": keyword, "level": level, "dataDomain": data_domain,
              "deliveryType": delivery_type, "descend": str(descend).lower(),
              "pageNo": page_no, "pageSize": page_size}
    return _check_result(_request("/api/open/v1/market/ontologies", params=params, cookie=cookie))


def fetch_market_detail(ontology_id: str, cookie=None) -> dict:
    """GET /api/open/v1/market/ontologies/:id — 需登录"""
    return _check_result(_request(f"/api/open/v1/market/ontologies/{ontology_id}", cookie=cookie))


def fetch_all_data_domains(cookie: str) -> list:
    """GET /api/v1/data-domains/all — 需登录"""
    return _check_result(_request("/api/v1/data-domains/all", cookie=cookie))


def fetch_current_user_secret(cookie: str) -> dict:
    """GET /api/v1/users/current-secret — 需登录"""
    return _check_result(_request("/api/v1/users/current-secret", cookie=cookie))


def fetch_integration_config(cookie: str) -> dict:
    """GET /api/v1/users/integration-config — 需登录"""
    return _check_result(_request("/api/v1/users/integration-config", cookie=cookie))


def fetch_attributes(ontology_id: str, cookie: str) -> list:
    """GET /api/v1/ontologies/:id/attributes — 需登录"""
    return _check_result(_request(f"/api/v1/ontologies/{ontology_id}/attributes", cookie=cookie))


def fetch_delivery_configs(ontology_id: str, cookie: str) -> list:
    """GET /api/v1/ontologies/:id/delivery-configs — 需登录"""
    return _check_result(_request(f"/api/v1/ontologies/{ontology_id}/delivery-configs", cookie=cookie))


def fetch_slas(ontology_id: str, cookie: str) -> list:
    """GET /api/v1/ontologies/:id/slas — 需登录"""
    return _check_result(_request(f"/api/v1/ontologies/{ontology_id}/slas", cookie=cookie))


def test_market_query(ontology_name: str, attributes: list, filter_list: dict = None,
                      order_list: list = None, page_no: int = 1, page_size: int = 10,
                      cookie: str = None) -> dict:
    """POST /api/v1/market/test-query — 需登录"""
    body = {
        "ontologyName": ontology_name,
        "page": {"pageNo": page_no, "pageSize": page_size, "totalSize": 0},
        "attributes": attributes,
        "filterList": filter_list or {"condition": "AND", "singleFilter": []},
        "orderList": order_list or [],
    }
    return _check_result(_request("/api/v1/market/test-query", method="POST", body=body, cookie=cookie))


def resolve_query_attributes(attrs_arg: Optional[str], ontology_id: Optional[str],
                             cookie: str) -> List[str]:
    """
    决定 test-query 要查的字段列表：
      - 显式 --attrs（逗号分隔）优先，行为不变；
      - 省略 --attrs 但给了 --id → 拉该本体全部属性的 englishName，取**全字段**样例。
    两者都没有则报错（test-query 必须知道查哪些字段）。
    """
    if attrs_arg:
        return [a.strip() for a in attrs_arg.split(",") if a.strip()]
    if ontology_id:
        raw = fetch_attributes(ontology_id, cookie)
        items = raw if isinstance(raw, list) else (raw.get("items") or [raw])
        fields = [(a.get("englishName") or a.get("nameEn")) for a in items if isinstance(a, dict)]
        fields = [f for f in fields if f]
        if not fields:
            raise RuntimeError(f"本体 {ontology_id} 没取到任何字段（attributes 为空）")
        return fields
    raise RuntimeError(
        "test-query 需要指定字段：给 --attrs \"f1,f2,...\"，"
        "或给 --id <ontologyId> 自动取全字段。"
    )


# ── test-query 超时判定 + 重试 ────────────────────────────
# 网关 504 / uoneservice 慢会以 HTTP 200 + error 字段回来（不是异常），
# 措辞固定含"查询超时（网关 504），uoneservice 响应较慢"。这类是**瞬时**故障、
# 值得重试；而"权限不足/参数错误/属性不存在"是确定性失败，重试无意义、也不该重试。
_TIMEOUT_SIGNS = ("超时", "504", "响应较慢", "timeout", "time out", "timed out")

# 仅对超时重试的退避序列（秒）：首次立即，之后 1.5s、3s、4.5s，共 4 次尝试
# （对齐上游 skill-bdg-data-manage-analysis 的重试节奏；uoneservice 瞬时慢多能在几秒内自愈）。
_TQ_RETRY_BACKOFF = (1.5, 3, 4.5)


def _looks_like_timeout(msg) -> bool:
    """错误信息是否是网关超时/504 一类（据此决定要不要重试）。"""
    m = str(msg or "").lower()
    return any(sign in m for sign in _TIMEOUT_SIGNS)


def _query_error(result) -> Optional[str]:
    """从 test-query 返回体里取错误信息（无错返回 None）。"""
    if isinstance(result, dict):
        return result.get("error") or result.get("errorMsg")
    return None


def _backoff_sleep(seconds: float) -> None:
    time.sleep(seconds)


def test_market_query_with_retry(ontology_name: str, attributes: list, filter_list: dict = None,
                                 order_list: list = None, page_no: int = 1, page_size: int = 10,
                                 cookie: str = None, backoff=_TQ_RETRY_BACKOFF) -> dict:
    """
    执行接入测试查询；**仅对网关超时/504 类失败按退避重试**。
    权限不足 / 参数错误 / 属性不存在等确定性失败**不重试**，原样返回，交给 fmt 层区分提示。
    重试仍超时则返回最后一次（超时）结果，由 fmt 层报"超时、已重试"。
    """
    attempts = 1 + len(backoff)
    for i in range(attempts):
        if i > 0:
            print(f"⏳ 网关超时，第 {i}/{len(backoff)} 次重试（等待 {backoff[i - 1]}s）…", file=sys.stderr)
            _backoff_sleep(backoff[i - 1])
        is_last = i == attempts - 1
        try:
            result = test_market_query(
                ontology_name=ontology_name, attributes=attributes,
                filter_list=filter_list, order_list=order_list,
                page_no=page_no, page_size=page_size, cookie=cookie,
            )
        except RuntimeError as e:
            # 请求层异常（socket 超时/网关裸错）：超时类且还有次数才重试，其余直接抛
            if not is_last and _looks_like_timeout(e):
                continue
            raise
        err = _query_error(result)
        if not is_last and err and _looks_like_timeout(err):
            continue
        return result


# ─────────────────────────────────────────────────────────
#  格式化输出
# ─────────────────────────────────────────────────────────

# 展示给用户的本体详情链接：同样按 BDG_ENV 自适应，prod 下别给出 test 链接。
DETAIL_URL_TPL = f"https://{_DATA_MANAGE_HOST}/ontology/market/{{id}}"
LEVEL_LABEL = {"FACT": "事实层", "APPLICATION": "应用层"}
DOMAIN_LABEL = {
    "JIAOYAN": "教研域", "JIAOXUE": "教学域", "SHICHANG": "市场域",
    "YONGHU": "用户域", "ZHUANHUA": "转化域", "FUWU": "服务域",
    "DIANSHANG": "电商域", "RENLI": "人力域", "CAIWU": "财务域", "JINGYING": "经营域",
}


def fmt_list(data: dict) -> str:
    items = data.get("items") or data.get("list") or []
    total = data.get("total", len(items))
    if not items:
        return "未找到匹配的本体，请尝试更换关键词或筛选条件。"

    lines = [f"共找到 **{total}** 个本体（本页 {len(items)} 条）\n",
             "| 本体名称 | 英文名 | 层级 | 数据域 | 负责人 | 状态 | 交付形式 | 详情 |",
             "|---------|--------|------|--------|--------|------|---------|------|"]

    for o in items:
        name = o.get("name") or o.get("ontologyName", "-")
        en = o.get("englishName") or o.get("nameEn", "-")
        level = LEVEL_LABEL.get(o.get("level", ""), o.get("level", "-"))
        domain_code = o.get("dataDomain") or o.get("domain", "")
        domain = DOMAIN_LABEL.get(domain_code, domain_code or "-")
        owner = o.get("owner") or o.get("ownerName") or o.get("principal", "-")
        status = o.get("status", "-")
        delivery = o.get("deliveryType") or ",".join(o.get("deliveryTypes", [])) or "-"
        oid = o.get("id") or o.get("ontologyId", "")
        link = f"[详情]({DETAIL_URL_TPL.format(id=oid)})" if oid else "-"
        lines.append(f"| {name} | {en} | {level} | {domain} | {owner} | {status} | {delivery} | {link} |")

    return "\n".join(lines)


def fmt_detail(o: dict) -> str:
    oid = o.get("id") or o.get("ontologyId", "")
    lines = [
        f"## 本体详情：{o.get('name', '-')}",
        f"- **英文名**：{o.get('englishName', '-')}",
        f"- **层级**：{LEVEL_LABEL.get(o.get('level', ''), o.get('level', '-'))}",
        f"- **数据域**：{DOMAIN_LABEL.get(o.get('dataDomain', ''), o.get('dataDomain', '-'))}",
        f"- **负责人**：{o.get('owner') or o.get('ownerName', '-')}",
        f"- **状态**：{o.get('status', '-')}",
        f"- **交付形式**：{o.get('deliveryType') or ','.join(o.get('deliveryTypes', [])) or '-'}",
        f"- **用途描述**：{o.get('description') or o.get('desc', '-')}",
        f"- **详情页**：{DETAIL_URL_TPL.format(id=oid)}",
    ]
    return "\n".join(lines)


def fmt_attributes(attrs: list) -> str:
    if not attrs:
        return "该本体暂无属性信息。"
    lines = [f"共 **{len(attrs)}** 个属性字段：\n",
             "| 英文名 | 中文名 | 类型 | 描述 |",
             "|--------|--------|------|------|"]
    for a in attrs:
        en = a.get("englishName") or a.get("nameEn", "-")
        cn = a.get("name") or a.get("nameCn", "-")
        typ = a.get("type") or a.get("dataType", "-")
        desc = a.get("description") or a.get("desc", "-")
        lines.append(f"| `{en}` | {cn} | {typ} | {desc} |")
    return "\n".join(lines)


def fmt_test_result(result: dict) -> str:
    error = _query_error(result)
    if error:
        # 超时（网关 504/uoneservice 慢）与"权限不足/参数错误"是两类不同的失败，
        # 分开提示——超时是瞬时故障（已自动重试），不该引导用户去"申请权限"。
        if _looks_like_timeout(error):
            return (
                "⏱️ 查询超时（网关 504 / uoneservice 响应慢），已自动重试仍未成功：\n"
                f"> {error}\n\n"
                "多半是查询太重，建议依次：① 本体若有 `dt` 分区字段就加 dt 收窄到近 1–3 天；"
                "② 减少字段（全字段先退回关键几列）；③ 调小 `--size`；之后再试。"
            )
        return f"⚠️ 查询失败（权限不足或参数错误）：\n> {error}\n\n请联系本体负责人申请权限。"

    data = result.get("data") or []
    meta = result.get("meta") or []
    page = result.get("page") or {}
    lines = [f"✅ 查询成功，返回 **{len(data)}** 行样例数据（总计 {page.get('totalSize', '?')} 条）\n"]

    if data:
        headers = ([m.get("name") if isinstance(m, dict) else str(m) for m in meta]
                   if meta else list(data[0].keys()) if isinstance(data[0], dict) else [])
        if headers:
            lines.append("| " + " | ".join(headers) + " |")
            lines.append("| " + " | ".join(["---"] * len(headers)) + " |")
            for row in data:
                vals = ([str(row.get(h, "-")) for h in headers] if isinstance(row, dict)
                        else [str(v) for v in row] if isinstance(row, list) else [str(row)])
                lines.append("| " + " | ".join(vals) + " |")
        else:
            lines.append("```json")
            lines.append(json.dumps(data[:5], ensure_ascii=False, indent=2))
            lines.append("```")
    return "\n".join(lines)


# ─────────────────────────────────────────────────────────
#  CLI 入口
# ─────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="数据管理平台-数据市场 API 工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    def _add_key(p):
        p.add_argument("--key", default=None, help="SecretKey（无则自动生成）")
        p.add_argument("--cookie", default=None, help="直接传入 Cookie，跳过 secretKey 认证流程")

    # auth（调试用）
    p_auth = sub.add_parser("auth", help="验证 SecretKey，输出 Cookie")
    _add_key(p_auth)

    # search
    p_search = sub.add_parser("search", help="搜索本体市场列表")
    p_search.add_argument("--keyword", default=None)
    p_search.add_argument("--level", default=None, choices=["FACT", "APPLICATION"])
    p_search.add_argument("--domain", default=None)
    p_search.add_argument("--delivery", default=None,
                          choices=["API", "KAFKA", "MYSQL", "HBASE", "HIVE", "DORIS", "LAKEHOUSE"])
    p_search.add_argument("--page", type=int, default=1)
    p_search.add_argument("--size", type=int, default=20)
    _add_key(p_search)

    # detail
    p_detail = sub.add_parser("detail", help="本体详情")
    p_detail.add_argument("--id", required=True)
    _add_key(p_detail)

    # 以下命令需要 --key
    for name, help_text in [
        ("domains", "数据域列表"),
        ("user-secret", "获取当前用户接入凭证"),
        ("integration-config", "获取接入配置"),
    ]:
        p = sub.add_parser(name, help=help_text)
        _add_key(p)

    p_attr = sub.add_parser("attributes", help="本体属性列表")
    p_attr.add_argument("--id", required=True)
    _add_key(p_attr)

    p_deliv = sub.add_parser("delivery", help="本体交付配置")
    p_deliv.add_argument("--id", required=True)
    _add_key(p_deliv)

    p_sla = sub.add_parser("sla", help="本体 SLA")
    p_sla.add_argument("--id", required=True)
    _add_key(p_sla)

    p_tq = sub.add_parser("test-query", help="接入测试查询")
    p_tq.add_argument("--name", required=True, help="本体英文名")
    p_tq.add_argument("--attrs", default=None,
                      help="逗号分隔的字段列表；省略且给 --id 时自动取全字段")
    p_tq.add_argument("--id", default=None,
                      help="本体 ontologyId；省略 --attrs 时用它自动拉全字段样例")
    p_tq.add_argument("--filter", default=None, help="filterList JSON")
    p_tq.add_argument("--order", default=None, help="orderList JSON")
    p_tq.add_argument("--page", type=int, default=1)
    p_tq.add_argument("--size", type=int, default=10, help="取样行数（默认 10）")
    _add_key(p_tq)

    args = parser.parse_args()

    try:
        # A market result must not reuse numbered choices from an older sync list.
        if args.cmd in ("search", "detail", "attributes", "test-query"):
            from harness_state import invalidate_recent_candidates
            invalidate_recent_candidates()
        if args.cmd == "auth":
            cookie = _require_cookie(args.key, cookie=args.cookie)
            print(f"✅ Cookie 有效（前 80 字符）：\n{cookie[:80]}...")

        elif args.cmd == "search":
            cookie = _require_cookie(args.key, cookie=args.cookie)
            data = fetch_market_list(
                keyword=args.keyword, level=args.level, data_domain=args.domain,
                delivery_type=args.delivery, page_no=args.page, page_size=args.size,
                cookie=cookie,
            )
            print(fmt_list(data))

        elif args.cmd == "detail":
            cookie = _require_cookie(args.key, cookie=args.cookie)
            print(fmt_detail(fetch_market_detail(args.id, cookie=cookie)))

        elif args.cmd == "domains":
            cookie = _require_cookie(args.key, cookie=args.cookie)
            domains = fetch_all_data_domains(cookie)
            print("数据域列表：")
            for d in (domains if isinstance(domains, list) else [domains]):
                print(f"  {d.get('code', d.get('domainCode', '-'))}  {d.get('name', d.get('domainName', '-'))}")

        elif args.cmd == "user-secret":
            cookie = _require_cookie(args.key, cookie=args.cookie)
            print(json.dumps(fetch_current_user_secret(cookie), ensure_ascii=False, indent=2))

        elif args.cmd == "integration-config":
            cookie = _require_cookie(args.key, cookie=args.cookie)
            print(json.dumps(fetch_integration_config(cookie), ensure_ascii=False, indent=2))

        elif args.cmd == "attributes":
            cookie = _require_cookie(args.key, cookie=args.cookie)
            attrs = fetch_attributes(args.id, cookie)
            attrs = attrs if isinstance(attrs, list) else (attrs.get("items") or [attrs])
            print(fmt_attributes(attrs))

        elif args.cmd == "delivery":
            cookie = _require_cookie(args.key, cookie=args.cookie)
            print(json.dumps(fetch_delivery_configs(args.id, cookie), ensure_ascii=False, indent=2))

        elif args.cmd == "sla":
            cookie = _require_cookie(args.key, cookie=args.cookie)
            print(json.dumps(fetch_slas(args.id, cookie), ensure_ascii=False, indent=2))

        elif args.cmd == "test-query":
            cookie = _require_cookie(args.key, cookie=args.cookie)
            attributes = resolve_query_attributes(args.attrs, args.id, cookie)
            # 排查信息：一眼看清这次探查打的哪个环境、拉了多少字段、取几行——
            # 之前"能不能复现 504"来回猜，就缺这条。留在 stderr，不污染给 agent 的 stdout。
            print(
                f"ℹ️ test-query: env={_BDG_ENV} host={_DATA_MANAGE_HOST} "
                f"ontology={args.name} attrs={len(attributes)} pageSize={args.size}",
                file=sys.stderr,
            )
            filter_list = json.loads(args.filter) if args.filter else None
            order_list = []
            if args.order:
                parsed = json.loads(args.order)
                order_list = parsed if isinstance(parsed, list) else [parsed]
            result = test_market_query_with_retry(
                ontology_name=args.name, attributes=attributes,
                filter_list=filter_list, order_list=order_list,
                page_no=args.page, page_size=args.size, cookie=cookie,
            )
            print(fmt_test_result(result))

    except Exception as e:
        print(f"❌ 错误：{e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
