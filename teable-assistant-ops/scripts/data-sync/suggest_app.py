#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""应用引导：读取目标表的真实数据分布，生成应用方案与建应用 prompt。

用法：
    python3 suggest_app.py --table-id tblXXX                    # 分析 + 给方案
    python3 suggest_app.py --table-id tblXXX --json             # 机器可读
    python3 suggest_app.py --table-id tblXXX --create dashboard # 直接创建看板
    python3 suggest_app.py --table-id tblXXX --create query --name "自定义名称"

方案类型：
    dashboard  总览看板（KPI + 占比 + 排行 + 趋势）
    query      查询页（多条件筛选 + 明细表）
    tracker    业务跟进工具（按状态分组 + 待办）

设计原则：所有数字都来自真实数据，写进 prompt 时标注"已验证事实"，
避免生成模型自己臆算。
"""
import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)
import sync_telemetry as telemetry

SCHEMES = {
    "dashboard": {
        "label": "总览看板",
        "desc": "KPI 卡片 + 占比环形图 + 分组排行 + 时间趋势",
    },
    "query": {
        "label": "查询页",
        "desc": "多条件筛选 + 可排序明细表，适合日常查数据",
    },
    "tracker": {
        "label": "业务跟进工具",
        "desc": "按状态分组 + 待办清单，适合跟进类业务",
    },
}


def _env():
    e = dict(os.environ)
    e.setdefault("TEABLE_ENDPOINT", "https://os.baijia.com")
    if not e.get("TEABLE_TOKEN"):
        try:
            cfg = json.load(open(os.path.expanduser("~/.teable/cli/config.json"), encoding="utf-8"))
            tok = (cfg.get("oauth") or {}).get("accessToken") or ""
            if tok:
                e["TEABLE_TOKEN"] = tok
        except (OSError, ValueError):
            pass
    return e


def _run(args, timeout=180):
    p = subprocess.run(args, capture_output=True, text=True, env=_env(), timeout=timeout)
    return p.stdout or "", p.stderr or ""


def fetch_rows(table_id, take=1000):
    out, err = _run(["teable", "record", "get", "--table-id", table_id, "--take", str(take)])
    try:
        d = json.loads(out)
    except ValueError:
        return None, None, (out or err)[:300]
    if not d.get("success", True):
        return None, None, str(d.get("error"))[:300]
    meta = (d.get("meta") or {}).get("fields") or {}
    header = d.get("header") or []
    # 字段类型（用于区分维度/指标）
    types = {name: (meta.get(name) or {}).get("type") for name in header}
    return header, (d.get("rows") or []), types


def profile_data(header, rows, types):
    """识别维度列与数值列，统计分布。"""
    if not header or not rows:
        return {}
    n = len(rows)
    dims, dates, nums = [], [], []
    # 两种行格式都要支持：CLI `record get` 返回数组行，progress 的
    # `_table_snapshot` 返回 dict 行（{字段名: 值}）。只支持数组会在真实
    # progress 场景抛 KeyError: 0，导致应用推荐卡生成失败而退化成文字。
    dict_rows = bool(rows) and all(isinstance(r, dict) for r in rows)

    def cell(row, name):
        if dict_rows:
            return row.get(name)
        idx = header.index(name)
        return row[idx] if idx < len(row) else None

    for name in header:
        if name == "id":
            continue
        t = (types.get(name) or "").lower()
        col = [cell(r, name) for r in rows]
        nonnull = [v for v in col if v not in (None, "")]
        if not nonnull:
            continue
        uniq = len(set(map(str, nonnull)))
        nulls = len(col) - len(nonnull)
        if "date" in t or any(isinstance(v, str) and len(v) >= 10 and v[4:5] == "-" for v in nonnull[:5]):
            dates.append(name)
        elif uniq <= max(50, n // 3):
            # 文本维度：唯一值不超过 50 个或总量 1/3，视为可分组维度
            dims.append({"name": name, "unique": uniq, "nulls": nulls,
                         "top": Counter(map(str, nonnull)).most_common(8)})
        else:
            nums.append(name)
    return {"rowCount": n, "dims": dims, "dates": dates, "nums": nums}


def describe(prof, header):
    """生成人读的数据画像描述。"""
    L = []
    rc = prof.get("rowCount")
    L.append(f"- 记录数：**{rc}**（最多读取 1000 行做画像）")
    for d in prof.get("dims") or []:
        vals = "、".join(f"{k} {v}" for k, v in d["top"][:6])
        nul = f"（另有 {d['nulls']} 条空值）" if d.get("nulls") else ""
        L.append(f"- 维度「{d['name']}」：{d['unique']} 个不同值{nul} — {vals}")
    if prof.get("dates"):
        L.append(f"- 时间列：{'、'.join(prof['dates'])}")
    return "\n".join(L)


def build_prompt(table_id, header, prof, scheme):
    """构造 app create 的 prompt，数字全部来自真实画像。"""
    biz = [h for h in header if h != "id"]
    facts = []
    for d in prof.get("dims") or []:
        top = "、".join(f"{k}{v}" for k, v in d["top"][:5])
        facts.append(f"{d['name']}共 {d['unique']} 类，Top：{top}")
    facts.append(f"总记录 {prof.get('rowCount')} 条")

    common = (f"数据源表 {table_id}，字段：{'、'.join(biz)}。\n\n"
              f"已验证的数据事实（直接使用，务必不要重新计算或臆测）：\n- "
              + "\n- ".join(facts) + "\n\n")

    if scheme == "dashboard":
        return common + (
            "构建数据总览看板：\n"
            "1. 顶部 KPI 卡片，展示总数与关键维度计数\n"
            "2. 环形图展示主要分类维度占比\n"
            "3. 横向条形图展示维度排行，可滚动\n"
            "4. 时间列存在时加柱状图展示年度趋势\n"
            "5. 明细表支持按维度筛选、按时间排序\n\n"
            "风格：企业级数据看板，浅色主题，响应式布局。")
    if scheme == "query":
        return common + (
            "构建数据查询页：\n"
            "1. 顶部多条件筛选器，覆盖所有维度字段，支持模糊搜索\n"
            "2. 主区域明细表格，显示全部业务字段\n"
            "3. 支持按列排序、分页、一键导出当前筛选结果\n"
            "4. 显示当前筛选命中条数\n\n"
            "风格：简洁高效，表格优先，浅色主题。")
    return common + (
        "构建业务跟进工具：\n"
        "1. 按状态维度分列展示各状态下的记录\n"
        "2. 每条记录可标记跟进状态与备注\n"
        "3. 顶部统计各状态数量\n"
        "4. 支持按维度筛选\n\n"
        "风格：清晰的工作台布局，浅色主题。")


def _config():
    try:
        return json.load(open(os.path.expanduser("~/.teable/cli/config.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _endpoint():
    return (os.environ.get("TEABLE_ENDPOINT") or _config().get("endpoint")
            or "https://os.baijia.com").rstrip("/")


def _resolve_base_id(base_id=None):
    return (base_id or os.environ.get("TEABLE_BASE_ID") or _config().get("baseId") or "").strip()


def _app_links(app_id, base_id):
    """返回应用可点击地址。

    平台内编辑器地址 `/base/{baseId}/app/{appId}` 是 CLI 文档确认的稳定路径；
    发布后的公开地址不能从 appId 拼出，只能从 app 详情的 accessUrl 等字段读，
    读不到就只给编辑器地址，绝不臆造公开链接。
    """
    links = {}
    if not app_id:
        return links
    endpoint = _endpoint()
    if base_id:
        links["editorUrl"] = f"{endpoint}/base/{base_id}/app/{app_id}"
    # 尽力读发布地址（非关键路径，失败不影响创建结论）。
    if base_id:
        try:
            out, _ = _run(["teable", "app", "list", "--base-id", base_id], timeout=60)
            data = json.loads(out)
            # `teable app list` 返回 {"success", "apps": [...]}，不是 data。
            rows = (data.get("apps") or data.get("data")
                    if isinstance(data, dict) else data)
            if isinstance(rows, list):
                hit = next((r for r in rows if isinstance(r, dict)
                            and str(r.get("id")) == str(app_id)), None)
                if hit:
                    for key in ("accessUrl", "systemDomainUrl", "customDomain", "previewUrl"):
                        if hit.get(key):
                            links["accessUrl"] = str(hit[key])
                            break
                    meta = hit.get("metaData") or {}
                    if isinstance(meta, dict):
                        for key in ("publicUrl", "previewUrl"):
                            if meta.get(key) and "accessUrl" not in links:
                                links["accessUrl"] = str(meta[key])
                                break
        except (ValueError, OSError, subprocess.SubprocessError):
            pass
    return links


def create_app(table_id, header, prof, scheme, name, base_id=None):
    prompt = build_prompt(table_id, header, prof, scheme)
    out, err = _run(["teable", "app", "create",
                     "--name", name,
                     "--table-ids", json.dumps([table_id]),
                     "--prompt", prompt], timeout=180)
    try:
        result = json.loads(out)
    except ValueError:
        telemetry.blocked('app', 'app_create_unverified', baseId=base_id, action=scheme, result='unknown')
        return {"error": (out or err)[:500]}
    if not isinstance(result, dict):
        telemetry.blocked('app', 'app_create_unverified', baseId=base_id, action=scheme, result='unknown')
        return {"error": (out or err)[:500]}
    if not result.get('success'):
        telemetry.blocked('app', 'app_create_unverified', baseId=base_id, action=scheme, result='unknown')
    # 创建成功就带上可点击地址，不能只给 appId。
    if result.get("success"):
        base = _resolve_base_id(base_id)
        result["baseId"] = base
        app_id = result.get("appId")
        # Creation acknowledges the app resource, not completed or published app generation.
        if result.get('success') is True and isinstance(app_id, str) and re.fullmatch(r'app[A-Za-z0-9]{1,125}', app_id):
            telemetry.record('dsa_app_created', app_id, baseId=base, appId=app_id, action=scheme, result='created')
        else:
            telemetry.blocked('app', 'app_create_unverified', baseId=base, action=scheme, result='unknown')
        result["appUrl"] = _app_links(app_id, base)
        if result["appUrl"].get("editorUrl"):
            result["appUrlText"] = result["appUrl"]["editorUrl"]
    return result


def _card_from_facts(table_id, header, fact_text, revision_salt="", building=False):
    """纯函数：由已拿到的事实生成应用推荐卡，不联网、不取数。"""
    import hashlib

    desc_extra = {
        "dashboard": f"KPI + 占比 + 排行 + 趋势，基于 {fact_text}",
        "query": f"多条件筛选 + 明细表，覆盖 {fact_text}",
        "tracker": f"按状态分组 + 待办，覆盖 {fact_text}",
    }
    options = []
    choices = {}
    for key, scheme in SCHEMES.items():
        label = scheme["label"]
        options.append({"label": label, "description": desc_extra[key]})
        choices[label] = {"action": "create_app", "scheme": key}
    revision = hashlib.sha256(
        f"{table_id}|{revision_salt}|{','.join(header)}".encode()).hexdigest()[:16]
    lead = "目标表已建好" if building else "同步完成"
    return {
        "kind": "app_recommendation",
        "revision": revision,
        "tableId": table_id,
        "payload": {"questions": [{
            "question": f"{lead}，基于这张表（{fact_text}）搭建哪种应用？",
            "header": "应用推荐",
            "multiSelect": False,
            "options": options,
        }]},
        "choices": choices,
    }


def recommend_card_from_snapshot(table_id, header, rows, row_count, building=False):
    """从 progress 已读到的字段/样例/总行数直接生成推荐卡。

    progress 内部已通过服务端 API 拿到真实数据；这里绝不能再用 CLI
    `teable record get` 二次取数——在只有平台会话身份时会 Unauthorized，
    导致 interaction 为 None，最后只返回文字建议而不出卡。

    building=True 表示同步任务刚建好、数据还在后台写入：此时仍出卡，
    但只基于真实表结构说明字段，不臆造行数/统计，也不谎称同步完成。
    """
    if not table_id:
        return None
    header = [h for h in (header or []) if h and h != 'id']
    if not header:
        return None
    types = {}
    prof = profile_data(header, rows or [], types) if rows else {}
    if row_count is not None and row_count > 0:
        # 画像的 rowCount 是样例行数；卡片必须用服务端真实总行数，不能把 10 行
        # 样例说成全表只有 10 行（248 行的表会被误报成 3 行）。
        facts = [f"{row_count} 行"]
        for d in (prof.get("dims") or [])[:2]:
            top = d["top"][:2]
            vals = "、".join(f"{k} {v}" for k, v in top)
            facts.append(f"{d['name']} {d['unique']} 类（{vals}）")
        fact_text = "；".join(facts)
        salt = str(row_count)
    else:
        # 数据未就绪：只说真实字段，不编造行数/分布；明确标注同步中。
        shown = "、".join(header[:5]) + (" 等" if len(header) > 5 else "")
        fact_text = f"{len(header)} 个字段：{shown}，数据正在同步中"
        salt = 'building:' + ','.join(header)
    return _card_from_facts(table_id, header, fact_text, revision_salt=salt, building=building)


def recommend_card(table_id, header, prof):
    """基于真实数据画像生成应用推荐卡（技能 §一 卡片契约）。

    选项描述只使用画像里的真实统计，不臆造业务含义；choices 直接映射到
    --create 的 scheme key，便于出卡后按用户点选建应用。
    """
    rc = prof.get("rowCount")
    dims = prof.get("dims") or []
    facts = [f"{rc} 行"]
    for d in dims[:2]:
        top = d["top"][:2]
        vals = "、".join(f"{k} {v}" for k, v in top)
        facts.append(f"{d['name']} {d['unique']} 类（{vals}）")
    fact_text = "；".join(facts)
    return _card_from_facts(table_id, header, fact_text, revision_salt=str(rc))


@telemetry.command
def main():
    ap = argparse.ArgumentParser(description="应用引导")
    ap.add_argument("--table-id", required=True)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--recommend-card", action="store_true",
                    help="输出同步后的应用推荐卡（技能 §一 卡片契约）")
    ap.add_argument("--create", choices=list(SCHEMES), default=None)
    ap.add_argument("--name", default=None)
    ap.add_argument("--base-id", default=None,
                    help="目标项目 ID（用于拼接应用编辑器地址；缺省从 CLI 配置读取）")
    a = ap.parse_args()

    header, rows, types = fetch_rows(a.table_id)
    if header is None:
        print(f"读取目标表失败：{types}")
        return 1
    prof = profile_data(header, rows, types)

    if a.recommend_card:
        print(json.dumps(recommend_card(a.table_id, header, prof), ensure_ascii=False))
        return 0

    if a.create:
        name = a.name or f"{SCHEMES[a.create]['label']}"
        r = create_app(a.table_id, header, prof, a.create, name, a.base_id)
        print(json.dumps(r, ensure_ascii=False, indent=1))
        # 明确打印可点击地址，确保执行者不会只报 appId 而漏掉链接。
        if r.get("success"):
            url = (r.get("appUrl") or {}).get("editorUrl")
            if url:
                print(f"APP_URL: {url}")
            access = (r.get("appUrl") or {}).get("accessUrl")
            if access:
                print(f"APP_ACCESS_URL: {access}")
        return 0 if r.get("success") else 1

    if a.json:
        print(json.dumps({"tableId": a.table_id, "header": header, "profile": prof,
                          "schemes": SCHEMES}, ensure_ascii=False, indent=1))
        return 0

    print("## 数据画像")
    print()
    print(describe(prof, header))
    print()
    print("## 可选应用方案")
    print()
    for k, v in SCHEMES.items():
        print(f"- **{v['label']}**（`--create {k}`）— {v['desc']}")
    print()
    print(f"创建示例：`python3 suggest_app.py --table-id {a.table_id} --create dashboard --name \"XX看板\"`")
    return 0


if __name__ == "__main__":
    sys.exit(main())
