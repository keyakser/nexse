"""Logging filter that keeps client addresses out of application logs."""

from __future__ import annotations

import logging
import re

_IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_H = r"[0-9a-fA-F]{1,4}"
_IPV6 = re.compile(
    rf"(?:{_H}:){{7}}{_H}"  # full form
    rf"|(?:{_H}:){{1,7}}:(?:{_H}(?::{_H}){{0,6}})?"  # compressed, e.g. 2001:db8::1
    rf"|::(?:{_H}:?){{1,7}}"  # leading ::
)


class DropClientAddressFilter(logging.Filter):
    """Remove request objects and anything that looks like an IP address."""

    def filter(self, record: logging.LogRecord) -> bool:
        if hasattr(record, "request"):
            record.request = None
        msg = record.getMessage()
        cleaned = _IPV6.sub("[addr]", _IPV4.sub("[addr]", msg))
        if cleaned != msg:
            record.msg = cleaned
            record.args = ()
        return True
