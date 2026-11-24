"""Versioned model tasks. No implicit API call or fabricated provenance."""
from dataclasses import dataclass
from pathlib import Path
import hashlib, json
from jsonschema import Draft202012Validator

@dataclass(frozen=True)
class PromptSpec:
    path: Path
    document: dict
    sha256: str
    @classmethod
    def load(cls, path):
        path=Path(path); raw=path.read_bytes(); d=json.loads(raw)
        Draft202012Validator.check_schema(d['output_schema'])
        return cls(path,d,hashlib.sha256(raw).hexdigest())
    def task(self, post, target, taxonomy=None):
        if self.document['id']=='event_pair': raise ValueError('Use pair_task')
        return {'post_id':post.id,'fingerprint':post.fingerprint,'headline':post.headline,'content':post.content,'target':target,'taxonomy':taxonomy or []}
    def pair_task(self,a,b,target):
        if self.document['id']!='event_pair': raise ValueError('Expected event_pair')
        def rec(p):return {'post_id':p.id,'fingerprint':p.fingerprint,'headline':p.headline,'content':p.content}
        return {'pair_id':f'{a.id}:{b.id}','a':rec(a),'b':rec(b),'target':target}
    def validate(self,task,result):
        Draft202012Validator(self.document['output_schema']).validate(result)
        def verify(span, t):
            if span and not (span in t['headline'] or span in t['content']):raise ValueError('Evidence is not a verbatim span')
        if self.document['id']=='event_pair':
            if result['pair_id']!=task['pair_id']:raise ValueError('Pair mismatch')
            verify(result['span_a'],task['a']);verify(result['span_b'],task['b'])
            if result['relation']=='same_event' and not (result['span_a'] and result['span_b']):raise ValueError('same_event requires evidence from both posts')
        else:
            if any(result[k]!=task[k] for k in ('post_id','fingerprint')):raise ValueError('Post identity mismatch')
            verify(result.get('evidence_span',''),task)
            if self.document['id']=='sentiment' and result['label'] in ('Negative','Positive','Mixed') and not result['evidence_span']:raise ValueError('Evaluative label requires evidence')
            for o in result.get('observations',[]):
                verify(o['span'],task)
                if task.get('taxonomy') and o['topic'] not in task['taxonomy']:raise ValueError('Unknown topic')
        return result
    def envelope(self,task,result,*,model,source,parameters=None,model_revision=None):
        self.validate(task,result)
        if not model or not source:raise ValueError('Model/source required')
        canonical=json.dumps(task,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
        return {'prompt_id':self.document['id'],'prompt_version':self.document['version'],'prompt_sha256':self.sha256,'input_sha256':hashlib.sha256(canonical).hexdigest(),'model':model,'model_revision':model_revision,'source':source,'parameters':parameters or {},'result':result}
