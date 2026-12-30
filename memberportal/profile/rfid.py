"""RFID tag format rules: RFID_NUMERIC_ONLY and RFID_MAX_LENGTH.

Two independent, opt-in rules, for readers that need them:

- numeric only: some door controllers parse tags with C's atoi, and one tag
  like "NA" then breaks the whole tag sync.
- a length cap: readers with fixed-size IDs, e.g. 8 for 26-bit Wiegand
  (facility code and ID combined, up to 67,108,863), or 14 for a 7-byte
  MIFARE UID in hex.

Both are off by default, because other readers use hex or 10-digit IDs. The
rules are enforced where tags are entered and synced, never on the model
field: a validator or a narrower column would reject or truncate existing
tags. The column's own max_length always caps the length, so an over-long tag
is refused cleanly instead of raising a database error on Postgres.
"""

import re

from constance import config

_ASCII_DIGITS = re.compile(r"[0-9]+")


def rfid_column_length():
    """Profile.rfid's max_length: the hard cap whatever is configured."""
    # Imported here, not at module level, so importing this module never
    # depends on the app registry or on import order with profile.models.
    from profile.models import Profile

    return Profile._meta.get_field("rfid").max_length


def rfid_format_rules():
    """(numeric_only, max_length) for this deployment.

    max_length is the effective cap: RFID_MAX_LENGTH when it is set (above 0)
    and below the column's limit, otherwise the column's limit.

    Each constance read is a query, so callers checking many tags (get_tags)
    read the rules once and pass them to rfid_format_error.
    """
    column_length = rfid_column_length()
    configured = config.RFID_MAX_LENGTH
    max_length = min(configured, column_length) if configured > 0 else column_length
    return config.RFID_NUMERIC_ONLY, max_length


def rfid_format_error(rfid, rules=None):
    """Why `rfid` breaks the rules: "not_numeric", "too_long" or None.

    Only ASCII digits count as numeric: str.isdigit() also accepts the likes
    of "²", which atoi doesn't parse.
    """
    numeric_only, max_length = rules if rules is not None else rfid_format_rules()
    if numeric_only and not _ASCII_DIGITS.fullmatch(rfid):
        return "not_numeric"
    if len(rfid) > max_length:
        return "too_long"
    return None
