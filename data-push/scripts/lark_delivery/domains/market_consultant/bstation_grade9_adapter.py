"""Independent 14:00/19:00 delivery with explicit weekday lists for B-station."""
from datetime import datetime
import json
from pathlib import Path

from . import bstation_grade9_report as report
from . import bstation_grade9_source as source
from . import grade9_daily_post as preview_post
from . import grade_bundle_delivery as delivery
from . import grade_bundle_source as bundle
from . import grade_bundle_model as model
from .channels.grade_compact import TZ, business_period
from .delivery_ledger import record_outcome

ROUTES = {
    'bstation_grade9_supervisor': ('主管', 'oc_3be9b914593ba873276cc5aa0a5007fc', 'reczz28jmAMjsfQH',
                                   'Codex-Lark-Market-Bstation-Grade9-Supervisor-Push'),
    'bstation_grade9_advisor': ('顾问', 'oc_3c652da1589558f0b0585d2bdb2f8cb9', 'reczz28joQ7uS0tp',
                                'Codex-Lark-Market-Bstation-Grade9-Advisor-Push'),
}
CALENDARS = {
    'bstation_grade9_supervisor': {'process': list(range(7)), 'result': []},
    'bstation_grade9_advisor': {'process': [0, 1, 2, 3], 'result': [2, 3, 4, 5, 6]},
}
CLEAN = {'sent_verified', 'skipped_no_source_rows', 'skipped_no_eligible_rows', 'prepared'}


def validate_definition(definition):
    channel_id = definition['channel_id']
    if channel_id not in ROUTES or definition['adapter'] != report.PROTOCOL:
        raise ValueError('Unknown B-station task')
    grain, chat_id, record_id, task_name = ROUTES[channel_id]
    target, = definition['targets']
    component, = definition['components']
    if (definition['domain'], definition['channel'], definition['channels'], target['chat_id'],
            definition['operator_record_id'], component['id'], component['grain'], component['source_values'],
            component['grades'], component['minimum_post_leads'], component['match']) != (
            'market_consultant', 'B站' + grain, ['B站' + grain], chat_id, record_id, channel_id, grain,
            ['B站信息流-亚飞'], ['初三'], 5, 'any_exact'):
        raise ValueError('B-station channel, grain, target or intake scope changed')
    settings = definition['report']
    conversion = bool(CALENDARS[channel_id]['result'])
    reminders = {'process': '不提醒', 'result': '截面单效最低值' if conversion else '不适用',
                 'ties': '全部提醒' if conversion else '不提醒'}
    if (settings['weekdays'] != CALENDARS[channel_id]
            or settings['show_totals'] != {'process': True, 'result': conversion}
            or settings['reminder'] != reminders or settings['column_order'] != component['column_order']):
        raise ValueError('B-station calendar, total or reminder rule differs from reviewed draft')
    if not conversion and (definition['source']['reminder_rule'] != 'none'
                           or component['column_order']['result']
                           or component['column_order']['process'][-2:] != ['当期单效', '截面单效']):
        raise ValueError('B-station supervisor requires a single process report with both efficiency metrics')
    job = definition['schedule']
    if (job['kind'], job['hours'], job['prepare_minute'], job['send_minute'], job['deadline_minute'], job['retry_minutes'],
            job['timezone'], job['upstream_hours'], job['windows_task_name']) != (
            'grade_bundle_twice_daily', [14, 19], 0, 0, 50, 2, 'Asia/Shanghai', {'14': 13, '19': 17}, task_name):
        raise ValueError('B-station scheduled slot or task name differs')
    if (definition['source']['raw_table_id'] != 'tbljWRvaqKTdrCx4'
            or definition['source']['base_token'] != 'PmpybDuXGaudYost6I3cTwChn3d'
            or definition['sender'] != {'identity': 'bot', 'name': '管家', 'open_id': 'ou_f3907e865135732c15a1dfce27828411'}
            or definition['upstream'] != {'task_key': 'market_consultant.leads'}):
        raise ValueError('B-station source or sender differs')
    for section, days in settings['weekdays'].items():
        if not days:
            continue
        columns = component['column_order'][section]
        if len(set(columns)) != len(columns) or (grain == '顾问' and '顾问' not in columns):
            raise ValueError('B-station column order is invalid')
        if section == 'process' and not {'5min外呼', '6h外呼', '5min'} <= set(columns):
            raise ValueError('B-station process columns must include both first-call rates and long-call rate')
        model.columns(component, section)
    return definition


