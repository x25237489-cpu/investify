import pandas as pd

from investify import universe as uni


def test_yahoo_symbols():
    assert uni.yahoo_symbol("VOD") == "VOD.L"
    assert uni.yahoo_symbol("BT.A") == "BT-A.L"
    assert uni.yahoo_symbol("RR.") == "RR.L"


def test_parse_marks_investment_trusts_as_funds():
    table = pd.DataFrame({"Company": ["Acme", "Big Trust"], "Ticker": ["ACM", "BTR"],
                          "FTSE Industry Classification Benchmark sector[13]": ["Media", "Investment Trusts"]})
    out = uni._parse(table, "FTSE 250")
    assert [l.ticker for l in out] == ["ACM.L", "BTR.L"]
    assert not out[0].is_fund and out[1].is_fund


def test_snapshot_has_ftse_350():
    listings = uni.load_snapshot()
    assert len(listings) >= 300
    assert all(l.ticker.endswith(".L") for l in listings)
