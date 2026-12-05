from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from lark_delivery.core import catalog
from lark_delivery.domains.market_consultant import high_school_channel_routes as routes
from lark_delivery.domains.market_consultant import grade_bundle_delivery as delivery
from lark_delivery.domains.market_consultant import high_school_channel_card as cards
from lark_delivery.domains.market_consultant import volume_report as volume
from lark_delivery.domains.market_consultant.delivery_ledger import connect_ledger

def config():return catalog.load_channel('market_consultant/high_school_supervisor_bundle')

def context(tmp_path,component):
    cfg=config();path=tmp_path/'base.png';path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b'image')
    return {'definition':cfg,'target':cfg['targets'][0],'period':'20261204期','snapshot':['20261203',15],
            'section':'process','directory':str(tmp_path),'component_ids':[component['id']],
            'message_type':'interactive','results':[{'component':component}],
            'artifacts':[{'path':str(path),'sha256':hashlib.sha256(b'image').hexdigest(),
                          'reminders':[{'grade':'高一','names':['主管甲'],'channel':component['label']}]}],
            'outcomes':{component['id']:{'status':'prepared'}}}

def test_final_destinations_preserve_reminders_and_reject_personal_routes(tmp_path):
    cfg=config();app=cfg['components'][1];tmk=cfg['components'][2]
    assert app['delivery_target']['chat_id']=='oc_9dc33c5731ce57c03d0589a2ac1d2e99'
    assert tmk['delivery_target']['chat_id']=='oc_6eb68afaf15aa7ca366a50704868aabc'
    assert app['reminders']['target']==tmk['reminders']['target']=='主管'
    routed=routes.group_context(context(tmp_path,app),app,app['delivery_target'],routes.units(app)[0][0])
    text=json.dumps(cards.build(routed,['img_k'],{'resolved':{'主管甲':'ou_manager'}}),ensure_ascii=False)
    assert '<at id=ou_manager>' in text and '较低' in text
    bad=deepcopy(routed);bad['target']['chat_id']=cfg['targets'][0]['chat_id']
    with pytest.raises(ValueError):routes.validate_context(bad)
    bad=deepcopy(app);bad['delivery_recipients']=[{'open_id':'ou_person'}]
    with pytest.raises(ValueError):routes.validate_component(bad)

def test_group_send_keeps_exact_new_chat_and_native_reminders(monkeypatch,tmp_path):
    cfg=config();component=cfg['components'][1];base=context(tmp_path/'prepared',component)
    identifier,target=routes.units(component)[0];routed=routes.group_context(base,component,target,identifier)
    monkeypatch.setattr(delivery.source,'guard',lambda c:None)
    from lark_delivery.domains.market_consultant import upstream
    monkeypatch.setattr(upstream,'verify_bot',lambda c:None)
    monkeypatch.setattr(delivery.im,'verify_sender_membership',lambda *a:None)
    monkeypatch.setattr(delivery.im,'upload_image',lambda *a:'img_group')
    monkeypatch.setattr(delivery,'resolve_people',lambda c:{'names':['主管甲'],'resolved':{'主管甲':'ou_manager'},'display_names':{},'fallback_reasons':{}})
    monkeypatch.setattr(delivery.reminders,'refresh_membership',lambda *a:({'主管甲':'ou_manager'},{}))
    sent={};calls=[]
    def api(args):
        if '+messages-mget' in args:return {'messages':[sent[args[args.index('--message-ids')+1]]]}
        assert '--chat-id' in args and '--user-id' not in args
        if '--dry-run' in args:return {}
        chat=args[args.index('--chat-id')+1];body=json.loads(args[args.index('--content')+1]);calls.append(chat)
        sent['om_group']={'message_id':'om_group','chat_id':chat,'deleted':False,'msg_type':'interactive',
                          'content':json.dumps(body),'sender':{'open_bot_id':cfg['sender']['open_id']}}
        return {'message_id':'om_group','chat_id':chat}
    monkeypatch.setattr(delivery,'api',api)
    with connect_ledger(tmp_path/'state') as db:
        delivery.init(db)
        assert delivery.stage_and_send(db,routed,'slot',lambda:None)['status']=='sent_verified'
    assert calls==[target['chat_id']]
    assert Path(base['artifacts'][0]['path']).exists()

def test_one_group_failure_does_not_block_other_group_or_koc_and_only_failed_retries(monkeypatch,tmp_path):
    cfg=config();attempts=[];fail={'active':True};app_id=routes.units(cfg['components'][1])[0][0]
    def prepare(_d,_t,*,state_dir,slot,component_ids):
        return context(state_dir,next(c for c in cfg['components'] if c['id']==component_ids[0]))
    monkeypatch.setattr(routes,'adapter_for',lambda d:SimpleNamespace(prepare=prepare,write_preview=lambda c:None))
    def stage(db,c,token,time_guard):
        key=c['component_ids'][0];attempts.append(key)
        if key==app_id and fail['active']:raise ValueError('APP group failed')
        db.execute('INSERT INTO bundle_messages VALUES (?,?,?,?,?,?,?)',(key,token,'sent_verified','om_'+key,'unused',json.dumps([key]),'{}'))
        db.execute('INSERT INTO deliveries VALUES (?,?,?,?,?,?)',(key,token,key,'sent_verified','om_'+key,'{}'));db.commit()
        return {'status':'sent_verified','message_id':'om_'+key}
    monkeypatch.setattr(delivery,'stage_and_send',stage)
    def replay(db,row,g):
        assert row[0]!='old_private', 'Cancelled private claim was replayed'
        return {'status':'sent_verified','message_id':row[3]}
    monkeypatch.setattr(delivery,'send_staged',replay)
    log=SimpleNamespace(outcomes={})
    def outcome(key,status,reason,**kw):log.outcomes[key]={'status':status}
    log.outcome=outcome
    with connect_ledger(tmp_path/'ledger') as db:
        delivery.init(db)
        db.execute('INSERT INTO bundle_messages VALUES (?,?,?,?,?,?,?)',('old_private','slot','uncertain','','unused',json.dumps(['draft_22_1__to__guojingru01']),'{}'));db.commit()
        one=routes.round_once(cfg,cfg['targets'][0],db,tmp_path,None,'slot',lambda:None,False,log)
        assert len(one['outcomes'])==3 and one['outcomes'][app_id]['status']=='blocked_delivery'
        assert sum(v['status']=='sent_verified' for v in one['outcomes'].values())==2
        fail['active']=False
        two=routes.round_once(cfg,cfg['targets'][0],db,tmp_path,None,'slot',lambda:None,False,log)
        assert two['status']=='complete'
    assert attempts.count(app_id)==2 and attempts.count('koc_channel')==1
    assert attempts.count(routes.units(cfg['components'][2])[0][0])==1

def test_volume_hides_retention_only_when_requested(tmp_path):
    row={'期次':'20261211期','年级':'高一','预估量级':100,'实际进量':80,'线索留存率':.8,'人均带班':8,'量级完成度':.8,
         '_退前线索':100,'_退后线索':80,'_接量顾问数':10}
    six=volume.render_image([row],tmp_path/'six.png',columns=[c for c in volume.IMAGE_COLUMNS if c!='线索留存率'])
    seven=volume.render_image([row],tmp_path/'seven.png')
    assert '线索留存率' not in six['display_columns'] and '线索留存率' not in six['progress_bar_fields']
    assert '线索留存率' in seven['display_columns'] and seven['width']-six['width']==155
