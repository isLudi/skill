"""Read and attest the 47-field Base revision for the two B-station reports."""
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
import re
from types import SimpleNamespace

from ...common.base import _fetch_view_records
from ...core import catalog
from ...integrations.push_platform import shared_base_snapshot
from . import grade_bundle_source as bundle
from . import immediate, raw_source_audit, reporting, scheduler
from .channels.grade_compact import TZ, business_period

METRICS = {
    '5min外呼': ('first_call_in_5min', '5min外呼线索数'),
    '6h外呼': ('first_call_in_6h', '6h外呼线索数'),
}


def read_clean_manifest(evidence, table_id):
    directory = Path(evidence['artifact_dir']).resolve()
    info = scheduler.read_json(directory / 'execution.json')
    stage, = info['stages']
    log_path = (directory / stage['log_file']).resolve()
    if (not log_path.is_relative_to(directory) or info['execution']['id'] != evidence['execution_id']
            or stage['log_sha256'] != evidence['log_sha256']):
        raise ValueError('B站外呼清单与已核验market2lark执行不一致')
    log_bytes = log_path.read_bytes()
    if hashlib.sha256(log_bytes).hexdigest() != evidence['log_sha256']:
        raise ValueError('B站外呼清单的stage日志Hash不符')
    log = log_bytes.decode('utf-8')
    matches = re.findall(r'^外呼字段双期全量清单：(\{[^\r\n]+\})\s*$', log, re.M)
    if len(matches) != 1 or f'目标多维表格校验通过：table_id={table_id}' not in log:
        raise ValueError('market2lark未提供目标Base的完整外呼清单')
    manifest = json.loads(matches[0])
    if (manifest['schema_version'], manifest['field_count'], manifest['row_count'], set(manifest['periods'])) != (
            'market2lark-two-period-audit-v2', 47, evidence['total'], set(evidence['periods'])):
        raise ValueError('market2lark外呼清单字段数、总行数或两期期次不符')
    return manifest


def read(definition, target, directory, slot, *, expected_execution=None):
    if expected_execution is None:
        rows, proof = bundle.read(definition, target, directory, slot)
        selected = [row for row in rows if (row['期次'], row['渠道'], row['年级']) ==
                    (proof['period'], 'B站信息流-亚飞', '初三')]
        return selected, proof
    # Explicit execution-bound trial only.
    at = datetime.now(TZ)
    cfg = bundle.schedule_config(definition, target)
    cfg["upstream"] = catalog.market_lead_binding(definition)
    upstream_slot = bundle.source_slot(at, slot)
    evidence = scheduler.upstream_ready(cfg, upstream_slot)
    if expected_execution is not None and evidence['execution_id'] != expected_execution:
        raise ValueError('当前成功执行与本次审核的自然批次不符')
    publication = immediate.verify_publication(cfg)
    period = business_period(at)
    manifest = read_clean_manifest(evidence, cfg['raw_table_id'])
    if period not in manifest['periods']:
        raise ValueError('B站本期未纳入已写入的两期数据')
    contract = scheduler.read_json(catalog.CONFIG_ROOT / definition['source']['field_contract'])
    contract['field_mapping'].update(dict(METRICS.values()))
    contract['numeric_fields'] = sorted(set(contract['numeric_fields']) | {alias for alias, _ in METRICS.values()})
    coords = {'base_token': definition['source']['base_token'], 'table_id': cfg['raw_table_id'], 'view_id': ''}
    fields = list(contract['field_mapping'].values())

    def validate(rows, audit):
        actual = raw_source_audit.audit(rows, contract)
        actual['schema_version'] = manifest['schema_version']
        if (audit.get('has_more') is not False or type(audit.get('rev')) is not int or actual != manifest
                or any(row.get(field) is None for row in rows for _, field in METRICS.values())):
            raise ValueError('Base 47字段全量读回与market2lark外呼清单不符')

    def load_snapshot():
        audit = {}
        rows = _fetch_view_records(coords, SimpleNamespace(base_as='user', timeout=60, max_pages=50), fields,
                                   temp_prefix='.market-bstation-grade9-', audit=audit)
        validate(rows, audit)
        return rows, audit

    rows, audit = shared_base_snapshot(
        {'domain': 'market_consultant', 'coords': coords, 'identity': 'user', 'fields': fields},
        {'execution_id': evidence['execution_id'], 'audit': manifest,
         'binding': bundle.fingerprint(cfg['upstream']), 'contract': bundle.fingerprint(contract)}, load_snapshot)
    validate(rows, audit)
    snapshot = [evidence['dt'], evidence['hour']]
    assert_fresh(period, snapshot, at, definition['source']['max_snapshot_age_hours'])
    proof = {'period': period, 'source_slot': upstream_slot.isoformat(), 'evidence': evidence,
             'read_audit': audit, 'snapshot': snapshot, 'publication': publication,
             'upstream_binding_sha256': bundle.fingerprint(cfg['upstream']), 'audit_field_count': 47}
    bundle.save(Path(directory) / 'source-receipt.json', proof)
    selected = [row for row in rows if (row['期次'], row['渠道'], row['年级']) == (period, 'B站信息流-亚飞', '初三')]
    return selected, proof


def assert_fresh(period, snapshot, at, max_age_hours):
    observed = datetime.strptime(str(snapshot[0]) + f'{int(snapshot[1]):02d}', '%Y%m%d%H').replace(tzinfo=TZ)
    if business_period(at) != period or not timedelta(0) <= at - observed <= timedelta(hours=max_age_hours):
        raise ValueError('B站期次或快照时效已变化')


def verify_trial_source(context, expected_execution):
    definition, target = context['definition'], context['target']
    cfg = bundle.schedule_config(definition, target)
    cfg["upstream"] = catalog.market_lead_binding(definition)
    proof = context['source']
    if (proof['audit_field_count'] != 47 or proof['upstream_binding_sha256'] != bundle.fingerprint(cfg['upstream'])
            or proof['evidence']['execution_id'] != expected_execution):
        raise ValueError('B站试发绑定或源批次发生变化')
    assert_fresh(context['period'], context['snapshot'], datetime.now(TZ), definition['source']['max_snapshot_age_hours'])
    latest = scheduler.upstream_ready(cfg, datetime.fromisoformat(proof['source_slot']))
    if latest['execution_id'] != expected_execution:
        raise ValueError('新执行已替换本次试发的Base批次')
    reporting.assert_current_revision({'coords': {'base_token': definition['source']['base_token']},
        'raw_table_id': cfg['raw_table_id'], 'raw_read_audit': proof['read_audit']}, cfg)
