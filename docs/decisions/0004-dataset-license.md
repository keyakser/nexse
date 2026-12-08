# 0004. Dataset licence: CC BY-SA 4.0

* Status: accepted
* Date: 2026-12-08

## Context

The dataset must stay a commons that can never be enclosed or sold as a closed
product. Mozilla Common Voice uses CC0.

## Decision

Release the dataset under **CC BY-SA 4.0**. The licence is a single config value,
`NEXSE_DATASET_LICENSE` (default `CC-BY-SA-4.0`), used in releases, DATASHEET and UI.

## Trade-off: CC BY-SA 4.0 vs CC0

| | CC BY-SA 4.0 | CC0 |
| --- | --- | --- |
| Attribution to contributors | required | not required |
| Derived datasets must stay open | yes (share-alike) | no |
| Compatible with Common Voice pooling | no: CV data is CC0 and cannot absorb BY-SA data | yes |
| Use in model training | allowed; whether trained models are "adaptations" is legally unsettled | allowed, no conditions |
| Friction for researchers and companies | higher | lowest |
| Protection against enclosure | stronger | none |

We prefer CC BY-SA because it matches the project's promise that the data stays a
commons. The cost is that Nexşe recordings cannot simply be merged into Common Voice
and that some users will avoid share-alike data. We still ship a Common Voice–
compatible **manifest format** (milestone 7) so CV-based tooling can read Nexşe data.

Training use is a separate, explicit consent (c), independent of the licence.

## Consequences

* Changing to CC0 later applies only to new releases and requires a consent text
  change; recordings made under BY-SA consent cannot be relicensed without new
  consent. [LEGAL_REVIEW_NEEDED]
