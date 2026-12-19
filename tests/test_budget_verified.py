"""budget.summarize carries each BOM line's `verified` record and survives bad prices (T-190)."""
from hangar.budget import summarize

REC = {"by": "A", "date": "2026-12-08", "method": "webfetch", "evidence": "https://example.com"}


def test_verified_record_copied_unchanged_and_counted():
    s = summarize([{"id": "p01", "qty": 1, "unit_cost_usd": 5.0, "verified": REC},
                   {"id": "p02", "qty": 1, "unit_cost_usd": 3.0}], 100)
    assert s["rows"][0]["verified"] == REC
    assert s["rows"][1]["verified"] is None
    assert s["verified_count"] == 1 and s["unverified_count"] == 1
    assert s["total_usd"] == 8.0


def test_bad_price_or_qty_is_unpriced_not_an_error():
    items = [{"id": "p01", "qty": 1, "unit_cost_usd": "n/a"}, {"id": "p02", "qty": 1, "unit_cost_usd": -4.0},
             {"id": "p03", "qty": -2, "unit_cost_usd": 4.0}, {"id": "p04", "qty": "two", "unit_cost_usd": 4.0},
             {"id": "p05", "qty": 1, "unit_cost_usd": True}, {"id": "p06", "qty": 2, "unit_cost_usd": 7.0}]
    s = summarize(items, 100)
    assert s["unpriced"] == ["p01", "p02", "p03", "p04", "p05"]
    assert [r["cost_usd"] for r in s["rows"]] == [0, 0, 0, 0, 0, 14.0]
    assert s["total_usd"] == 14.0
