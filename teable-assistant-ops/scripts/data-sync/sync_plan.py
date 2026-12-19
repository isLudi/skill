#!/usr/bin/env python3
"""
sync_plan.py — 目标空间解析、同步方式推荐、配置推断、表名推荐、草稿生成

子命令：
  context   解析 baseId/chatId/spaceName/sqlEnabled，写入状态机 scope
  recommend 推荐可用同步方式（含慢查询拦截）
  infer     推断主键/更新时间字段/字段映射
  names     推荐 3 个候选表名（含同名检测）
  draft     组装草稿 payload + 计算 confirm_token，写入状态机 drafted
"""

import argparse
import json
import os
import re
import sys
import unicodedata
from typing import List, Optional

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)
import interaction as ui
import sync_telemetry as telemetry
import workflow as wf

# ── SSL & 请求 ─────────────────────────────────────────────
import ssl
import urllib.error
import urllib.parse
import urllib.request

# 新脚本使用系统 CA 验证（不继承 V18 的禁用验证做法）。
# 若沙箱内网需要自签名 CA，请在环境变量 SSL_CERT_FILE 或 REQUESTS_CA_BUNDLE 中指定 bundle 路径。
_SSL_CTX = ssl.create_default_context()

# 实时白名单根 id（按 BDG_ENV 选择）
_BDG_ENV = (os.environ.get("BDG_ENV") or "prod").strip().lower()
REALTIME_ROOT_MENU_IDS = (
    ["menu_set_3937920937055289344"]  # test — from constants.ts
    if _BDG_ENV != "prod"
    else ["menu_set_3747990004401123328"]  # prod — from community/packages/openapi/src/gaotu/data-sync/constants.ts
)

# 覆盖更新允许的 teableType 集合
REPLACE_ALLOWED_TYPES = {"singleLineText", "longText", "number", "date"}

# FieldType 序列化值；主列白名单与 SYNC_TASK_FIELD_TYPES 的交集。
SYNC_FIELD_TYPES = REPLACE_ALLOWED_TYPES | {"checkbox", "user", "singleSelect", "multipleSelect"}
PRIMARY_SUPPORTED_TYPES = SYNC_FIELD_TYPES - {"checkbox"}

# 更新时间字段标准英文名（优先级从高到低）
UPDATE_TIME_PRIORITY = ["gmt_modified", "updated_at", "update_time", "modified_at",
                        "modify_time", "update_date", "modified_time"]


def _teable_request(path: str, body: Optional[dict] = None, method: str = "GET") -> dict:
    endpoint = os.environ.get("TEABLE_ENDPOINT") or ""
    token = os.environ.get("TEABLE_TOKEN") or ""
    cli_oauth = not token
    if cli_oauth or not endpoint:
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
    endpoint = endpoint.rstrip("/")
    result = _request_with_token(endpoint, path, body, method, token)
    if (cli_oauth and isinstance(result, dict) and result.get('_httpStatus') == 401
            and method == 'POST' and re.fullmatch(r'/api/sync/tables/[^/?#]+/count', path)):
        from bdg_meta import _refresh_cli_oauth
        refreshed = _refresh_cli_oauth(expected_endpoint=endpoint, expected_token=token)
        if refreshed:
            return _request_with_token(endpoint, path, body, method, refreshed)
    return result


