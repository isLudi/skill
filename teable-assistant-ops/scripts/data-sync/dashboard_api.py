#!/usr/bin/env python3
"""
数据管理平台 — 资产大盘分析脚本
API host follows BDG_ENV; production is the default.

功能：
  stats    查看本体统计聚合数据
  compare  日/周/月同环比分析

认证模式（无状态）：
  有 --key → getCookie 接口直接换取接口 cookie
  无 --key → 自动生成认证链接，引导用户登录绑定后再调用

用法示例：
  python3 dashboard_api.py stats --key <secretKey>
  python3 dashboard_api.py stats --domain JIAOYAN --start 2026-06-01 --end 2026-06-11 --key <secretKey>
  python3 dashboard_api.py compare --mode day --key <secretKey>
  python3 dashboard_api.py compare --mode week --key <secretKey>
  python3 dashboard_api.py compare --mode month --key <secretKey>
  python3 dashboard_api.py compare --mode day --domain YONGHU --key <secretKey>

数据域白名单（后端固定）：
  JIAOYAN / JIAOXUE / SHICHANG / YONGHU / ZHUANHUA
  FUWU / DIANSHANG / RENLI / CAIWU / JINGYING
"""

import argparse
import json
import os
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta
from typing import Optional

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
# 与 auth.py / market_api.py 保持一致——否则 prod 下用 prod cookie 打 test 域会被 SSO 拦成 HTML。
_BDG_ENV = (os.environ.get("BDG_ENV") or "prod").strip().lower()
_DATA_MANAGE_HOST = "data-manage.baijia.com" if _BDG_ENV == "prod" else "test-data-manage.baijia.com"
BASE_URL = f"https://{_DATA_MANAGE_HOST}/data-management-platform"


def _require_cookie(secret_key: Optional[str], cookie: Optional[str] = None) -> str:
    """
    认证入口：优先使用直接传入的 cookie；否则用 secretKey 调 getCookie 换取 cookie。
    失败则打印引导提示并退出。
    """
    resolved, hint = ensure_cookie(secret_key, cookie=cookie)
    if not resolved:
        print(hint, file=sys.stderr)
        sys.exit(1)
    return resolved

DOMAIN_LABEL = {
    "JIAOYAN": "教研域", "JIAOXUE": "教学域", "SHICHANG": "市场域",
    "YONGHU": "用户域", "ZHUANHUA": "转化域", "FUWU": "服务域",
    "DIANSHANG": "电商域", "RENLI": "人力域", "CAIWU": "财务域", "JINGYING": "经营域",
}
LEVEL_LABEL = {"FACT": "事实层", "APPLICATION": "应用层"}
STATUS_LABEL = {
    "ONLINE": "已上线", "OFFLINE": "已下线", "DRAFT": "草稿",
    "PENDING": "待审批", "REJECTED": "已驳回", "REVIEWING": "审批中",
}


# ─────────────────────────────────────────────────────────
#  通用 HTTP
# ─────────────────────────────────────────────────────────

