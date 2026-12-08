"""Withdrawal tokens.

A contributor gets a secret token once, at submission. Only a hash is stored,
so a database leak does not reveal tokens, and nobody (operators included) can
withdraw on someone's behalf without the token.

Tokens carry 256 bits of randomness, so a fast hash (SHA-256) is enough: there
is nothing to brute-force the way there is with human passwords.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

PREFIX = "nexse-w1-"
_TOKEN_BYTES = 32


def new_token() -> str:
    """Create a new random withdrawal token (shown to the contributor once)."""
    return PREFIX + secrets.token_urlsafe(_TOKEN_BYTES)


def normalize(token: str) -> str:
    """Tolerate whitespace from copy/paste; never change other characters."""
    return "".join(token.split())


def hash_token(token: str) -> str:
    """SHA-256 hex digest of the normalised token."""
    return hashlib.sha256(normalize(token).encode("utf-8")).hexdigest()


def looks_valid(token: str) -> bool:
    t = normalize(token)
    return t.startswith(PREFIX) and len(t) > len(PREFIX) + 32


def verify(token: str, stored_hash: str) -> bool:
    """Constant-time comparison of a presented token with a stored hash."""
    if not looks_valid(token) or not stored_hash:
        return False
    return hmac.compare_digest(hash_token(token), stored_hash)
