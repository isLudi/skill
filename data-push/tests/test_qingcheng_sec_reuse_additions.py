from copy import deepcopy
from datetime import datetime
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import run_qingcheng_sec_process as sec
import fetch_qingcheng_process_source as source_module

NEW={'sec_school_reuse_consultant':'SEC进校复用',
     'sec_one_to_one_reuse_consultant':'SEC一对一复用'}
NOW=datetime(2026,12,4,16,0,tzinfo=ZoneInfo('Asia/Shanghai'))

@pytest.mark.parametrize('report_id,channel',NEW.items())
def test_reviewed_route_uses_precise_secondary_department_and_live_intake(report_id,channel):
    cfg=sec._config();original=deepcopy(cfg)
    entry=next(e for e in cfg['reports'] if e['id']==report_id)
    assert type(entry['scheduled']) is bool
    assert entry['chat_id']=='oc_a8e793c81080ebf5b14dd22bd83a05a1'
    scoped=sec._report_config(entry,cfg)
    assert scoped['source']['sources']['sec_order_reuse']['match']=={'一级渠道':'公海','渠道':channel,'部门':'SEC'}
    assert cfg==original
    request=sec._request(entry)
    assert request['source']['request_id']=='qingcheng/'+report_id
    assert request['report']['minimum']=={'metric':'退前线索','operator':'>=','value':3}
    assert request['report']['process_show_total'] is entry['show_total'] is True
    assert request['reminder']['process_metric']=='好友率'
    assert request['reminder']['tie_handling']=='全部提醒'
    assert request['report']['process_display_order']=='期次、主管、顾问、年级、退前线索、好友率、等待时长、24h首call、沟通率、外呼时长、外呼频次'

def stub_pipeline(monkeypatch,cfg):
    monkeypatch.setattr(sec,'_config',lambda **kwargs:cfg)
    monkeypatch.setattr(sec,'_latest_verified_snapshot',lambda *a:{'snapshot':['20261204','16'],
      'raw_channel_counts':{name:10 for name in ['公域学霸','SEC未加好友','SEC首期掉海',*NEW.values()]}})
    monkeypatch.setattr(sec,'_build_report',lambda *a:{'period':'20261204期'})
    monkeypatch.setattr(sec,'_deliver',lambda *a:{'status':'sent_verified','message_id':'om_test'})

def test_staged_reports_never_read_source_or_receipts_and_preserve_existing_reports(monkeypatch,tmp_path):
    cfg=sec._config()
    for entry in cfg['reports']:
        if entry['id'] in NEW:entry['scheduled']=False
    stub_pipeline(monkeypatch,cfg)
    validate=sec._validate_entry
    def checked(entry):
        assert entry['id'] not in NEW,'A staged report was prepared'
        validate(entry)
    monkeypatch.setattr(sec,'_validate_entry',checked)
    def source(source,period,path,audit,scoped):
        assert scoped['source']['sources'][source]['match'].get('渠道') not in NEW.values()
        return [{}],{'period':period,'rev':42,'snapshot':['20261204','16']}
    monkeypatch.setattr(sec,'_source_rows',source)
    monkeypatch.setattr(sec,'_receipt_status',lambda path:None)
    result=sec._run_base(now=NOW,output=tmp_path)
    for name,value in result['reports'].items():
        assert value['status']==('skipped_schedule_disabled' if name in NEW else 'sent_verified')

@pytest.mark.parametrize('first_fails',[True,False])
def test_enabled_new_reports_prepare_independently_and_one_failure_does_not_stop_the_other(monkeypatch,tmp_path,first_fails):
    cfg=sec._config()
    for entry in cfg['reports']:entry['scheduled']=entry['id'] in NEW
    stub_pipeline(monkeypatch,cfg)
    seen=[]
    def source(source,period,path,audit,scoped):
        match=scoped['source']['sources'][source]['match']
        seen.append(match['渠道'])
        assert match['一级渠道']=='公海' and match['部门']=='SEC'
        if first_fails and match['渠道']=='SEC进校复用':raise ValueError('one report failed')
        return [{}],{'period':period,'rev':42,'snapshot':['20261204','16']}
    monkeypatch.setattr(sec,'_source_rows',source)
    result=sec._run_base(now=NOW,output=tmp_path)
    assert seen==list(NEW.values())
    assert result['reports']['sec_school_reuse_consultant']['status']==('blocked' if first_fails else 'sent_verified')
    assert result['reports']['sec_one_to_one_reuse_consultant']['status']=='sent_verified'

