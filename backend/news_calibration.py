"""Conservative retrospective event-return research, never an automatic shock.

Only approved public observations enter the joint historical sample. Current
portfolio weights are used ephemerally; no research results are persisted.
"""
from datetime import datetime
import math

import numpy as np

VERSION = "joint-reviewed-walk-forward-v1"
MIN_TRAIN = 40
MIN_TEST = 20
REVIEW_LIMIT = 2000
LEVELS = (0.1, 0.5, 0.9)


def calibrate_joint(rows, cutoff):
    """Expanding chronological validation. Training outcomes AND approval
    receipts must predate the next prediction entry. Nonoverlapping windows.
    Returns are full holding-period returns, not residual shocks.
    """
    eligible = sorted((r for r in rows if r["known_at"] <= cutoff
                       and r["entry"] < r["outcome"] <= r["known_at"]),
                      key=lambda r: (r["entry"], r["event_id"]))
    distinct, seen = [], set()
    for r in eligible:
        if r["event_id"] in seen or (distinct and r["entry"] <= distinct[-1]["outcome"]):
            continue
        if not all(math.isfinite(r[k]) and r[k] >= -1 for k in ("return", "benchmark")):
            continue
        seen.add(r["event_id"])
        distinct.append(r)
    losses = []
    for i, row in enumerate(distinct):
        train = [r for r in distinct[:i] if r["known_at"] < row["entry"]]
        if len(train) < MIN_TRAIN:
            continue
        p = np.quantile([r["return"] for r in train], LEVELS)
        b = np.quantile([r["benchmark"] for r in train], LEVELS)
        y = row["return"]
        def loss(q):
            diff = y - np.asarray(q)
            return float(np.mean(np.maximum(np.asarray(LEVELS)*diff, (np.asarray(LEVELS)-1)*diff)))
        losses.append((loss(p), loss(b), loss([0.,0.,0.]), float(p[0]<=y<=p[-1]), float(p[-1]-p[0])))
    result = dict(method=VERSION, sample=len(distinct), evaluated=len(losses),
                  min_train=MIN_TRAIN, min_test=MIN_TEST,
                  scope="reviewed retrospective joint full returns, not causal shocks",
                  status="insufficient_evidence")
    if len(losses) < MIN_TEST:
        return result
    model, benchmark, zero, coverage, width = map(float, np.mean(losses, axis=0))
    result.update(pinball_loss=model, benchmark_pinball_loss=benchmark,
                  zero_pinball_loss=zero, interval_coverage=coverage, mean_interval_width=width,
                  baseline="past matched benchmark returns and zero return",
                  status="research_candidate" if model < .95*min(benchmark,zero) and .70<=coverage<=.90
                  else "baseline_or_coverage_gate_failed")
    return result


def reviewed_joint(event, weights, horizon, cutoff):
    """Candidate requires same event type, assets, horizon, USD, aligned entry
    and outcome, and independently recorded operator receipts. No imported
    observations without receipts, no overlapping sample, no private storage.
    """
    import economic_intelligence as econ
    import news_events as ne
    import observed
    import research_lab as lab
    import store
    rule = econ.assessment(event)["rule"]
    if rule == "insufficient_scale_evidence" or not weights or not math.isclose(sum(weights.values()), 1, abs_tol=1e-8):
        return dict(method=VERSION,status="insufficient_evidence",reason="unknown_event_type_or_incomplete_weights",sample=0,evaluated=0)
    bounded = store.records(lab.REVIEW_ARCHIVE,limit=REVIEW_LIMIT)
    reviews = [r for r in bounded
               if r.get("status") == "approved_observed_returns" and r.get("observation")]
    observations = store.batch(lab.ARCHIVE,[r["observation"] for r in reviews])
    revisions = store.batch(ne.REVISIONS,[r["event_revision"] for r in reviews if r.get("event_revision")])
    outcomes = store.batch(observed.DONE,[r["outcome_id"] for r in reviews if r.get("outcome_id")])
    grouped = {}
    for review in reviews:
        try:
            obs = lab.Observation.model_validate(observations[review["observation"]])
            historical = revisions[review["event_revision"]]
            measured = outcomes[review["outcome_id"]]
            reviewed = datetime.fromisoformat(review["reviewed_at"])
            if (obs.uid()!=review["observation"] or obs.event_id==event["id"] or obs.asset not in weights
                or obs.category!=event["category"] or obs.horizon!=horizon or obs.currency!="USD"
                or historical["id"]!=obs.event_id or econ.assessment(historical)["rule"]!=rule
                or measured["event"]!=obs.event_id or not measured.get("review_eligible")
                or datetime.fromisoformat(historical["published"])!=obs.published
                or datetime.fromisoformat(historical["acquired"])>obs.available
                or not obs.outcome<=reviewed<=cutoff or measured["event_revision"]!=review["event_revision"]
                or measured["asset"]!=obs.asset or measured["horizon"]!=obs.horizon
                or measured["price_receipt_hash"]!=review["price_receipt_hash"]
                or ne.digest(measured["price_receipt"])!=review["price_receipt_hash"]
                or not math.isclose(measured["asset_return"],obs.asset_return,abs_tol=1e-12)
                or not math.isclose(measured["benchmark_return"],obs.benchmark_return,abs_tol=1e-12)
                or obs.path is None):
                continue
            key = (obs.event_id, review["event_revision"], obs.entry, obs.outcome, obs.published)
            grouped.setdefault(key, {}).setdefault(obs.asset, []).append((obs, reviewed))
        except (ValueError, KeyError, TypeError, ArithmeticError):
            continue
    joint=[]
    for (uid, _, entry, outcome, published), assets in grouped.items():
        if set(assets)!=set(weights) or any(len(v)!=1 for v in assets.values()):
            continue
        # The observed daily-close cohorts are not directly comparable to a
        # current intraday quote. Retain the publication-to-entry phase.
        phase=(entry.date()-published.date()).days
        if phase not in (0,1,2,3):
            continue
        joint.append(dict(event_id=uid, entry=entry,outcome=outcome,phase=phase,
                          known_at=max(v[0][1] for v in assets.values()),
                          **{"return": math.fsum(weights[k]*v[0][0].asset_return for k,v in assets.items())},
                          benchmark=math.fsum(weights[k]*v[0][0].benchmark_return for k,v in assets.items())))
    # Never pool reactions starting at different publication-to-entry phases.
    reports = {str(phase):calibrate_joint([r for r in joint if r["phase"]==phase],cutoff)
               for phase in range(4)}
    return dict(method=VERSION,status="research_only",sample=sum(v["sample"] for v in reports.values()),
                phases=reports,review_limit=REVIEW_LIMIT,review_limit_reached=len(bounded)==REVIEW_LIMIT,
                reason="current_quote_phase_and_independent_validation_not_established")
