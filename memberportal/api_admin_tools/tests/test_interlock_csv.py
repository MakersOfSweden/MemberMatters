"""Exporting who may use each interlock as a CSV, e.g. for a spreadsheet."""

import csv
import datetime
import io

import pytest
from django.urls import reverse

from access.models import InterlockAccessGrant
from tests.factories import InterlockFactory, ProfileFactory

pytestmark = pytest.mark.django_db

HEADER = [
    "Interlock",
    "Member Name",
    "Member Email",
    "Role",
    "Granted By",
    "Granted Date",
]


def rows(response):
    return list(csv.reader(io.StringIO(response.content.decode())))


def test_it_lists_every_grant_by_interlock_then_role_then_name(admin_client, settings):
    settings.TIME_ZONE = "Europe/Stockholm"
    lathe, bandsaw = InterlockFactory(name="Lathe"), InterlockFactory(name="Bandsaw")
    granter = ProfileFactory(first_name="Ada", last_name="Admin")
    zoe = ProfileFactory(first_name="Zoe", last_name="Z")
    amy = ProfileFactory(first_name="Amy", last_name="A")
    InterlockAccessGrant.objects.create(
        profile=zoe,
        interlock=lathe,
        granted_by=granter.user,
        granted_date=datetime.datetime(2026, 3, 1, 9, 30, tzinfo=datetime.timezone.utc),
    )
    InterlockAccessGrant.objects.create(
        profile=amy, interlock=lathe, granted_by=None, granted_date=None
    )
    InterlockAccessGrant.objects.create(
        profile=zoe, interlock=bandsaw, role=InterlockAccessGrant.ROLE_TRAINER
    )

    response = admin_client.get(reverse("InterlockAccessCSV"))

    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/csv")
    assert "interlock-access.csv" in response["Content-Disposition"]
    table = rows(response)
    assert table[0] == HEADER
    assert [r[:4] for r in table[1:]] == [
        ["Bandsaw", "Zoe Z", zoe.user.email, "trainer"],
        ["Lathe", "Amy A", amy.user.email, "user"],
        ["Lathe", "Zoe Z", zoe.user.email, "user"],
    ]
    # Unknown granter and date stay blank; dates are in the site's timezone.
    assert table[2][4:] == ["", ""]
    assert table[3][4:] == ["Ada Admin", "2026-03-01 10:30"]


def test_with_no_grants_it_is_just_the_header(admin_client):
    assert rows(admin_client.get(reverse("InterlockAccessCSV"))) == [HEADER]


@pytest.mark.parametrize("name", ["=HYPERLINK(1)", "+1", "-1", "@SUM(1)", "\tx"])
def test_cells_a_spreadsheet_would_run_as_formulas_are_defused(admin_client, name):
    member = ProfileFactory(first_name=name, last_name="")
    InterlockAccessGrant.objects.create(profile=member, interlock=InterlockFactory())

    (_, row) = rows(admin_client.get(reverse("InterlockAccessCSV")))

    assert row[1] == "'" + name + " "


def test_members_cannot_export(authed_client):
    assert authed_client.get(reverse("InterlockAccessCSV")).status_code == 403
