# 0009. Machine-draft UI translations; Wikidata labels for place names

* Status: accepted
* Date: 2026-12-08

## Context

The original brief said Kurdish UI strings and place names are never generated
by software. With only English and Turkish complete, five of seven languages in
the language picker showed English. The maintainer asked for every UI string to
be translated, and for place names on the map to follow the UI language.

## Decision

* UI strings for kmr, ckb, zza, ar and fa are machine drafts, marked as such in
  `locales/README.md`, to be reviewed by native speakers.
* Place names are **not** generated. They come from Wikidata labels (CC0),
  matched to our units by name; only exact matches are shown, Kurdish names are
  auto-accepted only on an exact match in the expected script, everything else
  waits for a moderator.
* Kurmanji place names are taken from Wîkîferheng (ku.wiktionary.org, CC BY-SA
  4.0, compatible with the dataset licence) and preferred over Wikidata labels;
  each name keeps its source page in `source_ref`.
* Corpus data (prompt sentences) remains human-written only. This decision
  covers the interface, not the dataset.

## Consequences

* Draft translations may contain errors; feedback is welcome through the usual
  channels.
* `import_wikidata_names` queries query.wikidata.org once, at import time, from
  the server. Visitors' browsers never contact Wikidata.

## Privacy trade-offs (if any)

None: the import is an admin command, no visitor data is involved.
