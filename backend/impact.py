import numpy as np

def historical_analogues(events, event_type, asset, horizon, as_of):
    # Caller supplies verified, benchmark-adjusted returns and point-in-time dates.
    matches=[e for e in events if e["type"]==event_type and e["asset"]==asset and e["horizon"]==horizon and e["outcome_date"]<as_of]
    values=np.asarray([e["abnormal_return"] for e in matches],dtype=float)
    if len(values)<10 or not np.isfinite(values).all():
        return {"status":"insufficient_evidence","count":len(values),"estimate":None}
    return {"status":"descriptive_only","count":len(values),"median":float(np.median(values)),"mean":float(values.mean()),"range_10_90":np.quantile(values,[.1,.9]).tolist(),"warning":"Historical sample, not calibrated forecast or causal estimate"}

def map_assets(mentioned, edges):
    # Only explicit verified direct links, no causal inference from correlations.
    result={a:{"kind":"direct","evidence":"article mention"} for a in mentioned}
    for edge in edges:
        if edge.get("verified") and edge.get("source") in mentioned and edge.get("evidence") and edge["target"] not in result:
            result[edge["target"]]={"kind":"indirect","evidence":edge["evidence"],"relationship":edge["relationship"]}
    return result
