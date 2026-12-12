"""AccessControlledDevice.get_tags(): the tag list a device is sent on sync.

get_tags() returns a (tags, md5-of-tags) tuple; `tags_on` unwraps it so a
`not in` assertion can't pass against the tuple by accident.
"""

import logging

import pytest

from access.models import Doors
from tests.factories import InterlockFactory, ProfileFactory
from tests.helpers import member_with_a_door

pytestmark = pytest.mark.django_db


def tags_on(device):
    return device.get_tags()[0]


class TestWhoIsListed:
    def test_an_active_members_tag_is_listed(self):
        profile, door = member_with_a_door(active=True)

        assert tags_on(door) == [profile.rfid]

    def test_a_member_who_is_not_active_is_not_listed(self):
        _, door = member_with_a_door()  # noob

        assert tags_on(door) == []

    def test_a_member_without_a_tag_is_not_listed(self):
        door = Doors.objects.create(name="Front", all_members=True)
        profile = ProfileFactory(active=True)
        profile.doors.add(door)

        assert tags_on(door) == []

    def test_an_interlock_lists_only_members_granted_it(self):
        interlock = InterlockFactory()
        granted = ProfileFactory(active=True, with_rfid=True)
        granted.interlocks.add(interlock)
        ProfileFactory(active=True, with_rfid=True)

        assert tags_on(interlock) == [granted.rfid]

    def test_the_hash_tracks_the_tag_list(self):
        profile, door = member_with_a_door(active=True)
        before = door.get_tags()[1]

        profile.rfid = "42"
        profile.save()

        assert door.get_tags()[1] != before


class TestTagFormat:
    def test_any_tag_format_is_sent_by_default(self):
        # Sweden's readers send hex and 10-digit IDs, so nothing is filtered
        # out unless a deployment opts in.
        door = Doors.objects.create(name="Front", all_members=True)
        tags = ["04A1B2C3D4", "1234567890", "NA"]
        for tag in tags:
            ProfileFactory(active=True, rfid=tag).doors.add(door)

        assert sorted(tags_on(door)) == sorted(tags)

    @pytest.mark.override_config(RFID_NUMERIC_ONLY=True, RFID_MAX_LENGTH=8)
    def test_with_the_rules_on_a_bad_tag_is_skipped_not_fatal(self):
        # One bad tag ("NA") used to break the whole sync and lock everyone
        # out; it is dropped and the rest still go.
        door = Doors.objects.create(name="Front", all_members=True)
        good = ProfileFactory(active=True, rfid="12345678")
        good.doors.add(door)
        for tag in ["NA", "04A1B2", "123456789", ""]:
            ProfileFactory(active=True, rfid=tag).doors.add(door)

        assert tags_on(door) == ["12345678"]

    @pytest.mark.override_config(RFID_NUMERIC_ONLY=True)
    def test_skipped_tags_are_logged_once_per_sync_without_the_tags(self, caplog):
        # Syncs run often (device connect, every change, every denied swipe),
        # so a sync logs one summary line, not one per tag.
        door = Doors.objects.create(name="Front", all_members=True)
        first = ProfileFactory(active=True, rfid="NA")
        second = ProfileFactory(active=True, rfid="04A1B2")
        for profile in (first, second):
            profile.doors.add(door)

        with caplog.at_level(logging.WARNING, logger="access"):
            tags_on(door)

        [record] = caplog.records
        message = record.getMessage()
        assert "Left 2 RFID tags out of the sync for Front" in message
        assert f"{first.id}" in message and f"{second.id}" in message
        assert "NA" not in message and "04A1B2" not in message

    def test_nothing_is_logged_when_no_tag_is_skipped(self, caplog):
        _, door = member_with_a_door(active=True)

        with caplog.at_level(logging.WARNING, logger="access"):
            tags_on(door)

        assert caplog.records == []

    @pytest.mark.override_config(RFID_NUMERIC_ONLY=True)
    def test_numeric_only_alone_has_no_length_cap(self):
        door = Doors.objects.create(name="Front", all_members=True)
        ProfileFactory(active=True, rfid="1234567890").doors.add(door)

        assert tags_on(door) == ["1234567890"]

    @pytest.mark.override_config(RFID_MAX_LENGTH=8)
    def test_a_length_cap_alone_keeps_hex_and_skips_long_tags(self, caplog):
        door = Doors.objects.create(name="Front", all_members=True)
        ProfileFactory(active=True, rfid="04A1B2").doors.add(door)
        long = ProfileFactory(active=True, rfid="123456789")
        long.doors.add(door)

        with caplog.at_level(logging.WARNING, logger="access"):
            assert tags_on(door) == ["04A1B2"]

        [record] = caplog.records
        assert f"{long.id}" in record.getMessage()
