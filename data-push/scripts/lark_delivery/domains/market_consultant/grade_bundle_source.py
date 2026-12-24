"""Pin a shared market period before rendering."""
from datetime import datetime, timedelta
import json
from pathlib import Path
from ...core import catalog
from . import immediate, market_snapshot
from .channels.grade_compact import TZ, business_period
from .window import scheduled_hours


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str)+'\n', encoding='utf-8')


def fingerprint(definition):
    import hashlib
    return hashlib.sha256(json.dumps(definition, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def schedule_config(definition, target):
    if definition.get('adapter') == 'market-volume-v1':
        from .volume_adapter import schedule_config as volume_config
        return volume_config(definition, target)
    from ...common.push_policy import current
    return {**definition['schedule'], 'domain': 'market_consultant', 'channel_id': definition['channel_id'],
        'channel_key': 'market_consultant/'+definition['channel_id'], 'target_id': target['id'],
        'channels': definition['channels'], 'chat_id': target['chat_id'], 'chat_name': target['display_name'],
        'bot_name': definition['sender']['name'], 'bot_open_id': definition['sender']['open_id'],
        'base_as': definition['base_identity'], 'state_dir': definition['state_dir'],
        'raw_table_id': definition['source']['raw_table_id'],
        'upstream': definition.get('upstream', {}) if current() else catalog.market_lead_binding(definition)}


def source_slot(at, slot=None, *, schedule=None):
    if slot is None:
        return immediate.latest_upstream_slot(at)
    schedule = schedule or {"hours": [14, 19], "upstream_hours": {"14": 13, "19": 17}}
    if slot.hour not in scheduled_hours(schedule, slot) or slot.minute or slot.second or slot.microsecond:
        raise ValueError('Bundle scheduled slot must match the configured send hours')
    return slot.replace(hour=schedule["upstream_hours"][str(slot.hour)])


def read(definition, target, directory, slot=None):
    at = slot or datetime.now(TZ)
    if slot is not None:
        source_slot(at, slot, schedule=definition['schedule'])
    following = ((definition['channel_id'] == 'grade9_supervisor_bundle' and at.weekday() >= 4)
                 or (definition['channel_id'] == 'high_school_supervisor_bundle' and at.weekday() >= 5))
    rows, proof = market_snapshot.leads(definition, at, following=following)
    proof['source_slot'] = (slot or at).isoformat()
    save(Path(directory)/'source-receipt.json', proof)
    return rows, proof


def guard(context):
    if context.get('delivery_route'):
        from .high_school_channel_routes import validate_context
        validate_context(context)
    elif context['definition'].get('channel_id')=='high_school_supervisor_bundle':
        routed_ids={c['id'] for c in context['definition']['components'] if c.get('delivery_target')}
        if routed_ids.intersection(context.get('component_ids',[])):
            raise ValueError('This channel must use its registered destination group')
    if context['definition'].get('adapter') == 'market-volume-v1':
        from .volume_adapter import guard as volume_guard
        return volume_guard(context)
    definition = catalog.load_channel('market_consultant/'+context['definition']['channel_id'])
    if fingerprint(definition) != context['definition_sha256']:
        raise ValueError('Bundle configuration changed after preparation')
    at = datetime.now(TZ)
    if context.get('grade9_role') is not None or context.get('grade9_preview_only'):
        from .grade9_daily_prepare import validate_context
        validate_context(context, definition, at)
    if context.get('daily_policy_date') is not None and context['daily_policy_date'] != at.date().isoformat():
        raise ValueError('Daily KOC standards changed at midnight; prepare a fresh card')
    snapshot_at = datetime.strptime(str(context['snapshot'][0])+f"{int(context['snapshot'][1]):02d}",'%Y%m%d%H').replace(tzinfo=TZ)
    if business_period(at) != context['period'] or not timedelta(0) <= at-snapshot_at <= timedelta(hours=7):
        raise ValueError('Bundle calendar or source freshness changed')
