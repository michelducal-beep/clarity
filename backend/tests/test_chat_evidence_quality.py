import pytest
import portfolio_chat as chat

def risk():
    return {"tool_portfolio_risk_1": {"status": "success", "observations": 249,
        "as_of": "2026-12-16", "metrics": {"capital_hhi": .3866,
        "effective_holdings": 1/.3866, "volatility": .2754,
        "var_95": .0275, "es": .0382, "diversification_score": 55.51}}}

def test_risk_sample_not_asset_count():
    assert "nie aktywów" in chat.canonical_risk(risk())

def test_risk_identities():
    facts = risk()
    assert not chat.evidence_checks(facts)
    facts["tool_portfolio_risk_1"]["metrics"]["effective_holdings"] = 4
    assert chat.evidence_checks(facts)

def test_tail_loss_identity():
    facts = risk()
    facts["tool_portfolio_risk_1"]["metrics"]["es"] = .01
    assert chat.evidence_checks(facts)

def test_canonical_units():
    m = chat.canonical_context(risk())["tool_portfolio_risk_1"]
    assert m["diversification_score"]["unit"] == "score_0_100"
    assert m["volatility"]["unit"] == "annual_fraction"

def test_numeric_screen():
    assert not chat.numeric_warnings("27.54%", risk())
    assert chat.numeric_warnings("99.99%", risk())

def test_macro_packet():
    facts = {"tool_macro_1": {"status":"partial", "series":{"DFF":{"status":"success","value":4.5,"unit":"percent","source":"FRED","observed":"2026-12-16"}}}}
    assert chat.domain_context(facts)["macro"]["series"]["DFF"]["value"] == 4.5


def test_analyst_playbook_portfolio():
    policy = chat.analyst_playbook("Kompleksowa analiza portfela")
    assert "Thesis tracker" in policy
    assert "Earnings analysis" in policy
    assert "Sector overview" in policy
    assert "beat/miss" in policy

def test_analyst_playbook_unrelated():
    assert chat.analyst_playbook("Jaka jest wartość?") == ""

def test_finrobot_policy_loads():
    assert "Clarity adaptation" in chat.finrobot_policy()