def _request(path: str, params: Optional[dict] = None, cookie: Optional[str] = None) -> dict:
    url = BASE_URL + path
    if params:
        clean = {k: v for k, v in params.items() if v is not None}
        if clean:
            url += "?" + urllib.parse.urlencode(clean)
    req = urllib.request.Request(url)
    req.add_header("Accept", "application/json")
    req.add_header("User-Agent", "Mozilla/5.0 (compatible; DataMarketBot/1.0)")
    if cookie:
        req.add_header("Cookie", cookie)
    opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=_SSL_CTX))
    try:
        with opener.open(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
            ct = resp.headers.get("Content-Type", "")
            if "text/html" in ct or raw.lstrip().startswith("<!"):
                raise RuntimeError(
                    "接口返回了 HTML 页面（SSO 登录跳转），请通过 --key 传入 SecretKey 后重试。"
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
            raise RuntimeError(f"HTTP {e.code}: {raw[:300]}")
    except RuntimeError:
        raise
    except Exception as e:
        raise RuntimeError(f"请求失败: {e}")


def _check_result(resp: dict):
    code = resp.get("code", resp.get("status"))
    if code not in (200, 0, "200", "0", "success", None) and resp.get("errorCode", -1) != 0:
        msg = resp.get("message") or resp.get("msg") or str(resp)
        raise RuntimeError(f"接口错误 (code={code}): {msg}")
    return resp.get("data", resp)


# ─────────────────────────────────────────────────────────
#  资产大盘接口
# ─────────────────────────────────────────────────────────

def fetch_ontology_stats(
    cookie: str,
    data_domain: str = None,
    status: str = None,
    start_time: str = None,
    end_time: str = None,
) -> dict:
    """GET /api/v1/ontologies/stats"""
    params = {
        "dataDomain": data_domain,
        "status": status,
        "startTime": start_time,
        "endTime": end_time,
    }
    resp = _request("/api/v1/ontologies/stats", params=params, cookie=cookie)
    return _check_result(resp)


# ─────────────────────────────────────────────────────────
#  格式化输出
# ─────────────────────────────────────────────────────────

def _bar(count: int, total: int, width: int = 20) -> str:
    if total == 0:
        return "░" * width
    filled = round(count / total * width)
    return "█" * filled + "░" * (width - filled)


def fmt_stats(stats: dict, title: str = None, date_range: str = None) -> str:
    lines = []
    header = title or "📊 资产大盘统计"
    if date_range:
        header += f"（{date_range}）"
    lines.append(header)
    lines.append("=" * 50)

    # 数据域分布
    domain_stats = stats.get("domainStats") or []
    if domain_stats:
        total_d = sum(d.get("count", 0) for d in domain_stats)
        lines.append(f"\n📂 数据域分布（共 {total_d} 个本体）")
        for d in sorted(domain_stats, key=lambda x: x.get("count", 0), reverse=True):
            code = d.get("domain") or d.get("code", "-")
            label = DOMAIN_LABEL.get(code, code)
            cnt = d.get("count", 0)
            pct = cnt / total_d * 100 if total_d else 0
            bar = _bar(cnt, total_d)
            lines.append(f"  {label:<10} {bar} {cnt:4d}  ({pct:.1f}%)")

    # 层级分布
    level_stats = stats.get("levelStats") or []
    if level_stats:
        total_l = sum(d.get("count", 0) for d in level_stats)
        lines.append(f"\n🏗️  层级分布（共 {total_l} 个）")
        for d in level_stats:
            code = d.get("level") or d.get("code", "-")
            label = LEVEL_LABEL.get(code, code)
            cnt = d.get("count", 0)
            pct = cnt / total_l * 100 if total_l else 0
            lines.append(f"  {label:<12} {cnt:4d}  ({pct:.1f}%)")

    # 状态分布
    status_stats = stats.get("statusStats") or []
    if status_stats:
        total_s = sum(d.get("count", 0) for d in status_stats)
        lines.append(f"\n🔖 状态分布（共 {total_s} 个）")
        for d in sorted(status_stats, key=lambda x: x.get("count", 0), reverse=True):
            code = d.get("status") or d.get("code", "-")
            label = STATUS_LABEL.get(code, code)
            cnt = d.get("count", 0)
            pct = cnt / total_s * 100 if total_s else 0
            lines.append(f"  {label:<12} {cnt:4d}  ({pct:.1f}%)")

    # 属性类型分布
    attr_stats = stats.get("attributeStats") or []
    if attr_stats:
        total_a = sum(d.get("count", 0) for d in attr_stats)
        lines.append(f"\n🏷️  属性类型分布（共 {total_a} 个属性）")
        for d in sorted(attr_stats, key=lambda x: x.get("count", 0), reverse=True):
            code = d.get("attrType") or d.get("type", "-")
            cnt = d.get("count", 0)
            pct = cnt / total_a * 100 if total_a else 0
            lines.append(f"  {code:<12} {cnt:4d}  ({pct:.1f}%)")

    return "\n".join(lines)


def _total_ontologies(stats: dict) -> int:
    """从 statusStats 汇总本体总数。"""
    return sum(d.get("count", 0) for d in (stats.get("statusStats") or []))


def _online_count(stats: dict) -> int:
    for d in (stats.get("statusStats") or []):
        if d.get("status") in ("ONLINE", "online"):
            return d.get("count", 0)
    return 0


def _delta_str(curr: int, prev: int) -> str:
    delta = curr - prev
    if delta > 0:
        return f"+{delta} ↑"
    elif delta < 0:
        return f"{delta} ↓"
    else:
        return "0 ─"


def _pct_change(curr: int, prev: int) -> str:
    if prev == 0:
        return "N/A"
    pct = (curr - prev) / prev * 100
    sign = "+" if pct >= 0 else ""
    return f"{sign}{pct:.1f}%"


def fmt_compare(
    curr_stats: dict,
    hb_stats: dict,     # 环比：上个周期
    tb_stats: dict,     # 同比：去年同期或上周同日
    curr_label: str,
    hb_label: str,
    tb_label: str,
) -> str:
    """格式化同环比输出。"""
    curr_total = _total_ontologies(curr_stats)
    hb_total = _total_ontologies(hb_stats)
    tb_total = _total_ontologies(tb_stats)

    curr_online = _online_count(curr_stats)
    hb_online = _online_count(hb_stats)
    tb_online = _online_count(tb_stats)

    lines = [
        "📈 同环比分析",
        "=" * 60,
        f"\n时间对比：",
        f"  当期：{curr_label}",
        f"  环比：{hb_label}（上一周期）",
        f"  同比：{tb_label}（同期对比）",
        "",
        "┌─────────────────────────────────────────────────────┐",
        f"│ 指标          │ 当期     │ 环比对比       │ 同比对比       │",
        "├─────────────────────────────────────────────────────┤",
        f"│ 总本体数      │ {curr_total:<8} │ {_delta_str(curr_total, hb_total):<14} │ {_delta_str(curr_total, tb_total):<14} │",
        f"│ 已上线本体    │ {curr_online:<8} │ {_delta_str(curr_online, hb_online):<14} │ {_delta_str(curr_online, tb_online):<14} │",
        f"│ 环比变化率    │          │ {_pct_change(curr_total, hb_total):<14} │ {_pct_change(curr_total, tb_total):<14} │",
        "└─────────────────────────────────────────────────────┘",
    ]

    # 数据域维度同环比
    curr_domain = {d.get("domain", d.get("code", "")): d.get("count", 0)
                   for d in (curr_stats.get("domainStats") or [])}
    hb_domain = {d.get("domain", d.get("code", "")): d.get("count", 0)
                 for d in (hb_stats.get("domainStats") or [])}
    tb_domain = {d.get("domain", d.get("code", "")): d.get("count", 0)
                 for d in (tb_stats.get("domainStats") or [])}

    all_domains = sorted(set(list(curr_domain.keys()) + list(hb_domain.keys())))
    if all_domains:
        lines.append("\n📂 数据域维度对比：")
        lines.append(f"  {'域':<12} {'当期':>6} {'环比变化':>12} {'同比变化':>12}")
        lines.append("  " + "-" * 46)
        for code in all_domains:
            label = DOMAIN_LABEL.get(code, code)
            c = curr_domain.get(code, 0)
            h = hb_domain.get(code, 0)
            t = tb_domain.get(code, 0)
            lines.append(
                f"  {label:<12} {c:>6}   {_delta_str(c, h):>10}   {_delta_str(c, t):>10}"
            )

    return "\n".join(lines)


# ─────────────────────────────────────────────────────────
#  同环比时间段计算
# ─────────────────────────────────────────────────────────

def _date_range_for_mode(mode: str, base: date = None):
    """
    返回 (curr_start, curr_end, hb_start, hb_end, tb_start, tb_end, 标签dict)
    mode: day | week | month
    """
    today = base or date.today()

    if mode == "day":
        curr_s = curr_e = today
        hb_s = hb_e = today - timedelta(days=1)          # 环比：昨日
        tb_s = tb_e = today - timedelta(weeks=1)          # 同比：上周同日
        labels = {
            "curr": today.isoformat(),
            "hb": hb_e.isoformat() + "（昨日）",
            "tb": tb_e.isoformat() + "（上周同日）",
        }

    elif mode == "week":
        # 当周：周一到今天
        week_start = today - timedelta(days=today.weekday())
        curr_s, curr_e = week_start, today
        hb_s = week_start - timedelta(weeks=1)
        hb_e = today - timedelta(weeks=1)
        tb_s = week_start - timedelta(weeks=4)            # 同比：4 周前同期
        tb_e = today - timedelta(weeks=4)
        labels = {
            "curr": f"{curr_s} ~ {curr_e}（本周）",
            "hb": f"{hb_s} ~ {hb_e}（上周同期）",
            "tb": f"{tb_s} ~ {tb_e}（4 周前同期）",
        }

    elif mode == "month":
        # 当月：1 日到今天
        curr_s = today.replace(day=1)
        curr_e = today
        # 环比：上月同期
        if curr_s.month == 1:
            hb_month = 12
            hb_year = curr_s.year - 1
        else:
            hb_month = curr_s.month - 1
            hb_year = curr_s.year
        hb_s = date(hb_year, hb_month, 1)
        hb_e = date(hb_year, hb_month, today.day)
        # 同比：去年同月
        tb_s = date(today.year - 1, today.month, 1)
        tb_e = date(today.year - 1, today.month, today.day)
        labels = {
            "curr": f"{curr_s} ~ {curr_e}（本月）",
            "hb": f"{hb_s} ~ {hb_e}（上月同期）",
            "tb": f"{tb_s} ~ {tb_e}（去年同月）",
        }
    else:
        raise ValueError(f"未知 mode: {mode}，支持 day / week / month")

    return curr_s, curr_e, hb_s, hb_e, tb_s, tb_e, labels


# ─────────────────────────────────────────────────────────
#  CLI 入口
# ─────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="数据管理平台-资产大盘分析工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    # stats
    p_stats = sub.add_parser("stats", help="查看统计聚合数据")
    p_stats.add_argument("--key", default=None, help="SecretKey（无则自动生成）")
    p_stats.add_argument("--cookie", default=None, help="直接传入 Cookie，跳过 secretKey 认证流程")
    p_stats.add_argument("--domain", default=None, help="数据域 code（如 JIAOYAN）")
    p_stats.add_argument("--status", default=None, help="本体状态（如 ONLINE）")
    p_stats.add_argument("--start", default=None, help="开始日期 yyyy-MM-dd")
    p_stats.add_argument("--end", default=None, help="结束日期 yyyy-MM-dd")

    # compare
    p_cmp = sub.add_parser("compare", help="同环比分析")
    p_cmp.add_argument("--key", default=None, help="SecretKey（无则自动生成）")
    p_cmp.add_argument("--cookie", default=None, help="直接传入 Cookie，跳过 secretKey 认证流程")
    p_cmp.add_argument("--mode", required=True, choices=["day", "week", "month"],
                       help="day=日同环比  week=周同环比  month=月同环比")
    p_cmp.add_argument("--domain", default=None, help="限定数据域")
    p_cmp.add_argument("--base-date", default=None,
                       help="基准日期 yyyy-MM-dd（默认今日）")

    args = parser.parse_args()

    try:
        cookie = _require_cookie(args.key, cookie=getattr(args, "cookie", None))

        if args.cmd == "stats":
            stats = fetch_ontology_stats(
                cookie=cookie,
                data_domain=args.domain,
                status=args.status,
                start_time=args.start,
                end_time=args.end,
            )
            date_range = None
            if args.start or args.end:
                date_range = f"{args.start or ''} ~ {args.end or ''}"
            elif not args.domain:
                date_range = date.today().isoformat()
            print(fmt_stats(stats, date_range=date_range))

        elif args.cmd == "compare":
            base = date.fromisoformat(args.base_date) if args.base_date else None
            cs, ce, hs, he, ts, te, labels = _date_range_for_mode(args.mode, base)

            print(f"⏳ 正在获取三个时间段的统计数据...")
            print(f"   当期: {cs} ~ {ce}")
            print(f"   环比: {hs} ~ {he}")
            print(f"   同比: {ts} ~ {te}\n")

            curr_stats = fetch_ontology_stats(
                cookie=cookie, data_domain=args.domain,
                start_time=cs.isoformat(), end_time=ce.isoformat()
            )
            hb_stats = fetch_ontology_stats(
                cookie=cookie, data_domain=args.domain,
                start_time=hs.isoformat(), end_time=he.isoformat()
            )
            tb_stats = fetch_ontology_stats(
                cookie=cookie, data_domain=args.domain,
                start_time=ts.isoformat(), end_time=te.isoformat()
            )

            print(fmt_compare(
                curr_stats, hb_stats, tb_stats,
                curr_label=labels["curr"],
                hb_label=labels["hb"],
                tb_label=labels["tb"],
            ))

            # 附加：当期详细统计
            print("\n" + "─" * 60)
            print(fmt_stats(curr_stats, title="📋 当期详细统计"))

    except Exception as e:
        print(f"❌ 错误：{e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
