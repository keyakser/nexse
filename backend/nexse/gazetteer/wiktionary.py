"""Kurmanji place names from Wîkîferheng (ku.wiktionary.org).

Entries in the categories "Parêzgeh / Navçe / Bajar bi kurmancî" are Kurmanji
headwords for provinces, districts and towns. Their translation tables
(``{{W|tr|Mardin}}``) say which official name they stand for, and district
definitions usually link their province ("li parêzgeha [[Mêrdîn]]ê"). Nothing
is generated: the headword is stored as written, with its page as source.
"""

from __future__ import annotations

import difflib
import re
import urllib.parse
from dataclasses import dataclass, field
from typing import Any

from nexse.gazetteer.wikidata import norm
from nexse.lib.scripts import LATIN, detect_script

API = "https://ku.wiktionary.org/w/api.php"
PAGE_URL = "https://ku.wiktionary.org/wiki/"
LICENSE = "CC-BY-SA-4.0"
LICENSE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"

# kind -> category
CATEGORIES = {
    "province": "Kategorî:Parêzgeh bi kurmancî",
    "district": "Kategorî:Navçe bi kurmancî",
    "town": "Kategorî:Bajar bi kurmancî",
}

# Which translation languages identify a unit in each country (plus English).
COUNTRY_LANGS = {"TR": ("tr", "en"), "IR": ("fa", "en"), "IQ": ("ar", "en"), "SY": ("ar", "en")}

_KU_SECTION = re.compile(r"^==\s*\{\{ziman\|ku\}\}\s*==\s*$", re.M)
_NEXT_LANG = re.compile(r"^==[^=].*$", re.M)
_TRANSLATION = re.compile(r"\{\{W\+?\|([a-z-]+)\|([^|}]+)")
_LINK = re.compile(r"\[\[([^\]|#]+)(?:\|[^\]]*)?\]\]")
_INVISIBLE = re.compile("[​-‏‪-‮⁦-⁩]")


def members_url(category: str, cont: str = "") -> str:
    params = {
        "action": "query",
        "format": "json",
        "formatversion": "2",
        "list": "categorymembers",
        "cmtitle": category,
        "cmnamespace": "0",
        "cmlimit": "500",
    }
    if cont:
        params["cmcontinue"] = cont
    return f"{API}?{urllib.parse.urlencode(params)}"


def content_url(titles: list[str]) -> str:
    params = {
        "action": "query",
        "format": "json",
        "formatversion": "2",
        "prop": "revisions",
        "rvprop": "content|ids",
        "rvslots": "main",
        "titles": "|".join(titles),
    }
    return f"{API}?{urllib.parse.urlencode(params)}"


@dataclass
class Entry:
    title: str
    kinds: set[str] = field(default_factory=set)
    translations: dict[str, list[str]] = field(default_factory=dict)
    links: list[str] = field(default_factory=list)  # pages linked from the definitions
    definition: str = ""
    revision: int = 0

    def keys(self, country: str) -> set[str]:
        langs = COUNTRY_LANGS.get(country, ("en",))
        out = {norm(t) for lang in langs for t in self.translations.get(lang, [])}
        out.discard("")
        return out


def kurmanji_section(wikitext: str) -> str:
    m = _KU_SECTION.search(wikitext or "")
    if not m:
        return ""
    rest = wikitext[m.end() :]
    nxt = _NEXT_LANG.search(rest)
    return rest[: nxt.start()] if nxt else rest


def parse_entry(title: str, wikitext: str, kinds: set[str], revision: int = 0) -> Entry | None:
    """Entry for a Kurmanji headword, or None if it is not a usable place name."""
    if detect_script(title) != LATIN:
        return None
    ku = kurmanji_section(wikitext)
    if not ku:
        return None
    e = Entry(title=title, kinds=set(kinds), revision=revision)
    for lang, value in _TRANSLATION.findall(ku):
        value = _INVISIBLE.sub("", value).strip()
        if value:
            e.translations.setdefault(lang, []).append(value)
    for line in ku.splitlines():
        if line.startswith("#") and not line.startswith(("#:", "#*")):
            e.links += [t.strip() for t in _LINK.findall(line)]
            e.definition += line + "\n"
    return e


