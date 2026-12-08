# Contributing to Nexşe

Thank you! There are four ways to help, and you do not need to be a programmer for
three of them. Please read the [code of conduct](CODE_OF_CONDUCT.md) first.

## 1. Developers

* Stack: Python 3.12, Django 5.2, PostgreSQL + PostGIS, Celery + Redis; Svelte 5 +
  Vite PWA with MapLibre GL. See [docs/architecture.md](docs/architecture.md).
* Run everything with Docker Compose (see the README). Tests: `docker compose exec web pytest`.
* Before opening a pull request: `ruff check . && ruff format --check . && mypy && pytest`
  inside `backend/`. CI runs the same, plus a dependency audit.
* The modules in `backend/nexse/lib/` (k-anonymity, withdrawal tokens, text folding)
  must keep **100% test coverage**.
* **Ask before adding** any dependency that contacts a server at runtime, any
  third-party service, or any non-free component. Fonts and scripts are self-hosted.
* **Privacy wins** over features. If a requirement conflicts with privacy or
  consent, write the trade-off down as an ADR in `docs/decisions/`.
* **Never generate Kurdish content** (prompts, translations, place names, linguistic
  claims) in code, tests or fixtures, including with AI tools. Use marked
  placeholders such as `PLACEHOLDER_PROMPT_01` or `[TRANSLATION_NEEDED]`.
* Keep it simple. A small volunteer team has to maintain this.

## 2. Linguists

You author everything Kurdish that Nexşe shows to speakers:

* **Prompt sets** (read prompts and elicitation prompts): see [prompts/README.md](prompts/README.md).
* **Concepts and pictures** for elicitation (pictures must be openly licensed).
* The **transcription convention** used by validators (currently a placeholder).
* **Variant groups** for word maps, in the reviewer pages at `/validate/variants/`. Grouping is
  always manual; software may only suggest exact matches.
* Checking `config/focus_regions.yaml` (core regions shown first).

Open an issue labelled `linguistics`, or write to the project contact.

## 3. Translators

UI strings live in `locales/<language>.json` (ICU MessageFormat).
English (`en`) and Turkish (`tr`) are complete. All Kurdish varieties (`kmr`, `ckb`,
`zza`), Arabic (`ar`) and Persian (`fa`) contain placeholders marked
`[TRANSLATION_NEEDED]`. Replace a placeholder with your translation and keep the
`{placeholders}` in curly braces unchanged. Sorani, Arabic and Persian are shown
right-to-left automatically.

Kurdish place names are also welcome: moderators fill the "missing Kurdish name"
queue in the admin. Please give the source of a name (where it is used).

## 4. Validators

Validators are volunteers who review new recordings at `/validate/` (an admin adds them to the `validator`, `linguist` or `moderator` group):

* check audio quality and that the recording matches the prompt;
* make sure free speech contains no personal information (names, addresses, phone
  numbers);
* check that the variety and region label is plausible;
* write transcripts, standard equivalents and glosses, and tag variation.

Every recording needs **two independent approvals**. Validators never change what a
contributor typed as their own written form; they can only flag it if it contains
personal information. Ask the project contact for a validator account.

## Licences of contributions

Code contributions are accepted under AGPL-3.0-or-later. Prompt content,
translations and documentation are accepted under CC BY-SA 4.0.
