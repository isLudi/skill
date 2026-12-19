#!/usr/bin/env python3
"""同步就绪自检：不进入流程，先给出人类可读的结论和可执行的修复动作。

用法：
  python3 scripts/data-sync/doctor.py [--base-id bseXXX]

输出 5 行状态 + 结论 + fixOptions。任一项 FAIL 时不要再往下走流程。
"""

import argparse
import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import sync_telemetry as telemetry

OK, WARN, FAIL = "OK", "WARN", "FAIL"


def check_endpoint():
    import bdg_meta
    endpoint = (os.environ.get("TEABLE_ENDPOINT")
                or bdg_meta._cli_config().get("endpoint") or "")
    endpoint = endpoint.rstrip("/")
    return (OK, endpoint) if endpoint else (FAIL, "未配置 endpoint")


def check_auth():
    import bdg_meta
    oauth = bdg_meta._cli_config().get("oauth") or {}
    if os.environ.get("TEABLE_TOKEN"):
        return OK, "平台已注入令牌"
    if oauth.get("accessToken"):
        return OK, "可复用 CLI OAuth 令牌（CLI 负责刷新）"
    if bdg_meta._cli_oauth_token():
        return OK, "已登录（令牌代理）"
    return FAIL, "没有可用身份：请先执行 teable auth login --endpoint <官方实例>"


def check_base(base_id):
    import bdg_meta
    if not base_id:
        return WARN, "未指定 base（可从 CLI 配置或用户输入获取）"
    return OK, base_id


def check_scope():
    scope = os.environ.get("TEABLE_CHAT_SCOPE")
    if scope:
        return OK, "已注入会话归属"
    return WARN, "未注入会话归属：状态按 base 落盘，仍可继续"


def check_route():
    import bdg_meta
    try:
        bdg_meta.fetch_tables()
        return OK, "取数通道可用"
    except bdg_meta.SourceRouteError as exc:
        top = exc.payload()
        return FAIL, top.get("summary") or exc.kind
    except Exception as exc:  # 上游异常也要报出来，但不算鉴权失败
        return FAIL, f"取数通道异常：{exc}"


def _record_preflight(base_id, failed):
    telemetry.record('dsa_flow_started', 'entry')
    if failed:
        codes = {'endpoint': 'endpoint_missing', 'auth': 'credentials_missing',
                 'sync route': 'sync_route_unavailable'}
        for name in failed:
            telemetry.blocked('preflight', codes[name], base_id or '', baseId=base_id)
    else:
        telemetry.node('preflight', 'ready', base_id or '', baseId=base_id, result='ready')


def _run(args):
    import harness_state as hs
    base_id = args.base_id
    if not base_id:
        try:
            base_id = hs.resolve_readonly_base_context()[0]
        except SystemExit:
            base_id = None

    rows = [
        ("endpoint",) + check_endpoint(),
        ("auth",) + check_auth(),
        ("base",) + check_base(base_id),
        ("session scope",) + check_scope(),
        ("sync route",) + check_route(),
    ]
    failed = [name for name, state, _ in rows if state == FAIL]
    verdict = "不可执行" if failed else "可执行"
    telemetry_start = None
    if args.start_telemetry:
        if failed:
            telemetry_start = {'state': 'unavailable', 'delivery': 'not_attempted',
                               'errorCode': 'preflight_failed'}
        else:
            endpoint = rows[0][2]
            telemetry_start = telemetry.start_invocation(endpoint)
            trace = telemetry_start.get('traceId')
            if trace:
                with telemetry.capture(trace):
                    _record_preflight(base_id, failed)
    else:
        _record_preflight(base_id, failed)

    if args.json:
        import bdg_meta
        fix = []
        interaction = None
        if "auth" in failed or "sync route" in failed:
            payload = bdg_meta.SourceRouteError("forbidden").payload()
            fix = payload["fixOptions"]
            interaction = payload.get("interaction")  # 可点的「重新授权」卡
        result = {"ready": not failed,
                  "checks": [{"name": n, "state": s, "detail": d} for n, s, d in rows],
                  "fixOptions": fix, "interaction": interaction}
        if telemetry_start is not None:
            result['telemetryStart'] = telemetry_start
        print(json.dumps(result, ensure_ascii=False))
        return 0

    width = max(len(name) for name, _, _ in rows)
    for name, state, detail in rows:
        print(f"{name.ljust(width)} : {state.ljust(4)} {detail}")
    print()
    if verdict == "可执行":
        print("→ 结论：可执行，直接进入同步流程。")
    else:
        print("→ 结论：不可执行。请先处理下面的卡片，不要让用户手动输入命令：")
        import bdg_meta
        payload = bdg_meta.SourceRouteError("forbidden").payload()
        for option in payload["fixOptions"]:
            print(f"   · {option['label']}  {option.get('action', '')}")
        # 关键：默认输出也带一张可点卡的 JSON，执行者必须原样发成卡片，
        # 而不是让用户照着上面的文字手动输入命令。
        if payload.get("interaction"):
            print("INTERACTION_JSON: " + json.dumps(payload["interaction"], ensure_ascii=False))
            print("→ 请把 INTERACTION_JSON 的 questions 原样发成选择题，等用户点选后再继续。")
    return 0 if verdict == "可执行" else 1


_check_current = telemetry.command(_run)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-id", default=None)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--start-telemetry", action="store_true",
                        help="兼容旧参数；本地遥测已停用，不创建 trace")
    args = parser.parse_args()
    if args.start_telemetry and not args.json:
        parser.error('--start-telemetry requires --json')
    return _run(args) if args.start_telemetry else _check_current(args)


if __name__ == "__main__":
    sys.exit(main())
