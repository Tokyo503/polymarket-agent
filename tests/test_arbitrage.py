"""Regression tests for ladder detection. Run: python -m pytest tests -q (or python tests/test_arbitrage.py)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import arbitrage as a  # noqa: E402


def market(mid, question, title, end, bid=0.4, ask=0.41):
    return {"id": mid, "question": question, "groupItemTitle": title, "endDate": end, "active": True,
            "closed": False, "clobTokenIds": f'["y{mid}", "n{mid}"]', "bestBid": bid, "bestAsk": ask}


def test_sports_spreads_are_not_ladders():
    # The bug of 2026-11-20: "under" was found inside "Thunder" and spreads became a reversed ladder.
    e = {"title": "Pelicans vs. Thunder", "tags": [{"slug": "nba"}], "markets": [
        market(1, "Spread: Thunder (-12.5)", "Spread -12.5", "2026-11-21T00:00:00Z"),
        market(2, "Spread: Thunder (-40.5)", "Spread -40.5", "2026-11-21T00:00:00Z")]}
    assert a._ladder_groups(e) == []
    e["tags"], e["title"] = [], "Thunder spreads"  # even without sports tags: signed numbers are refused
    assert a._ladder_groups(e) == []


def test_reach_threshold_direction():
    e = {"title": "What price will Bitcoin hit in November?", "markets": [
        market(1, "Will Bitcoin reach $90,000 in November?", "↑ 90,000", "2026-12-01T00:00:00Z"),
        market(2, "Will Bitcoin reach $95,000 in November?", "↑ 95,000", "2026-12-01T00:00:00Z")]}
    (g,) = a._ladder_groups(e)
    assert g["direction"] == -1 and [l["value"] for l in g["legs"]] == [90000, 95000]


def test_dates_without_year_take_their_own_market_year():
    # The bug of 2026-11-19: "November 30" took the event's year (2027) and sorted after June 2027.
    e = {"title": "Iran leadership change by...?", "endDate": "2027-07-01T00:00:00Z", "markets": [
        market(1, "Iran leadership change by November 30?", "November 30", "2026-12-01T04:00:00Z"),
        market(2, "Iran leadership change by June 30, 2027?", "June 30, 2027", "2027-07-01T04:00:00Z")]}
    (g,) = a._ladder_groups(e)
    assert g["direction"] == 1 and [l["title"] for l in g["legs"]] == ["November 30", "June 30, 2027"]


def test_direction_check_rejects_a_ladder_the_market_orders_the_other_way():
    g = {"direction": 1, "legs": [{"yes_token": f"y{i}"} for i in range(4)]}
    falling = {f"y{i}": {"bid": (0.8 - 0.2 * i, 10), "ask": (0.81 - 0.2 * i, 10)} for i in range(4)}
    rising = {f"y{i}": {"bid": (0.1 + 0.2 * i, 10), "ask": (0.11 + 0.2 * i, 10)} for i in range(4)}
    assert not a._direction_agrees(g, falling)
    assert a._direction_agrees(g, rising)


def test_duplicates_need_same_rules_and_dates():
    rules = "This market resolves YES if the Fed cuts rates at its December meeting." * 3
    def ev(eid, end, desc):
        m = market(eid * 10, "Fed rate cut in December?", None, end)
        m["description"] = desc
        return {"id": eid, "title": f"event {eid}", "markets": [m]}
    same = [ev(1, "2026-12-10T00:00:00Z", rules), ev(2, "2026-12-10T12:00:00Z", rules)]
    assert len(a._duplicate_groups(same)) == 1
    other_date = [ev(1, "2026-12-10T00:00:00Z", rules), ev(2, "2027-01-30T00:00:00Z", rules)]
    assert a._duplicate_groups(other_date) == []
    other_rules = [ev(1, "2026-12-10T00:00:00Z", rules),
                   ev(2, "2026-12-10T00:00:00Z", "Resolves YES only on an emergency cut before the meeting.")]
    assert a._duplicate_groups(other_rules) == []
    # the 2026-11-20 near-miss: one generic question in many different esports matches
    generic = [ev(i, "2026-12-10T00:00:00Z", rules) for i in range(1, 6)]
    assert a._duplicate_groups(generic) == []
    for e in same:
        e["title"] = "Team A vs Team B"
    assert a._duplicate_groups(same) == []


def _nr_event(markets):
    return {"id": 1, "title": "Who wins?", "negRisk": True, "markets": markets}


def test_negrisk_skips_outcomes_already_resolved_no():
    open1 = market(1, "Will A win?", "A", "2026-12-31T00:00:00Z")
    open2 = market(2, "Will B win?", "B", "2026-12-31T00:00:00Z")
    dropped = {**market(3, "Will C win?", "C", "2026-12-31T00:00:00Z"), "closed": True, "active": False,
               "outcomePrices": '["0", "1"]'}
    g = a._negrisk_group(_nr_event([open1, open2, dropped]))
    assert g and [l["market_id"] for l in g["legs"]] == ["1", "2"] and g["resolved_no"] == 1


def test_negrisk_rejects_event_with_a_closed_yes_or_unclear_outcome():
    open1 = market(1, "Will A win?", "A", "2026-12-31T00:00:00Z")
    open2 = market(2, "Will B win?", "B", "2026-12-31T00:00:00Z")
    for prices in ('["1", "0"]', '["0.5", "0.5"]', None):
        closed = {**market(3, "Will C win?", "C", "2026-12-31T00:00:00Z"), "closed": True,
                  "outcomePrices": prices}
        assert a._negrisk_group(_nr_event([open1, open2, closed])) is None, prices


def test_negrisk_needs_two_open_outcomes_and_no_augmented_events():
    open1 = market(1, "Will A win?", "A", "2026-12-31T00:00:00Z")
    dropped = {**market(3, "Will C win?", "C", "2026-12-31T00:00:00Z"), "closed": True,
               "outcomePrices": '["0", "1"]'}
    assert a._negrisk_group(_nr_event([open1, dropped])) is None
    open2 = market(2, "Will B win?", "B", "2026-12-31T00:00:00Z")
    assert a._negrisk_group({**_nr_event([open1, open2]), "negRiskAugmented": True}) is None


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
