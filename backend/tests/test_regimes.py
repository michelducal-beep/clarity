from datetime import date

import pytest

import regimes


def test_macro_question_selects_observations_by_topic():
    codes=regimes.requested_series(
        "Assume inflation falls, unemployment rises, and long-term Treasury yields increase."
    )
    assert {"CPIAUCSL","CPILFESL","PCEPI","UNRATE","PAYEMS","CES0500000003",
            "DGS10","DGS2","DGS3MO","DGS30","T10YIE","DFII10"} <= set(codes)
    assert not {"GDP","GDPC1","PCE"} & set(codes)


def test_macro_quarterly_growth_series_and_dated_changes():
    assert {"GDP","GDPC1","PCE","INDPRO"} <= set(regimes.requested_series("GDP growth and consumption"))
    observations={
        "2025-03-01":100.0,
        "2025-12-01":110.0,
        "2026-03-01":115.0,
    }
    result=regimes.changes("PCEPI",observations)
    assert result["1y"]["previous_date"]=="2025-03-01"
    assert result["1y"]["observed"]=="2026-03-01"
    assert result["1y"]["change"]==15.0
    assert result["1y"]["relative_change"]==pytest.approx(0.15)


def test_added_fred_series_are_parsed_with_nonfuture_observations():
    raw=b"observation_date,GDP\n2025-01-01,29000.0\n2027-01-01,30000.0\n"
    assert regimes.parse("GDP",raw,date(2026,12,22))=={"2025-01-01":29000.0}
