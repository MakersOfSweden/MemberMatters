import csv
import json
import re
from datetime import datetime
from datetime import timezone as dt_timezone
from urllib.parse import urlparse

import stripe
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from constance import config
from constance.codecs import dumps, loads
from constance.models import Constance as ConstanceSetting
from django.db import IntegrityError, transaction
from django.db.models import F, Sum, Value, CharField, Count, Max, Prefetch
from django.db.models.functions import Concat
from django.db.utils import OperationalError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.translation import gettext
from rest_framework import permissions
from rest_framework import serializers
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_api_key.permissions import HasAPIKey
from sentry_sdk import capture_exception
from sentry_sdk import capture_message

from access import models
from access.models import DoorLog, InterlockAccessGrant, InterlockLog, display_name
from api_general.models import DashboardCard
from api_billing.stripe_customer import update_stripe_customer_on_commit
from api_billing.stripe_utils import (
    invoice_subscription_id,
    subscription_period_end,
)
from api_billing.views import (
    ensure_stripe_customer,
    _email_admin_cancel_failed,
)
from membermatters.dates import from_unix
from memberbucks.models import (
    MemberBucks,
    MemberbucksProductPurchaseLog,
)
from profile.models import (
    CompleteSignupOutcome,
    Profile,
    SignupTriggeredBy,
    CancelTriggeredBy,
    User,
    UserEventLog,
    log_event,
    welcome_email_cards,
)
from profile.profile_changes import (
    ADMIN,
    ProfileConflict,
    ProfileFieldErrors,
    save_profile_changes,
)
from profile.profile_fields import HIDDEN, field_mode, setting_modes
from profile.rfid import rfid_format_error, rfid_format_rules
from services.sanitize import clean_html
from services import sms
from services.emails import send_email_to_admin
from services.email_i18n import member_email_translation
from .models import MemberTier, PaymentPlan


class StripeAPIView(APIView):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if not config.ENABLE_STRIPE:
            return

        try:
            stripe.api_key = config.STRIPE_SECRET_KEY
        except OperationalError as error:
            capture_exception(error)


class GetMembers(APIView):
    """
    get: This method returns a list of members.
    """

    permission_classes = (permissions.IsAdminUser | HasAPIKey,)

    def get(self, request):
        filtered = []

        members_queryset = User.objects.select_related("profile")

        screenName = request.GET.get("screenName")
        if screenName is not None:
            members_queryset = members_queryset.filter(profile__screen_name=screenName)

        members = members_queryset.all()

        for member in members:
            filtered.append(member.profile.get_basic_profile())

        return Response(filtered)


class SignupProgress(APIView):
    """
    get: Returns noob/inactive members with their signup-step progress so an
    admin can triage who needs help without opening each profile.
    """

    permission_classes = (permissions.IsAdminUser | HasAPIKey,)

    def get(self, request):
        # select_related the user so get_basic_profile()'s user access
        # doesn't fire a query per member.
        profiles = (
            Profile.objects.filter(state__in=["noob", "inactive"])
            .select_related("user")
            .all()
        )

        result = []
        for p in profiles:
            data = p.get_basic_profile()
            data["requiredSteps"] = p.can_signup()["requiredSteps"]
            result.append(data)

        return Response(result)


class MakeMember(APIView):
    """
    post: Activate a member ("Make Member") — admin override.

    Refused (409) for a locked member: the lock is cleared by an explicit
    unlock, never as a side effect of activating. The override skips the
    billing and requirements gates, not an operator's decision.

    Deactivation is not handled here — it flows through
    MemberCancelMembership.
    """

    permission_classes = (permissions.IsAdminUser,)

    def post(self, request, member_id):
        member = User.objects.get(id=member_id)
        result = member.profile.complete_signup(
            SignupTriggeredBy.ADMIN_OVERRIDE_ACTIVATE,
            request=request,
        )
        if result.outcome == CompleteSignupOutcome.STATE_LOCKED:
            return Response(
                {"success": False, "message": "adminTools.activateLockedNotAllowed"},
                status=status.HTTP_409_CONFLICT,
            )

        return Response({"success": True, "outcome": result.outcome.value})


class MemberAdminDisabledAccess(APIView):
    """
    post: Pause/resume a member's door access (admin override).

    Orthogonal to state / subscription_status — flips the
    `admin_disabled_access` flag so an operator can revoke access during a
    dispute or pause without cancelling billing. Body: {"disabled": true|false}
    """

    permission_classes = (permissions.IsAdminUser,)

    def post(self, request, member_id):
        member = User.objects.get(id=member_id)
        disabled = request.data.get("disabled")
        if not isinstance(disabled, bool):
            return Response(status=status.HTTP_400_BAD_REQUEST)
        member.profile.set_admin_disabled_access(disabled, request=request)
        return Response({"success": True})


