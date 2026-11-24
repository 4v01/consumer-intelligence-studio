"""Blind export and validated human adjudication. No implicit acceptance."""
from .model_runner import digest
from .dual_channel import validate_adjudication


def blind_task(spec,task):
    # Explicit allowlist; no local outputs or historical labels enter skill input.
    if spec.document['id']=='event_pair':
        clean={k:task[k] for k in ('pair_id','target')}
        for k in ('a','b'):clean[k]={f:task[k][f] for f in ('post_id','fingerprint','headline','content')}
    else:
        clean={k:task[k] for k in ('post_id','fingerprint','headline','content','target','taxonomy') if k in task}
    return {'task':clean,'input_sha256':digest(clean),'prompt_sha256':spec.sha256,'prompt_id':spec.document['id']}


def ingest_skill(spec,task,envelope):
    expected=blind_task(spec,task)
    if envelope.get('prompt_sha256')!=expected['prompt_sha256'] or envelope.get('input_sha256')!=expected['input_sha256'] or envelope.get('prompt_id')!=expected['prompt_id']:
        raise ValueError('Stale skill result or wrong task')
    if not envelope.get('source') or not envelope.get('model'):raise ValueError('Missing provenance')
    return spec.validate(expected['task'],envelope['result'])


def adjudicate(spec,task,item,decision):
    """Require fully validated structured result for every accepted/corrected record.
    Local candidates are not complete ABSA or event annotations; accepting local
    requires explicit human completion of evidence and all required fields.
    """
    clean=blind_task(spec,task)['task'];task_id=f"{spec.document['id']}:{clean.get('post_id',clean.get('pair_id'))}"
    if item.get('task_id')!=task_id or item.get('input_sha256')!=digest(clean):raise ValueError('Review task identity mismatch')
    validate_adjudication(item,decision);choice=decision['decision']
    if choice=='abstain':return {'status':'unresolved','task_id':task_id,'input_sha256':digest(clean),'decision':decision}
    if choice=='accept_skill':result=item['skill']
    else:result=decision.get('correction')
    if result is None:raise ValueError('Local candidate requires full human-completed result')
    if choice=='accept_local':
        l=item['local'];kind=spec.document['id']
        if kind=='sentiment' and result['label']!=l['label']:raise ValueError('Local label differs; use correct')
        if kind=='event_pair':
            if l.get('operational_prediction')=='abstain':raise ValueError('Local scorer abstained; use correct')
            allowed={'same_event'} if l['relation']=='same_event' else {'same_theme','different'}
            if result['relation'] not in allowed:raise ValueError('Local relation differs; use correct')
        if kind=='absa':
            a={(r['topic'],r['polarity']) for r in l};b={(r['topic'],r['polarity']) for r in result['observations'] if r['product_target']=='target'}
            if a!=b:raise ValueError('Local aspect set differs; use correct')
    spec.validate(clean,result)
    return {'status':'human_verified','task_id':task_id,'input_sha256':digest(clean),'prompt_sha256':spec.sha256,'result':result,'decision':decision}
