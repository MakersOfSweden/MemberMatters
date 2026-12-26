"""The app version /api/config/ reports, read from the root package.json."""

import json
from pathlib import Path

import pytest
from django.urls import reverse

pytestmark = pytest.mark.django_db

# Tests run from memberportal/, where the view reads ../package.json.
ROOT_PACKAGE = Path(__file__).resolve().parents[3] / "package.json"


def test_it_reports_the_version_in_package_json(api_client):
    expected = json.loads(ROOT_PACKAGE.read_text())["version"]

    response = api_client.get(reverse("get_config"))

    assert response.status_code == 200
    assert response.json()["version"] == expected


@pytest.mark.parametrize("error", [FileNotFoundError, PermissionError])
def test_an_unreadable_package_json_does_not_take_the_config_down(
    api_client, monkeypatch, error
):
    # Every feature flag, Stripe key and theme setting rides on this endpoint,
    # so the version is not worth failing it for.
    def unreadable(*args, **kwargs):
        raise error("package.json")

    monkeypatch.setattr("api_general.views.open", unreadable, raising=False)

    response = api_client.get(reverse("get_config"))

    assert response.status_code == 200
    assert response.json()["version"] == "unknown"


def test_a_corrupt_package_json_does_not_take_the_config_down(
    api_client, monkeypatch, tmp_path
):
    corrupt = tmp_path / "package.json"
    corrupt.write_text("{not json")
    real_open = open
    monkeypatch.setattr(
        "api_general.views.open",
        lambda path, *a, **kw: real_open(corrupt, *a, **kw),
        raising=False,
    )

    response = api_client.get(reverse("get_config"))

    assert response.status_code == 200
    assert response.json()["version"] == "unknown"
