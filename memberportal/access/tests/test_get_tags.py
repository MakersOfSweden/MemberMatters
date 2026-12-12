"""AccessControlledDevice.get_tags(): the tag list a device is sent on sync.

get_tags() returns a (tags, md5-of-tags) tuple; `tags_on` unwraps it so a
`not in` assertion can't pass against the tuple by accident.
"""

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