def parse_members(data: dict[str, Any]) -> tuple[list[str], str]:
    titles = [m["title"] for m in data.get("query", {}).get("categorymembers", [])]
    return titles, data.get("continue", {}).get("cmcontinue", "")


def parse_contents(data: dict[str, Any]) -> dict[str, tuple[str, int]]:
    out = {}
    for p in data.get("query", {}).get("pages", []):
        revs = p.get("revisions") or []
        if revs:
            out[p["title"]] = (revs[0]["slots"]["main"].get("content", ""), revs[0].get("revid", 0))
    return out


OFFICIAL_LANG = {"TR": "tr", "IR": "fa", "IQ": "ar", "SY": "ar"}


@dataclass(frozen=True)
class UnitKeys:
    id: str
    keys: frozenset[str]
    province_id: str = ""
    by_lang: tuple[tuple[str, frozenset[str]], ...] = ()

    def conflicts(self, e: Entry, local_links: frozenset[str] = frozenset()) -> bool:
        """True if the entry's translation in some language clearly names another place.

        ("Quds" translates Persian قدس, like Iran's Qods district, but its English
        translation is Jerusalem.) Spelling variants (Arbil / Erbil) are not conflicts.
        Translation tables mix senses ("Kop": Bulanık, but also "peak"), so an entry
        whose definition places it in Kurdistan or links another place entry is
        trusted on its matching translation alone.
        """
        if "kurdistan" in e.definition.casefold() or local_links & set(e.links):
            return False
        for lang, ours in self.by_lang:
            theirs = {norm(t) for t in e.translations.get(lang, [])} - {""}
            if not theirs or not ours or theirs & ours:
                continue
            best = max(difflib.SequenceMatcher(None, a, b).ratio() for a in theirs for b in ours)
            if best < 0.6:
                return True
        return False


def lang_keys(unit: Any, country: str) -> tuple[tuple[str, frozenset[str]], ...]:
    out: dict[str, set[str]] = {}
    for lang, name in (unit.display_names or {}).items():
        out.setdefault(lang, set()).add(norm(name))
    if unit.official_name:
        out.setdefault(OFFICIAL_LANG.get(country, "en"), set()).add(norm(unit.official_name))
    if unit.official_name_latin:
        out.setdefault("en", set()).add(norm(unit.official_name_latin))
    return tuple(sorted((k, frozenset(v - {""})) for k, v in out.items()))


def unit_keys(unit: Any) -> set[str]:
    names = [unit.official_name, unit.official_name_latin, *(unit.display_names or {}).values()]
    out = {norm(n) for n in names if n}
    out.discard("")
    return out


def match(
    entries: list[Entry],
    units: list[UnitKeys],
    country: str,
    prefer: tuple[str, ...],
    province_of_entry: dict[str, str] | None = None,
) -> dict[str, Entry]:
    """unit id -> entry. Unique matches only; entries of a preferred kind win.

    ``province_of_entry`` (entry title -> our province id) breaks ties between
    districts with the same name in different provinces.
    """
    out: dict[str, Entry] = {}
    # Links to other place entries (provinces, districts, towns of the region).
    place_titles = frozenset(x.title for x in entries)
    for kind in prefer:
        pool = [e for e in entries if kind in e.kinds]
        hits: dict[str, list[Entry]] = {}
        for e in pool:
            keys = e.keys(country)
            if not keys:
                continue
            local = frozenset(province_of_entry or {}) | place_titles
            cands = [u for u in units if u.keys & keys and not u.conflicts(e, local)]
            if len(cands) > 1 and province_of_entry:
                parents = {province_of_entry[link] for link in e.links if link in province_of_entry}
                cands = [u for u in cands if u.province_id in parents] if parents else cands
            if len(cands) == 1:
                hits.setdefault(cands[0].id, []).append(e)
        for uid, es in hits.items():
            if uid in out:
                continue
            titles = {e.title for e in es}
            if len(titles) == 1:  # two different headwords for one unit: leave it to a moderator
                out[uid] = es[0]
    return out
