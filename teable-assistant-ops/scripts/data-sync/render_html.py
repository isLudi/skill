#!/usr/bin/env python3
"""
数据管理平台 — HTML 渲染模块
将市场列表、资产大盘等数据渲染为 HTML 文件，供会话展示。

用法：
  python3 render_html.py market --key <secretKey>
  python3 render_html.py dashboard --key <secretKey>
  python3 render_html.py all --key <secretKey>
"""

import argparse
import json
import os
import sys
import webbrowser
from datetime import date
from typing import Optional
from urllib.parse import urlsplit

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from auth import ensure_cookie
from market_api import BASE_URL as MARKET_API_URL, DETAIL_URL_TPL, fetch_market_list
from dashboard_api import BASE_URL as DASHBOARD_API_URL, fetch_ontology_stats

# ── 输出目录 ──────────────────────────────────────────────
_OUTPUT_DIR = os.path.join(os.path.dirname(_SCRIPT_DIR), "output")
os.makedirs(_OUTPUT_DIR, exist_ok=True)

DOMAIN_LABEL = {
    "JIAOYAN": "教研域", "JIAOXUE": "教学域", "SHICHANG": "市场域",
    "YONGHU": "用户域", "ZHUANHUA": "转化域", "FUWU": "服务域",
    "DIANSHANG": "电商域", "RENLI": "人力域", "CAIWU": "财务域",
    "JINGYING": "经营域", "DEMO": "演示域", "APPLICATION": "应用域",
}
LEVEL_LABEL = {"fact": "事实层", "application": "应用层", "FACT": "事实层", "APPLICATION": "应用层"}
STATUS_COLOR = {
    "online": ("#10b981", "#d1fae5", "已上线"),
    "pending_offline": ("#f59e0b", "#fef3c7", "待下线"),
    "offline": ("#6b7280", "#f3f4f6", "已下线"),
    "approved": ("#3b82f6", "#dbeafe", "已审批"),
    "draft": ("#8b5cf6", "#ede9fe", "草稿"),
    "reviewing": ("#f97316", "#ffedd5", "审批中"),
    "pending_review": ("#f97316", "#ffedd5", "待审批"),
    "pending_update": ("#06b6d4", "#cffafe", "待更新"),
    "pending_update_review": ("#06b6d4", "#cffafe", "更新审批中"),
    "rejected": ("#ef4444", "#fee2e2", "已驳回"),
}
DELIVERY_COLOR = {
    "API": "#3b82f6", "MySQL": "#f59e0b", "Hive": "#10b981",
    "Kafka": "#8b5cf6", "KAFKA": "#8b5cf6", "HBase": "#f97316",
    "HBASE": "#f97316", "Doris": "#06b6d4", "DORIS": "#06b6d4",
    "Lakehouse": "#6366f1", "LAKEHOUSE": "#6366f1",
}


# ─────────────────────────────────────────────────────────
#  HTML 组件
# ─────────────────────────────────────────────────────────

def _status_badge(status: str) -> str:
    color, bg, label = STATUS_COLOR.get(status, ("#6b7280", "#f3f4f6", status))
    return (f'<span style="display:inline-block;padding:2px 8px;border-radius:9999px;'
            f'font-size:12px;font-weight:600;color:{color};background:{bg}">{label}</span>')


def _delivery_badges(types: list) -> str:
    badges = []
    for t in types:
        color = DELIVERY_COLOR.get(t, "#6b7280")
        badges.append(
            f'<span style="display:inline-block;padding:2px 6px;border-radius:4px;'
            f'font-size:11px;font-weight:500;color:#fff;background:{color};margin:1px">{t}</span>'
        )
    return "".join(badges)


def _level_badge(level: str) -> str:
    label = LEVEL_LABEL.get(level, level)
    color = "#4f46e5" if level in ("fact", "FACT") else "#0891b2"
    return (f'<span style="display:inline-block;padding:2px 7px;border-radius:4px;'
            f'font-size:11px;font-weight:500;color:#fff;background:{color}">{label}</span>')


