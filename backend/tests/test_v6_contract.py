from datetime import datetime, timezone, timedelta
import pytest
import analysis_contract
import live_nav


def test_receipt_binding_and_fail_closed():
    r=dict(status="success",input_id="source-A",metrics={"volatility":.2,"capital_hhi":.5},
           observations=100,as_of="2026-01-01",sources={"A":{"data_hash":"sha1","last":"2026-01-01"}})
    a=analysis_contract.attach(r,"snapshot","portfolio_risk")
    proof=a["analysis_receipt"]
    assert a["metrics"]==r["metrics"] and "analysis_receipt" not in r
    assert proof["metric_units"]["volatility"]=="annual_fraction"
    assert proof["data_status"]=="available" and proof["validation_status"]=="not_independently_validated"
    assert proof["analysis_id"]==analysis_contract.attach(r,"snapshot","portfolio_risk")["analysis_receipt"]["analysis_id"]
    assert proof["analysis_id"]!=analysis_contract.attach(r,"different","portfolio_risk")["analysis_receipt"]["analysis_id"]
    assert proof["analysis_id"]!=analysis_contract.attach(dict(r,input_id="other"),"snapshot","portfolio_risk")["analysis_receipt"]["analysis_id"]
    assert analysis_contract.attach({"status":"provider_unavailable"},"s","portfolio_risk")["analysis_receipt"]["data_status"]=="unavailable"


def test_raw_marks_require_identity_dates_and_unadjusted_close():
    today=datetime.now(timezone.utc).date()
    d=str(today-timedelta(days=1))
    record=dict(source="EODHD",symbol="A.US",retrieved=str(today),bars={d:{"price":50,"close":100}})
    assert live_nav.raw_marks(record,"EODHD","A.US",today)[d]==100
    with pytest.raises(ValueError):
        live_nav.raw_marks(record,"EODHD","B.US",today)
    record["bars"][d].pop("close")
    assert live_nav.raw_marks(record,"EODHD","A.US",today)=={}
    record["bars"][str(today)]={"price":100,"close":100}
    with pytest.raises(ValueError):
        live_nav.raw_marks(record,"EODHD","A.US",today)


def test_macro_regime_requires_corroboration():
    from regimes import regime_diagnostics
    def series(value, prior):
        return dict(status="success",value=value,observed="2026-04-01",values={"2026-01-01":prior,"2026-04-01":value})
    rows={"DFF":series(5,4),"DGS2":series(4.5,4)}
    result=regime_diagnostics(rows)
    assert result["states"]["rates"]=="rising_rate_environment"
    assert result["states"]["activity"]=="insufficient_evidence"
    rows["DGS2"]=series(3,4)
    result=regime_diagnostics(rows)
    assert result["states"]["rates"]=="mixed_conditions" and "rates" in result["contradictory"]
    rows["DGS2"]["status"]="stale"
    assert regime_diagnostics(rows)["states"]["rates"]=="insufficient_evidence"


def test_v6_suite_is_fixed_and_preflight_does_not_count_cases(monkeypatch):
    import asyncio
    import intelligence_acceptance as a
    monkeypatch.delenv("OLLAMA_MODEL",raising=False)
    assert len(a.v6_cases())==120
    result=asyncio.run(a.model_examples(100,all_attempts=True))
    assert result["status"]=="blocked" and result["attempted"]==result["evaluated"]==0
    assert result["target_cases"]==100 and result["max_attempts"]==120
    assert result["fallback_rate"] is None and result["truncation_rate"] is None


def test_matched_balance_anomalies_do_not_claim_dilution():
    from chat_evidence import fundamental_trends
    def period(year, shares, debt, income):
        def reported(value, unit, tag, start=None):
            return dict(value=value,unit=unit,tag=tag,quality="reported",start=start)
        return dict(end=f"{year}-12-31",available_at=f"{year+1}-02-01T00:00:00Z",metrics={
            "shares_outstanding":reported(shares,"shares","CommonStockSharesOutstanding"),
            "long_term_debt":reported(debt,"USD","LongTermDebtNoncurrent"),
            "operating_income":reported(income,"USD","OperatingIncomeLoss",f"{year}-01-01")})
    p=dict(status="partial",method="us_gaap_annual_usd_v2",source="fixture",asset_id="A",
           history=[period(2024,100,100,15),period(2025,120,125,13)])
    r=fundamental_trends(p)
    assert "reported_shares_increase_ge_10pct" in r["signals"]
    assert "noncurrent_debt_up_operating_income_not_up" in r["signals"]
    assert "does not establish shareholder dilution" in r["anomaly_details"][1]["limitations"]
    p["history"][-1]["metrics"]["shares_outstanding"]["tag"]="OtherShares"
    assert "reported_shares_increase_ge_10pct" not in fundamental_trends(p)["signals"]


def test_future_extended_quantiles_preserve_legacy_on_same_paths():
    import quant_lab
    plan=quant_lab.Plan(weights=[.6,.4],target=[.5,.5],returns=[[.01,-.01] if i%2 else [-.01,.02] for i in range(80)],
                        initial=1000,months=3,inflation=0)
    result=quant_lab.project(plan)
    assert result["extended_quantiles"]==["p05","p10","p50","p90","p95"]
    for period in result["history"]:
        for old,new in zip(period["real"],period["real_extended"]):
            assert new==sorted(new)
            assert old==pytest.approx(new[1:4])


def test_reviewed_rag_harness_freeze_multilabel_precision_and_abstention():
    import hashlib,json
    import rag_review
    rows=[
        dict(case_id="development-1",question="DCF WACC valuation",relevant_domains=["valuation"],split="development",reviewer="test-fixture"),
        dict(case_id="holdout-1",question="VaR Expected Shortfall and Pearson correlation",relevant_domains=["risk","quant"],split="holdout",reviewer="test-fixture"),
        dict(case_id="holdout-2",question="purplish giraffe origami",relevant_domains=[],split="holdout",reviewer="test-fixture")]
    raw=json.dumps(rows).encode()
    report=rag_review.evaluate(raw,hashlib.sha256(raw).hexdigest())
    assert report["groups"]["holdout"]["positive"]==report["groups"]["holdout"]["negative"]==1
    assert report["groups"]["holdout"]["recall_at_5"]==1
    assert report["groups"]["holdout"]["correct_abstention"]==1
    assert 0<report["groups"]["holdout"]["delivered_precision"]<=1
    assert report["review_status"]=="reviewer_declared_independence_not_verified"
    with pytest.raises(ValueError,match="hash mismatch"):
        rag_review.evaluate(raw,"bad")
