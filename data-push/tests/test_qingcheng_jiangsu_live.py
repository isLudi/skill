from datetime import datetime
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import fetch_qingcheng_process_source as source
import run_qingcheng_partner_process as partner
import run_qingcheng_transformation as transformation
import send_qingcheng_transformation as sender
import preview_qingcheng_partner_process as preview

JIANGSU='partner_jiangsu_live'
SHANDONG='partner_shandong_live'
PERIOD='20261204期'
CHAT='oc_c1d219ed6cdf0ba46de1215bf3ee6c8c'


def test_local_preview_skips_paused_channel_before_data_or_request_read(tmp_path, monkeypatch):
    operator=tmp_path/'operator.ndjson'
    operator.write_text('',encoding='utf-8')
    operator.with_suffix('.manifest.json').write_text(json.dumps({'has_more':False,'records_count':0}),encoding='utf-8')
    source_path=tmp_path/'empty.ndjson'
    source_path.with_suffix('.manifest.json').write_text(json.dumps({'period':PERIOD}),encoding='utf-8')
    cfg=partner._config()
    cfg['channels']=[next(e for e in cfg['channels'] if e['id']==SHANDONG)]
    monkeypatch.setattr(preview,'_config',lambda _:cfg)
    monkeypatch.setattr(preview,'_request',lambda *a:pytest.fail('Paused channel request was read'))
    result=preview.build({SHANDONG:source_path},operator,tmp_path/'preview')
    assert result['reports']==[{'id':SHANDONG,'status':'skipped_schedule_disabled'}]


def row():
    return {'record_id':'j1','记录键':'j1','期次':PERIOD,'一级渠道':'付费','渠道':'江苏直播间',
            '分区日期':'20261130','分区小时':'03'}


def test_jiangsu_is_a_new_route_with_separate_group_and_receipt_key():
    cfg=partner._config()
    jiangsu=next(x for x in cfg['channels'] if x['id']==JIANGSU)
    shandong=next(x for x in cfg['channels'] if x['id']==SHANDONG)
    assert jiangsu['target_chat_id']==CHAT!=shandong['target_chat_id']
    assert transformation._config_chat_id(JIANGSU,'consultant')==CHAT
    slot=datetime(2026,12,1,13,50,tzinfo=ZoneInfo('Asia/Shanghai'))
    assert partner._key(jiangsu,PERIOD,slot)!=partner._key(shandong,PERIOD,slot)
    assert jiangsu['show_total'] is True
    assert transformation._channel_levels(JIANGSU,'dept')==()


def test_source_read_and_revision_probe_both_bind_the_exact_secondary_channel(monkeypatch,tmp_path):
    calls=[]
    def read(args,**kwargs):
        spec=json.loads(args[args.index('--filter-json')+1])
        calls.append(spec['conditions'])
        path=Path(args[args.index('--output')+1])
        path.write_text(json.dumps(row(),ensure_ascii=False)+'\n',encoding='utf-8')
        path.with_suffix('.manifest.json').write_text(json.dumps({'base_token':source.BASE_TOKEN,'table_id':source.TABLE_ID,
            'records_count':1,'has_more':False,'rev':10}),encoding='utf-8')
    monkeypatch.setattr(source,'run_lark',read)
    assert source.fetch(JIANGSU,PERIOD,tmp_path/'data.ndjson')['records_count']==1
    assert source.probe_revision(JIANGSU,PERIOD,tmp_path/'probe.ndjson')==10
    assert all(['一级渠道','==','付费'] in x and ['渠道','==','江苏直播间'] in x and ['期次','==',PERIOD] in x for x in calls)


