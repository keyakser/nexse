from nexse.lib import tokens


def test_new_token_is_random_and_prefixed():
    a, b = tokens.new_token(), tokens.new_token()
    assert a != b
    assert a.startswith(tokens.PREFIX)
    assert tokens.looks_valid(a)


def test_hash_is_stable_and_not_the_token():
    t = tokens.new_token()
    h = tokens.hash_token(t)
    assert h == tokens.hash_token(t)
    assert t not in h
    assert len(h) == 64


def test_verify_accepts_correct_token_with_whitespace():
    t = tokens.new_token()
    h = tokens.hash_token(t)
    assert tokens.verify(t, h)
    spaced = f"  {t[:20]}\n{t[20:]} "
    assert tokens.verify(spaced, h)


def test_verify_rejects_wrong_or_malformed():
    t = tokens.new_token()
    h = tokens.hash_token(t)
    assert not tokens.verify(tokens.new_token(), h)
    assert not tokens.verify("nexse-w1-short", h)
    assert not tokens.verify("not-a-token" + "x" * 50, h)
    assert not tokens.verify(t, "")
