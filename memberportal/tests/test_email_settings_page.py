"""The Email Delivery section of the Constance settings page.

A script on the page shows only the settings of the service chosen in the
EMAIL_SERVICE dropdown. The dropdown carries which settings belong to which
service, so the script needs no list of its own.
"""

import html
import json
import re

import pytest
from django.contrib.staticfiles import finders
from django.test import Client

from membermatters.constance_config import (
    CONSTANCE_CONFIG_FIELDSETS,
    EMAIL_SERVICE_FIELDS,
    EMAIL_SERVICES,
)
from tests.factories import ProfileFactory

pytestmark = pytest.mark.django_db

SCRIPT = "api_admin_tools/email_service_fields.js"


def test_each_email_service_lists_its_own_settings():
    assert list(EMAIL_SERVICE_FIELDS) == [service for service, _label in EMAIL_SERVICES]

    listed = [name for names in EMAIL_SERVICE_FIELDS.values() for name in names]
    section = CONSTANCE_CONFIG_FIELDSETS["Email Delivery"]
    # Every setting in the section belongs to exactly one service, apart from
    # the dropdown itself.
    assert sorted(listed) == sorted(name for name in section if name != "EMAIL_SERVICE")


def test_the_settings_page_gives_the_script_each_services_settings():
    client = Client()
    admin = ProfileFactory(user__staff_user=True, user__is_superuser=True).user
    client.force_login(admin)

    response = client.get("/admin/constance/config/")

    assert response.status_code == 200
    page = response.content.decode()
    assert f'src="/static/{SCRIPT}"' in page
    [attribute] = re.findall(
        r'<select name="EMAIL_SERVICE"[^>]*data-email-service-fields="([^"]*)"', page
    )
    assert json.loads(html.unescape(attribute)) == {
        service: list(names) for service, names in EMAIL_SERVICE_FIELDS.items()
    }


def test_the_script_is_served_as_a_static_file():
    assert finders.find(SCRIPT)


@pytest.mark.override_config(SMTP_PASSWORD="s3cret")
def test_the_smtp_password_is_masked_but_kept_on_save():
    client = Client()
    admin = ProfileFactory(user__staff_user=True, user__is_superuser=True).user
    client.force_login(admin)

    page = client.get("/admin/constance/config/").content.decode()

    [field] = re.findall(r'<input[^>]*name="SMTP_PASSWORD"[^>]*>', page)
    assert 'type="password"' in field
    # Browsers would otherwise offer to fill in the admin's own login here.
    assert 'autocomplete="new-password"' in field
    # Sent back unchanged when the page is saved, rather than blanked.
    assert 'value="s3cret"' in field