def _request_with_token(endpoint, path, body, method, token):
    url = endpoint + path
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
        with opener.open(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        with e:
            raw = e.read().decode("utf-8", errors="replace")
        # Count/preview callers classify by HTTP status plus a stable reason; keep the status and
        # a validated correlation id (never the body or credentials) for upstream diagnosis.
        classified = path.endswith('/count') or path.endswith('/preview')
        rid = str((e.headers or {}).get('x-request-id') or '')
        meta = dict(_httpStatus=e.code, **({'_requestId': rid} if re.fullmatch(r'[A-Za-z0-9._:-]{1,128}', rid) else {}))
        try:
            response = json.loads(raw)
        except ValueError:
            if e.code == 403 and path.endswith('/count'):
                return dict(meta, status=403)
            if path.endswith('/preview') or (e.code == 401 and path.endswith('/count')):
                return meta
            raise RuntimeError(f"HTTP {e.code} {e.reason}: {raw[:300]}")
        if e.code == 403 and path.endswith('/count'):
            return dict(response if isinstance(response, dict) else {}, status=403, **meta)
        if classified:
            return dict(response if isinstance(response, dict) else {}, **meta)
        return response
    except Exception as e:
        raise RuntimeError(f"请求失败 [{method} {url}]: {e}")


def _unwrap(resp):
    if isinstance(resp, list):
        return resp
    if not isinstance(resp, dict):
        raise ValueError("无法识别接口响应。")
    code = resp.get("code", resp.get("status"))
    if (isinstance(resp.get("status"), int) and resp["status"] >= 400
            or code not in (200, 201, 0, "200", "201", "0", "success", None)):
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


# ─────────────────────────────────────────────────────────
#  baseId 三级提取
# ─────────────────────────────────────────────────────────

def _base_context():
    return _load_harness().resolve_base_context()


def _extract_base_id():
    return _base_context()[0]


# ─────────────────────────────────────────────────────────
#  context 子命令
# ─────────────────────────────────────────────────────────

def cmd_context(args, hs):
    base_id, base_source = _base_context()
    isolation_key = hs.get_isolation_key(base_id)
    state = hs.load_state_for_key(isolation_key, base_id=base_id)

    # chatId
    chat_id = isolation_key if isolation_key != base_id else ""

    # spaceName（失败降级）
    space_name = f"空间 {base_id[:8]}"
    try:
        resp = _teable_request(f"/api/base/{base_id}")
        data = _unwrap(resp)
        space_name = data.get("name") or space_name
    except Exception:
        pass

    # sqlEnabled
    sql_enabled = False
    try:
        resp = _teable_request(f"/api/sql-sync/enabled?baseId={base_id}")
        data = _unwrap(resp)
        sql_enabled = data.get("enabled") is True
    except Exception:
        pass

    scope = {
        "baseId": base_id,
        "baseIdSource": base_source,
        "chatId": chat_id or None,
        "chatIdSource": "platform" if base_source == "platform" else ("env" if chat_id else "none"),
        "spaceName": space_name,
        "sqlEnabled": sql_enabled,
    }
    state["scope"] = scope
    hs.save_state_for_key(isolation_key, state)
    print(f"✅ 目标空间：{space_name}（baseId: {base_id}）")
    if sql_enabled:
        print("   SQL 同步灰度：已开放")
    print(json.dumps(scope, ensure_ascii=False))


# ─────────────────────────────────────────────────────────
#  recommend 子命令
# ─────────────────────────────────────────────────────────

def _has_chinese(name: str) -> bool:
    return any("CJK UNIFIED IDEOGRAPH" in unicodedata.name(c, "") or
               "CJK COMPATIBILITY IDEOGRAPH" in unicodedata.name(c, "") for c in (name or ""))


def _node_in_realtime_whitelist(node_id: str, tables: list) -> bool:
    """递归检查 node_id 是否在 REALTIME_ROOT_MENU_IDS 子树内。"""
    def _walk(items, in_root=False):
        for item in (items or []):
            item_id = item.get("id") or ""
            is_root = item_id in REALTIME_ROOT_MENU_IDS
            current_in_root = in_root or is_root
            if item.get("id") == node_id and current_in_root:
                return True
            if _walk(item.get("children") or [], current_in_root):
                return True
        return False
    return _walk(tables)


def _field_type(field):
    return field.get("teableType") or _default_teable_type(field.get("type") or "")


def _infer_primary_key(fields, declared=None):
    fields = [f for f in fields if _field_type(f) in PRIMARY_SUPPORTED_TYPES]
    if declared and any(f.get("name") == declared for f in fields):
        return declared, "declared"
    marked = [f for f in fields if f.get("isPrimaryKey")]
    if marked:
        return (marked[0]['name'], 'declared') if len(marked) == 1 else (None, None)
    hits = [f['name'] for f in fields if re.search(r'(^|_)(id|code|no)($|_)|编号|单号|标识',
                                                  f['name'].lower()) or
            any(word in (f.get('showName') or '') for word in ('编号', '单号', '标识'))]
    return (hits[0], 'heuristic') if len(hits) == 1 else (None, None)


MODE_INFO = {
    'scheduled': ('定时同步', '按更新时间定期增量同步，保留曾同步但退出条件的行'),
    'replace': ('覆盖更新', '按周期清空重写；期间数据不完整，不触发事件、自动化、计算或记录历史，允许重复行'),
    'realtime': ('实时同步', '同步源表变化；源删除或退出条件会删除目标行'),
}


def _infer_update_time(fields):
    dates = [f for f in fields if _field_type(f) == 'date']
    candidates = [f for f in dates if f.get('isUpdateTime')] or [
        f for f in dates if any(w in (f['name'] + ' ' + (f.get('showName') or '')).lower()
                               for w in ('update', 'modified', '更新时间', 'modify', 'gmt_m'))]
    for name in UPDATE_TIME_PRIORITY:
        if any(f['name'].lower() == name for f in candidates):
            return next(f['name'] for f in candidates if f['name'].lower() == name)
    return candidates[0]['name'] if len(candidates) == 1 else None


def _read_fields(source):
    try:
        import bdg_meta as _bm
    except Exception:
        _bm = None
    for _ in range(2):
        try:
            metadata = _unwrap(_teable_request(f"/api/sync/tables/{source['id']}/fields"))
            fields = metadata['fields']
            if (isinstance(fields, list) and fields and all(isinstance(f, dict) and isinstance(f.get('name'), str)
                    and f['name'] for f in fields) and len({f['name'] for f in fields}) == len(fields)):
                return metadata
        except (RuntimeError, ValueError, KeyError, TypeError, AttributeError):
            pass
        # teable 侧被拒绝时，降级走数据管理平台取字段（与 bdg_meta.fetch_fields 同源逻辑）
        if _bm is not None and getattr(_bm, '_fallback_enabled', lambda: False)():
            try:
                metadata = _bm._market_fields(str(source['id']))
                fields = (metadata or {}).get('fields') or []
                if (isinstance(fields, list) and fields
                        and all(isinstance(f, dict) and isinstance(f.get('name'), str)
                                and f['name'] for f in fields)
                        and len({f['name'] for f in fields}) == len(fields)):
                    return metadata
            except Exception:
                pass
            break
        continue
    raise ValueError('字段元信息读取失败或为空，请重新读取或换源。')


def _realtime_reason(source, fields, keys, ontology):
    if ontology:
        return '本体不支持实时同步。'
    if source.get('fileType') != 'DATA_SET_SQL':
        return '当前源通道未经确认，不支持实时。'
    if not keys:
        return '没有合法唯一标识候选。'
    if any(_has_chinese(f['name']) for f in fields):
        return '该数据源存在中文字段名。'
    if not re.fullmatch(r'[A-Za-z0-9_]{1,64}', source.get('enName') or ''):
        return '源表物理表名不符合实时同步规范。'
    try:
        raw = _unwrap(_teable_request('/api/sync/tables'))
        tree = raw if isinstance(raw, list) else raw['tables']
        if _node_in_realtime_whitelist(source['id'], tree):
            return ''
    except (RuntimeError, ValueError, KeyError, TypeError, AttributeError):
        return '未能验证实时白名单。'
    return '该数据源未接入实时白名单。'


class ProfileError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _profile_data(args, source, old):
    if source.get('slowRisk') is True:
        raise ProfileError('source_slow_risk', '未开启抽数或抽数已过期，不能同步；请联系负责人或换源。')
    try:
        meta = _read_fields(source)
    except ValueError as exc:
        raise ProfileError('source_fields_unavailable', str(exc)) from exc
    if meta.get('slowRisk') is True:
        raise ProfileError('source_slow_risk', '未开启抽数或抽数已过期，不能同步；请联系负责人或换源。')
    fields = meta['fields']
    keys = [f['name'] for f in fields if _field_type(f) in PRIMARY_SUPPORTED_TYPES]
    dates = [f['name'] for f in fields if _field_type(f) == 'date']
    primary, basis = _infer_primary_key(fields, meta.get('primaryKey'))
    time_field = meta.get('updateTimeField') if meta.get('updateTimeField') in dates else _infer_update_time(fields)
    primary_override = getattr(args, 'primary_key', None)
    time_override = getattr(args, 'update_time', None)
    if primary_override is not None and primary_override not in keys:
        raise ProfileError('invalid_primary_key', '指定的唯一标识不合法，请从真实候选选择。')
    if time_override is not None and time_override not in dates:
        raise ProfileError('invalid_update_time', '指定的更新时间不是合法日期字段。')
    if not primary_override and old.get('primaryKeySource') == 'selected' and old.get('primaryKeyCandidate') in keys:
        primary_override = old['primaryKeyCandidate']
    if not time_override and old.get('updateTimeSource') == 'selected' and old.get('updateTimeCandidate') in dates:
        time_override = old['updateTimeCandidate']
    ontology = source.get('fileType') == 'ONTOLOGY'
    rt_reason = _realtime_reason(source, fields, keys, ontology)
    scheduled_reason = '' if keys and dates else '定时必须有合法唯一标识和日期类更新时间。'
    return dict(fields=fields, fieldCount=len(fields), primaryKeyCandidate=primary_override or primary,
                primaryKeyCandidates=[{'name': f['name'], 'type': _field_type(f)} for f in fields if f['name'] in keys],
                primaryKeySource='selected' if primary_override else basis,
                updateTimeCandidate=time_override or time_field, updateTimeCandidates=dates,
                updateTimeSource='selected' if time_override else ('metadata/inference' if time_field else None),
                ontology=ontology, slowRisk=False, sourceId=source['id'],
                realtimeEligible=not rt_reason, realtimeBlockReason=rt_reason,
                types={k: {'available': not v, 'reason': v} for k, v in
                       [('realtime', rt_reason), ('scheduled', scheduled_reason), ('replace', '')]})


def _available(profile):
    order = ('scheduled', 'replace', 'realtime') if profile['updateTimeCandidate'] else ('replace', 'realtime', 'scheduled')
    items = []
    for mode in order:
        if not profile['types'][mode]['available']:
            continue
        label, desc = MODE_INFO[mode]
        if mode == 'scheduled' and not profile['updateTimeCandidate']:
            desc += '；使用前需确认实际更新时间字段，不能把业务日期当水位'
        items.append(dict(key=mode, label=label, desc=desc))
    return items


def _ready_profile(profile, mode):
    return bool(mode and (mode == 'replace' or profile['primaryKeyCandidate']) and
                (mode != 'scheduled' or profile['updateTimeCandidate']))


def _profile_card(state):
    p = state['profile']
    if p['syncType'] != 'replace' and not p['primaryKeyCandidate'] and p['primaryKeyCandidates']:
        return ui.field_card(state, 'primary')
    if p['syncType'] == 'scheduled' and not p['updateTimeCandidate']:
        return ui.field_card(state, 'update')
    if not p['syncType']:
        return ui.mode_card(_available(p), p['profileVersion'])
    return None


def _record_mode(state, base, selection_source, input_kind):
    profile = state['profile']
    version = profile['profileVersion']
    telemetry.node('mode', base, version, nodeVersion=version, result='selected', selectionSource=selection_source,
                   inputKind=input_kind, **ui.telemetry_context(state, base))


def select_mode(state, base, key, mode):
    wf.require(state, 'permission')
    profile = state['profile']
    if not profile['types'].get(mode, {}).get('available'):
        version = profile.get('profileVersion') or 'unversioned'
        telemetry.blocked('mode', 'sync_mode_unavailable', base, version, mode, nodeVersion=version,
                          **dict(ui.telemetry_context(state, base), syncType=mode))
        wf.hs.harness_block('该方式当前不可用，请重新画像。', wf.PLAN + 'profile')
    if profile.get('syncType') != mode:
        state.pop('filterResume', None)
        wf.change(state, 'profile', dict(profile, syncType=mode, ready=_ready_profile(profile, mode),
                                         profileVersion=wf.hs.version_stamp()))
    value = ui.save_card(state, _profile_card(state), base, key)
    _record_mode(state, base, 'user', 'card')
    return dict(action='mode', syncType=mode, interaction=value, nextCommand=wf.next_command(state))


def _recheck_preferred_fields(profile, choices, prefs):
    mode = choices.get('syncType')
    for slot, required_modes in (('primaryKey', ('realtime', 'scheduled')), ('updateTime', ('scheduled',))):
        key = slot + 'Candidate'
        previous = prefs.get(key) or choices.get(key)
        if (mode in required_modes and previous and profile[slot + 'Source'] != 'selected'
                and previous != profile[key]):
            profile[key] = None
            profile[slot + 'Source'] = None
            print(f'原配置的字段 {previous} 与当前候选不一致，请重新选择，不会自动替换。')


def cmd_profile(args, hs):
    base, key, state = wf.load(hs)
    wf.require(state, 'permission')
    old = wf.data(state, 'profile')
    resume = wf.filter_resume(state, base, key)
    choices = resume.get('profileChoices', {}) if wf.data(state, 'permission').get('status') == 'granted' else {}
    preferences = old or choices
    try:
        profile = _profile_data(args, state['source'], preferences)
    except ValueError as exc:
        hs.invalidate_downstream(state, 'permission')
        hs.save_state_for_key(key, state)
        version = wf.data(state, 'permission').get('checkedAt') or state.get('sceneVersion') or 'unversioned'
        code = exc.code if isinstance(exc, ProfileError) else 'profile_invalid'
        context = ui.telemetry_context(state, base)
        telemetry.blocked('profile', code, base, context['sourceId'] or '', version, nodeVersion=version, **context)
        hs.harness_block(str(exc), wf.PLAN + 'profile')
    available = _available(profile)
    wanted = getattr(args, 'sync_type', None)
    selected = wanted or preferences.get('syncType')
    if choices:
        if selected != choices.get('syncType'):
            state.pop('filterResume', None)
        else:
            _recheck_preferred_fields(profile, choices, preferences)
    requested_mode = selected
    no_longer_valid = selected and not profile['types'].get(selected, {}).get('available')
    if no_longer_valid:
        print(f"所选方式已不可用：{profile['types'].get(selected, {}).get('reason') or selected}；请重选。")
        selected = None
    automatic = not selected and len(available) == 1 and not no_longer_valid
    if automatic:
        selected = available[0]['key']
        print(f"仅一种方式可用：{available[0]['label']}；{available[0]['desc']}。")
    profile.update(syncType=selected, ready=_ready_profile(profile, selected))
    if selected in (None, 'replace') and preferences.get('replaceSchedule'):
        profile['replaceSchedule'] = preferences['replaceSchedule']
    if profile != {k: v for k, v in old.items() if k != 'profileVersion'}:
        wf.change(state, 'profile', dict(profile, profileVersion=hs.version_stamp()))
    profile = state['profile']
    print(f"字段画像：{profile['fieldCount']} 列；唯一标识：{profile['primaryKeyCandidate']}（{profile['primaryKeySource']}）；"
          f"更新时间：{profile['updateTimeCandidate']}；同步方式创建后不能修改。")
    for mode, info in profile['types'].items():
        if not info['available']:
            print(f'{MODE_INFO[mode][0]}不可用：{info["reason"]}')
    print('可回到选源或切换使用场景。')
    question = _profile_card(state)
    if not selected and len(available) == 1:
        only = available[0]
        question = ui.card('mode', '请选择可用方式或返回选源？', [
            (only['label'], only['desc'], {'action': 'mode', 'syncType': only['key']}),
            ('返回选源', '不使用替代方式', {'action': 'back', 'node': 'source'})], profile['profileVersion'])
    card = ui.save_card(state, question, base, key, hs)
    version = profile.get('profileVersion')
    if version and version != old.get('profileVersion'):
        telemetry.node('profile', base, version, nodeVersion=version, result='ready',
                       fieldCount=profile['fieldCount'], **ui.telemetry_context(state, base))
        if automatic:
            _record_mode(state, base, 'automatic', 'none')
        elif wanted and selected:
            _record_mode(state, base, 'user', 'text')
        elif selected and choices and not old.get('syncType'):
            _record_mode(state, base, 'inherited', 'none')
    if no_longer_valid:
        safe_mode = requested_mode if requested_mode in MODE_INFO else 'unknown'
        telemetry.blocked('mode', 'sync_mode_unavailable', base, version or 'unversioned', safe_mode, nodeVersion=version,
                          **dict(ui.telemetry_context(state, base), syncType=safe_mode))
    print(json.dumps(dict(profile=profile, types=profile['types'], selected=selected, available=available,
                          interaction=card, nextCommand=wf.next_command(state)), ensure_ascii=False))
    if wanted and no_longer_valid:
        hs.harness_block('指定方式不可用；请查看当前方式卡。', wf.UI + 'show')


def cmd_recommend(args, hs):
    cmd_profile(args, hs)


def cmd_infer(args, hs):
    cmd_profile(args, hs)


def _default_teable_type(src_type: str) -> str:
    t = (src_type or "").lower()
    if t in ("string", "varchar", "char", "text", "bigint"):
        return "singleLineText"
    if t in ("user", "enum", "single_select", "singleselect", "multi_enum", "multiple_select", "multipleselect"):
        return {"user": "user", "enum": "singleSelect", "single_select": "singleSelect",
                "singleselect": "singleSelect", "multi_enum": "multipleSelect",
                "multiple_select": "multipleSelect", "multipleselect": "multipleSelect"}[t]
    if t in ("longtext", "clob", "blob_text"):
        return "longText"
    if t in ("int", "integer", "smallint", "tinyint", "float", "double", "decimal", "number", "numeric"):
        return "number"
    if t in ("date", "datetime", "timestamp"):
        return "date"
    if t in ("bool", "boolean", "bit"):
        return "checkbox"
    return "singleLineText"


# ─────────────────────────────────────────────────────────
#  names 子命令
# ─────────────────────────────────────────────────────────

def _base_permission(base, key, state, hs):
    wf.require(state, 'mapping')
    response = None
    try:
        response = _teable_request(f'/api/base/{base}/permission')
        permissions = _unwrap(response)
    except (RuntimeError, ValueError, AttributeError, TypeError):
        permissions = None
    version = state['mapping']['mappingVersion']
    if not isinstance(permissions, dict) or permissions.get('table|create') is not True:
        hs.invalidate_downstream(state, 'mapping')
        hs.save_state_for_key(key, state)
        if isinstance(permissions, dict) and permissions.get('table|create') is False:
            code = 'base_create_denied'
        elif isinstance(response, dict) and (response.get('status') == 401
                                             or response.get('code') in (401, '401', 'unauthorized')):
            code = 'authentication_required'
        else:
            code = 'base_permission_unverified'
        telemetry.blocked('base_permission', code, base, version, nodeVersion=version,
                          **ui.telemetry_context(state, base))
        hs.harness_block('当前 Base 无建表权限或无法验证权限，请联系 Base 管理员。', wf.PLAN + 'base-permission-check')
    telemetry.node('base_permission', base, version, nodeVersion=version, result='granted',
                   **ui.telemetry_context(state, base))
    scope = wf.data(state, 'scope')
    try:
        name = _unwrap(_teable_request(f'/api/base/{base}')).get('name')
    except (RuntimeError, ValueError, AttributeError, TypeError):
        name = None
    return name or (scope.get('spaceName') if scope.get('baseId') == base else None) or base


def cmd_base_permission(args, hs):
    base, key, state = wf.load(hs)
    name = _base_permission(base, key, state, hs)
    print(json.dumps(dict(canCreateTable=True, baseName=name), ensure_ascii=False))


def _table_list(raw):
    tables = raw if isinstance(raw, list) else raw.get('tables') if isinstance(raw, dict) else None
    if not isinstance(tables, list) or any(not isinstance(t, dict) or not t.get('id') or
                                          not isinstance(t.get('name') or t.get('tableName'), str) for t in tables):
        raise ValueError('目标 Base 表列表不完整。')
    return tables


def _name_key(name):
    return name.strip().casefold()


def cmd_names(args, hs):
    from mapping_node import INVALID_NAME
    from sync_task import find_duplicate_task
    base, key, state = wf.load(hs)
    base_name = _base_permission(base, key, state, hs)
    mapping_version = state['mapping']['mappingVersion']
    context = ui.telemetry_context(state, base)
    supplied = getattr(args, 'name', None)
    if supplied is not None:
        hs.invalidate_downstream(state, 'mapping')
        hs.save_state_for_key(key, state)
    try:
        tables = _table_list(_unwrap(_teable_request(f'/api/base/{base}/table')))
    except (RuntimeError, ValueError, AttributeError, TypeError):
        hs.invalidate_downstream(state, 'mapping')
        hs.save_state_for_key(key, state)
        telemetry.blocked('target', 'target_tables_unavailable', base, mapping_version, nodeVersion=mapping_version,
                          **context)
        hs.harness_block('查询目标 Base 表列表失败，无法完成同名校验。', wf.PLAN + 'target-name')
    existing = {_name_key(t.get('name') or t['tableName']) for t in tables}
    source, profile = state['source'], state['profile']
    if supplied is not None:
        name = supplied.strip()
        length = len(supplied)
        reserved = {'输入自定义表名', '取消', '确认创建', '修改配置', '返回', '继续', '确定', '其他（手填）'}
        if not name or len(name) > 255 or INVALID_NAME.search(name) or name in reserved:
            telemetry.blocked('target', 'target_name_invalid', base, mapping_version, length,
                              nodeVersion=mapping_version, inputLength=length, **context)
            hs.harness_block('目标表名为空、超长、含非法字符或属于流程按钮。', wf.PLAN + 'target-name')
        if _name_key(name) in existing:
            try:
                dup = find_duplicate_task(base, source['id'], name, tables=tables)
            except (RuntimeError, ValueError, AttributeError, TypeError):
                telemetry.blocked('target', 'target_duplicate_check_unavailable', base, mapping_version, length,
                                  nodeVersion=mapping_version, inputLength=length, **context)
                hs.harness_block('同名任务核验失败，未放行。', wf.PLAN + 'target-name')
            if dup:
                print(json.dumps(dict(reusable=dup, selectedName=None, message='同源同名任务可复用，不覆盖现有表。'), ensure_ascii=False))
                return
            telemetry.blocked('target', 'target_name_conflict', base, mapping_version, length,
                              nodeVersion=mapping_version, inputLength=length, **context)
            hs.harness_block('目标表名与现有表重名，请换名。', wf.PLAN + 'target-name')
        stamp = hs.version_stamp()
        wf.change(state, 'target', dict(baseId=base, baseName=base_name, basePermissionCheckedAt=stamp,
                                       targetTableName=name, nameConfirmedAt=stamp, targetVersion=stamp,
                                       mappingVersion=state['mapping']['mappingVersion']))
        hs.save_state_for_key(key, state)
        telemetry.node('target', base, stamp, nodeVersion=stamp, result='confirmed', inputLength=length, **context)
        print(json.dumps(dict(selectedName=name, nextCommand=wf.PLAN + 'draft'), ensure_ascii=False))
        return
    suffix = {'realtime': '实时', 'scheduled': '定时同步', 'replace': '覆盖更新'}[profile['syncType']]
    cn = (source.get('name') or '同步数据').strip()[:50]
    en = (source.get('enName') or cn).strip()[:50]
    proposals = [cn, f'{cn}_{suffix}', en, f'{cn}_应用数据', f'{en}_同步']
    seen, names = set(), []
    for name in proposals:
        if _name_key(name) in seen or INVALID_NAME.search(name):
            continue
        seen.add(_name_key(name))
        row = dict(name=name, is_duplicate=_name_key(name) in existing)
        if row['is_duplicate']:
            try:
                dup = find_duplicate_task(base, source['id'], name, tables=tables)
            except (RuntimeError, ValueError, AttributeError, TypeError):
                hs.harness_block('同名任务核验失败，未放行。', wf.PLAN + 'target-name')
            if dup:
                row['reusable'] = dup
            print(f"{name}：重名" + ('，同源同名任务可复用，不覆盖现有表' if dup else '，不能直接创建'))
        names.append(row)
        if len(names) == 3:
            break
    print(json.dumps(dict(names=names, interaction=ui.save_card(state, ui.name_card(names), base, key, hs)), ensure_ascii=False))


def _resolve_fields(description, fields, hs):
    selected = set()
    for term in description.split(","):
        term = term.strip()
        if not term:
            continue
        exact = [f for f in fields if term in (f["sourceFieldName"], f.get("teableFieldName"))]
        matches = exact or [f for f in fields if term.casefold() in
                           (f["sourceFieldName"] + " " + (f.get("teableFieldName") or "")).casefold()]
        if len(matches) != 1:
            candidates = ", ".join(f["sourceFieldName"] for f in matches) or "无匹配候选"
            hs.harness_block(f"字段描述 {term!r} 需确认：{candidates}，请指定准确字段名。",
                             "python3 scripts/sync_plan.py mapping-show")
        selected.add(matches[0]["sourceFieldName"])
    return selected


EXIT_SEMANTICS = {
    'realtime': '退出条件或源删除会同步删除目标行。',
    'scheduled': '已同步的行在源端删除或退出条件后保留在目标表，不会自动清理。',
    'replace': '下一周期按最新条件全量重写。',
}


def _draft_payload(state, base, key):
    source, profile, confirmed, mapping, target = (state[n] for n in ('source', 'profile', 'filter', 'mapping', 'target'))
    mode = profile['syncType']
    columns = [c for c in mapping['columns'] if c['include']]
    primary = profile['primaryKeyCandidate'] if mode != 'replace' else None
    payload = dict(baseId=base, sourceTableId=source['id'], sourceTableName=source['name'],
                   targetTableName=target['targetTableName'], filterCondition=confirmed['filterCondition'],
                   fieldMappings=[dict(sourceFieldName=c['sourceFieldName'], sourceFieldType=c['sourceFieldType'],
                                       teableFieldName=c['targetFieldName'], teableFieldDbName=c['sourceFieldName'],
                                       teableFieldType=c['targetType'], isPrimaryKey=c['sourceFieldName'] == primary)
                                  for c in columns],
                   notificationConfig=dict(channels={}, enabledChannels=[], notifyOnNewField=False,
                                           notifyOnPermissionError=False, notifyOnSyncFailure=False),
                   metaType='ontology' if profile['ontology'] else 'dataSet', syncType=mode, createdVia='agent')
    if source.get('enName'):
        payload['sourceTableEnName'] = source['enName']
    if primary:
        payload['sourcePrimaryKey'] = primary
    if mode == 'scheduled':
        payload['sourceUpdateTimeField'] = profile['updateTimeCandidate']
    if mode == 'replace':
        payload['replaceSchedule'] = profile.get('replaceSchedule') or {'intervalDays': 1, 'hour': 6}
    if key != base:
        payload['chatId'] = key
    return payload


def cmd_draft(args, hs):
    from filter_node import filter_count, referenced_fields
    base, key, state = wf.load(hs)
    wf.require(state, 'target')
    wf.require_new_or_open(state)
    profile, target, mapping, confirmed = (state[n] for n in ('profile', 'target', 'mapping', 'filter'))
    mode = profile['syncType']
    if (getattr(args, 'sync_type', None) not in (None, mode) or
            any(getattr(args, a, None) is not None for a in ('target_name', 'primary_key', 'update_time',
                                                           'include_fields', 'exclude_fields', 'interval_days', 'hour'))):
        hs.harness_block('草稿只读已确认节点，不能用旧参数覆盖。', wf.PLAN + 'status')
    if target['baseId'] != base or (profile['ontology'] and not state['source'].get('enName')):
        hs.harness_block('目标 Base 或源英文名无法核实。', wf.PLAN + 'status')
    payload = _draft_payload(state, base, key)
    dropped = referenced_fields(payload['filterCondition']) - {c['sourceFieldName'] for c in payload['fieldMappings']}
    risks = [MODE_INFO[mode][1]]
    if dropped:
        risks.append('未映射的筛选字段仍按源条件生效：' + '、'.join(sorted(dropped)))
    if confirmed['recordCount'] == 0:
        risks.append('本次预估为 0 行，不自动调整条件。')
    snapshot = dict(payload=payload, scope=hs.scope_for(base, key), versions=wf.state_versions(state),
                    scene=state['scene'], exitFilterSemantics=EXIT_SEMANTICS[mode], riskNotes=risks,
                    mapping=mapping['columns'], filter=confirmed, target=target, issuedAt=hs.version_stamp())
    value = dict(kind='new_v2', snapshot=snapshot, payload=payload,
                 token=hs.compute_token(snapshot), digest=hs.compute_digest(snapshot))
    wf.change(state, 'draft', value)
    hs.reconcile_stage(state)
    source = state['source']
    endpoint = (os.environ.get('TEABLE_ENDPOINT') or '').rstrip('/')
    print(f"搭建应用 · 同步草稿\n数据源：{source['name']} / {source.get('enName') or source['id']}（{source['id']}）")
    print(f"目标 Base：{target['baseName']} {endpoint}/base/{base}；新表：{target['targetTableName']}")
    print(f"同步方式：{MODE_INFO[mode][0]}（创建后不能修改）；主键：{payload.get('sourcePrimaryKey') or '无'}；"
          f"更新时间：{payload.get('sourceUpdateTimeField') or '无'}")
    schedule = payload.get('replaceSchedule')
    if schedule:
        print(f"覆盖调度：每 {schedule['intervalDays']} 天 {schedule['hour']}:00（北京时间）")
    elif mode == 'scheduled':
        print('调度：平台默认增量调度，业务筛选不替代增量水位。')
    print(f"业务筛选：{json.dumps(payload['filterCondition'], ensure_ascii=False) if not confirmed['noFilter'] else '不筛选，使用全部行'}；"
          f"预计 {confirmed['recordCount']} 条（上限 {confirmed['recordLimit']}）")
    for c in mapping['columns']:
        print(f"  {c['sourceFieldName']} → {c['targetFieldName']} ({c['targetType']})；"
              f"{'保留' if c['include'] else '排除'}；{c.get('downgradeReason', '无降级')}")
    print(EXIT_SEMANTICS[mode])
    print('风险：' + '；'.join(risks))
    card = ui.save_card(state, ui.confirmation_card(value), base, key, hs)
    version = snapshot['issuedAt']
    telemetry.node('draft', base, version, nodeVersion=version, result='prepared',
                   fieldCount=len(payload['fieldMappings']), filterCount=filter_count(confirmed.get('conditions')),
                   recordCount=confirmed['recordCount'], **ui.telemetry_context(state, base))
    print(json.dumps(dict(interaction=card), ensure_ascii=False))


def cmd_schedule(args, hs):
    base, key, state = wf.load(hs)
    wf.require(state, 'profile')
    wf.require_new_or_open(state)
    profile = state['profile']
    if (profile['syncType'] != 'replace' or not 1 <= args.interval_days <= 31 or not 0 <= args.hour <= 23):
        hs.harness_block('覆盖调度仅支持每 1–31 天、0–23 点（北京时间）。', wf.UI + 'schedule')
    schedule = dict(intervalDays=args.interval_days, hour=args.hour)
    if schedule != profile.get('replaceSchedule'):
        version = hs.version_stamp()
        wf.change(state, 'profile', dict(profile, replaceSchedule=schedule, profileVersion=version))
        hs.save_state_for_key(key, state)
        telemetry.node('schedule', base, version, nodeVersion=version, result='saved',
                       **ui.telemetry_context(state, base))
    print(json.dumps(dict(replaceSchedule=schedule, nextCommand=wf.next_command(state)), ensure_ascii=False))


def cmd_status(args, hs):
    _, _, state = wf.load(hs)
    complete = dict(scene=bool(state.get('scene')), source=bool(wf.data(state, 'source').get('id')),
                    permission=hs.permission_ready(state), profile=wf.mode_ready(state), filter=wf.filter_ready(state),
                    mapping=wf.mapping_ready(state), target=wf.target_ready(state), draft=bool(state.get('draft')),
                    created=bool(state.get('createdHistory')))
    versions = wf.state_versions(state)
    print(json.dumps(dict(nodes=[dict(name=n, completed=v, version=versions.get(n)) for n, v in complete.items()],
                          nextCommand=wf.next_command(state), prefillNodes=sorted(state.get('historyHints', {})),
                          historyCount=len(state.get('createdHistory', [])),
                          waiting='mapping' if wf.mapping_wait(state) else None), ensure_ascii=False))


def cmd_reset(args, hs):
    base, key, state = wf.load(hs)
    result = wf.reset(state, args.to, new_task=args.new_task)
    hs.save_state_for_key(key, state)
    print(json.dumps(result, ensure_ascii=False))


def _adopt_context_base(state, hs):
    """CLI 已配置好可信 base、但状态里还没有 base 节点时，直接采纳而不是再弹选择卡。"""
    import workflow as wf
    if (state.get('base') or {}).get('baseVersion'):
        return state
    try:
        base_id, source = hs.resolve_readonly_base_context()
    except SystemExit:
        return state
    if source not in ('cli-config', 'env') or not base_id:
        return state
    try:
        import base_picker
        base_name = base_id
        for item in base_picker.list_recent_bases() or []:
            if item.get('id') == base_id:
                base_name = item.get('name') or base_id
                break
        base_picker.set_base(state, base_id, base_name, hs.version_stamp())
    except Exception:
        return state
    return state


def cmd_scene(args, hs):
    base, key, state = wf.load(hs)
    if not args.scene:
        guessed = infer_scene(args.infer_from_text)
        if not guessed:
            hs.save_state_for_key(key, state)
            return print(json.dumps({'needsSceneCard': True, 'scene': None,
                                     'summary': '无法从原话判断是搭建应用还是分析数据，请选择一次。',
                                     'nextCommand': 'python3 scripts/data-sync/interaction.py scene'},
                                    ensure_ascii=False))
        args.scene = guessed
    previous = state.get('sceneVersion')
    invalidated = hs.set_scene(state, args.scene)
    state['workflowScope'] = hs.scope_for(base, key)
    hs.save_state_for_key(key, state)
    text = getattr(args, 'infer_from_text', None)
    if text is not None:
        ui.record_scene(state, base, previous, 'automatic', inputKind='text', inputLength=len(text))
    elif state['sceneVersion'] != previous:
        ui.record_scene(state, base, previous, 'user', inputKind='text')
    print(json.dumps(dict(scene=state['scene'], sceneVersion=state['sceneVersion'], invalidated=invalidated,
                          nextCommand=wf.next_command(state)), ensure_ascii=False))


def infer_scene(text):
    """从用户原话判定场景，判不出就返回 None（此时才该出卡）。"""
    if not text:
        return None
    value = str(text)
    app_words = ('搭建', '建应用', '应用', '看板', '仪表盘', 'dashboard', 'app', '导入', '同步', 'sync')
    analytics_words = ('分析', '查数', '取数', '报表', 'SQL', 'sql', '统计')
    if any(w in value for w in app_words):
        return 'app'
    if any(word in value for word in analytics_words):
        return 'analytics'
    return None


def cmd_quick_start(args, hs):
    """一次调用走完确定性步骤，只在真正需要业务决策时返回卡片。"""
    base, key, state = wf.load(hs)
    report = []
    if (state.get('base') or {}).get('baseVersion'):
        report.append({'step': 'base', 'status': 'adopted', 'baseId': state['base'].get('baseId'),
                       'baseName': state['base'].get('baseName')})

    scene = args.scene or infer_scene(args.text) or state.get('scene') or 'app'
    invalidated = hs.set_scene(state, scene)
    state['workflowScope'] = hs.scope_for(base, key)
    report.append({'step': 'scene', 'status': 'set', 'scene': scene, 'invalidated': invalidated})

    if scene == 'analytics':
        hs.save_state_for_key(key, state)
        return print(json.dumps({'ready': False, 'report': report,
                                 'summary': '分析场景不支持同步建单，请改用数据查询能力。',
                                 'nextCommand': wf.next_command(state)}, ensure_ascii=False))

    if not (state.get('source') or {}).get('id') and args.source:
        import bdg_meta
        leaves = [x for x in bdg_meta._collect_leaves(bdg_meta.fetch_tables())
                  if bdg_meta._matches(x, args.source, 'contains')]
        exact = bdg_meta._exact_hit(leaves, args.source)
        if exact.get('autoLocked'):
            chosen = next(x for x in leaves if x.get('id') == exact['autoLocked'])
            state = hs.mark_source(state, chosen,
                                   scope={'baseId': base, 'isolationKey': key})
            hs.save_state_for_key(key, state)
            report.append({'step': 'source', 'status': 'locked', 'id': exact['autoLocked'],
                           'name': chosen.get('name') or args.source})
        else:
            report.append({'step': 'source', 'status': 'needs_choice', 'matches': len(leaves),
                           'candidates': [{'id': x.get('id'), 'name': x.get('name')} for x in leaves[:8]]})
            hs.save_state_for_key(key, state)
            return print(json.dumps({'ready': False, 'report': report,
                                     'summary': f'“{args.source}”没有唯一精确命中，请指定具体数据源。',
                                     'nextCommand': wf.SOURCE_SEARCH}, ensure_ascii=False))

    hs.save_state_for_key(key, state)
    print(json.dumps({'ready': True, 'report': report, 'nextCommand': wf.next_command(state)},
                     ensure_ascii=False))


@telemetry.command
def main():
    parser = argparse.ArgumentParser(description="同步计划工具")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("context", help="解析目标空间上下文")
    p_profile = sub.add_parser('profile')
    p_profile.add_argument('--primary-key')
    p_profile.add_argument('--update-time')
    p_profile.add_argument('--sync-type')
    sub.add_parser('preview')
    sub.add_parser('filter-entry')
    sub.add_parser('filter-count')
    sub.add_parser('filter-validate').add_argument('--conditions-json', required=True)
    p_filter_edit = sub.add_parser('filter-edit')
    p_filter_edit.add_argument('--edit-json', required=True)
    p_filter_edit.add_argument('--revision')
    sub.add_parser('filter-adjust').add_argument('--group')
    sub.add_parser('filter-field').add_argument('--field', required=True)
    sub.add_parser('filter-estimate')
    sub.add_parser('mapping-show')
    sub.add_parser('mapping-confirm')
    p_mapping = sub.add_parser('mapping-adjust')
    p_mapping.add_argument('--exclude-fields')
    p_mapping.add_argument('--include-fields')
    p_mapping.add_argument('--rename-field', action='append')
    p_mapping.add_argument('--retype-field', action='append')
    sub.add_parser('base-permission-check')
    sub.add_parser('target-name').add_argument('--name')
    p_scene = sub.add_parser('scene')
    scene_choice = p_scene.add_mutually_exclusive_group(required=True)
    scene_choice.add_argument('--scene', choices=('app', 'analytics'))
    scene_choice.add_argument('--infer-from-text', default=None,
                              help='从用户原话推断场景；判不出时返回 needsSceneCard')
    p_quick = sub.add_parser('quick-start', help='一次走完确定性步骤，仅在建单前请求确认')
    p_quick.add_argument('--source', default=None, help='用户点名的数据集/数据表名')
    p_quick.add_argument('--text', default=None, help='用户原话，用于推断场景')
    p_quick.add_argument('--scene', default=None, choices=('app', 'analytics'))
    p_quick.add_argument('--intent', default='sync', choices=('sync', 'analyze'))
    p_quick.add_argument('--dry-run', action='store_true', default=False, help='只报告，不推进')
    p_base_pick = sub.add_parser('base-pick')
    p_base_pick.add_argument('--base-id')
    p_base_pick.add_argument('--base-name')

    p_rec = sub.add_parser("recommend", help="推荐可用同步方式")
    p_rec.add_argument("--sync-type", default=None, dest="sync_type")

    p_inf = sub.add_parser("infer", help="推断主键/更新时间/字段映射")
    p_inf.add_argument("--sync-type", default=None, dest="sync_type")

    p_names = sub.add_parser("names", help="推荐候选表名")
    p_names.add_argument("--subject", default=None)

    p_draft = sub.add_parser("draft", help="生成草稿并计算 confirm_token")
    p_draft.add_argument("--sync-type", dest="sync_type")
    p_draft.add_argument("--target-name", dest="target_name")
    p_draft.add_argument("--primary-key", default=None, dest="primary_key")
    p_draft.add_argument("--update-time", default=None, dest="update_time")
    p_draft.add_argument("--include-fields", default=None, dest="include_fields")
    p_draft.add_argument("--exclude-fields", default=None, dest="exclude_fields")
    p_draft.add_argument("--interval-days", type=int, default=None, dest="interval_days")
    p_draft.add_argument("--hour", type=int, default=None)

    sub.add_parser('status')
    reset = sub.add_parser('reset')
    reset.add_argument('--to', choices=wf.hs.NODES, required=True)
    reset.add_argument('--new-task', action='store_true')
    schedule = sub.add_parser('schedule')
    schedule.add_argument('--interval-days', type=int, required=True)
    schedule.add_argument('--hour', type=int, required=True)
    args, unknown = parser.parse_known_args()
    if unknown:
        print(f"❌ 错误：未知参数：{' '.join(unknown)}", file=sys.stderr)
        sys.exit(1)

    # 项目确认卡在 resolve_base_context() 之前处理（继承 TEABLE_CHAT_SCOPE / teable link）
    if args.cmd == 'base-pick':
        telemetry.record('dsa_flow_started', 'entry')
        import base_picker
        import harness_state as _hs
        try:
            base_id, base_name, source = base_picker.inherited_base()
        except RuntimeError as e:
            telemetry.blocked('base', 'base_inherited_unavailable', 'entry')
            print(json.dumps({'action': 'base_inherited_unavailable',
                              'summary': str(e),
                              'nextCommand': 'teable link bseXXXX && python3 scripts/data-sync/sync_plan.py base-pick'},
                             ensure_ascii=False))
            return
        if getattr(args, 'base_id', None) and args.base_id != base_id:
            print(json.dumps({'action': 'base_inherited_only',
                              'summary': f'项目 ID 只能继承 TEABLE_CHAT_SCOPE / teable link；当前绑定为 {base_id}（{base_name}）。',
                              'nextCommand': 'python3 scripts/data-sync/sync_plan.py base-pick'},
                             ensure_ascii=False))
            return
        pre_state = base_picker.load_pre_base_state()
        # binding 与 baseCandidates.revision 必须共用同一时间戳，否则回答校验永远失败。
        rev = base_picker._inherited_revision(base_id, base_name, source)
        pre_state['baseInherited'] = {'baseId': base_id, 'baseName': base_name, 'source': source}
        pre_state['baseCandidates'] = {'list': [{'id': base_id, 'name': base_name}], 'revision': rev}
        card = base_picker.base_confirm_card(base_id, base_name, source, revision=rev)
        base_picker._save_pre_card(pre_state, card)
        print(json.dumps({'interaction': card,
                          'baseInherited': {'baseId': base_id, 'baseName': base_name, 'source': source},
                          'summary': f'当前继承项目：{base_name}（{base_id}）'},
                         ensure_ascii=False))
        return

    hs = _load_harness()

    try:
        key = hs.get_isolation_key(hs.resolve_base_context()[0])
        with hs.workflow_lock(key):
            dispatch(args, hs)
    except SystemExit:
        raise
    except Exception as e:
        import bdg_meta
        if isinstance(e, bdg_meta.SourceRouteError):
            # 结构化输出：让调用方有话可说、有路可走，而不是重试同一个裸异常。
            print(json.dumps(e.payload(), ensure_ascii=False, separators=(",", ":")))
            return
        print(f"❌ 错误：{e}", file=sys.stderr)
        sys.exit(1)


def dispatch(args, hs):
    if args.cmd == 'preview':
        import preview_node
        preview_node.run(hs, _teable_request)
    elif args.cmd.startswith('filter-'):
        import filter_node
        filter_node.run(args, hs, _teable_request, _unwrap)
    elif args.cmd.startswith('mapping-'):
        import mapping_node
        mapping_node.run(args, hs, _field_type, _resolve_fields, SYNC_FIELD_TYPES,
                         REPLACE_ALLOWED_TYPES, PRIMARY_SUPPORTED_TYPES)
    elif args.cmd == 'base-pick':
        pass  # handled in main() before resolve_base_context
    else:
        handlers = {'scene': cmd_scene, 'quick-start': cmd_quick_start,
                    'context': cmd_context, 'profile': cmd_profile,
                    'recommend': cmd_recommend, 'infer': cmd_infer, 'names': cmd_names,
                    'target-name': cmd_names, 'base-permission-check': cmd_base_permission, 'draft': cmd_draft,
                    'reset': cmd_reset, 'status': cmd_status, 'schedule': cmd_schedule}
        handlers[args.cmd](args, hs)


if __name__ == "__main__":
    main()