schedule_config = bundle.schedule_config


def sections_for(definition, weekday):
    return [section for section, weekdays in definition['report']['weekdays'].items() if weekday in weekdays]


def section_token(token, section, period):
    return f'{token}|bstation|{section}|{period}'


def prepare(definition, target, *, state_dir=None, report_type='auto', slot=None, period=None, **_unused):
    validate_definition(definition)
    if target not in definition['targets']:
        raise ValueError('Unregistered B-station preview target')
    at = slot or datetime.now(TZ)
    active = sections_for(definition, at.weekday())
    configured = [section for section, days in definition['report']['weekdays'].items() if days]
    if report_type in {'auto', 'both'}:
        sections = active if report_type == 'auto' else configured
    elif report_type in configured:
        sections = [report_type]
    else:
        raise ValueError('B-station report section is not configured for this target')
    if period is not None and period != business_period(at):
        raise ValueError('B-station preview requires the verified current period')
    directory = Path(state_dir or definition['state_dir'])
    rows, proof = source.read(definition, target, directory, slot)
    contexts = [report.prepare(definition, target, section, rows, proof, directory / section, at.weekday())
                for section in sections]
    return {'period': proof['period'], 'parts': contexts, 'skip_delivery': all(c['skip_delivery'] for c in contexts)}


def _write_one(context):
    return preview_post.write_preview({**context, 'grade9_role': 'current_' + context['section']})


def write_preview(context):
    return {part['section']: _write_one(part)['html'] for part in context['parts']}


def dry_run(context):
    for part in context['parts']:
        if part['artifacts']:
            bundle.guard(part)
            people = delivery.resolve_people(part)
            payload = delivery.native_post(part, ['LOCAL_IMAGE'] * len(part['artifacts']), people)
            delivery.api(['im', '+messages-send', '--chat-id', part['target']['chat_id'], '--msg-type', 'post',
                          '--content', json.dumps(payload, ensure_ascii=True), '--as', 'bot', '--format', 'json', '--dry-run'])


def round_once(definition, target, db, state, slot, token, time_guard, preflight, log):
    delivery.init(db)
    validate_definition(definition)
    at = slot or datetime.now(TZ)
    period = business_period(at)
    prepared_source = None
    outcomes, contexts = {}, []
    for section in sections_for(definition, at.weekday()):
        child_token = section_token(token, section, period)
        try:
            time_guard()
            prior = db.execute('SELECT * FROM bundle_messages WHERE slot=?', (child_token,)).fetchone()
            if prior and not preflight:
                outcome = delivery.send_staged(db, prior, time_guard)
                contexts.append(prior[4])
            else:
                directory = state / section / ('prepare-' + datetime.now(TZ).strftime('%Y%m%d-%H%M%S-%f'))
                if prepared_source is None:
                    try:
                        prepared_source = source.read(definition, target, directory, slot)
                    except Exception as exc:
                        prepared_source = exc
                if isinstance(prepared_source, Exception):
                    raise prepared_source
                context = report.prepare(definition, target, section, *prepared_source, directory, at.weekday())
                _write_one(context)
                contexts.append(str(directory / 'context.json'))
                outcome = next(iter(context['outcomes'].values()))
                if context['artifacts'] and not preflight:
                    outcome = delivery.stage_and_send(db, context, child_token, time_guard)
        except Exception as exc:
            outcome = {'status': 'blocked_prepare_or_delivery', 'reason': type(exc).__name__ + ': ' + str(exc)[:300]}
        log.outcome(section, outcome['status'], outcome.get('reason', ''), message_id=outcome.get('message_id'))
        record_outcome(db, datetime.now(TZ).isoformat(), at, section, outcome['status'], outcome.get('reason', ''))
        outcomes[section] = outcome
    return {'outcomes': outcomes, 'context_path': contexts[0] if contexts else None, 'context_paths': contexts,
            'preflight': preflight,
            'status': 'complete' if all(item['status'] in CLEAN for item in outcomes.values()) else 'needs_attention'}


def schedule(definition, target, *, preflight=False):
    from .grade_bundle_runner import run
    return run(definition, target, preflight=preflight)


def send_now(definition, target, request_id, *, preflight=False):
    from .grade_bundle_runner import run
    return run(definition, target, request_id=request_id, preflight=preflight)
