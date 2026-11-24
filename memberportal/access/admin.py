from django.contrib import admin
from rest_framework_api_key.admin import APIKeyModelAdmin
from .models import *


@admin.register(AccessControlledDeviceAPIKey)
class AccessControlledDeviceAPIKeyAdmin(APIKeyModelAdmin):
    pass


@admin.register(ExternalAccessControlAPIKey)
class ExternalAccessControlAPIKey(APIKeyModelAdmin):
    pass


@admin.register(Doors)
class DoorsAdmin(admin.ModelAdmin):
    pass


@admin.register(DoorLog)
class DoorLogAdmin(admin.ModelAdmin):
    pass


@admin.register(Interlock)
class InterlockAdmin(admin.ModelAdmin):
    pass


@admin.register(InterlockAccessGrant)
class InterlockAccessGrantAdmin(admin.ModelAdmin):
    list_display = ("profile", "interlock", "role", "granted_by", "granted_date")
    list_filter = ("role", "interlock")
    search_fields = (
        "profile__first_name",
        "profile__last_name",
        "profile__user__email",
        "interlock__name",
    )
    raw_id_fields = ("profile", "granted_by")


@admin.register(InterlockLog)
class InterlockLogAdmin(admin.ModelAdmin):
    pass


@admin.register(MemberbucksDevice)
class MemberbucksDeviceAdmin(admin.ModelAdmin):
    pass


# TODO:
# @admin.register(MemberbucksDeviceLog)
# class MemberbucksDeviceLogAdmin(admin.ModelAdmin):
#     pass
