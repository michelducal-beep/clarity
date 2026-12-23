import v81_acceptance as a
import chat_router


def test_corpus_and_metrics():
    smoke,sha=a.cases("Smoke");full,sha2=a.cases("Full")
    assert len(smoke)==12 and len(full)>=100 and sha==sha2
    assert a.metrics([],len(full))["independent_mean_quality"] is None
    assert a.metrics([],len(full))["remaining"]==len(full)
    assert a.metrics([{"actual_generation_attempt":True,"completed_generation":False,"outcome":"fallback"}],2)["completed_generations"]==0


def test_future_public_scope():
    p=chat_router.route("Omów nadchodzące wydarzenie BLS: Employment Situation",[],["NVDA"],{})
    assert p["mode"]=="FUTURE_EVENT_ANALYSIS" and p["calls"]==[{"tool":"calendar","assets":[]}]
    assert chat_router.validate_call("calendar",["NVDA"],["NVDA"])=="invalid_cardinality"
