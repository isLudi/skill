"""Reviewed per-channel group destinations with independent claims and receipts."""
from copy import deepcopy
from datetime import datetime
import json
from pathlib import Path
import shutil

from ...core.registry import adapter_for
from . import grade_bundle_delivery as delivery
from . import grade_bundle_source as source
from .channels.grade_compact import TZ
from .delivery_ledger import record_outcome

TARGETS={
    'draft_22_1':{'id':'app_gaoyang','chat_id':'oc_9dc33c5731ce57c03d0589a2ac1d2e99','display_name':'【APP】&【高阳】市场业务对接','enabled':True},
    'draft_23_1':{'id':'tmk_gaoyang','chat_id':'oc_6eb68afaf15aa7ca366a50704868aabc','display_name':'【自营TMK】&【高阳】','enabled':True},
}
CLEAN={'sent_verified','duplicate_suppressed','prepared','skipped_no_source_rows','skipped_no_eligible_rows'}


def validate_component(component):
    route=component.get('delivery_target')
    if component.get('delivery_recipients'):
        raise ValueError('Personal delivery was cancelled; only reviewed group targets are allowed')
    if component['id'] in TARGETS:
        if route!=TARGETS[component['id']]:
            raise ValueError('APP/TMK group destination differs from its reviewed channel')
    elif route:
        raise ValueError('Other high-school channels must retain the original group')


def units(component):
    route=TARGETS.get(component['id'])
    return [(component['id']+'__to__'+route['id'],route)] if route else [(component['id'],None)]


def validate_context(context):
    definition=context['definition']
    if definition['channel_id']!='high_school_supervisor_bundle':
        raise ValueError('Per-channel group routing is limited to the reviewed high-school task')
    component=next(c for c in definition['components'] if c['id']==context['delivery_component_id'])
    validate_component(component)
    route=component.get('delivery_target')
    if not route or context['delivery_route']!=route or context['target']!=route or context['component_ids']!=[component['id']+'__to__'+route['id']]:
        raise ValueError('Context destination differs from the registered component group')
    return route


def group_context(context,component,route,claim_id):
    result=deepcopy(context)
    directory=Path(context['directory'])/'destinations'/route['id']
    directory.mkdir(parents=True,exist_ok=True)
    result.update(directory=str(directory),source_target=context['target'],target=route,
                  delivery_route=route,delivery_component_id=component['id'],component_ids=[claim_id])
    for index,artifact in enumerate(result['artifacts']):
        path=directory/('image-%02d.png'%index);shutil.copy2(artifact['path'],path);artifact['path']=str(path)
    source.save(directory/'context.json',result)
    validate_context(result)
    return result


def round_once(definition,target,db,state,slot,token,time_guard,preflight,log):
    adapter=adapter_for(definition);delivery.init(db)
    all_units={claim:(component,route) for component in definition['components'] for claim,route in units(component)}
    aliases={alias:c['id'] for c in definition['components'] for alias in [c['id'],*c.get('source_component_ids',[])]}
    def active(identifier):
        mapped=aliases.get(identifier,identifier)
        return mapped if mapped in all_units else None
    outcomes,settled={},set()
    if not preflight:
        for row in db.execute('SELECT * FROM bundle_messages WHERE slot=?',(token,)).fetchall():
            identifiers={active(i) for i in json.loads(row[5])}-{None}
            if not identifiers:continue  # Never replay cancelled personal or old core-group APP/TMK messages.
            try:result=delivery.send_staged(db,row,time_guard)
            except Exception as exc:result={'status':'blocked_delivery','reason':str(exc)[:300]}
            for identifier in identifiers:
                outcomes[identifier]=result
                if result['status']=='sent_verified':settled.add(identifier)
    claimed=set() if preflight else {active(r[0]) for r in db.execute('SELECT channel FROM deliveries WHERE slot=?',(token,)).fetchall()}-{None}
    paths=[]
    for component in definition['components']:
        pending=[]
        for identifier,route in units(component):
            if identifier in settled:continue
            if identifier in claimed:
                outcomes.setdefault(identifier,{'status':'blocked_delivery','reason':'Existing claim requires its original receipt'})
                continue
            pending.append((identifier,route))
        if not pending:continue
        folder=state/'channels'/component['id']/('prepare-'+datetime.now(TZ).strftime('%Y%m%d-%H%M%S-%f'))
        try:
            validate_component(component);time_guard()
            context=adapter.prepare(definition,target,state_dir=folder,slot=slot,component_ids=[component['id']])
            adapter.write_preview(context)
        except Exception as exc:
            for identifier,_route in pending:outcomes[identifier]={'status':'blocked_prepare','reason':str(exc)[:300]}
            continue
        for identifier,route in pending:
            try:
                routed=group_context(context,component,route,identifier) if route and context['artifacts'] else context
                paths.append(str(Path(routed['directory'])/'context.json'))
                result=dict(context['outcomes'][component['id']])
                if context['artifacts'] and not preflight:result=delivery.stage_and_send(db,routed,token,time_guard)
                outcomes[identifier]=result
            except Exception as exc:outcomes[identifier]={'status':'blocked_delivery','reason':str(exc)[:300]}
    for identifier,result in outcomes.items():
        log.outcome(identifier,result['status'],result.get('reason',''),message_id=result.get('message_id'))
        log.outcomes[identifier]['message_id']=result.get('message_id')
        record_outcome(db,datetime.now(TZ).isoformat(),slot or datetime.now(TZ),identifier,result['status'],result.get('reason',''))
    return {'outcomes':outcomes,'context_path':paths[0] if paths else None,'context_paths':paths,'preflight':preflight,
            'status':'complete' if all(r['status'] in CLEAN for r in outcomes.values()) else 'needs_attention'}
