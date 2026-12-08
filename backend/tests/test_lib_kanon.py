import pytest

from nexse.lib.kanon import (
    DISTRICT,
    HIDDEN,
    PROVINCE,
    Disclosure,
    Placement,
    disclose,
    disclose_all,
    district_counts,
    province_counts,
    public_districts,
)


def P(c, prov, dist):
    return Placement(contributor=c, province=prov, district=dist)


def test_counts_distinct_contributors():
    ps = [P("a", "p1", "d1"), P("a", "p1", "d1"), P("b", "p1", "d1"), P("c", "p1", None)]
    assert district_counts(ps) == {"d1": 2}
    assert province_counts(ps) == {"p1": 3}


def test_public_districts_threshold():
    ps = [P(c, "p1", "d1") for c in "abc"] + [P(c, "p1", "d2") for c in "de"]
    assert public_districts(ps, k=3) == {"d1"}
    assert public_districts(ps, k=2) == {"d1", "d2"}


def test_district_level_when_threshold_met():
    ps = [P(c, "p1", "d1") for c in "abc"]
    out = disclose_all(ps, k=3)
    assert out["a"] == Disclosure(DISTRICT, "p1", "d1")


def test_generalised_to_province_when_district_small():
    ps = [P("a", "p1", "d1"), P("b", "p1", "d2"), P("c", "p1", None)]
    out = disclose_all(ps, k=3)
    assert out["a"] == Disclosure(PROVINCE, "p1", None)
    assert out["c"] == Disclosure(PROVINCE, "p1", None)


def test_hidden_when_province_small_too():
    ps = [P("a", "p1", "d1"), P("b", "p1", "d1"), P("c", "p2", "d3")]
    out = disclose_all(ps, k=3)
    assert out["a"].level == HIDDEN
    assert out["a"].province is None and out["a"].district is None
    assert out["c"].level == HIDDEN


def test_mixed_public_and_generalised_in_same_province():
    ps = [P(c, "p1", "d1") for c in "abc"] + [P("x", "p1", "d2")]
    out = disclose_all(ps, k=3)
    assert out["a"].level == DISTRICT
    assert out["x"] == Disclosure(PROVINCE, "p1", None)


def test_k_one_shows_every_district():
    out = disclose_all([P("a", "p1", "d1")], k=1)
    assert out["a"].level == DISTRICT


def test_disclose_with_missing_counts_defaults_to_hidden():
    assert disclose(P("a", "p1", "d1"), {}, {}, k=3).level == HIDDEN


@pytest.mark.parametrize("fn", [public_districts, disclose_all])
def test_invalid_k(fn):
    with pytest.raises(ValueError):
        fn([], k=0)


def test_invalid_k_disclose():
    with pytest.raises(ValueError):
        disclose(P("a", "p", "d"), {}, {}, k=0)


def test_withdrawal_can_push_district_below_threshold():
    ps = [P(c, "p1", "d1") for c in "abc"]
    assert disclose_all(ps)["a"].level == DISTRICT
    remaining = [p for p in ps if p.contributor != "c"]
    assert disclose_all(remaining)["a"].level == HIDDEN