class MemberCancelMembership(StripeAPIView):
    """
    post: Admin cancels a member's membership.

    Body: {"timing": "at_period_end" | "immediately"}

    With a live Stripe subscription, orchestrates the Stripe cancel here
    then complete_cancel(ADMIN_OVERRIDE_CANCEL) reacts on the profile
    side; "immediately" records a "Xd Yh remaining" audit entry. With no
    live subscription, deactivates the member directly.
    """

    permission_classes = (permissions.IsAdminUser,)

    def post(self, request, member_id):
        member = User.objects.get(id=member_id)
        profile = member.profile

        # No live subscription (Stripe disabled, or never subscribed):
        # nothing to cancel in Stripe, so just deactivate the member.
        if not profile.stripe_subscription_id:
            profile.complete_cancel(
                CancelTriggeredBy.ADMIN_OVERRIDE_CANCEL, request=request
            )
            admin_subject = (
                f"{request.user.get_full_name()} cancelled "
                f"{profile.get_full_name()}'s membership (no live subscription)."
            )
            try:
                send_email_to_admin(
                    subject=admin_subject,
                    template_vars={
                        "title": admin_subject,
                        "message": admin_subject,
                    },
                    user=request.user,
                    reply_to=request.user.email,
                )
            except Exception as e:
                capture_exception(e)
            return Response({"success": True})

        timing = request.data.get("timing", "at_period_end")
        if timing not in ("at_period_end", "immediately"):
            return Response(
                {"success": False, "message": "billing.invalidTiming"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if timing == "at_period_end":
            return self._cancel_at_period_end(request, profile)
        return self._cancel_immediately(request, profile)

    def _cancel_at_period_end(self, request, profile):
        # Schedule cancel-at-period-end on Stripe. complete_cancel is NOT
        # called yet — the actual deactivation flows through
        # customer.subscription.deleted when the period ends.
        failed = False
        with transaction.atomic():
            locked = Profile.objects.select_for_update().get(pk=profile.pk)

            if not locked.stripe_subscription_id:
                return Response(
                    {"success": False, "message": "paymentPlan.notExists"},
                    status=status.HTTP_409_CONFLICT,
                )

            try:
                modified = stripe.Subscription.modify(
                    locked.stripe_subscription_id,
                    cancel_at_period_end=True,
                )
            except stripe.StripeError as e:
                capture_exception(e)
                failed = True
            else:
                if not modified.cancel_at_period_end:
                    failed = True
                else:
                    locked.subscription_status = "cancelling"
                    locked.save(update_fields=["subscription_status"])

                    locked.user.log_event(
                        f"Admin scheduled membership cancellation at "
                        f"period end (by {request.user.get_full_name()}).",
                        "admin",
                    )

                    with member_email_translation(locked.user):
                        member_subject = gettext(
                            "Your membership cancellation is scheduled"
                        )
                        member_message = gettext(
                            "An admin has scheduled your membership to cancel at the "
                            "end of the current billing period. Your access continues "
                            "until then."
                        )
                    admin_subject = (
                        f"{request.user.get_full_name()} cancelled "
                        f"{locked.get_full_name()}'s membership (at period end)."
                    )
                    actor = request.user
                    member_user = locked.user

                    def _on_commit_notifications():
                        try:
                            member_user.email_notification(
                                member_subject, member_message
                            )
                        except Exception as e:
                            capture_exception(e)
                        try:
                            send_email_to_admin(
                                subject=admin_subject,
                                template_vars={
                                    "title": admin_subject,
                                    "message": admin_subject,
                                },
                                user=actor,
                                reply_to=actor.email,
                            )
                        except Exception as e:
                            capture_exception(e)

                    transaction.on_commit(_on_commit_notifications)
                    return Response({"success": True})

        if failed:
            _email_admin_cancel_failed(request.user)
        return Response({"success": False})

    def _cancel_immediately(self, request, profile):
        # Immediate cancel: capture period_end for the audit "Xd Yh remaining"
        # line, do Stripe-side cleanup (void invoices + Subscription.delete)
        # on_commit, then call complete_cancel(ADMIN_OVERRIDE_CANCEL) for the
        # profile-side reaction.
        with transaction.atomic():
            locked = Profile.objects.select_for_update().get(pk=profile.pk)

            if not locked.stripe_subscription_id:
                return Response(
                    {"success": False, "message": "paymentPlan.notExists"},
                    status=status.HTTP_409_CONFLICT,
                )

            subscription_id = locked.stripe_subscription_id
            full_name = locked.get_full_name()

            # Capture current_period_end so operators have the unused window
            # for prorated refunds. If Stripe is unreachable we still cancel
            # locally — the remaining line just gets omitted.
            period_end_dt = None
            try:
                stripe_sub = stripe.Subscription.retrieve(subscription_id)
                period_end_ts = subscription_period_end(stripe_sub)
                if period_end_ts:
                    period_end_dt = datetime.fromtimestamp(
                        period_end_ts, tz=dt_timezone.utc
                    )
            except stripe.StripeError as e:
                capture_exception(e)

            locked.membership_plan = None
            locked.stripe_subscription_id = None
            locked.subscription_status = "inactive"
            locked.save(
                update_fields=[
                    "membership_plan",
                    "stripe_subscription_id",
                    "subscription_status",
                ]
            )

            if period_end_dt:
                remaining = period_end_dt - timezone.now()
                if remaining.total_seconds() > 0:
                    days = remaining.days
                    hours = remaining.seconds // 3600
                    locked.user.log_event(
                        f"Admin cancelled membership immediately with "
                        f"{days}d {hours}h remaining on the current billing "
                        f"period (period_end={period_end_dt.isoformat()}).",
                        "stripe",
                    )

            with member_email_translation(locked.user):
                member_subject = gettext("Your membership has been cancelled")
                member_message = gettext(
                    "An admin has cancelled your membership effective immediately. "
                    "Your subscription has been ended and any open invoices voided. "
                    "If this is unexpected, please let us know."
                )
            admin_subject = (
                f"{request.user.get_full_name()} cancelled "
                f"{full_name}'s membership (immediately)."
            )
            actor = request.user
            member_user = locked.user

            # Registered before _on_commit_stripe_cleanup / _on_commit_complete_cancel
            # so the explanation email lands before deactivate()'s access-
            # disabled notification, matching the at-period-end ordering.
            def _on_commit_notifications():
                try:
                    member_user.email_notification(member_subject, member_message)
                except Exception as e:
                    capture_exception(e)
                try:
                    send_email_to_admin(
                        subject=admin_subject,
                        template_vars={
                            "title": admin_subject,
                            "message": admin_subject,
                        },
                        user=actor,
                        reply_to=actor.email,
                    )
                except Exception as e:
                    capture_exception(e)

            transaction.on_commit(_on_commit_notifications)

            def _on_commit_stripe_cleanup(
                subscription_id=subscription_id,
                user=locked.user,
                full_name=full_name,
            ):
                try:
                    try:
                        open_invoices = stripe.Invoice.list(
                            subscription=subscription_id, status="open"
                        )
                        for invoice in open_invoices.auto_paging_iter():
                            try:
                                stripe.Invoice.void_invoice(invoice.id)
                            except stripe.StripeError as e:
                                capture_exception(e)
                        stripe.Subscription.delete(
                            subscription_id, invoice_now=False, prorate=False
                        )
                    except stripe.StripeError as e:
                        capture_exception(e)
                        user.log_event(
                            f"Failed to delete subscription {subscription_id} "
                            "on Stripe after admin DB cancel; manual cleanup "
                            "required.",
                            "stripe",
                        )
                        failure_subject = (
                            f"Action Required: clean up Stripe subscription "
                            f"{subscription_id} for {full_name}"
                        )
                        failure_message = (
                            f"An admin cancelled {full_name}'s membership in "
                            "the portal, but the Stripe-side cleanup failed. "
                            f"Subscription {subscription_id} and any open "
                            "invoices may still be live in Stripe — please "
                            "void/delete them manually."
                        )
                        try:
                            send_email_to_admin(
                                subject=failure_subject,
                                template_vars={
                                    "title": failure_subject,
                                    "message": failure_message,
                                },
                                user=user,
                                reply_to=user.email,
                            )
                        except Exception as email_err:
                            capture_exception(email_err)
                except Exception as e:
                    capture_exception(e)

            transaction.on_commit(_on_commit_stripe_cleanup)

            def _on_commit_complete_cancel(profile=locked):
                try:
                    profile.complete_cancel(
                        CancelTriggeredBy.ADMIN_OVERRIDE_CANCEL,
                        request=request,
                    )
                except Exception as e:
                    capture_exception(e)

            transaction.on_commit(_on_commit_complete_cancel)

        return Response({"success": True})


class MemberStateLock(APIView):
    """
    post: Lock or unlock a member's state against automated changes.

    Body: {"locked": true|false}. Locking is refused (409) for an active
    member: the lock guards against automated activation, so it is only
    meaningful while a member is noob or inactive. A live subscription is
    not grounds for refusal — see Profile.set_state_locked.
    """

    permission_classes = (permissions.IsAdminUser,)

    def post(self, request, member_id):
        member = User.objects.get(id=member_id)
        locked = request.data.get("locked")
        if not isinstance(locked, bool):
            return Response(status=status.HTTP_400_BAD_REQUEST)

        if not member.profile.set_state_locked(locked, request=request):
            return Response(
                {"success": False, "message": "adminTools.lockNotAllowed"},
                status=status.HTTP_409_CONFLICT,
            )

        return Response({"success": True})


class Doors(APIView):
    """
    get: returns a list of doors.
    put: updates a specific door.
    delete: deletes a specific door.
    """

    permission_classes = (permissions.IsAdminUser,)

    def get(self, request):
        doors = models.Doors.objects.all()

        def get_door(door):
            logs = models.DoorLog.objects.filter(door_id=door.id)

            # Query to get the statistics
            stats = (
                logs.select_related("user__profile")
                .values("door_id")
                .annotate(
                    screen_name=F("user__profile__screen_name"),
                    full_name=Concat(
                        F("user__profile__first_name"),
                        Value(" "),
                        F("user__profile__last_name"),
                        output_field=CharField(),
                    ),
                    total_swipes=Count("door_id"),
                    last_swipe=Max("date"),
                )
                .order_by("-total_swipes")
            )

            return {
                "id": door.id,
                "name": door.name,
                "description": door.description,
                "ipAddress": door.ip_address,
                "serialNumber": door.serial_number,
                "lastSeen": door.last_seen,
                "offline": door.get_unavailable(),
                "defaultAccess": door.all_members,
                "maintenanceLockout": door.locked_out,
                "playThemeOnSwipe": door.play_theme,
                "postDiscordOnSwipe": door.post_to_discord,
                "postSlackOnSwipe": door.post_to_slack,
                "exemptFromSignin": door.exempt_signin,
                "hiddenToMembers": door.hidden,
                "totalSwipes": logs.count(),
                "userStats": stats,
            }

        return Response(map(get_door, doors))

    def put(self, request, door_id):
        door = models.Doors.objects.get(pk=door_id)
        data = request.data
        all_members_added = False
        all_members_removed = False
        locked_out_changed = False

        if door.all_members != data.get("defaultAccess"):
            if data.get("defaultAccess"):
                all_members_added = True
            else:
                all_members_removed = True

        if door.locked_out != data.get("maintenanceLockout"):
            locked_out_changed = True

        # Noted before the fields are overwritten below.
        exempt_signin_changed = door.exempt_signin != data.get("exemptFromSignin")

        door.name = data.get("name")
        door.description = data.get("description")
        door.ip_address = data.get("ipAddress")
        door.serial_number = data.get("serialNumber")
        door.all_members = data.get("defaultAccess")
        door.locked_out = data.get("maintenanceLockout")
        door.play_theme = data.get("playThemeOnSwipe")
        door.post_to_discord = data.get("postDiscordOnSwipe")
        door.post_to_slack = data.get("postSlackOnSwipe")
        door.exempt_signin = data.get("exemptFromSignin")
        door.hidden = data.get("hiddenToMembers")
        door.save()

        if locked_out_changed:
            channel_layer = get_channel_layer()
            async_to_sync(channel_layer.group_send)(
                door.serial_number, {"type": "update_device_locked_out"}
            )

        if all_members_added or all_members_removed:
            members = User.objects.all()

            for member in members:
                if all_members_added:
                    member.profile.doors.add(door)
                else:
                    member.profile.doors.remove(door)

        if (
            all_members_added
            or all_members_removed
            or locked_out_changed
            or exempt_signin_changed
        ):
            # once we're done, sync changes to the device
            door.sync()

            # update the door object on the websocket consumer
            channel_layer = get_channel_layer()
            async_to_sync(channel_layer.group_send)(
                door.serial_number, {"type": "update_device_object"}
            )

        return Response()

    def delete(self, request, door_id):
        door = models.Doors.objects.get(pk=door_id)
        door.delete()

        return Response()


class InterlockCreateSerializer(serializers.ModelSerializer):
    ipAddress = serializers.IPAddressField(
        source="ip_address", required=False, allow_null=True, allow_blank=True
    )
    # Optional. A device commissions itself by serial number when it first
    # connects, so giving it here binds the device to this interlock (and the
    # access already granted on it) rather than to a new one.
    serialNumber = serializers.CharField(
        source="serial_number",
        required=False,
        allow_null=True,
        allow_blank=True,
        max_length=50,
    )

    class Meta:
        model = models.Interlock
        fields = ("name", "description", "ipAddress", "serialNumber")
        extra_kwargs = {"description": {"required": False, "allow_blank": True}}

    def validate_ipAddress(self, value):
        # The column is nullable, and on Postgres an empty string isn't an inet.
        return value or None

    def validate_serialNumber(self, value):
        value = value or None
        # Unique across every kind of device, not just interlocks: the column
        # is on the shared AccessControlledDevice table.
        others = models.AccessControlledDevice.objects.filter(serial_number=value)
        if self.instance is not None:
            others = others.exclude(pk=self.instance.pk)
        if value and others.exists():
            raise serializers.ValidationError(
                "Another device already has this serial number."
            )
        return value


class Interlocks(APIView):
    """
    get: returns a list of interlocks.
    post: create an interlock.
    put: update a specific interlock.
    delete: delete a specific interlock.
    """

    permission_classes = (permissions.IsAdminUser,)

    def post(self, request):
        serializer = InterlockCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        try:
            with transaction.atomic():
                interlock = serializer.save()
        except IntegrityError:
            # Validation passed, but another admin, or a device commissioning
            # itself, took the name or serial number before the insert.
            return Response(
                {
                    "non_field_errors": [
                        "Another device was just added with this name or serial "
                        "number."
                    ]
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response({"id": interlock.id}, status=status.HTTP_201_CREATED)

    def get(self, request):
        # By name, as the device table sorts them, so Previous/Next in the
        # device dialog walk the order the admin sees.
        interlocks = models.Interlock.objects.order_by("name").prefetch_related(
            Prefetch(
                "access_grants",
                queryset=InterlockAccessGrant.objects.select_related(
                    "profile__user", "granted_by__profile"
                ).order_by(F("granted_date").desc(nulls_last=True), "-id"),
            )
        )

        def get_interlock(interlock):
            # Calculate total on time
            logs = InterlockLog.objects.filter(interlock_id=interlock.id)
            total_time = logs.aggregate(total_time=Sum("total_time")).get("total_time")
            total_time_seconds = total_time.total_seconds() if total_time else 0

            # Retrieve stats
            stats = (
                logs.select_related("user_started__profile")
                .values("interlock_id")
                .annotate(
                    screen_name=F("user_started__profile__screen_name"),
                    full_name=Concat(
                        F("user_started__profile__first_name"),
                        Value(" "),
                        F("user_started__profile__last_name"),
                        output_field=CharField(),
                    ),
                    total_swipes=Count("total_time"),
                    total_seconds=Sum("total_time"),
                )
                .order_by("-total_seconds", "-total_swipes")
            )

            return {
                "id": interlock.id,
                "authorised": interlock.authorised,
                "name": interlock.name,
                "description": interlock.description,
                "ipAddress": interlock.ip_address,
                "serialNumber": interlock.serial_number,
                "lastSeen": interlock.last_seen,
                "offline": interlock.get_unavailable(),
                "defaultAccess": interlock.all_members,
                "maintenanceLockout": interlock.locked_out,
                "playThemeOnSwipe": interlock.play_theme,
                "exemptFromSignin": interlock.exempt_signin,
                "hiddenToMembers": interlock.hidden,
                "totalTimeSeconds": total_time_seconds,
                "userStats": list(stats),
                "authorisedMembers": [
                    grant.get_object() for grant in interlock.access_grants.all()
                ],
            }

        return Response(map(get_interlock, interlocks))

    def put(self, request, interlock_id):
        interlock = models.Interlock.objects.get(pk=interlock_id)
        data = request.data

        # Optional, so callers that don't send it leave the device bound. It's
        # checked before anything is saved, as Add Interlock checks it.
        if "serialNumber" in data:
            serial = InterlockCreateSerializer(
                instance=interlock,
                data={"serialNumber": data.get("serialNumber")},
                partial=True,
            )
            if not serial.is_valid():
                return Response(serial.errors, status=status.HTTP_400_BAD_REQUEST)
            interlock.serial_number = serial.validated_data["serial_number"]

        all_members_added = False
        all_members_removed = False
        locked_out_changed = False

        if interlock.all_members != data.get("defaultAccess"):
            if data.get("defaultAccess"):
                all_members_added = True
            else:
                all_members_removed = True

        if interlock.locked_out != data.get("maintenanceLockout"):
            locked_out_changed = True

        # Noted before the fields are overwritten below.
        exempt_signin_changed = interlock.exempt_signin != data.get("exemptFromSignin")

        interlock.name = data.get("name")
        interlock.description = data.get("description")
        interlock.ip_address = data.get("ipAddress")
        interlock.all_members = data.get("defaultAccess")
        interlock.locked_out = data.get("maintenanceLockout")
        interlock.play_theme = data.get("playThemeOnSwipe")
        interlock.exempt_signin = data.get("exemptFromSignin")
        interlock.hidden = data.get("hiddenToMembers")
        interlock.save()

        # Device messages go to the serial number. An interlock added from the
        # web UI has none until a device is bound to it, so there's no one to
        # tell (sync() makes the same check).
        if locked_out_changed and interlock.serial_number:
            channel_layer = get_channel_layer()
            async_to_sync(channel_layer.group_send)(
                interlock.serial_number, {"type": "update_device_locked_out"}
            )

        if all_members_added or all_members_removed:
            members = User.objects.all()

            for member in members:
                if all_members_added:
                    member.profile.interlocks.add(interlock)
                else:
                    member.profile.interlocks.remove(interlock)

            # One entry for the interlock rather than one on every member's log.
            log_event(
                f"Default access to {interlock.name} "
                f"{'turned on' if all_members_added else 'turned off'} "
                f"by {display_name(request.user)}.",
                "interlock",
                data=json.dumps(
                    {
                        "action": (
                            "default_access_on"
                            if all_members_added
                            else "default_access_off"
                        ),
                        "interlock": interlock.id,
                        "by": request.user.id,
                    }
                ),
                interlock=interlock,
            )

        if (
            all_members_added
            or all_members_removed
            or locked_out_changed
            or exempt_signin_changed
        ):
            # once we're done, sync changes to the device
            interlock.sync()

            # update the door object on the websocket consumer
            if interlock.serial_number:
                channel_layer = get_channel_layer()
                async_to_sync(channel_layer.group_send)(
                    interlock.serial_number, {"type": "update_device_object"}
                )

        return Response()

    def delete(self, request, interlock_id):
        interlock = models.Interlock.objects.get(pk=interlock_id)
        interlock.delete()

        return Response()


def _spreadsheet_safe(value):
    """Stops a spreadsheet running a cell as a formula (CSV injection).

    Member names are typed in by members, and this file is meant to be opened
    in a spreadsheet, where a cell starting with one of these runs as one.
    """
    if value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


class InterlockAccessCSV(APIView):
    """
    get: every interlock grant as a CSV: who may use which interlock, in what
    role, and who granted it when.
    """

    permission_classes = (permissions.IsAdminUser,)

    def get(self, request):
        grants = InterlockAccessGrant.objects.select_related(
            "interlock", "profile__user", "granted_by__profile"
        ).order_by(
            "interlock__name", "role", "profile__first_name", "profile__last_name"
        )

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="interlock-access.csv"'
        writer = csv.writer(response)
        writer.writerow(
            [
                "Interlock",
                "Member Name",
                "Member Email",
                "Role",
                "Granted By",
                "Granted Date",
            ]
        )
        for grant in grants:
            granted_date = (
                timezone.localtime(grant.granted_date).strftime("%Y-%m-%d %H:%M")
                if grant.granted_date
                else ""
            )
            writer.writerow(
                [
                    _spreadsheet_safe(value)
                    for value in [
                        grant.interlock.name,
                        grant.profile.get_full_name(),
                        grant.profile.user.email,
                        grant.role,
                        grant.granted_by_name or "",
                        granted_date,
                    ]
                ]
            )

        return response


class MemberbucksDevices(APIView):
    """
    get: returns a list of memberbucks devices.
    put: update a specific memberbucks device.
    delete: delete a specific memberbucks device.
    """

    permission_classes = (permissions.IsAdminUser,)

    def get(self, request):
        devices = models.MemberbucksDevice.objects.all()

        def get_device(device):
            # Calculate total transaction volume
            purchases = MemberbucksProductPurchaseLog.objects.filter(
                memberbucks_device_id=device.id, success=True
            )
            total_count = purchases.count()
            total_volume = (
                purchases.aggregate(total_volume=Sum("price")).get("total_volume") or 0
            ) / 100

            # Retrieve stats
            stats = (
                purchases.select_related("user__profile")
                .values("memberbucks_device_id")
                .annotate(
                    screen_name=F("user__profile__screen_name"),
                    full_name=Concat(
                        F("user__profile__first_name"),
                        Value(" "),
                        F("user__profile__last_name"),
                        output_field=CharField(),
                    ),
                    total_purchases=Count("price"),
                    total_volume=(Sum("price") or 0) / 100,
                )
                .order_by("-total_purchases", "-total_volume")
            )

            return {
                "id": device.id,
                "authorised": device.authorised,
                "name": device.name,
                "description": device.description,
                "ipAddress": device.ip_address,
                "lastSeen": device.last_seen,
                "offline": device.get_unavailable(),
                "defaultAccess": device.all_members,
                "maintenanceLockout": device.locked_out,
                "playThemeOnSwipe": device.play_theme,
                "exemptFromSignin": device.exempt_signin,
                "hiddenToMembers": device.hidden,
                "totalPurchases": total_count,
                "totalVolume": total_volume,
                "userStats": list(stats),
            }

        return Response(map(get_device, devices))

    def put(self, request, device_id):
        device = models.MemberbucksDevice.objects.get(pk=device_id)

        data = request.data

        device.name = data.get("name")
        device.description = data.get("description")
        device.ip_address = data.get("ipAddress")

        device.all_members = data.get("defaultAccess")
        device.locked_out = data.get("maintenanceLockout")
        device.play_theme = data.get("playThemeOnSwipe")
        device.exempt_signin = data.get("exemptFromSignin")
        device.hidden = data.get("hiddenToMembers")

        device.save()

        return Response()

    def delete(self, request, device_id):
        device = models.MemberbucksDevice.objects.get(pk=device_id)
        device.delete()

        return Response()


class MemberAccess(APIView):
    """
    get: This method gets a member's access permissions.
    """

    permission_classes = (permissions.IsAdminUser | HasAPIKey,)

    def get(self, request, member_id):
        member = User.objects.get(id=member_id)

        return Response(member.profile.get_access_permissions(ignore_user_state=True))


class MemberWelcomeEmail(APIView):
    """
    post: This method sends a welcome email to the specified member.
    """

    permission_classes = (permissions.IsAdminUser,)

    def post(self, request, member_id):
        member = User.objects.get(id=member_id)
        member.email_welcome()

        return Response()


class MemberSendSms(APIView):
    """
    post: This method sends a custom sms alert to the specified member.
    """

    permission_classes = (permissions.IsAdminUser,)

    def post(self, request, member_id):
        member = User.objects.get(id=member_id)
        sms_body = request.data["smsBody"]

        if not config.SMS_ENABLE:
            return Response(
                {"success": False, "message": "SMS functionality not enabled."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        if field_mode("phone") == HIDDEN:
            return Response(
                {
                    "success": False,
                    "message": "No SMS is sent while the phone field is hidden.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not member.profile.phone:
            return Response(
                {"success": False, "message": "Member does not have a phone number."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # check if the sms body exists, is at least 1 character, and isn't more than 320 characters
        if not sms_body or len(sms_body) < 1 or len(sms_body) > 320:
            return Response(
                {"success": False, "message": "SMS body is invalid."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        sms_message = sms.SMS()
        sms_message.send_custom_notification(
            to_number=member.profile.phone,
            message=sms_body,
            portal_user_sender=request.user,
            portal_user_recipient=member,
        )

        return Response()


class MemberEnsureStripeCustomer(StripeAPIView):
    """
    post: This method ensures that a Stripe customer exists for the specified member.
    """

    permission_classes = (permissions.IsAdminUser,)

    def post(self, request, member_id):
        member = get_object_or_404(User, id=member_id)

        ok, err = ensure_stripe_customer(member)
        if ok:
            return Response(
                {
                    "success": True,
                    "message": f"Stripe customer exists with ID: {member.profile.stripe_customer_id}",
                }
            )
        else:
            return Response(
                {
                    "success": False,
                    "message": "Failed to create Stripe customer. Please try again later.",
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )


def _rfid_holder(rfid, exclude_user_id):
    """The profile holding `rfid`, other than the given user's, or None."""
    return Profile.objects.filter(rfid=rfid).exclude(user_id=exclude_user_id).first()


def _rfid_holder_name(profile):
    """The holder's display name, or None if they have no name set.

    get_full_name() is `first_name + " " + last_name`, so a member with
    neither comes back as a lone space rather than empty.
    """
    return profile.get_full_name().strip() or None


def _rfid_conflict_response(holder):
    """The 409 for a tag already held by `holder`, or by someone who has since
    given it up if `holder` is None.

    Names the holder so an admin can go and find them. These are admin-only
    views, so the name is not a disclosure; the member-facing equivalent in
    api_billing.AssignAccessCard deliberately stays anonymous.
    """
    name = _rfid_holder_name(holder) if holder is not None else None
    if name is None:
        return Response(
            {"message": "validation.rfidAlreadyInUseNoName"},
            status=status.HTTP_409_CONFLICT,
        )
    return Response(
        {"message": "validation.rfidAlreadyInUse", "usedBy": name},
        status=status.HTTP_409_CONFLICT,
    )


class RFIDInUse(APIView):
    """
    post: Whether an RFID tag is already held by a member, and by whom.

    Body: {"rfid": str, "excludeMemberId": int (optional)}. excludeMemberId
    leaves out the member being edited, so their own tag doesn't read as a
    collision. A POST so the tag, a door credential, stays out of URLs and
    access logs.
    """

    permission_classes = (permissions.IsAdminUser,)

    def post(self, request):
        rfid = request.data.get("rfid") or ""
        exclude_member_id = request.data.get("excludeMemberId")

        if isinstance(exclude_member_id, str) and exclude_member_id.isdecimal():
            exclude_member_id = int(exclude_member_id)
        if not isinstance(rfid, str) or not (
            exclude_member_id is None
            or (
                isinstance(exclude_member_id, int)
                and not isinstance(exclude_member_id, bool)
            )
        ):
            return Response(
                {"message": "error.requestFailed"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        rfid = rfid.strip()
        holder = _rfid_holder(rfid, exclude_member_id) if rfid else None
        if holder is None:
            return Response({"inUse": False})

        # usedBy is None for a nameless holder; the client then shows the
        # nameless message rather than "assigned to ."
        return Response({"inUse": True, "usedBy": _rfid_holder_name(holder)})


class MemberEmailExport(APIView):
    """
    post: Opt a member out of, or back in to, the admin email export.

    Body: {"excludeFromEmailExport": true|false}. Only that flag is written,
    so the toggle neither needs nor saves the rest of the profile form.
    """

    permission_classes = (permissions.IsAdminUser,)

    def post(self, request, member_id):
        member = get_object_or_404(User, id=member_id)
        exclude = request.data.get("excludeFromEmailExport")
        if not isinstance(exclude, bool):
            return Response(status=status.HTTP_400_BAD_REQUEST)

        member.profile.exclude_from_email_export = exclude
        member.profile.save(update_fields=["exclude_from_email_export"])

        return Response({"success": True})


class MemberProfile(APIView):
    """
    put: This method updates a member's profile.
    """

    permission_classes = (permissions.IsAdminUser,)

    def put(self, request, member_id):
        member = get_object_or_404(User, id=member_id)
        body = request.data

        # The access card isn't one of the profile fields yet: see the to-do
        # in profile/profile_fields.py. It is only changed when it is sent.
        rfid = (body.get("rfidCard") or "").strip() or None
        rfid_changed = "rfidCard" in body and member.profile.rfid != rfid

        # Only a changed tag is checked, so a member holding a tag from
        # before the RFID format rules were turned on can still be edited.
        rfid_rules = rfid_format_rules()
        rfid_error = (
            rfid_format_error(rfid, rfid_rules) if rfid_changed and rfid else None
        )
        if rfid_error == "not_numeric":
            return Response(
                {"message": "validation.rfidMustBeNumeric"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if rfid_error == "too_long":
            return Response(
                {
                    "message": "validation.rfidTooLong",
                    "maxLength": rfid_rules[1],
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if rfid_changed and rfid:
            holder = _rfid_holder(rfid, member.id)
            if holder is not None:
                return _rfid_conflict_response(holder)

        try:
            with transaction.atomic():
                # Each field follows its PROFILE_FIELD_* setting: an admin can
                # change any field that isn't hidden, but can't leave a
                # required one blank.
                changed = save_profile_changes(member.profile, body, ADMIN)
                if rfid_changed:
                    member.profile.rfid = rfid
                    member.profile.save(update_fields=["rfid"])
                update_stripe_customer_on_commit(member.profile, changed)
        except ProfileFieldErrors as error:
            return Response(error.errors, status=status.HTTP_400_BAD_REQUEST)
        except ProfileConflict as conflict:
            return Response(
                {"message": conflict.message}, status=status.HTTP_409_CONFLICT
            )
        except IntegrityError:
            # The profile fields handle their own races, so another request
            # committed the same tag between the check above and this save.
            return _rfid_conflict_response(_rfid_holder(rfid, member.id))

        if rfid_changed:
            for door in member.profile.doors.all():
                door.sync()

        return Response()


class ManageMembershipTier(StripeAPIView):
    """
    get: gets a membership tier.
    post: creates a new membership tier.
    put: updates a membership tier.
    delete: deletes a membership tier.
    """

    permission_classes = (permissions.IsAdminUser,)

    def get_tier(self, tier: MemberTier):
        return {
            "id": tier.id,
            "name": tier.name,
            "description": tier.description,
            "visible": tier.visible,
            "featured": tier.featured,
            "stripeId": tier.stripe_id,
        }

    def get(self, request, tier_id=None):
        if tier_id:
            try:
                tier = MemberTier.objects.get(pk=tier_id)
                return Response(self.get_tier(tier))

            except MemberTier.DoesNotExist as e:
                return Response(status=status.HTTP_404_NOT_FOUND)

        else:
            formatted_tiers = []

            for tier in MemberTier.objects.all():
                formatted_tiers.append(self.get_tier(tier))

            return Response(formatted_tiers)

    def post(self, request):
        body = request.data

        try:
            product = stripe.Product.create(
                name=body["name"], description=body["description"]
            )
            tier = MemberTier.objects.create(
                name=body["name"],
                description=body["description"],
                visible=body["visible"],
                featured=body["featured"],
                stripe_id=product.id,
            )

            return Response(self.get_tier(tier))

        except stripe.AuthenticationError:
            return Response(
                {"success": False, "message": "error.stripeNotConfigured"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def put(self, request, tier_id):
        body = request.data

        tier = MemberTier.objects.get(pk=tier_id)

        tier.name = body["name"]
        tier.description = body["description"]
        tier.visible = body["visible"]
        tier.featured = body["featured"]
        tier.save()

        return Response(self.get_tier(tier))

    def delete(self, request, tier_id):
        tier = MemberTier.objects.get(pk=tier_id)
        tier.delete()

        return Response()


class ManageMembershipTierPlan(StripeAPIView):
    """
    get: gets an individual or a list of payment plans.
    post: creates a new payment plan.

    """

    permission_classes = (permissions.IsAdminUser,)

    def get_plan(self, plan: PaymentPlan):
        return {
            "id": plan.id,
            "name": plan.name,
            "description": plan.description,
            "stripeId": plan.stripe_id,
            "memberTier": plan.member_tier.id,
            "visible": plan.visible,
            "currency": plan.currency,
            "cost": plan.cost / 100,  # convert to dollars
            "intervalCount": plan.interval_count,
            "interval": plan.interval,
        }

    def get(self, request, plan_id=None, tier_id=None):
        if plan_id:
            try:
                plan = PaymentPlan.objects.get(pk=plan_id)
                return Response(self.get_plan(plan))

            except PaymentPlan.DoesNotExist as e:
                return Response(status=status.HTTP_404_NOT_FOUND)

        if tier_id:
            try:
                formatted_plans = []

                for plan in PaymentPlan.objects.filter(member_tier=tier_id):
                    formatted_plans.append(self.get_plan(plan))

                return Response(formatted_plans)

            except PaymentPlan.DoesNotExist as e:
                return Response(status=status.HTTP_404_NOT_FOUND)

        else:
            formatted_plans = []

            for plan in PaymentPlan.objects.all():
                formatted_plans.append(self.get_plan(plan))

            return Response(formatted_plans)

    def post(self, request, tier_id=None):
        if tier_id is not None:
            return Response(status=status.HTTP_400_BAD_REQUEST)

        body = request.data

        member_tier = MemberTier.objects.get(pk=body["memberTier"])

        stripe_plan = stripe.Price.create(
            unit_amount=round(body["cost"]),
            currency=str(body["currency"]).lower(),
            recurring={
                "interval": body["interval"],
                "interval_count": body["intervalCount"],
            },
            product=member_tier.stripe_id,
        )

        plan = PaymentPlan.objects.create(
            name=body["name"],
            description=body.get("description", ""),
            stripe_id=stripe_plan.id,
            member_tier_id=body["memberTier"],
            visible=body["visible"],
            currency=str(body["currency"]).lower(),
            cost=round(body["cost"]),
            interval_count=body["intervalCount"],
            interval=body["interval"],
        )

        return Response(self.get_plan(plan))

    def put(self, request, plan_id):
        body = request.data

        plan = PaymentPlan.objects.get(pk=plan_id)

        plan.name = body["name"]
        plan.description = body.get("description", "")
        plan.visible = body["visible"]
        plan.cost = body["cost"]
        plan.save()

        return Response(self.get_plan(plan))

    def delete(self, request, plan_id):
        plan = PaymentPlan.objects.get(pk=plan_id)
        plan.delete()

        return Response()


class MemberBillingInfo(StripeAPIView):
    """
    get: This method gets a member's memberbucks/billing info. Subscription
    details live in MemberSubscriptionInfo so the slow Stripe call there
    doesn't hold up this (DB-only) data.
    """

    permission_classes = (permissions.IsAdminUser | HasAPIKey,)

    def get(self, request, member_id):
        member = User.objects.get(id=member_id)

        billing_info = {}

        # get the most recent memberbucks transactions and order them by date
        recent_transactions = MemberBucks.objects.filter(user=member).order_by("date")[
            ::-1
        ][:100]

        def get_transaction(transaction):
            return transaction.get_transaction_display()

        billing_info["memberbucks"] = {
            "balance": member.profile.memberbucks_balance,
            "stripe_card_last_digits": member.profile.stripe_card_last_digits,
            "stripe_card_expiry": member.profile.stripe_card_expiry,
            "transactions": map(get_transaction, recent_transactions),
            "lastPurchase": member.profile.last_memberbucks_purchase,
        }

        return Response(billing_info)


class MemberSubscriptionInfo(StripeAPIView):
    """
    get: This method gets a member's subscription info from Stripe. Split out
    from MemberBillingInfo so a slow/unavailable Stripe doesn't block the rest
    of the billing tab.
    """

    permission_classes = (permissions.IsAdminUser | HasAPIKey,)

    def get(self, request, member_id):
        member = User.objects.get(id=member_id)

        result = {"subscription": None, "subscriptionUnavailable": False}

        if member.profile.membership_plan and member.profile.stripe_subscription_id:
            try:
                s = stripe.Subscription.retrieve(
                    member.profile.stripe_subscription_id,
                    # expand so invoice-billed members get a payable link
                    expand=["latest_invoice"],
                )
            except stripe.StripeError as e:
                capture_exception(e)
                result["subscriptionUnavailable"] = True
                return Response(result)

            invoice_url = None
            if s.latest_invoice and hasattr(s.latest_invoice, "hosted_invoice_url"):
                invoice_url = s.latest_invoice.hosted_invoice_url

            result["subscription"] = {
                "status": member.profile.subscription_status,
                "billingCycleAnchor": from_unix(s.billing_cycle_anchor),
                "currentPeriodEnd": from_unix(subscription_period_end(s)),
                "cancelAt": from_unix(s.cancel_at),
                "cancelAtPeriodEnd": s.cancel_at_period_end,
                "startDate": from_unix(s.start_date),
                "collectionMethod": s.collection_method,
                "billingMethod": member.profile.billing_method,
                "invoiceUrl": invoice_url,
                "membershipTier": member.profile.membership_plan.member_tier.get_object(),
                "membershipPlan": member.profile.membership_plan.get_object(),
            }

        return Response(result)


class MemberLogs(APIView):
    """
    get: This method gets a member's logs.
    """

    permission_classes = (permissions.IsAdminUser | HasAPIKey,)

    def get(self, request, member_id):
        user = User.objects.get(id=member_id)

        user_event_logs = []
        door_logs = []
        interlock_logs = []

        for user_event_log in UserEventLog.objects.order_by("-date").filter(user=user)[
            :1000
        ]:
            user_event_logs.append(
                {
                    "date": user_event_log.date,
                    "description": user_event_log.description,
                    "logtype": user_event_log.get_logtype_display(),
                }
            )

        for door_log in DoorLog.objects.order_by("-date").filter(user=user)[:500]:
            door_logs.append(
                {
                    "date": door_log.date,
                    "door": door_log.door.name,
                    "success": door_log.success,
                }
            )

        for interlock_log in InterlockLog.objects.filter(user_started=user)[:1000]:
            status = None

            if not interlock_log.success:
                status = -1
            else:
                status = 1 if interlock_log.date_ended else 0

            interlock_logs.append(
                {
                    "interlockName": interlock_log.interlock.name,
                    "dateStarted": interlock_log.date_started,
                    "totalTime": interlock_log.total_time,
                    "totalCost": (interlock_log.total_cost or 0) / 100,
                    "status": status,
                    "userEnded": (
                        interlock_log.user_ended.get_full_name()
                        if interlock_log.user_ended
                        else None
                    ),
                }
            )

        logs = {
            "userEventLogs": user_event_logs,
            "doorLogs": door_logs,
            "interlockLogs": interlock_logs,
        }

        return Response(logs)


class ManageSettings(APIView):
    """
    get: This method gets a constance setting value or values.
    put: This method updates a constance setting value.
    """

    permission_classes = (permissions.IsAdminUser,)

    def get_setting(self, setting):
        return {
            "key": setting.key,
            "value": loads(setting.value),
        }

    def get(self, request, setting_key=None):
        if setting_key:
            try:
                setting = ConstanceSetting.objects.get(key=setting_key)
                return Response(self.get_setting(setting))

            except ConstanceSetting.DoesNotExist as e:
                return Response(status=status.HTTP_404_NOT_FOUND)

        else:
            settings = []

            for setting in ConstanceSetting.objects.all():
                settings.append(self.get_setting(setting))

            return Response(settings)

    def put(self, request, setting_key=None):
        if not setting_key:
            return Response(status=status.HTTP_400_BAD_REQUEST)

        body = request.data

        # Choice settings aren't checked by constance outside its admin form,
        # so check the profile field ones here.
        modes = setting_modes(setting_key)
        if modes is not None and body.get("value") not in modes:
            return Response(
                {"message": "error.invalidValue"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            setting = ConstanceSetting.objects.get(key=setting_key)
            setting.value = dumps(body["value"])
            setting.save()

            return Response(self.get_setting(setting))

        except ConstanceSetting.DoesNotExist as e:
            return Response(status=status.HTTP_404_NOT_FOUND)


# An invoice-billed member owes a membership invoice while signing up and again
# at every renewal, until the subscription ends.
OUTSTANDING_INVOICE_STATUSES = ("pending", "active", "cancelling")


def _invoice_billed_profiles():
    return Profile.objects.select_related("user", "membership_plan").filter(
        billing_method="invoice",
        subscription_status__in=OUTSTANDING_INVOICE_STATUSES,
    )


class PendingInvoices(StripeAPIView):
    """
    get: Returns every open Stripe invoice on an invoice-billed membership
    subscription — the first invoice at signup, or a renewal. Used by the
    admin Pending Invoices panel to facilitate off-Stripe payment collection
    (bank transfer, cash, etc.) while still using the Stripe subscription
    mechanism.
    """

    permission_classes = (permissions.IsAdminUser,)

    def get(self, request):
        # Intentionally no ENABLE_INVOICE_BILLING gate: existing invoice
        # subscriptions keep billing in Stripe even when new invoice signups
        # are disabled, so admins still need this view to record off-Stripe
        # payments for those members. The frontend shows a config warning.
        profiles_by_subscription = {
            profile.stripe_subscription_id: profile
            for profile in _invoice_billed_profiles()
            if profile.stripe_subscription_id
        }
        if not profiles_by_subscription:
            return Response([])

        try:
            open_invoices = list(
                stripe.Invoice.list(
                    status="open", collection_method="send_invoice", limit=100
                ).auto_paging_iter()
            )
        except stripe.StripeError as e:
            capture_exception(e)
            return Response(
                {"success": False, "message": "Failed to load invoices from Stripe."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        results = []
        for invoice in open_invoices:
            profile = profiles_by_subscription.get(invoice_subscription_id(invoice))
            if profile is None:
                continue

            plan = profile.membership_plan
            results.append(
                {
                    "memberId": profile.user.id,
                    "memberName": profile.get_full_name(),
                    "memberEmail": profile.user.email,
                    "planName": plan.name if plan else None,
                    "invoiceId": invoice.id,
                    "invoiceNumber": invoice.number,
                    "amountDue": invoice.amount_due,
                    "currency": invoice.currency,
                    "created": from_unix(invoice.created),
                    "dueDate": from_unix(invoice.due_date),
                    "hostedInvoiceUrl": invoice.hosted_invoice_url,
                }
            )

        return Response(results)


class MarkInvoicePaid(StripeAPIView):
    """
    post: Marks a Stripe invoice as paid out-of-band (e.g. bank transfer,
    cash) without charging through Stripe. An optional comment is stored on
    the invoice's metadata for audit trail purposes.
    """

    permission_classes = (permissions.IsAdminUser,)

    def post(self, request, invoice_id):
        # No ENABLE_INVOICE_BILLING gate — admins must be able to record
        # off-Stripe payments for legacy invoice subscriptions even after
        # new invoice signups are disabled.
        comment = (request.data.get("comment") or "").strip()

        try:
            invoice = stripe.Invoice.retrieve(invoice_id)
        except stripe.StripeError as e:
            capture_exception(e)
            return Response(
                {
                    "success": False,
                    "message": "Failed to retrieve invoice from Stripe.",
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        # Only invoices on a live invoice-billed membership subscription can be
        # marked paid — this prevents marking arbitrary invoices in the Stripe
        # account (memberbucks top-ups, unrelated charges, etc.) as paid.
        subscription_id = invoice_subscription_id(invoice)
        member_profile = (
            _invoice_billed_profiles()
            .filter(stripe_subscription_id=subscription_id)
            .first()
            if subscription_id
            else None
        )
        if member_profile is None:
            return Response(
                {
                    "success": False,
                    "message": "Invoice is not for an invoice-billed membership subscription.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            stripe.Invoice.pay(invoice_id, paid_out_of_band=True)
        except stripe.StripeError as e:
            capture_exception(e)
            return Response(
                {
                    "success": False,
                    "message": "Failed to mark invoice as paid in Stripe.",
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        if comment:
            try:
                stripe.Invoice.modify(
                    invoice_id,
                    metadata={
                        # User id (not email) so we don't ship staff PII to
                        # Stripe. Internal lookups can resolve id → user.
                        "marked_paid_by_user_id": str(request.user.id),
                        "marked_paid_comment": comment[:500],
                    },
                )
            except stripe.StripeError as e:
                capture_exception(e)
                request.user.log_event(
                    f"Failed to attach audit comment to Stripe invoice "
                    f"{invoice_id} (invoice was still marked paid).",
                    "stripe",
                    data=comment,
                )

        request.user.log_event(
            f"Marked Stripe invoice {invoice_id} as paid out-of-band.",
            "stripe",
            data=comment,
        )
        member_profile.user.log_event(
            f"Admin {request.user.get_full_name()} marked Stripe invoice "
            f"{invoice_id} as paid out-of-band.",
            "stripe",
            data=comment,
        )

        return Response({"success": True})


class SignupPreview(APIView):
    """
    get: Renders the welcome email exactly as members receive it, plus the
    terms & conditions cards, so admins can preview signup content. Quick
    admin tool — no member context, just the configured content.
    """

    permission_classes = (permissions.IsAdminUser,)

    def get(self, request):
        # Rendered in the member email language, as members receive it.
        with member_email_translation():
            welcome_email_html = render_to_string(
                "email_welcome.html",
                {"email": {"cards": welcome_email_cards()}, "config": config},
            )

        try:
            terms_cards = json.loads(config.TERMS_ACCEPTANCE_CARDS)
        except (ValueError, TypeError):
            terms_cards = []

        return Response(
            {
                "welcomeEmailHtml": welcome_email_html,
                "termsAcceptanceCards": terms_cards,
            }
        )


ROUTE_NAME = re.compile(r"[A-Za-z0-9_-]+")
ICON_NAME = re.compile(r"mdi-[a-z0-9-]+")
LINK_URL_SCHEMES = ("http", "https", "mailto")


class DashboardCardSerializer(serializers.ModelSerializer):
    class Meta:
        model = DashboardCard
        fields = ("title", "icon", "description", "links", "enabled")

    def validate_icon(self, value):
        if not ICON_NAME.fullmatch(value):
            raise serializers.ValidationError(
                "Icons must be a Material Design Icons name, e.g. mdi-calendar."
            )
        return value

    def validate_description(self, value):
        return clean_html(value)

    def validate_links(self, links):
        if not isinstance(links, list) or not all(
            isinstance(link, dict) for link in links
        ):
            raise serializers.ValidationError("Links must be a list of objects.")

        cleaned = []
        for link in links:
            label, url, route = link.get("label"), link.get("url"), link.get("route")

            if not isinstance(label, str) or not label.strip():
                raise serializers.ValidationError("Every link needs a label.")

            if bool(url) == bool(route):
                raise serializers.ValidationError(
                    "Every link needs either a URL or a portal page, not both."
                )

            if url:
                # urlparse strips the leading whitespace and tabs a browser
                # would also ignore, so " javascript:" is caught here too.
                if not isinstance(url, str) or not (
                    url.strip().startswith("/")
                    or urlparse(url).scheme in LINK_URL_SCHEMES
                ):
                    raise serializers.ValidationError(
                        "Link URLs must start with http://, https://, mailto: or /."
                    )
                cleaned.append({"label": label.strip(), "url": url.strip()})
            else:
                if not isinstance(route, str) or not ROUTE_NAME.fullmatch(route):
                    raise serializers.ValidationError("Invalid portal page.")
                cleaned.append({"label": label.strip(), "route": route})

        return cleaned


class DashboardCardOrderSerializer(serializers.Serializer):
    ids = serializers.ListField(child=serializers.IntegerField())


class DashboardCards(APIView):
    """
    get: returns every dashboard card, including disabled ones.
    post: creates a dashboard card at the end of the list.
    """

    permission_classes = (permissions.IsAdminUser,)

    def get(self, request):
        return Response(
            [card.get_admin_object() for card in DashboardCard.objects.all()]
        )

    def post(self, request):
        serializer = DashboardCardSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        last_position = DashboardCard.objects.aggregate(Max("position"))[
            "position__max"
        ]
        card = serializer.save(
            position=0 if last_position is None else last_position + 1
        )

        return Response(card.get_admin_object(), status=status.HTTP_201_CREATED)


class DashboardCardDetail(APIView):
    """
    put: updates the given fields of a dashboard card.
    delete: deletes a dashboard card.
    """

    permission_classes = (permissions.IsAdminUser,)

    def put(self, request, card_id):
        card = get_object_or_404(DashboardCard, pk=card_id)
        serializer = DashboardCardSerializer(card, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        return Response(serializer.save().get_admin_object())

    def delete(self, request, card_id):
        get_object_or_404(DashboardCard, pk=card_id).delete()

        return Response()


class DashboardCardOrder(APIView):
    """
    put: reorders the dashboard cards to match a list of every card id.
    """

    permission_classes = (permissions.IsAdminUser,)

    def put(self, request):
        serializer = DashboardCardOrderSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        ids = serializer.validated_data["ids"]
        cards = DashboardCard.objects.in_bulk()
        # Requiring every card rejects an order built from a stale list, e.g.
        # while another admin added or deleted a card.
        if len(ids) != len(set(ids)) or set(ids) != set(cards):
            return Response(
                {"ids": ["Must list every dashboard card exactly once."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        for position, card_id in enumerate(ids):
            cards[card_id].position = position
        DashboardCard.objects.bulk_update(cards.values(), ["position"])

        return Response([cards[card_id].get_admin_object() for card_id in ids])
