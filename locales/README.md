# UI translations

ICU MessageFormat strings, one JSON file per UI language. Keys are identical in
every file (checked by `backend/tests/test_locales.py`).

| File | Language | Direction | State |
| --- | --- | --- | --- |
| `en.json` | English | LTR | complete |
| `tr.json` | Turkish | LTR | complete |
| `kmr.json` | Kurmanji | LTR | **machine draft, needs native review** |
| `ckb.json` | Sorani | RTL | **machine draft, needs native review** |
| `zza.json` | Zazaki | LTR | **machine draft, needs native review** |
| `ar.json` | Arabic | RTL | **machine draft, needs native review** |
| `fa.json` | Persian | RTL | **machine draft, needs native review** |

The five draft files were machine-translated at the maintainer's request so the
site is usable in every language (see ADR 0009). Treat them as drafts: native
speakers are asked to review and correct them. New keys start as
`[TRANSLATION_NEEDED]` (shown in English); keep words in `{curly braces}` unchanged.
