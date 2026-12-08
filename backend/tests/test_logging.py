import logging

from nexse.core.logging import DropClientAddressFilter


def test_ip_addresses_are_removed():
    args = ("10.1.2.3", "2001:db8::1:2")
    rec = logging.LogRecord("x", logging.INFO, __file__, 1, "from %s and %s", args, None)
    rec.request = object()
    assert DropClientAddressFilter().filter(rec)
    assert "10.1.2.3" not in rec.getMessage()
    assert "2001:db8" not in rec.getMessage()
    assert rec.request is None


def test_full_ipv6_removed_but_times_kept():
    msg = "at 12:30:45 from fe80:0:0:0:200:f8ff:fe21:67cf"
    rec = logging.LogRecord("x", logging.INFO, __file__, 1, msg, (), None)
    DropClientAddressFilter().filter(rec)
    assert rec.getMessage() == "at 12:30:45 from [addr]"


def test_plain_messages_untouched():
    rec = logging.LogRecord("x", logging.INFO, __file__, 1, "hello %s", ("world",), None)
    DropClientAddressFilter().filter(rec)
    assert rec.getMessage() == "hello world"
