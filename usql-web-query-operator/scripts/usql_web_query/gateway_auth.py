"""Verified current-user CAS session for the named company data gateway."""

from __future__ import annotations

import hashlib
import http.cookiejar
import json
import os
import re
import shutil
import ssl
import subprocess
import threading
import webbrowser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, Request, build_opener

from _shared.config import RUNTIME_DIR
from _shared.env import read_env_section
from _shared.errors import UsageError
from .query_auth import USQL_CREDENTIAL_SECTION

CAS_ORIGIN = "https://cas.baijia.com"
PORTAL_ORIGIN = "https://data-manage.baijia.com"
PORTAL_IDENTITY = PORTAL_ORIGIN + "/gateway-api/ac/getAuth"


class TrustedRedirect(HTTPRedirectHandler):
    def __init__(self, origin=None):
        self.origin = origin

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlsplit(newurl)
        if not self.origin or (target.scheme, target.netloc) != ("https", urlsplit(self.origin).netloc):
            raise UsageError("Unexpected authentication or gateway redirect.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class GatewayError(UsageError):
    def __init__(self, code, status=None, platform_code=None):
        self.platform_code = platform_code if re.fullmatch(r"-?[0-9]{1,8}", str(platform_code)) else None
        self.code = code
        self.status = status
        super().__init__(f"{code} (HTTP {status})" if status else code)


def request_bytes(opener, request, timeout, limit):
    try:
        with opener.open(request, timeout=timeout) as response:
            body = response.read(limit + 1)
    except HTTPError as exc:
        code = {401: "auth_required", 403: "permission_denied", 429: "rate_limited"}.get(exc.code, "http_error")
        raise GatewayError(code, exc.code) from None
    except (OSError, TimeoutError, URLError) as exc:
        reason = getattr(exc, "reason", exc)
        if isinstance(reason, ssl.SSLError):
            raise GatewayError("tls_verification_error") from None
        if isinstance(reason, OSError):
            raise GatewayError("network_unavailable") from None
        raise GatewayError("connection_unverified") from None
    if len(body) > limit:
        raise GatewayError("response_too_large")
    return body


def request_json(opener, request, timeout=15, limit=4 * 1024 * 1024):
    try:
        value = json.loads(request_bytes(opener, request, timeout, limit).decode("utf-8"))
    except (ValueError, UnicodeError):
        raise GatewayError("invalid_json") from None
    if not isinstance(value, dict):
        raise GatewayError("invalid_response")
    return value


def cas_command():
    if os.name == "nt":
        private = RUNTIME_DIR / "cas-cli/node_modules/@gaotu/cas-cli-win32-x64/bin/cas-cli.exe"
        if private.is_file():
            return [str(private)]
    binary = shutil.which("cas-cli")
    if binary:
        if Path(binary).suffix.lower() in {".cmd", ".bat", ".ps1"}:
            entry = Path(binary).parent / "node_modules/@gaotu/cas-cli/bin/cas-cli.js"
            node = shutil.which("node")
            if node and entry.is_file():
                return [node, str(entry)]
        else:
            return [binary]
    raise UsageError("Official cas-cli missing. Install the reviewed CAS CLI separately; see the gateway reference.")


def cas_output(action):
    try:
        result = subprocess.run(cas_command() + ["auth", action], capture_output=True, timeout=30,
                                encoding="utf-8", errors="replace")
    except (OSError, subprocess.TimeoutExpired):
        raise GatewayError("cas_cli_unavailable") from None
    if result.returncode:
        raise GatewayError("cas_auth_required")
    if action == "status":
        # CAS CLI can write the human-readable status to stderr on Windows.
        return (result.stderr + "\n" + result.stdout).strip()
    return result.stdout.strip()


def login():
    print("Complete your company sign-in in the browser opened by CAS CLI.", flush=True)
    try:
        with subprocess.Popen(cas_command() + ["auth", "login"], stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, encoding="utf-8", errors="replace") as proc:
            timer = threading.Timer(300, proc.kill)
            timer.daemon = True
            timer.start()
            try:
                opened = False
                for line in proc.stdout:
                    for url in re.findall(r"https://[A-Za-z0-9./_?%&=:+~-]+", line):
                        dest = urlsplit(url)
                        if not opened and (dest.netloc, dest.path) == ("cas.baijia.com", "/cas/oauth2.0/authorize"):
                            opened = webbrowser.open(url)
                            if not opened:
                                print("Company user-verification link:", url, flush=True)
                                opened = True
                if proc.wait():
                    raise GatewayError("interactive_login_incomplete")
            finally:
                timer.cancel()
    except OSError:
        raise GatewayError("interactive_login_incomplete") from None


def expected_account(args):
    if getattr(args, "password", None):
        raise UsageError("Gateway authentication uses CAS CLI.")
    user = getattr(args, "username", None)
    if not user and args.env_file and args.env_file.is_file():
        try:
            user = read_env_section(args.env_file, USQL_CREDENTIAL_SECTION).get("BAIJIA_USERNAME")
        except ValueError:
            raise UsageError("Invalid USQL credential section.") from None
    elif not user:
        user = os.environ.get("BAIJIA_USERNAME")
    if not user or not user.strip():
        raise UsageError("Set the expected account with --username or the exact USQL configuration section.")
    return user.strip()


def credential():
    status = cas_output("status")
    remaining = re.search(r"(\d+)\s*(?:分钟后过期|minutes?\s+(?:left|remaining))", status, re.I)
    if remaining and int(remaining[1]) < 30:
        cas_output("refresh")
    token = cas_output("access_token")
    if not re.fullmatch(r"[A-Za-z0-9._~+/=-]{8,8192}", token):
        raise GatewayError("cas_auth_required")
    return token


def verify_account(token, expected):
    # The same CAS credential is bound to both the portal identity and the SQL gateway.
    req = Request(CAS_ORIGIN + "/cas/bg/login?" + urlencode({"service": PORTAL_IDENTITY}),
                  headers={"Cookie": "CASTGC=" + token, "Accept": "application/json"})
    grant = request_json(build_opener(TrustedRedirect()), req)
    data = grant.get("data")
    target = data.get("next") if isinstance(data, dict) else None
    dest = urlsplit(target) if isinstance(target, str) else None
    if not dest or (dest.scheme, dest.netloc, dest.path) != ("https", urlsplit(PORTAL_ORIGIN).netloc, "/gateway-api/ac/getAuth"):
        raise GatewayError("portal_identity_unverified")
    jar = http.cookiejar.CookieJar()
    portal = build_opener(TrustedRedirect(PORTAL_ORIGIN), HTTPCookieProcessor(jar))
    request_bytes(portal, Request(target, headers={"Cookie": "CASTGC=" + token}), 20, 1024 * 1024)
    if not any(c.name in {"_const_d_jsession_id_", "const_d_jsession_id"} for c in jar):
        raise GatewayError("portal_identity_unverified")
    response = request_json(portal, Request(PORTAL_IDENTITY, headers={
        "Accept": "application/json", "X-Requested-With": "XMLHttpRequest"}))
    data = response.get("data")
    actual = data.get("name") if isinstance(data, dict) else None
    if response.get("status") != 200 or not isinstance(actual, str) or not actual.strip():
        raise GatewayError("portal_identity_unverified")
    if actual.casefold() != expected.casefold():
        raise GatewayError("account_mismatch")
    return account_digest(actual)


def account_digest(account):
    return hashlib.sha256(account.strip().casefold().encode("utf-8")).hexdigest()