def _pie_chart_svg(data: list, label_key: str, count_key: str,
                   label_map: dict, colors: list, size: int = 180) -> str:
    """生成简单的 SVG 饼图。"""
    total = sum(d.get(count_key, 0) for d in data)
    if total == 0:
        return ""
    import math
    cx = cy = size / 2
    r = size / 2 - 10
    paths = []
    legend = []
    angle = -90.0
    palette = colors + ["#94a3b8", "#cbd5e1", "#e2e8f0"]
    for i, d in enumerate(data):
        cnt = d.get(count_key, 0)
        pct = cnt / total
        sweep = pct * 360
        color = palette[i % len(palette)]
        x1 = cx + r * math.cos(math.radians(angle))
        y1 = cy + r * math.sin(math.radians(angle))
        angle += sweep
        x2 = cx + r * math.cos(math.radians(angle))
        y2 = cy + r * math.sin(math.radians(angle))
        large = 1 if sweep > 180 else 0
        code = d.get(label_key, "-")
        label = label_map.get(code, code)
        paths.append(
            f'<path d="M{cx},{cy} L{x1:.2f},{y1:.2f} A{r},{r} 0 {large},1 {x2:.2f},{y2:.2f} Z" '
            f'fill="{color}" stroke="#fff" stroke-width="2">'
            f'<title>{label}: {cnt} ({pct*100:.1f}%)</title></path>'
        )
        legend.append(
            f'<div style="display:flex;align-items:center;gap:6px;margin:3px 0;font-size:12px">'
            f'<span style="width:12px;height:12px;border-radius:2px;background:{color};flex-shrink:0"></span>'
            f'<span style="color:#374151">{label}</span>'
            f'<span style="margin-left:auto;font-weight:600;color:#111827">{cnt}</span>'
            f'<span style="color:#9ca3af">({pct*100:.0f}%)</span>'
            f'</div>'
        )
    svg = (f'<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}">'
           + "".join(paths) + "</svg>")
    legend_html = '<div style="flex:1;min-width:120px">' + "".join(legend) + '</div>'
    return (f'<div style="display:flex;align-items:center;gap:16px;flex-wrap:wrap">'
            f'{svg}{legend_html}</div>')


def _bar_chart(data: list, label_key: str, count_key: str,
               label_map: dict, color: str = "#4f46e5") -> str:
    total = max((d.get(count_key, 0) for d in data), default=1)
    rows = []
    for d in sorted(data, key=lambda x: x.get(count_key, 0), reverse=True):
        code = d.get(label_key, "-")
        label = label_map.get(code, code)
        cnt = d.get(count_key, 0)
        pct = cnt / total * 100 if total else 0
        rows.append(
            f'<div style="display:flex;align-items:center;gap:8px;margin:5px 0">'
            f'<span style="width:80px;font-size:12px;color:#374151;text-align:right;flex-shrink:0">{label}</span>'
            f'<div style="flex:1;background:#f3f4f6;border-radius:4px;height:18px;overflow:hidden">'
            f'<div style="width:{pct:.1f}%;background:{color};height:100%;border-radius:4px;'
            f'transition:width .4s"></div></div>'
            f'<span style="width:32px;font-size:12px;font-weight:600;color:#111827">{cnt}</span>'
            f'</div>'
        )
    return '<div style="padding:4px 0">' + "".join(rows) + '</div>'


# ─────────────────────────────────────────────────────────
#  页面：数据市场列表
# ─────────────────────────────────────────────────────────

