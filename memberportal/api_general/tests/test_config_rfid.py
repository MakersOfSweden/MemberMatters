"""GET /api/config/ advertises the RFID format rules, so the frontend applies
the same checks as the backend. maxLength is the effective cap: the column's
20 characters unless RFID_MAX_LENGTH sets a lower one."""

import pytest


def rfid_features(api_client):
    return api_client.get("/api/config/").data["features"]["rfid"]


@pytest.mark.django_db
def test_defaults(api_client):
    assert rfid_features(api_client) == {"numericOnly": False, "maxLength": 20}


@pytest.mark.django_db
@pytest.mark.override_config(RFID_NUMERIC_ONLY=True, RFID_MAX_LENGTH=8)
def test_reflects_the_configured_rules(api_client):
    assert rfid_features(api_client) == {"numericOnly": True, "maxLength": 8}
