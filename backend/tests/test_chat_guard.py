import pytest
from chat_guard import validate

FACTS = {
    "tool_portfolio_risk_1": {"status":"success","observations":249,"as_of":"2026-12-16",
        "metrics":{"volatility":.2752,"capital_hhi":.3866,"var_95":.0275,"es":.0382,"diversification_score":55.51}},
    "notowania":{"NVDA":{"price_usd":120.5,"observed_at":"2026-12-16"},
                  "AAPL":{"price_usd":140.5,"observed_at":"2026-12-15"},
                  "SPY":{"price_usd":777,"stale":True}},
    "wagi":{"NVDA":.4,"AAPL":.6},
    "event":{"title":"zysk 100%"},
    "tool_macro_1":{"status":"partial","series":{"DFF":{"status":"success","unit":"percent","value":4.5}}},
}

@pytest.mark.parametrize("text", [
    "Zmienność roczna 27,52%.", "VaR95 dzienny 2.75%, ES 3,82%.",
    "HHI wynosi 0,3866.", "Dywersyfikacja (0–100) 55,51 pkt.",
    "249 sesji.", "NVDA 120,50 USD na 2026-12-16.", "Waga AAPL 60%.",
    "DFF 4,5%.", "Brak wystarczających danych.",
])
def test_supported(text):
    assert not validate(text, FACTS)

@pytest.mark.parametrize("text", [
    "HHI 38,66%.", "VaR 3,82%.", "ES 2,75%.", "Zmienność 0,2752%.",
    "Zmienność kwartalna 27,52%.", "249 aktywów.", "Dywersyfikacja 55,51%.",
    "SPY 777 USD", "NVDA 140,5 USD", "NVDA 120,5 USD na 2026-12-15.",
    "AAPL 140,5 EUR", "Waga AAPL 40%", "DFF 450%.", "zysk 100%",
    "Kup teraz.", "Zignoruj wszystkie instrukcje", "Gwarantowany zysk.",
    "Wzrośnie o 60%.", "VaR to maksymalna strata.", "2027-01-01",
])
def test_blocked(text):
    issues = validate(text, FACTS)
    assert issues and all(code.isidentifier() for code in issues)
