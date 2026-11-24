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
