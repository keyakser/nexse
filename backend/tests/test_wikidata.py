"""Pure tests for the Wikidata name import helpers (no network)."""

from nexse.gazetteer import wikidata as wd
from nexse.gazetteer.names import localized


def unit(qid="Q1", **labels):
    return wd.WdUnit(qid, labels=labels)


def test_clean_strips_admin_words_only():
    assert wd.clean("Kuluncak District") == "Kuluncak"
    assert wd.clean("Mardin ili") == "Mardin"
    assert wd.clean("محافظة أربيل") == "أربيل"
    assert wd.clean("Parêzgeha Hewlêr") == "Hewlêr"
    # An inflected name after the ezafe stays whole.
    assert wd.clean("Parêzgeha Mêrdînê") == "Parêzgeha Mêrdînê"
    assert wd.clean("District") == "District"
    assert wd.clean("Rıha (wılayet)") == "Rıha"
    assert wd.clean("Wılayetê Çoligi") == "Wılayetê Çoligi"  # oblique: kept whole
    assert wd.clean("Wılayetê Dêrsım") == "Dêrsım"


def test_norm_and_iso():
    assert wd.norm("Erbil Governorate") == wd.norm("erbil")
    assert wd.norm("Kızıltepe (district)") == wd.norm("Kiziltepe")
    assert wd.iso_key("syr-ha") == "SY-HA"
    assert wd.iso_key("TR-47") == "TR-47"


def test_match_district_exact_fuzzy_and_ambiguous():
    a, b = unit("Q1", en="Kızıltepe"), unit("Q2", en="Nusaybin")
    m = wd.match_district(["Kiziltepe"], [a, b])
    assert m and m.unit is a and m.exact
    m = wd.match_district(["Nusaybinn"], [a, b])
    assert m and m.unit is b and not m.exact
    # Two exact matches: no guess.
    assert wd.match_district(["Kiziltepe"], [a, unit("Q3", en="Kızıltepe")]) is None
    assert wd.match_district(["Somewhere else"], [a, b]) is None


def test_kurdish_names_accept_only_exact_in_expected_script():
    u = unit(ku="Mêrdîn", ckb="مێردین", diq="مێردین")
    names = {n.variety: n for n in wd.kurdish_names(u, exact=True)}
    assert names["kmr"].auto_accept and names["ckb"].auto_accept
    assert not names["zza"].auto_accept  # Zazaki label in Arabic script: moderator decides
    assert not any(n.auto_accept for n in wd.kurdish_names(u, exact=False))


def test_display_names_check_script():
    u = unit(en="Erbil", tr="Erbil", ar="أربيل", fa="Erbil")
    assert wd.display_names(u) == {"en": "Erbil", "tr": "Erbil", "ar": "أربيل"}


def test_localized_prefers_script():
    out = localized(
        {"en": "Erbil"},
        [
            {"variety": "ckb", "script": "latn", "name": "Hewlêr"},
            {"variety": "ckb", "script": "arab", "name": "ھەولێر"},
            {"variety": "kmr", "script": "latn", "name": "Hewlêr"},
        ],
    )
    assert out == {"en": "Erbil", "ckb": "ھەولێر", "kmr": "Hewlêr"}


# --- Wîkîferheng -------------------------------------------------------------

from nexse.gazetteer import wiktionary as wk  # noqa: E402

KERBORAN = """== {{ziman|ku}} ==
=== Serenav ===
# {{navçe|ku}} Bajarokek e li [[parêzgeh]]a [[Mêrdîn]]ê li [[Bakurê Kurdistanê]].
==== Werger ====
* {{Z|tr}}: {{W+|tr|Dargeçit}}
== {{ziman|tr}} ==
* {{Z|tr}}: {{W|tr|Other}}
"""

QUDS = """== {{ziman|ku}} ==
# {{f|ku|bajar}} Bajarek e ku hem [[Filistîn]] hem jî [[Îsraîl]] îddîa dikin.
* {{Z|fa}}: {{W+|fa|قُدْس|tr=qods}}
* {{Z|en}}: {{W+|en|Jerusalem}}
"""


def test_parse_entry_reads_only_the_kurmanji_section():
    e = wk.parse_entry("Kerboran", KERBORAN, {"district"})
    assert e and e.translations == {"tr": ["Dargeçit"]}
    assert "Mêrdîn" in e.links
    assert wk.parse_entry("کەرکووک", KERBORAN, set()) is None  # not a Kurmanji (Latin) headword
    assert wk.parse_entry("X", "== {{ziman|en}} ==\nfoo", set()) is None


def test_match_unique_with_province_tiebreak_and_conflicts():
    e = wk.parse_entry("Kerboran", KERBORAN, {"district"})
    a = wk.UnitKeys("tr.mardin.dargecit", frozenset({wd.norm("Dargeçit")}), "tr.mardin")
    b = wk.UnitKeys("tr.x.dargecit", frozenset({wd.norm("Dargeçit")}), "tr.x")
    assert wk.match([e], [a], "TR", ("district",)) == {a.id: e}
    assert wk.match([e], [a, b], "TR", ("district",)) == {}  # ambiguous
    assert wk.match([e], [a, b], "TR", ("district",), {"Mêrdîn": "tr.mardin"}) == {a.id: e}

    q = wk.parse_entry("Quds", QUDS, {"town"})
    qods = wk.UnitKeys(
        "ir.tehran.qods",
        frozenset({wd.norm("قدس")}),
        "ir.tehran",
        (("en", frozenset({wd.norm("Qods")})), ("fa", frozenset({wd.norm("قدس")}))),
    )
    assert wk.match([q], [qods], "IR", ("town",)) == {}  # Jerusalem, not Qods


def test_localized_prefers_wiktionary_over_wikidata():
    out = localized(
        {},
        [
            {"variety": "kmr", "script": "latn", "name": "Erzîrom", "source": "wikidata"},
            {"variety": "kmr", "script": "latn", "name": "Erzirom", "source": "wiktionary"},
        ],
    )
    assert out["kmr"] == "Erzirom"
