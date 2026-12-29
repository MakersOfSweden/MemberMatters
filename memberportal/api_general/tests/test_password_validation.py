"""Django's password validators (AUTH_PASSWORD_VALIDATORS) on the places a
member picks a password through the API: signing up, resetting it and
changing it.

Signup and change answer a rejected password the same way: a 400 whose body
maps the field to a list of i18n keys, one per broken rule, that the frontend
translates. Reset answers with the validators' own messages.
"""

import datetime
import uuid

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from api_general.views import password_error_keys
from tests.factories import UserFactory

pytestmark = pytest.mark.django_db

# UserFactory's default.
PASSWORD = "test-password"
STRONG = "a-much-Stronger-passphrase-42"


class TestChangePassword:
    URL = "/api/profile/password/"

    def change(self, client, current, new):
        return client.put(self.URL, {"current": current, "new": new}, format="json")

    def test_it_sets_the_new_password(self, authed_client, member):
        response = self.change(authed_client, PASSWORD, STRONG)

        assert response.status_code == 200
        assert response.data == {"success": True}
        member.user.refresh_from_db()
        assert member.user.check_password(STRONG)

    def test_a_wrong_current_password_is_forbidden(self, authed_client, member):
        response = self.change(authed_client, "not-my-password", STRONG)

        assert response.status_code == 403
        member.user.refresh_from_db()
        assert member.user.check_password(PASSWORD)

    def test_it_needs_a_logged_in_member(self, api_client):
        response = self.change(api_client, PASSWORD, STRONG)

        assert response.status_code in (401, 403)

    def test_a_weak_new_password_is_refused_with_error_keys(
        self, authed_client, member
    ):
        response = self.change(authed_client, PASSWORD, "password")

        assert response.status_code == 400
        assert response.data == {"new": ["error.passwordTooCommon"]}
        member.user.refresh_from_db()
        assert member.user.check_password(PASSWORD)

    def test_it_lists_every_rule_the_password_breaks(self, authed_client):
        response = self.change(authed_client, PASSWORD, "123")

        assert response.status_code == 400
        assert response.data == {
            "new": [
                "error.passwordTooShort",
                "error.passwordTooCommon",
                "error.passwordEntirelyNumeric",
            ]
        }

    def test_the_new_password_is_compared_with_the_members_email(self, authed_client):
        response = self.change(authed_client, PASSWORD, "member-example-com")

        assert response.status_code == 400
        assert response.data == {"new": ["error.passwordTooSimilar"]}

    @pytest.mark.parametrize("field", ["first_name", "last_name"])
    def test_the_new_password_is_compared_with_the_members_name(
        self, authed_client, member, field
    ):
        # As at signup: the names live on the Profile, not the User.
        setattr(member, field, "Featherstonehaugh")
        member.save(update_fields=[field])

        response = self.change(authed_client, PASSWORD, "Featherstonehaugh1")

        assert response.status_code == 400
        assert response.data == {"new": ["error.passwordTooSimilar"]}

    def test_a_user_without_a_profile_can_change_their_password(self, api_client):
        # createsuperuser makes a User with no Profile.
        user = UserFactory()
        api_client.force_authenticate(user=user)

        response = self.change(api_client, PASSWORD, STRONG)

        assert response.status_code == 200
        user.refresh_from_db()
        assert user.check_password(STRONG)

    @pytest.mark.parametrize("new", [None, "", 12345678])
    def test_a_missing_new_password_is_refused(self, authed_client, member, new):
        response = self.change(authed_client, PASSWORD, new)

        assert response.status_code == 400
        assert response.data == {"new": ["error.fieldRequired"]}
        member.user.refresh_from_db()
        assert member.user.check_password(PASSWORD)

    def test_a_missing_new_password_is_refused_with_no_rules_configured(
        self, authed_client, member, settings
    ):
        # With no validators, set_password(None) would leave the member with
        # an unusable password.
        settings.AUTH_PASSWORD_VALIDATORS = []

        response = self.change(authed_client, PASSWORD, None)

        assert response.status_code == 400
        member.user.refresh_from_db()
        assert member.user.check_password(PASSWORD)

    def test_a_wrong_current_password_is_checked_before_the_new_one(
        self, authed_client
    ):
        # Otherwise the error keys would tell someone at an unlocked session
        # about the password rules without their knowing the current password.
        response = self.change(authed_client, "not-my-password", "password")

        assert response.status_code == 403