def render_market_html(data: dict) -> str:
    items = data.get("items") or []
    total = data.get("total", len(items))
    today = date.today().isoformat()

    rows = []
    for o in items:
        oid = o.get("id", "")
        name = o.get("name") or o.get("ontologyName", "-")
        en = o.get("englishName") or o.get("nameEn", "-")
        version = o.get("version", "")
        level = _level_badge(o.get("level", ""))
        domain_code = o.get("dataDomain") or o.get("domain", "")
        domain = DOMAIN_LABEL.get(domain_code, domain_code or "-")
        owner = o.get("ownerName") or o.get("owner", "-")
        dev = o.get("devOwnerName") or "-"
        status = _status_badge(o.get("status", "-"))
        delivery = _delivery_badges(o.get("deliveryTypes") or [o.get("deliveryType", "-")])
        updated = (o.get("updatedAt") or "")[:10]
        link = (f'<a href="{DETAIL_URL_TPL.format(id=oid)}" target="_blank" '
                f'style="color:#4f46e5;text-decoration:none;font-size:12px">查看详情 →</a>') if oid else "-"
        rows.append(f"""
        <tr>
          <td><div style="font-weight:600;color:#111827">{name}</div>
              <div style="font-size:11px;color:#6b7280;margin-top:2px">{en} · {version}</div></td>
          <td>{level}</td>
          <td><span style="font-size:13px;color:#374151">{domain}</span></td>
          <td><div style="color:#374151">{owner}</div>
              <div style="font-size:11px;color:#9ca3af">开发：{dev}</div></td>
          <td>{status}</td>
          <td>{delivery}</td>
          <td style="color:#9ca3af;font-size:12px">{updated}</td>
          <td>{link}</td>
        </tr>""")

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>数据市场 — 本体列表</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'PingFang SC', sans-serif;
         background: #f8fafc; color: #1f2937; padding: 24px; }}
  .header {{ display:flex; align-items:center; justify-content:space-between;
             margin-bottom:20px; }}
  .header h1 {{ font-size:20px; font-weight:700; color:#111827; }}
  .header .meta {{ font-size:13px; color:#6b7280; }}
  .badge-total {{ display:inline-flex; align-items:center; gap:6px; padding:6px 14px;
                  background:#eef2ff; border-radius:8px; font-size:13px;
                  font-weight:600; color:#4f46e5; }}
  table {{ width:100%; border-collapse:collapse; background:#fff;
           border-radius:12px; overflow:hidden;
           box-shadow:0 1px 3px rgba(0,0,0,.08); }}
  thead tr {{ background:#f9fafb; }}
  th {{ padding:11px 14px; text-align:left; font-size:12px; font-weight:600;
        color:#6b7280; letter-spacing:.04em; text-transform:uppercase;
        border-bottom:1px solid #e5e7eb; }}
  td {{ padding:12px 14px; border-bottom:1px solid #f3f4f6; vertical-align:middle; }}
  tr:last-child td {{ border-bottom:none; }}
  tr:hover td {{ background:#fafafa; }}
  .footer {{ margin-top:12px; font-size:12px; color:#9ca3af; text-align:right; }}
</style>
</head>
<body>
<div class="header">
  <h1>📦 数据市场 · 本体列表</h1>
  <div style="display:flex;align-items:center;gap:12px">
    <span class="badge-total">共 {total} 个本体</span>
    <span class="meta">更新于 {today}</span>
  </div>
</div>
<table>
  <thead>
    <tr>
      <th>本体名称</th><th>层级</th><th>数据域</th><th>负责人</th>
      <th>状态</th><th>交付形式</th><th>更新时间</th><th>详情</th>
    </tr>
  </thead>
  <tbody>{"".join(rows)}</tbody>
</table>
<div class="footer">数据来源：{urlsplit(MARKET_API_URL).hostname} · 生成时间：{today}</div>
</body>
</html>"""


# ─────────────────────────────────────────────────────────
#  页面：资产大盘
# ─────────────────────────────────────────────────────────

CHART_COLORS = ["#4f46e5", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6",
                "#06b6d4", "#f97316", "#6366f1", "#14b8a6", "#e11d48"]
STATUS_LABEL_MAP = {
    "online": "已上线", "offline": "已下线", "draft": "草稿",
    "approved": "已审批", "reviewing": "审批中",
    "pending_review": "待审批", "pending_offline": "待下线",
    "pending_update": "待更新", "pending_update_review": "更新审批中",
    "rejected": "已驳回",
}


def render_dashboard_html(stats: dict) -> str:
    today = date.today().isoformat()
    total = sum(d.get("count", 0) for d in (stats.get("statusStats") or []))
    online = next((d.get("count", 0) for d in (stats.get("statusStats") or [])
                   if d.get("status") == "online"), 0)
    domain_count = len(stats.get("domainStats") or [])
    attr_total = sum(d.get("count", 0) for d in (stats.get("attributeStats") or []))

    domain_pie = _pie_chart_svg(
        stats.get("domainStats") or [], "domain", "count", DOMAIN_LABEL, CHART_COLORS)
    level_pie = _pie_chart_svg(
        stats.get("levelStats") or [], "level", "count", LEVEL_LABEL,
        ["#4f46e5", "#06b6d4"])
    status_bar = _bar_chart(
        stats.get("statusStats") or [], "status", "count", STATUS_LABEL_MAP, "#10b981")
    attr_bar = _bar_chart(
        stats.get("attributeStats") or [], "attrType", "count", {}, "#f59e0b")

    def _card(icon, label, value, sub="", color="#4f46e5"):
        return f"""<div style="background:#fff;border-radius:12px;padding:20px 24px;
                   box-shadow:0 1px 3px rgba(0,0,0,.08);flex:1;min-width:160px">
          <div style="font-size:24px;margin-bottom:4px">{icon}</div>
          <div style="font-size:28px;font-weight:700;color:{color}">{value}</div>
          <div style="font-size:13px;color:#374151;margin-top:2px">{label}</div>
          {f'<div style="font-size:12px;color:#9ca3af;margin-top:4px">{sub}</div>' if sub else ''}
        </div>"""

    def _section(title, content):
        return f"""<div style="background:#fff;border-radius:12px;padding:20px 24px;
                   box-shadow:0 1px 3px rgba(0,0,0,.08)">
          <h3 style="font-size:14px;font-weight:600;color:#374151;margin-bottom:16px;
                     border-left:3px solid #4f46e5;padding-left:10px">{title}</h3>
          {content}
        </div>"""

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>资产大盘 — 数据管理平台</title>
<style>
  * {{ box-sizing:border-box; margin:0; padding:0; }}
  body {{ font-family:-apple-system,BlinkMacSystemFont,'PingFang SC',sans-serif;
         background:#f8fafc; color:#1f2937; padding:24px; }}
  h1 {{ font-size:20px; font-weight:700; color:#111827; margin-bottom:6px; }}
  .meta {{ font-size:13px; color:#6b7280; margin-bottom:20px; }}
  .cards {{ display:flex; gap:14px; flex-wrap:wrap; margin-bottom:20px; }}
  .grid {{ display:grid; grid-template-columns:1fr 1fr; gap:16px; }}
  @media(max-width:700px) {{ .grid {{ grid-template-columns:1fr; }} }}
  .footer {{ margin-top:16px; font-size:12px; color:#9ca3af; text-align:right; }}
</style>
</head>
<body>
<h1>📊 资产大盘</h1>
<div class="meta">数据管理平台 · 截至 {today}</div>

<div class="cards">
  {_card("📦", "本体总数", total, f"已上线 {online} 个", "#4f46e5")}
  {_card("✅", "已上线本体", online, f"占比 {online/total*100:.0f}%" if total else "", "#10b981")}
  {_card("🗂️", "数据域数", domain_count, "活跃数据域", "#f59e0b")}
  {_card("🏷️", "属性总数", attr_total, "所有本体属性字段", "#8b5cf6")}
</div>

<div class="grid">
  {_section("📂 数据域分布", domain_pie)}
  {_section("🏗️ 层级分布", level_pie)}
  {_section("🔖 状态分布", status_bar)}
  {_section("🏷️ 属性类型分布", attr_bar)}
</div>

<div class="footer">数据来源：{urlsplit(DASHBOARD_API_URL).hostname} · 生成时间：{today}</div>
</body>
</html>"""


# ─────────────────────────────────────────────────────────
#  写文件 + 返回路径
# ─────────────────────────────────────────────────────────

def _write(filename: str, content: str) -> str:
    path = os.path.join(_OUTPUT_DIR, filename)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return path


# ─────────────────────────────────────────────────────────
#  CLI
# ─────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="数据管理平台 HTML 渲染工具")
    sub = parser.add_subparsers(dest="cmd", required=True)

    for name in ("market", "dashboard", "all"):
        p = sub.add_parser(name)
        p.add_argument("--key", default=None, help="SecretKey")
        p.add_argument("--cookie", default=None, help="直接传入 Cookie，跳过 secretKey 认证流程")
        if name in ("market",):
            p.add_argument("--keyword", default=None)
            p.add_argument("--domain", default=None)
            p.add_argument("--level", default=None, choices=["FACT", "APPLICATION", "fact", "application"])
            p.add_argument("--size", type=int, default=50)

    args = parser.parse_args()

    # 认证：优先使用直接传入的 cookie
    cookie, hint = ensure_cookie(args.key, cookie=getattr(args, "cookie", None))
    if not cookie:
        print(hint, file=sys.stderr)
        sys.exit(1)

    paths = []

    if args.cmd in ("market", "all"):
        kw = getattr(args, "keyword", None)
        domain = getattr(args, "domain", None)
        level = getattr(args, "level", None)
        size = getattr(args, "size", 50)
        data = fetch_market_list(keyword=kw, data_domain=domain, level=level,
                                 page_size=size, cookie=cookie)
        html = render_market_html(data)
        path = _write("market_list.html", html)
        paths.append(("数据市场列表", path))

    if args.cmd in ("dashboard", "all"):
        stats = fetch_ontology_stats(cookie=cookie)
        html = render_dashboard_html(stats)
        path = _write("dashboard.html", html)
        paths.append(("资产大盘", path))

    for label, path in paths:
        print(f"✅ {label} → {path}")

    # 用文件协议 URL 供会话展示
    for label, path in paths:
        print(f"   file://{path}")


if __name__ == "__main__":
    main()
