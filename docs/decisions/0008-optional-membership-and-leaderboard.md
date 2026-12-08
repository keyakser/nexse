# 0008. Optional membership, community review and an opt-in leaderboard

* Status: accepted
* Date: 2026-12-08

## Context

The project wants more people to help review recordings (like Common Voice's
"Listen"), and to recognise the people who contribute most. The brief also says
nobody needs an account to record, and that privacy wins when requirements
conflict. Being publicly known as a Kurdish speaker, or as someone from a
particular place, can put people at risk (see the threat model).

## Decision

* **Recording stays account-free.** Membership is optional.
* **Members** sign up with a private login username and a password only. No
  email address, phone number or real name is asked for or stored (so there is
  no email password reset; the account page says so). A separate **display
  name** is chosen for public use; email-like or phone-like display names are
  rejected.
* **Community review:** any member can listen to pending recordings and vote.
  Two approvals still approve a recording; two rejections reject it; mixed
  votes wait for another reviewer. Members never review their own recordings
  (recordings made while logged in are linked to the member internally). Votes
  are capped per member per day (default 300). Reviewer groups
  (validator/linguist/moderator) keep their extra tools at `/validate/`.
* **Leaderboard:** opt-in (off by default), shows only display name, rank and a
  count of approved recordings or of reviews, for this week, month or all time.
  It never shows places, varieties, dates of individual recordings or links to
  recordings, and the login name is never exposed.
* **Account deletion** is self-service. Reviews stay (approvals must remain
  auditable) but point to an anonymised, disabled account. The member chooses
  whether their recordings are also deleted (same path as withdrawal) or kept
  anonymously.
* **Totals on the home page** (recordings, hours, speakers, places, reviews,
  members) are shown only after the project has at least 30 approved
  contributors, so early numbers cannot point to individuals.

## Consequences

* Sock-puppet accounts could approve bad recordings. Mitigations: daily vote
  cap, signup rate limit, flags and moderators who can hide recordings, and the
  per-recording audit trail. If abuse appears, a "trusted reviewer" threshold
  can be added without changing the data model.
* Without email, forgotten passwords cannot be recovered; a new account is
  needed. This is the privacy trade-off we accept.

## Privacy trade-offs

Opting into the leaderboard publicly ties a pseudonym to "contributes Kurdish
recordings". The signup and account pages explain this next to the switch.
