# UI translations

ICU MessageFormat strings, one JSON file per UI language. Keys are identical in
every file (checked by `backend/tests/test_locales.py`).

| File | Language | Direction | State |
| --- | --- | --- | --- |
| `en.json` | English | LTR | complete |
| `tr.json` | Turkish | LTR | complete |
| `kmr.json` | Kurmanji | LTR | **placeholders, needs human translators** |
| `ckb.json` | Sorani | RTL | **placeholders** |
| `zza.json` | Zazaki | LTR | **placeholders** |
| `ar.json` | Arabic | RTL | **placeholders** |
| `fa.json` | Persian | RTL | **placeholders** |

Replace `[TRANSLATION_NEEDED]` with a translation. Keep words in `{curly braces}`
unchanged. Kurdish strings are never machine-generated.
