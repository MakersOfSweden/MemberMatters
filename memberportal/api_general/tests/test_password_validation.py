"""Django's password validators (AUTH_PASSWORD_VALIDATORS) on the two places a
member picks a password through the API: signing up and changing it.
"""

import pytest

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

    def test_a_wrong_current_password_is_checked_before_the_new_one(
        self, authed_client
    ):
        # Otherwise the error keys would tell someone at an unlocked session
        # about the password rules without their knowing the current password.
        response = self.change(authed_client, "not-my-password", "password")

        assert response.status_code == 403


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
