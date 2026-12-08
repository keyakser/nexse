# Privacy in Nexşe (plain language)

> **[LEGAL_REVIEW_NEEDED]** This text explains how Nexşe is designed. It is **not**
> legal advice and has not been reviewed by a lawyer. Before public launch:
>
> * A legal **data controller** must be named (a person or organisation responsible
>   under GDPR). Today the operator is "Nexşe community project", which is not a
>   legal entity. A non-profit foundation is planned.
> * A lawyer must review this text against the **GDPR** (EU; the hosted instance
>   runs in Germany) and Turkey's **KVKK** (Law No. 6698), and decide the legal
>   basis for processing, whether voice is treated as special-category data in
>   this context, whether a Data Protection Impact Assessment is required, and
>   the rules for contributors from Iraq, Iran and Syria.
> * Nothing on this page should be read as a claim that Nexşe already complies
>   with any law.

The operator name and contact address are configuration values
(`NEXSE_OPERATOR_NAME`, `NEXSE_CONTACT_EMAIL`).

## Your voice is personal data

A voice can identify a person, even without a name. Nexşe treats every recording
as personal data, and is designed to collect as little else as possible.

## What we collect

| Data | Required? | Public? | In the dataset? |
| --- | --- | --- | --- |
| Your recordings | yes | yes, after review and only if you agree (a) | only if you agree (b) |
| What you typed: how you write it in your speech | no | yes | yes, if (b) |
| Variety, and the name you use for your local speech | variety yes | yes | yes, if (b) |
| Province and district your **speech comes from** | province yes, district optional | only when enough people from there took part (see below) | same rule |
| A village or place name you add | no | **never** | **never** |
| Country where you live now | no | no (aggregate counts only) | country only |
| Age band (18–29, 30–49, 50–69, 70+) and gender in your own words | no | aggregate only | yes, if (b) |
| A pseudonym | no | no | no |
| Your consent choices and the consent text version | yes | no | as flags |
| Email address | no | no | no |

The email address is used only to send you your withdrawal link once, and is then
deleted.

## What we never collect

* Your name, phone number, face or photos.
* GPS coordinates or your browser's location. Nexşe never asks for it.
* Anything finer than district level.
* IP addresses in application logs. The web server is configured not to log them.
* Analytics, ads, third-party trackers or fonts/scripts from other servers.

## Who decides what is public: three consents

Before any audio is captured, you see the consent text in your language and choose:

* **(a)** publish my recordings on the map (required to take part);
* **(b)** include them in the open dataset under CC BY-SA 4.0 (optional);
* **(c)** allow them to be used to train open speech models (optional).

Each recording remembers which consent text version it was made under.

In **assisted mode** a helper records an elder or another speaker who cannot read
the screen. The speaker's spoken consent is recorded as a separate clip. Nobody's
identity is stored, neither the helper's nor the speaker's.

## Small places stay hidden (k-anonymity)

A district appears on the map only after at least **3** different approved
contributors are from there (configurable as `NEXSE_K_MIN_CONTRIBUTORS`). Until then,
recordings are shown as "somewhere in province X", and if the province is also below
3, they are not shown at all. Dataset releases follow the same rule.

## Withdrawing

When you submit, you get a **secret withdrawal link**. It is shown once. Save it.
Nexşe stores only a fingerprint (hash) of it, so nobody else, including the
operators, can use it or recover it.

With the link you can withdraw at any time, without an account. Withdrawing:

* deletes your audio and all your information from the live service immediately;
* excludes your recordings from **every future** dataset release.

What withdrawing **cannot** do: copies of past dataset releases that people have
already downloaded cannot be recalled. This is true of any open dataset. If that is
a concern for you, do not choose option (b).

What remains after withdrawal: only the random recording ids, with no link to you,
so future releases can leave them out and the release notes can count withdrawals.

## Where the data is stored

The hosted instance keeps the database, audio files and backups on servers in the
European Union (Germany). No service that moves data outside the EU is used. Anyone
may run their own copy of Nexşe; they are then responsible for their own instance.

## Who can see what

* **Everyone:** approved recordings and their texts, at district or province level as
  described above.
* **Validators** (volunteers with an account): new recordings, to check quality and
  remove personal information.
* **Moderators:** additionally the optional private place name, only to check the
  district.

## Contact

Write to the address in `NEXSE_CONTACT_EMAIL` (currently info@kurdolingo.com).
