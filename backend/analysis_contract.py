"""Additive V6 evidence receipt for browser analytics; no alternate math engine."""
import hashlib
import json
from datetime import datetime, timezone

VERSION = "clarity.analysis.v1"
UNITS = {
    "volatility": "annual_fraction", "downside": "annual_fraction",
    "drawdown": "signed_fraction", "var_95": "daily_loss_fraction", "es": "daily_loss_fraction",
    "capital_hhi": "ratio_0_1", "risk_hhi": "ratio_0_1",
    "diversification_score": "score_0_100", "correlation": "pearson_ratio",
    "percentage_risk_contribution": "signed_fraction", "contributions": "annual_fraction",
    "effective_holdings": "count", "largest_position": "fraction", "top3_concentration": "fraction",
    "top5_concentration": "fraction", "beta_vs_spy": "ratio", "diversification_ratio": "ratio",
}


def attach(result, snapshot_id, kind, *, basis="browser_weights", extra=None):
    """Receipt ties the result to the actual input data, not a fictional portfolio ID.

    Keeps legacy response fields; missing/failed results never acquire a verified status.
    Independent requests may have different snapshots. No additional persistence.
    """
    sources = result.get("sources") or {}
    dates = [v.get("last") for v in sources.values() if isinstance(v, dict) and v.get("last")]
    status = result.get("status", "insufficient_evidence")
    data_status = {"success": "available", "stale": "stale", "provider_unavailable": "unavailable",
                   "invalid": "invalid"}.get(status, "insufficient_evidence")
    payload = {
        "contract_version": VERSION, "analysis_kind": kind,
        "snapshot_id": snapshot_id, "scope": basis,
        "input_id": result.get("input_id"), "panel_receipt": result.get("panel_receipt"),
        "methodology": result.get("methodology") or result.get("method"),
        "source_hashes": {k: v.get("data_hash") for k, v in sources.items() if isinstance(v, dict)},
        "as_of": result.get("as_of"), "observations": result.get("observations"),
        "historical_window":{"start":result.get("start"),"end":result.get("as_of")},
        "algorithm_version":VERSION,
        "status": status, "parameters": extra or {},
    }
    receipt = dict(payload, analysis_id=hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest(),
                   calculated_at=result.get("computed_at") if kind=="investment_simulation" else result.get("computed_at") or datetime.now(timezone.utc).isoformat(),
                   source_as_of=min(dates) if dates else result.get("as_of"),
                   data_sources=[{**v,"instrument_id":k} for k,v in sources.items() if isinstance(v,dict)],
                   portfolio_id="browser_snapshot:"+snapshot_id if snapshot_id and basis=="browser_weights" else None,
                   assumptions=[result.get("assumptions") or "historical inputs; current invested weights"],
                   data_status=data_status, currency="USD", weight_basis="invested_instruments_only",
                   metric_units={k: UNITS[k] for k in (result.get("metrics") or {}) if k in UNITS},
                   validation_status="not_independently_validated",
                   limitations=["browser cash is not supplied", "weights are a point-in-time snapshot",
                                "historical calculations do not validate future performance"] if basis == "browser_weights" else
                               ["historical calculations do not validate future performance"])
    return dict(result, basis=basis, snapshot_id=snapshot_id, weight_basis="invested_instruments_only", analysis_receipt=receipt)
