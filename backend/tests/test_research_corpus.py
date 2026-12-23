"""Authored controls for the actual read projection, not a financial holdout."""

from datetime import UTC, datetime

import economic_intelligence as econ
import live_context as lc
import pytest

# Synthetic portfolio: 20% NVDA, 30% BTC, 50% fund containing 10% NVDA.
# Labels: channel, linked position IDs, capital from direct and dated holdings.
CASES = [
    ("CPI surprise lifts real yields", "inflation", "", 0),
    ("US inflation above survey in early report", "inflation", "", 0),
    ("PCE inflation slows", "inflation", "", 0),
    ("Inflacja obniża popyt na produkty NVDA", "inflation", "NVDA FUND", 0.25),
    ("Fed hikes interest rates", "rates", "", 0),
    ("ECB holds policy rate", "rates", "", 0),
    ("Fed cuts rates as NVIDIA costs rise", "rates", "NVDA FUND", 0.25),
    ("NVIDIA earnings beat analyst estimates", "earnings", "NVDA FUND", 0.25),
    ("NVDA quarterly results revised", "earnings", "NVDA FUND", 0.25),
    ("NVIDIA revenue falls", "earnings", "NVDA FUND", 0.25),
    ("NVDA cuts guidance", "guidance", "NVDA FUND", 0.25),
    ("NVIDIA raises outlook", "guidance", "NVDA FUND", 0.25),
    ("War affects shipping lanes", "supply", "", 0),
    ("Conflict disrupts NVIDIA deliveries", "supply", "NVDA FUND", 0.25),
    ("Crude oil shortage", "supply", "", 0),
    ("Oil price shock after pipeline outage", "commodities", "", 0),
    ("NVIDIA revises copper purchasing terms", "commodities", "NVDA FUND", 0.25),
    ("Bank run prompts liquidity facility", "credit", "", 0),
    ("Credit spreads widen", "credit", "", 0),
    ("NVIDIA bankruptcy filing", "credit", "NVDA FUND", 0.25),
    ("US regulator reviews NVDA transaction", "regulation", "NVDA FUND", 0.25),
    ("Antitrust probe at unrelated company", "regulation", "", 0),
    ("Semiconductor export controls affect NVIDIA", "trade", "NVDA FUND", 0.25),
    ("NVDA faces sanctions", "trade", "NVDA FUND", 0.25),
    ("NVIDIA supply chain warning", "supply", "NVDA FUND", 0.25),
    ("Stronger USD weighs on NVIDIA", "currency", "NVDA FUND", 0.25),
    ("Weaker dollar supports foreign sales", "currency", "", 0),
    ("Bitcoin exchange halts withdrawals", "crypto", "BTC", 0.3),
    ("Bitcoin regulation vote delayed", "regulation", "BTC", 0.3),
    ("Bitcoin and NVDA react to Fed decision", "rates", "NVDA FUND BTC", 0.55),
    ("FUND adjusts index methodology", None, "FUND", 0.5),
    ("FUND and NVIDIA guidance update", "guidance", "NVDA FUND", 0.7),
    ("Unemployment rises", "growth", "", 0),
    ("New payrolls data point to slowdown", "growth", "", 0),
    ("GDP report corrected", "growth", "", 0),
    ("NVIDIA affected by recession", "growth", "NVDA FUND", 0.25),
    ("Fiscal incentives for NVDA", "fiscal", "NVDA FUND", 0.25),
    ("Local sports team wins cup", None, "", 0),
    ("Apple growers report bumper harvest", None, "", 0),
    ("Unknown firm issues statement", None, "", 0),
    ("NVDA conference agenda", None, "NVDA FUND", 0.25),
    ("Bitcoin report disputed by second publisher", "crypto", "BTC", 0.3),
    (
        "NVDA earnings corrected after conflicting figures",
        "earnings",
        "NVDA FUND",
        0.25,
    ),
    ("Duplicate publication of NVIDIA revenue release", "earnings", "NVDA FUND", 0.25),
]


@pytest.mark.parametrize("title,channel,linked,identified", CASES)
def test_projection(title, channel, linked, identified):
    reg = {
        k: {"ticker": k, "name": name, "kind": kind}
        for k, name, kind in [
            ("NVDA", "NVIDIA", "equity"),
            ("BTC", "Bitcoin", "crypto"),
            ("FUND", "Test Basket", "etf"),
            ("AAPL", "Apple", "equity"),
        ]
    }
    weights = {"NVDA": 0.2, "BTC": 0.3, "FUND": 0.5}
    at = datetime(2024, 1, 2, tzinfo=UTC).isoformat()
    raw = lc._article({"title": title, "source": "synthetic", "published_at": at})
    composition = {
        "fund": "FUND",
        "weights": {"NVDA": 0.1},
        "observed_at": at,
        "evidence": "synthetic",
    }
    row = lc._exposure(raw, weights, reg, lc._index(reg), [], [composition])
    if "disputed" in title or "conflicting" in title:
        row["possible_conflicting_events"] = ["other"]
    analysis = econ.enrich(row, weights, reg)
    assert set(row["evidence"]) == set(linked.split())
    assert row["exposure"] == pytest.approx(sum(weights[k] for k in linked.split()))
    assert row["capital"]["identified"] == pytest.approx(identified)
    assert (analysis["transmission"] or {}).get("id") == channel
    if channel:
        assert all(
            analysis["transmission"][k] for k in ("condition", "countercase", "watch")
        )
    assert (
        analysis["expected_return"] is None
        and analysis["surprise"]["standardized"] is None
    )
    assert all(a["direction"] == "unknown" for a in analysis["affected_assets"])
    if not linked:
        assert analysis["portfolio_level"] == "unknown"
    if row.get("possible_conflicting_events"):
        assert all(a["qualitative_level"] == "C" for a in analysis["affected_assets"])
