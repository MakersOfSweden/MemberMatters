from django import forms


class EmailServiceSelect(forms.Select):
    """The EMAIL_SERVICE dropdown on the Constance settings page.

    Its script shows only the settings of the chosen service, which the
    dropdown lists in its data-email-service-fields attribute.
    """

    class Media:
        js = ("api_admin_tools/email_service_fields.js",)
