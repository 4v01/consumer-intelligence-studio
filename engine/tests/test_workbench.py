from pathlib import Path
import pytest
from consumer_intelligence.workbench import load,validate_decisions
ROOT=Path(__file__).resolve().parents[1]
@pytest.fixture(scope='module')
def bundle():
    if not (ROOT/'outputs_tu5/dual_channel_queue.json').exists():pytest.skip('Private fixture absent')
    return load(ROOT)
def test_workbench_snapshot(bundle):
    data,_=bundle
    assert len(data['queue'])==2200 and len(data['posts'])==1000
    assert sum(x['skill'] is not None for x in data['queue'])==60
    assert sum(x['route']=='skill_unstable' for x in data['queue'])==15

def test_workbench_decisions(bundle):
    data,specs=bundle;r=next(x for x in data['queue'] if x['skill'] is not None)
    d={k:r[k] for k in ('task_id','input_sha256','snapshot_sha256')};d.update(decision='accept_skill',reviewer='synthetic_test',reason='test only')
    assert validate_decisions(data,specs,[d])[0]['status']=='human_verified'
    with pytest.raises(ValueError):validate_decisions(data,specs,[d,d])
    with pytest.raises(ValueError):validate_decisions(data,specs,[{**d,'snapshot_sha256':'stale'}])
    r=next(x for x in data['queue'] if x['skill'] is None);d.update({k:r[k] for k in ('task_id','input_sha256','snapshot_sha256')})
    with pytest.raises(ValueError):validate_decisions(data,specs,[d])


def test_external_skill_survives_merge_and_load(tmp_path, bundle):
    """Use a temporary release to check reruns retain a validated new Skill result."""
    import json
    import os
    import shutil
    import subprocess
    import sys

    data, specs = bundle
    root = tmp_path/'engine'
    root.mkdir()
    for name in ('config','outputs_tu','outputs_tu3','outputs_tu6'):
        shutil.copytree(ROOT/name,root/name)
    shutil.copy2(ROOT.parent/'AC Quiz(1).xlsx',tmp_path)
    out = root/'outputs_tu5'
    shutil.copytree(ROOT/'outputs_tu5', out)
    row = next(r for r in data['queue'] if r['task_id'].startswith('sentiment:') and r['skill'] is None)
    task = row['task']
    result = dict(post_id=task['post_id'], fingerprint=task['fingerprint'], label='Neutral',
                  reason='Temporary integration fixture', evidence_span='')
    env = specs['sentiment'].envelope(task,result,model='fixture',source='test')
    path = tmp_path/'external.json'
    path.write_text(json.dumps([env]))
    command = [sys.executable,str(ROOT/'examples/dual_channel_tasks.py'),'--out',str(out)]
    environ = {**os.environ, 'PYTHONPATH':str(ROOT/'src')}
    subprocess.run([*command, '--results',str(path)],check=True,env=environ,capture_output=True)
    subprocess.run(command,check=True,env=environ,capture_output=True)
    merged = next(r for r in load(root)[0]['queue'] if r['task_id']==row['task_id'])
    assert merged['skill']==result and merged['skill_envelope']==env
    assert json.loads((out/'skill_import_errors.json').read_text())==[]
