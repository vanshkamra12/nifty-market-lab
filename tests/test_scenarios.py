import json

from marketlab.scenarios import scenario


def test_resilience_reproduces_and_keeps_losses_distinct():
    rows=scenario()
    assert json.dumps(rows,sort_keys=True)==json.dumps(scenario(),sort_keys=True)
    gap=next(r for r in rows if r.get('sequence_gap')==2)
    assert gap['publisher_drops']==0
    stats=next(r for r in rows if r['event']=='STATS')
    assert stats['publisher_drops']==3 and stats['sequence_gap']==0
    assert 'CROSSED' in {r.get('state') for r in rows}
    assert 'STALE' in {r.get('state') for r in rows}
    assert 'MISSING_SIDE' in {r.get('state') for r in rows}
    assert not any(r.get('seq')==8 for r in rows)
    reconnect=next(r for r in rows if r['event']=='RECONNECT')
    assert reconnect['cache_entries']==0
    assert rows[-1]['event']=='CLEAN_EOF'


def test_chunk_fragmentation_preserves_data_order():
    rows=scenario('fragmented')
    assert [r['seq'] for r in rows if r['event']=='TICK']==[1,2,3]
    assert rows[-1]['event']=='CLEAN_EOF'


def test_truncation_is_explicit_and_invalidates_cache():
    assert scenario('truncated')[-1]=={'synthetic':True,'event':'EOF_FAULT','cache_entries':0}