class TestResetPassword:
    URL = "/api/password/reset/"

    @pytest.fixture(autouse=True)
    def _throttle_rates(self, enable_throttling):
        # ResetPassword is a scoped view, and a scoped view can't run without
        # its rate.
        pass

    @pytest.fixture
    def token(self, member):
        user = member.user
        user.password_reset_key = uuid.uuid4()
        user.password_reset_expire = timezone.now() + datetime.timedelta(hours=1)
        user.save(update_fields=["password_reset_key", "password_reset_expire"])
        return str(user.password_reset_key)

    def reset(self, client, token, password):
        return client.post(
            self.URL, {"token": token, "password": password}, format="json"
        )

    def test_it_sets_the_new_password(self, api_client, member, token):
        response = self.reset(api_client, token, STRONG)

        assert response.status_code == 200
        assert response.data == {"success": True}
        member.user.refresh_from_db()
        assert member.user.check_password(STRONG)

    def test_a_weak_password_is_refused_with_its_messages(
        self, api_client, member, token
    ):
        response = self.reset(api_client, token, "password")

        assert response.status_code == 400
        assert response.data == {
            "success": False,
            "errors": ["This password is too common."],
        }
        member.user.refresh_from_db()
        assert member.user.check_password(PASSWORD)

    def test_the_new_password_is_compared_with_the_members_email(
        self, api_client, token
    ):
        response = self.reset(api_client, token, "member-example-com")

        assert response.status_code == 400
        assert response.data["errors"] == [
            "The password is too similar to the email address."
        ]

    @pytest.mark.parametrize("field", ["first_name", "last_name"])
    def test_the_new_password_is_compared_with_the_members_name(
        self, api_client, member, token, field
    ):
        # As at signup and on a password change.
        setattr(member, field, "Featherstonehaugh")
        member.save(update_fields=[field])

        response = self.reset(api_client, token, "Featherstonehaugh1")

        assert response.status_code == 400
        assert response.data["success"] is False
        member.user.refresh_from_db()
        assert member.user.check_password(PASSWORD)


@pytest.mark.override_config(ENABLE_CAPTCHA=False, ENABLE_REGISTRATION=True)
class TestRegisterPassword:
    URL = "/api/register/"

    @pytest.fixture(autouse=True)
    def _throttle_rates(self, enable_throttling):
        # Register is a scoped view, and a scoped view can't run without its
        # rate.
        pass

    def register(self, client, password, **fields):
        return client.post(
            self.URL,
            {
                "email": "new.member@example.com",
                "password": password,
                "firstName": fields.get("firstName", "New"),
                "lastName": fields.get("lastName", "Member"),
                "screenName": "newbie",
                "mobile": "+61417999999",
            },
            format="json",
        )

    def test_a_strong_password_registers(self, api_client):
        response = self.register(api_client, STRONG)

        assert response.status_code == 201

    def test_a_common_password_is_refused_with_its_error_key(self, api_client):
        response = self.register(api_client, "password")

        assert response.status_code == 400
        assert response.data == {"password": ["error.passwordTooCommon"]}

    @pytest.mark.parametrize("field", ["firstName", "lastName"])
    def test_the_password_is_compared_with_the_new_members_name(
        self, api_client, field
    ):
        response = self.register(
            api_client, "Featherstonehaugh1", **{field: "Featherstonehaugh"}
        )

        assert response.status_code == 400
        assert response.data == {"password": ["error.passwordTooSimilar"]}

    def test_it_lists_every_rule_the_password_breaks(self, api_client):
        response = self.register(api_client, "12345678")

        assert response.status_code == 400
        assert response.data == {
            "password": [
                "error.passwordTooCommon",
                "error.passwordEntirelyNumeric",
            ]
        }


class TestPasswordErrorKeys:
    def test_an_acceptable_password_has_none(self, member):
        assert password_error_keys(STRONG, member.user) == []

    def test_an_unmapped_rule_falls_back_to_a_generic_key_once(
        self, member, monkeypatch
    ):
        # A validator a site adds itself has codes the frontend doesn't know.
        def validate_password(password, user=None):
            raise ValidationError(
                [
                    ValidationError("No vowels.", code="site_no_vowels"),
                    ValidationError("Too short.", code="password_too_short"),
                    ValidationError("No emoji.", code="site_no_emoji"),
                ]
            )

        monkeypatch.setattr("api_general.views.validate_password", validate_password)

        assert password_error_keys("x", member.user) == [
            "error.passwordInvalid",
            "error.passwordTooShort",
        ]
