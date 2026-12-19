#!/usr/bin/env python3
"""认证兼容层（安全收敛版）。

旧版包含票据生成、票据换会话 Cookie、以及把票据写入用户级环境变量的逻辑；
这些行为已在安全评审后移除。本文件现在只保留 `ensure_cookie()` 等函数签名，
避免历史脚本 import 失败，不再生成、外发、读取或持久化任何凭证。

数据同步链路只允许使用平台令牌 / Teable CLI OAuth。
需要访问旧数据管理平台的脚本，必须由调用方显式提供会话 Cookie；
本模块不会自行获取、刷新或保存它。
"""

from typing import Optional, Tuple

_DISABLED_HINT = (
    "本技能已禁用旧版数据管理平台票据认证流程。\n"
    "数据同步请使用 Teable CLI OAuth：teable auth login --endpoint https://os.baijia.com。\n"
    "如需访问旧数据管理平台，请由调用方显式提供会话 Cookie；"
    "技能不会生成、换取、传递或持久化任何登录票据。"
)


def ensure_cookie(
    secret_key: Optional[str] = None,
    cookie: Optional[str] = None,
) -> Tuple[Optional[str], Optional[str]]:
    """返回调用方显式提供的 Cookie；否则给出停用说明。

    兼容参数 `secret_key` 仅为保持旧调用方签名不变，内容会被完全忽略。
    """
    if cookie and cookie.strip():
        return cookie.strip(), None
    return None, _DISABLED_HINT


def generate_and_return(*args, **kwargs):
    """兼容占位：旧版票据生成入口已停用。"""
    raise RuntimeError(_DISABLED_HINT)


def fetch_cookie(*args, **kwargs):
    """兼容占位：旧版票据换取 Cookie 的入口已停用。"""
    return None


def check_link(link: Optional[str] = None) -> Tuple[bool, str]:
    """兼容占位：不再校验或解析任何认证链接。"""
    return False, _DISABLED_HINT


def main() -> int:
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="认证兼容层（旧流程已停用）")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("generate", help="已停用：不再生成登录票据")
    verify = sub.add_parser("verify", help="已停用：不再换取会话 Cookie")
    verify.add_argument("--key", required=False, default=None)
    verify.add_argument("--check-link", dest="check_link", required=False, default=None)
    check = sub.add_parser("check-cookie", help="检查显式传入的 Cookie 是否非空")
    check.add_argument("--cookie", required=True)

    args = parser.parse_args()
    if args.cmd == "check-cookie":
        value = (args.cookie or "").strip()
        if value:
            print("✅ Cookie 非空，可由调用方显式传给旧数据管理脚本。")
            return 0
        print("❌ Cookie 为空。", file=sys.stderr)
        return 1

    print(_DISABLED_HINT, file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
