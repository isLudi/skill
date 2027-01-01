"""Render the reviewed B-station grade-nine supervisor and advisor images."""
from decimal import Decimal
import hashlib
from pathlib import Path

from . import bstation_grade9_source as source
from . import grade_bundle_compact as compact
from . import grade_bundle_source as bundle
from . import supervisor_report as supervisor
from . import supervisor_video49_report as advisor
from . import supervisor_yafei_advisor_report as advisor_fields
from .workflow import merge_duplicate_lead_ids

PROTOCOL = 'market-bstation-grade9-v1'


def add_outbound_rates(report):
    for block in report['blocks']:
        totals = dict.fromkeys(source.METRICS, Decimal(0))
        post_total = Decimal(0)
        for row in block['rows']:
            post = Decimal(row['sums']['退后线索'])
            post_total += post
            for metric, (_, field) in source.METRICS.items():
                numerator = Decimal(row['sums'][field])
                totals[metric] += numerator
                row['fields'][metric] = supervisor._rate(numerator, post)
        for metric, numerator in totals.items():
            block['total']['fields'][metric] = supervisor._rate(numerator, post_total)


def aggregate(component, section, rows, period):
    if component['grain'] == '主管':
        scope = {'match_mode': 'any_exact', 'values': component['source_values']}
        supervisor.validate_scope(rows, component['label'], period, source_channel=scope)
        projection, calculator = supervisor.projection, supervisor.build_report
    else:
        advisor.validate_scope(rows, component['label'], period, source_channel=component['source_values'][0])
        projection, calculator = advisor_fields.projection, advisor.build_report
    field_names = list(rows[0])
    _, counters = projection(field_names, section)
    if section == 'process':
        _, financial = projection(field_names, 'result')
        counters = tuple(dict.fromkeys((*counters, *financial, *(field for _, field in source.METRICS.values()))))
        for row in rows:
            short, long = (Decimal(str(row[field])) for _, field in source.METRICS.values())
            post = Decimal(str(row['退后线索']))
            if short != short.to_integral_value() or long != long.to_integral_value() or not 0 <= short <= long <= post:
                raise ValueError('B站首呼分子不符合5min≤6h≤退后线索')
    result = calculator(rows, counters, period, section, min_post_leads=component['minimum_post_leads'],
                        included_grades=component['grades'])
    result['show_totals'] = component['show_totals']
    if section == 'process':
        add_outbound_rates(result)
        for block in result['blocks']:
            block['reminders']['process'] = []
    return result


def prepare(definition, target, section, rows, proof, directory, weekday):
    if not definition['report']['weekdays'].get(section):
        raise ValueError('B-station report section is disabled for this target')
    component = {**definition['components'][0], 'show_totals': definition['report']['show_totals'][section]}
    period = proof['period']
    raw_count = len(rows)
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    scope_audit, outcomes, artifacts = {}, {}, []
    if rows:
        selected = merge_duplicate_lead_ids(rows, scope_audit)
        report = aggregate(component, section, selected, period)
        if report['blocks']:
            _, artifacts, checks = compact.render([{'component': component, 'report': report}], section, period,
                                                    target['display_name'], directory, outcomes)
            for artifact in artifacts:
                for reminder in artifact['reminders']:
                    reminder['metric'] = '截面单效'
                artifact['sha256'] = hashlib.sha256(Path(artifact['path']).read_bytes()).hexdigest()
            bundle.save(directory / 'image-audit.json', {'checks': checks, 'report': report, 'dedup': scope_audit})
    label = '过程' if section == 'process' else '转化'
    status = 'prepared' if artifacts else 'skipped_no_eligible_rows' if raw_count else 'skipped_no_source_rows'
    outcomes.setdefault(component['id'], {'status': status, 'channel': component['label'], 'raw_count': raw_count})
    context = {'definition': definition, 'definition_sha256': bundle.fingerprint(definition), 'target': target,
               'source': proof, 'snapshot': proof['snapshot'], 'period': period, 'section': section,
               'directory': str(directory), 'artifact_protocol': PROTOCOL, 'message_type': 'post',
               'grade9_weekday': weekday, 'message_title': f'🔥【{period}】{component["label"]}{label}数据播报',
               'component_ids': [component['id']] if artifacts else [], 'artifacts': artifacts,
               'outcomes': outcomes, 'skip_delivery': not artifacts}
    bundle.save(directory / 'context.json', context)
    return context