def test_another_livestream_is_rejected_even_if_the_server_returns_it(monkeypatch,tmp_path):
    def read(args,**kwargs):
        path=Path(args[args.index('--output')+1]);data=row();data['渠道']='山东直播间'
        path.write_text(json.dumps(data)+'\n',encoding='utf-8')
        path.with_suffix('.manifest.json').write_text(json.dumps({'base_token':source.BASE_TOKEN,'table_id':source.TABLE_ID,
            'records_count':1,'has_more':False,'rev':10}),encoding='utf-8')
    monkeypatch.setattr(source,'run_lark',read)
    with pytest.raises(ValueError,match='secondary channel'):
        source.fetch(JIANGSU,PERIOD,tmp_path/'data.ndjson')


def test_shandong_is_paused_across_all_periods_and_jiangsu_stays_active():
    cfg=partner._config();sd=next(x for x in cfg['channels'] if x['id']==SHANDONG);js=next(x for x in cfg['channels'] if x['id']==JIANGSU)
    assert sd['scheduled'] is False and 'excluded_periods' not in sd
    assert js.get('scheduled',True) is True
    batch=transformation._batch()
    assert next(e for e in batch['channels'] if e['id']==SHANDONG)['scheduled'] is False
    assert next(e for e in batch['channels'] if e['id']==JIANGSU)['scheduled'] is True


@pytest.mark.parametrize('jiangsu_fails',[False,True])
def test_process_pause_precedes_source_reads_and_failure_is_channel_local(monkeypatch,tmp_path,jiangsu_fails):
    cfg=partner._config();entries={e['id']:e for e in cfg['channels']}
    cfg['channels']=[entries[x] for x in [JIANGSU,SHANDONG,'partner_local','supervisor_local']]
    monkeypatch.setattr(partner,'_config',lambda **kwargs:cfg)
    monkeypatch.setattr(partner.sources, "process_audit",lambda *a:{'raw_channel_counts':{'江苏直播间':1,'山东直播间':0,'河南APP':1}})
    reads=[]
    def fetch(key,*args):
        assert key!=SHANDONG
        reads.append(key)
        if key==JIANGSU and jiangsu_fails:raise ValueError('one channel failed')
        return [row()],{'rev':10,'snapshot':['20261130','03']}
    monkeypatch.setattr(partner,'_source',fetch)
    monkeypatch.setattr(partner,'_build',lambda *a:{'prepared':True})
    monkeypatch.setattr(partner,'_deliver',lambda *a:{'status':'sent_verified'})
    batch=partner._run_base(now=datetime(2026,12,1,13,50,tzinfo=ZoneInfo('Asia/Shanghai')),output=tmp_path)
    assert batch['channels'][SHANDONG]['status']=='skipped_schedule_disabled'
    assert batch['channels'][JIANGSU]['status']==('blocked' if jiangsu_fails else 'sent_verified')
    assert batch['channels']['partner_local']['status']==batch['channels']['supervisor_local']['status']=='sent_verified'
    assert SHANDONG not in reads


@pytest.mark.parametrize('period_date',['20261204','20261211','20270101'])
def test_transformation_pause_does_not_prepare_or_fetch_the_channel(monkeypatch,tmp_path,period_date):
    batch=transformation._batch();batch['channels']=[x for x in batch['channels'] if x['id']==SHANDONG]
    monkeypatch.setattr(transformation,'_batch',lambda:batch)
    monkeypatch.setattr(transformation,'fetch',lambda *a,**k:pytest.fail('excluded source was fetched'))
    result=transformation.run(period_date=period_date,output=tmp_path,audience='standard')
    assert result['channels'][SHANDONG]['groups']['consultant']['status']=='skipped_schedule_disabled'


def test_manual_sender_cannot_bypass_the_channel_pause(monkeypatch,tmp_path):
    (tmp_path/'review.json').write_text(json.dumps({'period':PERIOD}),encoding='utf-8')
    monkeypatch.setattr(sys,'argv',['send_qingcheng_transformation.py','--channel',SHANDONG,'--level','consultant',
        '--review-dir',str(tmp_path),'--idempotency-key','test_period_guard','--send'])
    monkeypatch.setattr(sender,'verify_sender_membership',lambda *a:pytest.fail('guard must precede delivery preparation'))
    with pytest.raises(ValueError,match='paused'):
        sender.main()
