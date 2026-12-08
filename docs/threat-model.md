# Threat model

Nexşe collects voices of Kurdish speakers and ties them to places. In the region
this data comes from, being identified as a speaker of a language, as coming from a
particular place, or as taking part in a Kurdish-language project can carry real
risk. This document lists what we protect, from whom, and how the design responds.
It is a living document; update it whenever a feature changes.

## Assets

1. **Contributor identity**: voices can identify people; combined with a district,
   an age band and a variety, a small group can become a single person.
2. **Fine-grained location**: where speakers of a variety live.
3. **Private locality notes**: village or valley names typed by contributors.
4. **Withdrawal tokens**: whoever holds one can delete a contributor's data.
5. **Integrity of the data**: labels (variety, region), consent records, the
   dataset releases.
6. **Validator and moderator accounts.**

## Adversaries

| Adversary | Goal | Capability |
| --- | --- | --- |
| A state actor or authority hostile to Kurdish-language activity | Identify or map speakers, contributors, helpers | Can download all public data and releases, observe network traffic in-country, request data from hosting providers, compromise servers |
| Researchers or companies acting in bad faith | Profile communities, re-identify voices, use data against consent | Download releases, combine with other datasets, speaker-recognition models |
| Harassers / political opponents | Expose or intimidate individuals, vandalise the map | Upload abusive content, false labels, mass submissions |
| Commercial data brokers | Resell the data | Scrape releases |
| Insiders (validators, moderators, operators) | Curiosity or misuse | Access to pending recordings, locality notes |
| Opportunistic attackers | Generic compromise | Web attacks, credential stuffing |

## Design responses

### Collect less

* No names, phone numbers, faces, images or accounts for contributors.
* No coordinates and no browser geolocation, ever. Province + district only.
* Demographics only as optional bands; gender in own words, with "prefer not to say".
* Email only to send the withdrawal link, then deleted.
* No IP addresses in application logs; the proxy strips `X-Forwarded-For` before the
  app sees requests (see `deploy/`). Postgres connection logging stays off.
* Audio container metadata is stripped before anything is stored (ffmpeg `-map_metadata -1`).
* No third-party scripts, fonts, CDNs, analytics or tile APIs, which would leak who
  visits and listens. Map tiles are self-hosted (PMTiles).

### Show less: k-anonymity

* A district is public only with ≥ `K_MIN_CONTRIBUTORS` (default 3) approved
  distinct contributors; below that, recordings are shown "somewhere in province X";
  below that again, hidden. The same rule applies to releases.
  Implemented as pure functions in `backend/nexse/lib/kanon.py` (100% tested).
* Free-text locality notes are never public and never released.
* Residence is stored at country level only, and only shown in aggregate.
* Known limits: k=3 is small; voices themselves remain identifiable to people who
  know the speaker, and speaker-recognition models can link recordings across
  datasets. k-anonymity protects the *location*, not the *voice*. The consent text
  must say this plainly.
* Contributors in the same district with a rare variety and age band could still be
  narrowed down. Milestone 5 will evaluate whether the age band should also be
  hidden below the threshold.

### Free speech review

Free speech can contain names, addresses or political content that endangers the
speaker. Two independent validators must approve every recording; validators are
asked explicitly to check for personal information and can flag it.

### Withdrawal

* Tokens have 256 bits of randomness; only SHA-256 hashes are stored, so a database
  leak does not let anyone withdraw (or see) on contributors' behalf.
* Withdrawal hard-deletes the contributor and their recordings from the live system
  and object storage; only random recording ids remain as tombstones, used to
  exclude them from future releases.
* Honest limit: downloaded releases cannot be recalled. Documented to contributors
  before they choose dataset inclusion.

### Assisted mode

The helper's and speaker's identities are not stored. The spoken consent clip is a
recording of a voice and is treated as such: it is never published on the map and
never included in releases; it exists only as evidence of consent.

### Political neutrality and misuse of the map

* Only official administrative boundaries; no ethnic or claimed territory lines;
  no area labelled as belonging to any group (see [geography.md](geography.md)).
* The map shows *recordings that people chose to share*, not population figures or
  "where Kurds live". Counts are of recordings, not of speakers or residents.
* The Kurdistan Region layer is off by default.

### Hosting and legal exposure

* Hosted in the EU (Germany) under GDPR. Database, audio and backups stay in the EU.
* Self-hosting on any small VPS is possible; operators of other instances must know
  that hosting jurisdiction affects who can compel access to the data.
* [LEGAL_REVIEW_NEEDED] Lawful requests from authorities: a policy for responding
  (and for transparency reports) must be written once a legal entity exists.

### Integrity and abuse

* Two-approval rule before anything becomes public.
* Rate limiting without client addresses: global per-endpoint buckets and per-upload-key buckets.
* Flags for abuse, wrong labels, personal data.
* Admin and moderator audit log that records ids and field names, never values.
* Strict CSP, CSRF protection, upload size and type limits, dependency audit in CI.
* Releases are reproducible and checksummed.

### Network observers

* HTTPS only, HSTS. A network observer in-country can still see that someone
  connects to the Nexşe domain. Offline-first recording reduces how long and how
  often contributors need to be online. We do not claim to protect against this.

## Open questions

* Should the default k be higher than 3 in some countries?
* Should district-level display be disabled entirely in some countries at launch?
* Should releases be delayed (for example, a recording appears in a release only
  after N months) to give contributors time to reconsider?
* How should spoken-consent clips be retained and when deleted?
