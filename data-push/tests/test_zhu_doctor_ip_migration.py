"""The replacement merges only approved aliases and preserves channel isolation."""
from collections import Counter
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import sys

import pytest

SKILL=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(SKILL/'scripts'))
from lark_delivery.domains.market_consultant import chenruichun_daily_adapter as adapter
from lark_delivery.domains.market_consultant import supervisor_video49_report as report


def definition():
    return json.loads((SKILL/'config/departments/market_consultant/supervisor_chenruichun.json').read_text(encoding='utf-8'))


def rows_for(channel,count,advisor,start):
    _,counters=report.projection([*report.DIMENSIONS,*report.COMMON,*report.PROCESS,*report.RESULT_REPORT],'both')
    rows=[]
    for i in range(count):
        row=dict.fromkeys(counters,0)
        row.update({'lead_id':str(start+i),'期次':'20261204期','渠道':channel,'经理':'负责人甲',
                    '主管':'主管甲','顾问':advisor,'年级':'高一','分区日期':'20261203','分区小时':11,
                    '退前线索':1,'退后线索':1,'首call完成标记':1,'5min标记':int(i%2==0),
                    '净收款':10,'当期净收款':5,'收款':10})
        rows.append(row)
    return rows


def prepare(monkeypatch,tmp_path,rows,section='process'):
    counts=Counter(row['渠道'] for row in rows)
    proof={'period':'20261204期','snapshot':['20261203',11],
           'evidence':{'periods':{'20261204期':{'channel_counts':dict(counts)}}}}
    monkeypatch.setattr(adapter.source,'read',lambda *args:(deepcopy(rows),deepcopy(proof)))
    cfg=definition()
    return adapter.prepare(cfg,cfg['targets'][0],state_dir=tmp_path,report_type=section)


@pytest.mark.parametrize('channel,expected',[
    ('朱博士-B站',True),('B站信息流-朱汉祺',True),('朱博士-朱汉祺',True),
    ('陈瑞春-抖音199',False),('APP',False),('',False),
])
def test_only_the_two_reviewed_aliases_match(channel,expected):
    assert adapter.matches_channel(channel) is expected


@pytest.mark.parametrize('section',['process','result'])
def test_sources_merge_before_five_lead_threshold_and_double_alias_counts_once(monkeypatch,tmp_path,section):
    rows=(rows_for('朱博士-B站',3,'合并顾问',1)+rows_for('B站信息流-朱汉祺',2,'合并顾问',10)
          +rows_for('朱博士-朱汉祺',5,'双别名顾问',20)+rows_for('朱博士-B站',4,'小样本顾问',30)
          +rows_for('陈瑞春-抖音199',20,'旧渠道顾问',100))
    context=prepare(monkeypatch,tmp_path,rows,section)
    block=context['computed_report']['blocks'][0]
    assert {r['fields']['顾问'] for r in block['rows']}=={'合并顾问','双别名顾问'}
    assert block['total']['fields']['退后线索']==10
    assert context['outcomes']['chenruichun_all']['raw_count']==14
    assert context['source_channel_values']==['B站信息流-朱汉祺','朱博士-B站','朱博士-朱汉祺']
    assert context['target']['chat_id']=='oc_a9d8b5c199c4602466eab5be43f7db3c'
    assert context['definition']['schedule']['hours']==[14,19]
    assert context['definition']['report']['process_weekdays']==[0,1,2,3]
    assert context['definition']['report']['result_weekdays']==[4,5,6]


@pytest.mark.parametrize('channel',['朱博士-B站','B站信息流-朱汉祺'])
def test_either_alias_alone_is_sufficient(monkeypatch,tmp_path,channel):
    context=prepare(monkeypatch,tmp_path,rows_for(channel,5,'有效顾问',1))
    assert context['outcomes']['chenruichun_all']['status']=='prepared'


def test_old_channel_alone_silently_skips_and_does_not_prepare_an_image(monkeypatch,tmp_path):
    context=prepare(monkeypatch,tmp_path,rows_for('陈瑞春-抖音199',6,'旧渠道顾问',1))
    assert context['artifacts']==[]
    assert context['outcomes']['chenruichun_all']['status']=='skipped_no_source_rows'


def test_unreviewed_old_target_or_threshold_is_rejected():
    cfg=definition()
    adapter.validate_definition(cfg)
    old=deepcopy(cfg);old['targets'][0]['chat_id']='oc_510ee233f666207fbda3a4ec473bf388'
    with pytest.raises(ValueError): adapter.validate_definition(old)
    old=deepcopy(cfg);old['report']['minimum_post_leads']=6
    with pytest.raises(ValueError): adapter.validate_definition(old)


def test_registry_export_preserves_both_contains_keywords_and_new_name():
    spec=importlib.util.spec_from_file_location('zhu_registry_export',SKILL/'scripts/export_channel_registry_records.py')
    exporter=importlib.util.module_from_spec(spec);spec.loader.exec_module(exporter)
    cfg=definition()
    fields=exporter._operator_record(adapter.KEY,cfg)
    assert fields['渠道标准名称']=='朱汉祺IP'
    assert fields['渠道匹配方式']==['名称包含']
    assert fields['匹配关键词或规范值']=='朱博士 OR 朱汉祺'
    assert fields['门槛值']==5
