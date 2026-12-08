# 0005. Withdrawal: hashed tokens, hard delete, id-only tombstones

* Status: accepted
* Date: 2026-12-08

## Context

Contributors must be able to withdraw at any time without an account. Withdrawal
must remove their data from live storage immediately and from all future releases.

## Decision

* At submission, generate a token with 256 bits of randomness (`nexse-w1-…`), show it
  once (and optionally email it, then delete the address). Store only its SHA-256.
  A slow password hash is unnecessary because the token is not guessable.
* Withdrawal deletes the `Contributor` row; recordings and suggestions cascade;
  audio objects are deleted from storage by a job in the same request cycle.
* A `WithdrawalTombstone` keeps only the random recording ids, so the release builder
  can exclude them and count withdrawals in the changelog.
* Admin "delete" in the moderator UI uses the same code path.

## Consequences

* Lost token = no self-service withdrawal. A moderator-assisted path (verifying a
  contributor without identity data is hard) is an open question.
* Backups still contain withdrawn data until they expire. Backup retention must be
  short (e.g. 30 days) and documented in PRIVACY.md. [LEGAL_REVIEW_NEEDED]
* Copies of past releases cannot be recalled; this is said before consent (b).
