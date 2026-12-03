"""APP renaming retains old localization scope and the same-period snapshot gates."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import fetch_qingcheng_process_source as process
import export_conversion_refresh as conversion
from preview_qingcheng_public_pool_process import _matches_channel

PERIOD = '20261204期'


def row(key, primary='APP', secondary='河南', period=PERIOD):
    return {'record_id': key, '记录键': key, '期次': period, '一级渠道': primary,
            '渠道': secondary, '分区日期': '20261201', '分区小时': '14'}


def install_reader(monkeypatch, module, rows, table_id):
    def read(args, **kwargs):
        filtered = json.loads(args[args.index('--filter-json') + 1])
        assert filtered == {'logic': 'or', 'conditions': [
            ['一级渠道', '==', '本地化'], ['一级渠道', '==', 'APP']]}
        offset = int(args[args.index('--offset') + 1])
        page = rows[offset:offset + 2]
        path = Path(args[args.index('--output') + 1])
        path.write_text(''.join(json.dumps(value, ensure_ascii=False) + '\n' for value in page), encoding='utf-8')
        path.with_suffix('.manifest.json').write_text(json.dumps({
            'base_token': module.BASE_TOKEN, 'table_id': table_id, 'rev': 42,
            'records_count': len(page), 'has_more': offset + len(page) < len(rows),
        }), encoding='utf-8')
        return '{}'
    monkeypatch.setattr(module, 'run_lark', read)


def test_process_reads_both_aliases_and_discards_another_period(monkeypatch, tmp_path):
    rows = [row('henan'), row('anhui', secondary='安徽'),
            row('legacy', primary='本地化', secondary='河南私域'),
            row('other_period', period='20261127期')]
    install_reader(monkeypatch, process, rows, process.TABLE_ID)
    path = tmp_path / 'process.ndjson'
    result = process.fetch('partner_local', PERIOD, path)
    actual = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
    assert {value['记录键'] for value in actual} == {'henan', 'anhui', 'legacy'}
    assert result['records_count'] == 3 and result['rev'] == 42 and result['has_more'] is False
    assert result['snapshot'] == ['20261201', '14']


@pytest.mark.parametrize('fault', ['other_primary', 'mixed_snapshot', 'duplicate_key', 'no_current_period'])
def test_process_still_rejects_unproven_sources(monkeypatch, tmp_path, fault):
    rows = [row('first'), row('second', secondary='安徽')]
    if fault == 'other_primary':
        rows[1]['一级渠道'] = '公海'
    elif fault == 'mixed_snapshot':
        rows[1]['分区小时'] = '13'
    elif fault == 'duplicate_key':
        rows[1]['记录键'] = rows[0]['记录键']
    else:
        for value in rows:
            value['期次'] = '20261127期'
    install_reader(monkeypatch, process, rows, process.TABLE_ID)
    with pytest.raises(ValueError):
        process.fetch('partner_local', PERIOD, tmp_path / 'source.ndjson')


def test_conversion_retains_same_scope_after_the_primary_rename(monkeypatch, tmp_path):
    rows = [row('henan'), row('anhui', secondary='安徽'),
            row('legacy', primary='本地化', secondary='河南私域'),
            row('other_period', period='20261127期')]
    install_reader(monkeypatch, conversion, rows, conversion.TABLE_ID)
    path = tmp_path / 'conversion.ndjson'
    result = conversion.export_conversion('partner_local', PERIOD, path, cache_dir=tmp_path / 'pages')
    assert result['records_count'] == 3 and result['export_records_count'] == 4
    assert result['rev'] == 42 and result['has_more'] is False
    cfg = json.loads((Path(__file__).resolve().parents[1] / 'config/departments/qingcheng/transformation_preview.json').read_text(encoding='utf-8'))
    match = next(value for value in cfg['channels'] if value['id'] == 'partner_local')['match']
    assert all(_matches_channel(value, match) for value in rows[:3])
    assert not _matches_channel(row('outside', primary='公海', secondary='河南'), match)
