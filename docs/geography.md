# Geography in Nexşe

This page explains which places Nexşe knows about, where the boundaries come from,
and the rules that keep the map politically neutral and safe for contributors.

## Two levels, four countries

Everything is modelled as **country → level 1 → level 2**. The code uses generic
names (`Province` = level 1, `District` = level 2). The UI shows each country's own
terms, stored per country in the database (`Country.level1_terms`, `level2_terms`):

| Country | Level 1 | Level 2 |
| --- | --- | --- |
| Turkey | il | ilçe |
| Iraq | governorate (muhafaza / parêzga) | district (qada / qeza) |
| Iran | province (ostan / parêzga) | county (shahrestan) |
| Syria | governorate (muhafaza) | district (mintaqa) |

Adding a country later (for example for diaspora communities) is a data change: a
row in `Country` and an entry in `config/gazetteer_sources.yaml`. No code changes.

## Every unit is loaded

All provinces and districts of all four countries are imported, not only the core
Kurdish-speaking ones. No speaker is excluded by a hard-coded list, including
speakers from central Anatolia, Khorasan in north-east Iran, or large cities.

`config/focus_regions.yaml` (maintained by the project team) only decides the
**default map view** and which provinces the picker **suggests first**. The seeded
list is a draft that the team must verify. For central Anatolia, the team still has
to name the districts; none were filled in by developers.

## "Where your speech comes from"

The picker asks which province and district **your speech comes from**, not where
you live. A speaker born in Hakkari who lives in Istanbul picks Hakkari. An optional
second question, "Where do you live now?", is stored at country level only.

An optional free-text place (village, valley) is private: moderators may use it to
check the district, but it is never shown and never released.

Nexşe never stores coordinates, never asks for browser geolocation, and never shows
anything finer than district level.

## Boundary sources

Decided in [ADR 0003](decisions/0003-gazetteer-sources.md). All boundaries come from
**geoBoundaries gbOpen**, pinned to one snapshot, with the following upstream sources:

| Country | Level | Upstream source | Licence | Units |
| --- | --- | --- | --- | --- |
| Turkey | 1 | OpenStreetMap | CC BY-SA 2.0 (as stated by geoBoundaries) | 81 |
| Turkey | 2 | OpenStreetMap, OSM Boundaries | ODbL 1.0 | 973 |
| Iraq | 1 | geoBoundaries, Wikimedia Commons | CC0 1.0 | 18 |
| Iraq | 2 | Iraq Central Statistics Office, OCHA | CC BY 3.0 IGO | 101 |
| Iran | 1 | OpenStreetMap (Wambacher) | ODbL 1.0 | 31 |
| Iran | 2 | OpenStreetMap (Wambacher), state of 2017 | ODbL 1.0 | 432 |
| Syria | 1 | UN Cartographic Section, OCHA ROSC | CC BY 3.0 IGO | 14 |
| Syria | 2 | UN Cartographic Section, OCHA ROSC | CC BY 3.0 IGO | 61 |

The import command records, for every file: URL, licence, attribution, import date,
SHA-256 checksum and unit count (`GazetteerSource`). It refuses to run if a file does
not contain the number of units we verified.

### Licence consequences

Parts of the gazetteer are derived from OpenStreetMap under the **ODbL**. The
gazetteer as a database must therefore be offered under the ODbL when it is
distributed, with the attribution "© OpenStreetMap contributors". Kurdish names
taken from OSM tags carry the same obligation. Map pages show the attributions of
all sources. Dataset releases include district ids and names, so the release
DATASHEET (milestone 7) repeats these attributions.

### Known gaps in the sources

* **Halabja (Iraq)** is a separate governorate in practice, but the boundary source
  still shows it as the district "Halabcha" in Sulaymaniyah governorate. Nexşe
  follows the source. When a source with Halabja as a governorate is imported, the
  district keeps its id and the new governorate is added; nothing is lost.
* **Iran level 2** reflects 2017. Counties created since then are missing.
* **A mislabelled feature in the Iran level 2 file**: two features are named
  "Paveh"; the one inside Tehran province is wrong and needs a moderator to fix
  its name.
* The geoBoundaries API metadata gives different unit counts (Turkey ADM2: 999,
  Iran ADM1: 33) from the files (973 and 31). Nexşe trusts the files, which match
  the official numbers.

## Versions and stable ids

Boundaries change, especially in Iraq and Syria. Every import creates a
`GazetteerVersion`. Ids such as `tr.diyarbakir.bismil` are derived once from the
name and then never change, even if the source renames the unit. A re-import
matches existing units by code, then by name within the same province, then by
spatial overlap. Units that disappear are marked `superseded_by` the unit that
overlaps them most, and are **never deleted**, so recordings never lose their
location. Superseded units are not offered in the picker.

Geometries: `geom` is the full-resolution polygon, `geom_web` is geoBoundaries'
topology-preserving simplified version (made with mapshaper), and `centroid` is a
point guaranteed to lie inside the unit, used for markers.

## Place names

Each unit has an **official name** (in the official script: Latin for Turkey,
Arabic for Iraq and Syria, Persian for Iran) and its Latin transliteration from the
boundary source. Kurdish names are stored separately (`PlaceName`), per variety and
script, each with its source:

* OpenStreetMap tags `name:ku`, `name:kmr` (Kurmanji), `name:ckb` (Sorani),
  `name:diq`, `name:zza` (Zazaki), imported by `import_osm_names`;
* lists supplied by the project team;
* moderators.

**No place name is invented, translated or transliterated by software.** A name
from OSM is accepted automatically only when the OSM element clearly is the same
unit (its Latin name matches ours after folding) and the name is in the expected
script. Everything else waits for a moderator. Units with no accepted Kurdish name
appear in the admin's **"missing Kurdish name"** queue.

Both names are shown side by side and both are searchable. Search ignores accents,
case and common spelling variants in both scripts: `Sirnak` finds `Şırnak`, `Hewler`
finds `Hewlêr`, and Arabic-script variants such as ي/ی/ێ, ك/ک, ه/ە/ھ are treated as
equal. The stored names are never changed.

## Political neutrality

* Only **official administrative boundaries** and country borders are drawn.
* No ethnic, historical or claimed territory lines are drawn, and no area is
  labelled as belonging to any group.
* The **Kurdistan Region of Iraq** may be shown because it is an official federal
  region under Iraq's constitution. It will be an optional map layer, **off by
  default**.
* Where a unit is administratively disputed, Nexşe follows the boundary source as it
  is and does not take a position. Examples: parts of Kirkuk, Nineveh (including
  Sinjar and Shekhan) and Diyala (including Khanaqin) governorates are disputed
  between the federal government and the Kurdistan Region. In these places Nexşe
  shows the boundaries of the source listed above.
* Focus regions are a convenience for finding places, not a statement about whose
  land anything is. Speakers from any district of the four countries can contribute.

## Why so cautious

A detailed map of where Kurdish speakers live could be misused. The k-anonymity
rule (a district is public only from 3 contributors), the private locality field,
and the refusal to collect coordinates all come from this. The reasoning is in the
[threat model](threat-model.md).
