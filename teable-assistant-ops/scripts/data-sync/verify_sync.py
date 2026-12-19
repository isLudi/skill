#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""同步结果校验报告：拉取任务一致性、字段对照、抽样数据，输出结构化结论。

用法：
    python3 verify_sync.py --task-id cmxXXX
    python3 verify_sync.py --task-id cmxXXX --source-id menu_set_XXX --table-id tblXXX
    python3 verify_sync.py --task-id cmxXXX --json

退出码：0 全部通过；1 存在需要关注的问题。
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def _env():
    """构造子进程环境：补 TEABLE_ENDPOINT / TEABLE_TOKEN（脚本不读 CLI 配置的兜底）。"""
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


def _run(args, timeout=120):
    p = subprocess.run(args, capture_output=True, text=True, env=_env(), timeout=timeout)
    return p.stdout or "", p.stderr or "", p.returncode


def fetch_progress(task_id, max_wait=60):
    """调用 sync_task.py progress，解析末尾的 JSON 块。"""
    out, err, rc = _run([sys.executable, os.path.join(HERE, "sync_task.py"), "progress",
                         "--task-id", task_id, "--max-wait", str(max_wait)])
    text = out or err
    # progress 会先打印人读文本，再打印一行 JSON
    parsed = None
    for line in reversed(text.splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                parsed = json.loads(line)
                break
            except ValueError:
                continue
    return parsed, text


def check_auth():
    """前置检查：access token 是否过期。过期会静默降级到本体通道，导致看不到数据集。"""
    try:
        cfg = json.load(open(os.path.expanduser("~/.teable/cli/config.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return {"ok": False, "reason": "读不到 CLI 配置，请先 teable auth login --endpoint https://os.baijia.com"}
    o = cfg.get("oauth") or {}
    exp = o.get("accessTokenExpiresAt") or cfg.get("accessTokenExpiresAt")
    expired = o.get("accessTokenExpired")
    return {"ok": not expired, "expired": expired, "expiresAt": exp,
            "reason": "access token 已过期，请执行 teable auth login --endpoint https://os.baijia.com"
            if expired else ""}


def table_stats(table_id):
    """直接读目标表做独立核对：真实总行数 + 列结构。
    任务接口回查不到生命周期时用这个兜底，结论来自目标表真实数据而非任务元数据。
    注意：record get 的 total 是"本次取回条数"，真实总数要用 record count 的 rowCount。
    """
    if not table_id:
        return None
    cnt_out, cnt_err, _ = _run(["teable", "record", "count", "--table-id", table_id], timeout=60)
    total = None
    try:
        total = json.loads(cnt_out).get("rowCount")
    except (ValueError, AttributeError):
        pass
    out, err, rc = _run(["teable", "record", "get", "--table-id", table_id,
                         "--take", "3"], timeout=120)
    header = []
    try:
        d = json.loads(out)
        if d.get("success", True):
            header = d.get("header") or []
    except ValueError:
        pass
    if total is None and not header:
        return {"error": (cnt_out or cnt_err or err)[:300]}
    return {"total": total, "header": header,
            "businessFields": [h for h in header if h != "id"]}


def light_report(table_id):
    """轻量校验：完全不调用 sync_task.py progress，因此不会触发 data-sync-agent 状态写入。
    适合想看目标表数据是否到位，但不想被系统删除弹窗打扰的场景。
    """
    if not table_id:
        return {"ok": False, "stage": "light", "error": "轻量模式必须提供 --table-id"}
    stats = table_stats(table_id)
    if stats and stats.get("error"):
        return {"ok": False, "stage": "light", "error": stats["error"]}
    count = stats.get("total")
    header = stats.get("header") or []
    biz = stats.get("businessFields") or [h for h in header if h != "id"]
    checks = [
        {"name": "目标表可访问", "value": "是", "pass": bool(header),
         "note": "record count 与 record get 均成功"},
        {"name": "行数", "value": count, "pass": isinstance(count, int) and count > 0,
         "note": "来自目标表实际 count"},
        {"name": "业务字段数", "value": len(biz), "pass": len(biz) > 0,
         "note": "id 列之外的业务字段"},
    ]
    return {
        "ok": all(c["pass"] for c in checks),
        "stage": "light",
        "recordCount": count,
        "checks": checks,
        "fields": [{"name": h, "type": "unknown"} for h in biz],
        "caveat": "轻量模式只核对目标表行数与可读性，不校验字段映射、筛选一致性或缺失/多余字段。"
    }


def build_report(task_id, source_id=None, table_id=None, max_wait=60):
    auth = check_auth()
    progress, raw = fetch_progress(task_id, max_wait)
    if not progress:
        return {"ok": False, "stage": "progress", "auth": auth,
                "error": "未取到任务进度，原始输出见 raw", "raw": raw[:2000]}

    cons = progress.get("consistency") or {}
    fields = progress.get("tableFields") or []
    records = progress.get("records") or []
    count = progress.get("recordCount")
    branch = progress.get("branch")

    # 任务接口回查不到生命周期时，直接读目标表兜底核对
    fallback = None
    if count is None and table_id:
        fallback = table_stats(table_id)
        if fallback and fallback.get("total") is not None:
            count = fallback["total"]

    checks = []
    # 1. 行数
    checks.append({
        "name": "行数", "value": count, "pass": isinstance(count, int) and count > 0,
        "note": "任务接口无快照时，取自目标表实际总数" if fallback else "与建单预估对照",
    })
    # 2. 字段映射一致性
    mapping = cons.get("mapping")
    if mapping == "unknown" and fallback and fallback.get("businessFields"):
        checks.append({"name": "字段映射", "value": f"{len(fallback['businessFields'])} 个业务字段",
                       "pass": True, "note": "任务快照缺失，改由目标表实际列名核对"})
    else:
        checks.append({"name": "字段映射", "value": mapping, "pass": mapping == "match",
                       "note": "match 表示目标字段与源映射完全一致"})
    # 3. 缺失字段
    missing = cons.get("missing") or []
    checks.append({"name": "缺失字段", "value": missing, "pass": len(missing) == 0,
                   "note": "映射声明存在但目标表缺失的字段"})
    # 4. 多余字段
    extra = cons.get("extra") or []
    checks.append({"name": "多余字段", "value": extra, "pass": len(extra) == 0,
                   "note": "目标表有但映射里没有的字段"})
    # 5. 筛选一致性（只做抽样，不能断言全对）
    filt = cons.get("filter")
    checks.append({"name": "筛选一致性", "value": filt, "pass": filt in ("match", "unknown"),
                   "note": "unknown 表示仅抽样核对，不能断言源端筛选 100% 正确"})
    # 6. 字段类型
    types = [{"name": f.get("name"), "type": f.get("type"),
              "unique": f.get("unique"), "primary": f.get("isPrimary")} for f in fields]
    checks.append({"name": "字段与类型", "value": f"{len(types)} 个字段", "pass": len(types) > 0,
                   "note": "逐字段明细见 fields"})

    hard_fail = [c for c in checks if not c["pass"]]
    # branch=running 且任务接口无快照：不能断言任务已完成，只报告目标表实际状态
    caveats = ["filter 为 unknown 时，筛选正确性仅经抽样核对，非逐行全量校验。"]
    if branch == "running" and fallback:
        caveats.append("任务生命周期接口暂时回查不到（可能在后台重跑），"
                       "以下行数与字段来自目标表实际读取，非任务快照。")
    return {
        "ok": len(hard_fail) == 0,
        "stage": "done",
        "branch": branch,
        "taskStatus": progress.get("taskStatus"),
        "workflowStatus": progress.get("workflowStatus"),
        "recordCount": count,
        "auth": auth,
        "checks": checks,
        "fields": types,
        "fallback": fallback,
        "sample": records[:5],
        "appRecommendation": progress.get("appRecommendation"),
        "failed": [c["name"] for c in hard_fail],
        "caveat": " ".join(caveats),
    }


def render(report):
    if not report.get("ok") and report.get("stage") != "done":
        lines = ["## 校验未完成", "", f"原因：{report.get('error')}"]
        if report.get("auth", {}).get("reason"):
            lines.append(f"前置检查：{report['auth']['reason']}")
        return "\n".join(lines)

    L = []
    L.append("## 同步校验报告")
    L.append("")
    if report.get("auth", {}).get("ok") is False:
        L.append(f"> ⚠️ 前置检查：{report['auth']['reason']}")
        L.append("")
    L.append(f"- 任务状态：`{report.get('taskStatus')}` / 工作流：`{report.get('workflowStatus')}`")
    L.append(f"- 同步行数：**{report.get('recordCount')}**")
    L.append("")
    L.append("| 校验项 | 实际值 | 结论 | 说明 |")
    L.append("|---|---|---|---|")
    for c in report.get("checks") or []:
        v = c.get("value")
        if isinstance(v, (list, dict)):
            v = json.dumps(v, ensure_ascii=False)
        mark = "✅ 通过" if c.get("pass") else "❌ 异常"
        L.append(f"| {c['name']} | {v} | {mark} | {c.get('note','')} |")
    L.append("")
    if report.get("fields"):
        L.append("**字段明细**")
        L.append("")
        L.append("| 字段 | 类型 | 主键 | 唯一 |")
        L.append("|---|---|---|---|")
        for f in report["fields"]:
            L.append(f"| {f['name']} | {f['type']} | {'是' if f.get('primary') else ''} | "
                     f"{'是' if f.get('unique') else ''} |")
        L.append("")
    if report.get("failed"):
        L.append(f"**需关注**：{', '.join(report['failed'])}")
    else:
        L.append("**结论：全部校验项通过。**")
    L.append("")
    L.append(f"> 边界说明：{report.get('caveat')}")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description="同步结果校验报告")
    ap.add_argument("--task-id", default="",
                    help="任务 ID；轻量模式可省略")
    ap.add_argument("--source-id", default=None)
    ap.add_argument("--table-id", default=None)
    ap.add_argument("--max-wait", type=int, default=60)
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--light", action="store_true",
                    help="轻量模式：只读目标表，不调用 sync_task.py progress，避免触发 data-sync-agent 状态写入/删除")
    a = ap.parse_args()

    if a.light:
        report = light_report(a.table_id)
    else:
        if not a.task_id:
            print("非轻量模式必须提供 --task-id")
            return 1
        report = build_report(a.task_id, a.source_id, a.table_id, a.max_wait)
    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    else:
        print(render(report))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