def test_explicit_total_setting_rejects_drift():
    cfg=sec._config();entry=next(e for e in cfg['reports'] if e['id'] in NEW)
    entry['show_total']=False
    with pytest.raises(ValueError,match='total-row'):
        sec._request(entry)

def test_global_sender_and_original_pool_exclusions_are_preserved():
    cfg=sec._config()
    assert cfg['source']['snapshot_policy']=='latest_complete_current_period'
    pool=next(e for e in cfg['reports'] if e['id']=='sec_order_reuse_consultant')
    assert pool['secondary_channel'] is None
    assert pool['excluded_secondary_channels']==['顾问未加好友','0元信息流','SEC进校复用','SEC一对一复用']
    assert set(sec.SEC_BAR_FIELDS)=={'好友率','24h首call','外呼时长','外呼频次'}

@pytest.mark.parametrize('channel',NEW.values())
def test_source_fetch_and_send_revision_probe_accept_only_the_reviewed_secondary(monkeypatch,tmp_path,channel):
    calls=[]
    def read(args,**kwargs):
        calls.append(json.loads(args[args.index('--filter-json')+1])['conditions'])
        path=Path(args[args.index('--output')+1])
        row={'record_id':'rec-new','记录键':'key-new','期次':'20261204期','一级渠道':'公海','渠道':channel,
             '部门':'SEC','分区日期':'20261204','分区小时':'16'}
        path.write_text(json.dumps(row)+'\n',encoding='utf-8')
        path.with_suffix('.manifest.json').write_text(json.dumps({'base_token':source_module.BASE_TOKEN,
          'table_id':source_module.TABLE_ID,'records_count':1,'has_more':False,'rev':42}),encoding='utf-8')
    monkeypatch.setattr(source_module,'run_lark',read)
    assert source_module.fetch('sec_order_reuse','20261204期',tmp_path/'source.ndjson',secondary_channel=channel)['records_count']==1
    assert source_module.probe_revision('sec_order_reuse','20261204期',tmp_path/'probe.ndjson',secondary_channel=channel)==42
    assert len(calls)==2
    assert all(['一级渠道','==','公海'] in c and ['渠道','==',channel] in c and ['期次','==','20261204期'] in c for c in calls)

def test_unregistered_secondary_remains_rejected_before_network(monkeypatch,tmp_path):
    monkeypatch.setattr(source_module,'run_lark',lambda *a,**k:pytest.fail('Unreviewed network request'))
    with pytest.raises(ValueError,match='Unreviewed'):
        source_module.fetch('sec_order_reuse','20261204期',tmp_path/'bad.ndjson',secondary_channel='未登记SEC渠道')

def test_explicit_preview_does_not_upload_or_send_if_native_mentions_were_not_verified(monkeypatch,tmp_path):
    monkeypatch.setattr(sec,'probe_revision',lambda *a,**k:42)
    monkeypatch.setattr(sec,'_members',lambda *a:set())
    monkeypatch.setattr(sec,'_resolve',lambda *a,**k:({}, {}, {'advisor'}))
    monkeypatch.setattr(sec,'upload_image',lambda *a:pytest.fail('Image upload preceded mention verification'))
    entry={'id':'sec_school_reuse_consultant','source':'sec_order_reuse','secondary_channel':'SEC进校复用','chat_id':'oc_preview'}
    with pytest.raises(ValueError,match='verified native mentions'):
        sec._deliver(entry,{'period':'20261204期'},{'rev':42},{'sender':{'open_id':'ou_bot'}},tmp_path,NOW,
                     require_native_mentions=True)
