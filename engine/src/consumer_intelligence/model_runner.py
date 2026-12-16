"""Validated inference, durable cache, explicit provider identity; no default network calls."""
import hashlib,json,sqlite3,time,uuid
from dataclasses import dataclass

def digest(obj):return hashlib.sha256(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
@dataclass(frozen=True)
class Provider:
    name:str
    model:str
    revision:str
    generate:object
    parameters:dict

class Runner:
    def __init__(self,path,provider):
        if not all((provider.name,provider.model,provider.revision)):raise ValueError('Explicit provider/model/revision required')
        self.provider=provider;self.db=sqlite3.connect(path)
        self.db.execute('CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, envelope TEXT NOT NULL)')
    def close(self):self.db.close()
    def run(self,spec,task,retries=2,*,fresh=False,run_id=None):
        p=self.provider;key=digest([spec.sha256,task,p.name,p.model,p.revision,p.parameters])
        row=self.db.execute('SELECT envelope FROM cache WHERE key=?',(key,)).fetchone()
        if row and not fresh:
            env=json.loads(row[0]);spec.validate(task,env['result']);return {**env,'cache_hit':True}
        for attempt in range(retries+1):
            try:
                result=p.generate(spec,task);env=spec.envelope(task,result,model=p.model,source=p.name,parameters=p.parameters,model_revision=p.revision)
                env.update(cache_hit=False,run_id=run_id or str(uuid.uuid4()))
                if not fresh:
                    self.db.execute('INSERT OR REPLACE INTO cache VALUES (?,?)',(key,json.dumps(env,ensure_ascii=False)));self.db.commit()
                return env
            except Exception:
                if attempt==retries:raise
                time.sleep(min(2**attempt,8))
    def batch(self,spec,tasks,*,fresh=False,run_id=None):
        run_id=run_id or str(uuid.uuid4())
        for task in tasks:
            try:yield {'status':'ok','envelope':self.run(spec,task,fresh=fresh,run_id=run_id)}
            except Exception as e:yield {'status':'error','input_sha256':digest(task),'error_type':type(e).__name__}

def openai_provider(model,revision,*,local=False):
    from openai import OpenAI
    if local:
        import httpx
        client = OpenAI(base_url="http://127.0.0.1:11434/v1", api_key="ollama",
                        http_client=httpx.Client(trust_env=False, follow_redirects=False))
    else:
        client = OpenAI()
    def generate(spec,task):
        response=client.chat.completions.create(model=model,messages=[{'role':'system','content':spec.document['system']+'\nReturn only JSON conforming to this schema: '+json.dumps(spec.document['output_schema'],ensure_ascii=False)},{'role':'user','content':json.dumps(task,ensure_ascii=False)}],response_format={'type':'json_object'})
        return json.loads(response.choices[0].message.content)
    return Provider('ollama' if local else 'openai_api', model, revision, generate,
                    {'response_format':'json_object', 'endpoint_hash':digest(str(client.base_url))})
