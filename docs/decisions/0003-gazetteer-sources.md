# 0003. Gazetteer boundary sources and admin levels

* Status: accepted
* Date: 2026-12-08

## Context

We need all level-1 and level-2 administrative units of Turkey, Iraq, Iran and
Syria, under an open licence, reproducibly. The brief prefers geoBoundaries
(CC BY 4.0) or OCHA HDX COD-AB, with OpenStreetMap as alternative, and asks us to
verify admin levels from the data instead of assuming them.

## Decision

Use **geoBoundaries gbOpen**, pinned to snapshot
`1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc`, ADM1 as level 1
and ADM2 as level 2 for all four countries. For Iraq ADM2 and Syria ADM1/ADM2,
geoBoundaries redistributes the OCHA COD-AB data, so this also covers the OCHA option.
URLs, licences, attributions and expected counts are in
`config/gazetteer_sources.yaml`.

### Verification (2026-12-08)

The simplified files were downloaded and inspected (feature counts, properties,
names, duplicates, parent assignment by point-in-polygon):

| Country | ADM | Features | Units after merge | Official count | Canonical name in metadata |
| --- | --- | --- | --- | --- | --- |
| TUR | 1 | 81 | 81 | 81 il | province |
| TUR | 2 | 973 | 973 | 973 ilçe | Districts |
| IRQ | 1 | 18 | 18 | 19 incl. Halabja | Governorates (muḥāfaẓāt) |
| IRQ | 2 | 101 | 101 | — | Districts |
| IRN | 1 | 32 | 31 | 31 ostan | ostānhā / provinces |
| IRN | 2 | 432 | 432 | more since 2017 | Shahrestan |
| SYR | 1 | 14 | 14 | 14 muhafaza | Governorate |
| SYR | 2 | 61 | 61 | — | District |

ADM3 exists for Iran (bakhsh) and Syria (sub-district), which confirms that ADM2
is the right level 2 (shahrestan / mintaqa), not ADM3.

Findings that shaped the importer:

* **ADM2 files have no parent field.** The parent province is found spatially
  (the province containing the district's point-on-surface; largest overlap as
  fallback).
* **Duplicate names:** 23 district names repeat across Turkish provinces (Gölbaşı,
  Ereğli, …). Features are therefore merged only when they share a non-empty ISO
  code (Mazandaran, IR-21, is split into two features), or when they have the same
  name **and** the same parent.
* **Source error:** the IRN ADM2 file has two "Paveh" features; one lies in
  Tehran province and is mislabelled. Imported as two units; moderator fix needed.
* **Halabja** is not a governorate in the source (it is the district "Halabcha" in
  Sulaymaniyah).
* **Metadata counts disagree with the files** (TUR ADM2 999 vs 973; IRN ADM1 33 vs
  32). We trust the files and pin expected counts; the importer aborts on mismatch.
* **Licences are mixed** (CC0, CC BY 3.0 IGO, CC BY-SA 2.0, ODbL 1.0), not the
  CC BY 4.0 the brief hoped for. ODbL parts make the gazetteer a derived database
  under ODbL share-alike when distributed (see docs/geography.md).

### Kurdish names

Taken from existing OSM tags (`name:ku`, `name:kmr`, `name:ckb`, `name:diq`,
`name:zza`) through the Overpass API (overpass-api.de, Germany), cached, with the
relation id stored per name. OSM admin levels per country are configured
(`osm_admin_levels`) and must be confirmed from the match report printed by
`import_osm_names`. Unclear matches stay pending for moderators.

### Web geometry

`geom_web` uses geoBoundaries' own simplified files, which are simplified with
topology preserved across shared borders (mapshaper). A per-unit
`simplify(preserve_topology=True)` is only a fallback, because simplifying units
one by one opens gaps between neighbours.

## Consequences

* Iran level 2 is out of date (2017) and Halabja is missing as a governorate.
  When better sources appear (e.g. a newer OCHA COD-AB for Iran or Iraq), add them
  in the config, bump the gazetteer version and re-import; ids stay stable.
* A re-import overwrites official Latin names from the source. A small
  "name corrections" file for moderator fixes that survive re-imports is planned
  for milestone 6.
* Download size about 100 MB per full import; cached for offline re-runs.

## Alternatives considered

* **OSM admin boundaries directly:** most up to date, but a heavy extraction
  pipeline (osmium, multipolygon assembly) and inconsistent admin levels; also ODbL.
* **OCHA HDX COD-AB directly:** good for Iraq and Syria, but no COD-AB for Turkey,
  and HDX downloads are less stable to pin than geoBoundaries snapshots.
