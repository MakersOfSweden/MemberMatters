"""profile.rfid: the RFID tag format rules.

Two independent, opt-in rules:

- RFID_NUMERIC_ONLY (default off): only ASCII digits. For door controllers
  that parse tags with atoi, where one tag like "NA" breaks the whole sync.
- RFID_MAX_LENGTH (default 0 = no limit of its own): a character cap, for
  readers with fixed-size IDs, e.g. 8 for 26-bit Wiegand.

The column's own 20-character limit always applies, so an over-long tag is a
clean refusal rather than a database error on Postgres.

Sweden's UART/MIFARE readers use hex and 10-digit IDs, so with both off
anything that fits the column is accepted.
"""

import pytest

from profile.rfid import rfid_column_length, rfid_format_error, rfid_format_rules

pytestmark = pytest.mark.django_db


def test_the_column_limit_is_read_from_the_model():
    from profile.models import Profile

    assert rfid_column_length() == Profile._meta.get_field("rfid").max_length == 20


class TestDefaults:
    @pytest.mark.parametrize(
        "tag", ["04A1B2C3D4", "1234567890123", "NA", "12 34", "x" * 20]
    )
    def test_anything_that_fits_the_column_is_accepted(self, tag):
        assert rfid_format_error(tag) is None

    def test_a_tag_longer_than_the_column_is_refused(self):
        assert rfid_format_error("x" * 21) == "too_long"

    def test_the_rules_say_so(self):
        assert rfid_format_rules() == (False, 20)


@pytest.mark.override_config(RFID_NUMERIC_ONLY=True)
class TestNumericOnly:
    @pytest.mark.parametrize("tag", ["1", "0042", "67108863", "1" * 20])
    def test_ascii_digits_are_accepted_at_any_length_the_column_allows(self, tag):
        assert rfid_format_error(tag) is None

    @pytest.mark.parametrize(
        "tag",
        [
            "NA",
            "04A1B2",
            "12 34",
            "-123",
            "+123",
            "1.5",
            "",
            # str.isdigit() accepts these, but atoi doesn't parse them.
            "²",  # superscript two
            "١٢٣",  # Arabic-Indic digits
        ],
    )
    def test_anything_but_ascii_digits_is_refused(self, tag):
        assert rfid_format_error(tag) == "not_numeric"

    def test_a_non_numeric_tag_is_not_numeric_even_if_also_too_long(self):
        assert rfid_format_error("x" * 21) == "not_numeric"


@pytest.mark.override_config(RFID_MAX_LENGTH=14)
class TestMaxLength:
    def test_a_hex_tag_within_the_cap_is_accepted(self):
        # A 7-byte MIFARE UID: the cap works without numeric-only.
        assert rfid_format_error("04A1B2C3D4E5F6") is None

    def test_a_tag_over_the_cap_is_refused(self):
        assert rfid_format_error("04A1B2C3D4E5F6A") == "too_long"

    def test_the_rules_carry_the_cap(self):
        assert rfid_format_rules() == (False, 14)

    @pytest.mark.override_config(RFID_MAX_LENGTH=50)
    def test_a_cap_above_the_column_is_clamped_to_it(self):
        assert rfid_format_rules() == (False, 20)
        assert rfid_format_error("x" * 21) == "too_long"

    @pytest.mark.override_config(RFID_MAX_LENGTH=-1)
    def test_a_negative_cap_means_no_cap_of_its_own(self):
        assert rfid_format_rules() == (False, 20)


@pytest.mark.override_config(RFID_NUMERIC_ONLY=True, RFID_MAX_LENGTH=8)
class TestBoth:
    """The 26-bit Wiegand setup: at most 8 digits."""

    def test_eight_digits_are_accepted(self):
        assert rfid_format_error("67108863") is None

    def test_nine_digits_are_too_long(self):
        assert rfid_format_error("123456789") == "too_long"

    def test_letters_are_not_numeric(self):
        assert rfid_format_error("NA") == "not_numeric"


class TestPassingRulesIn:
    def test_rules_passed_in_are_used_instead_of_config(self):
        # get_tags() reads the rules once per sync rather than per member.
        assert rfid_format_error("NA", rules=(True, 8)) == "not_numeric"
        assert rfid_format_error("123", rules=(True, 2)) == "too_long"
        assert rfid_format_error("NAN", rules=(False, 2)) == "too_long"
        assert rfid_format_error("NA", rules=(False, 8)) is None
