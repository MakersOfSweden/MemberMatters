from access.models import (
    Doors,
    Interlock,
    InterlockAccessGrant,
    MemberbucksDevice,
    display_name,
    log_access_change,
    HasExternalAccessControlAPIKey,
)
from profile.models import Profile, User
import api_access.metrics as metrics
from api_access.permissions import IsAnyInterlockTrainer, IsInterlockTrainer

from django.db import IntegrityError, transaction
from django.db.models import Case, F, IntegerField, Q, Value, When
from django.shortcuts import get_object_or_404
from rest_framework import status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from constance import config


def _caller_level(request, interlock):
    """How far up the interlock's roles the caller sits (see ROLE_LEVELS)."""
    if request.user.is_staff:
        return InterlockAccessGrant.LEVEL_STAFF
    grant = InterlockAccessGrant.objects.filter(
        profile__user=request.user, interlock=interlock
    ).first()
    return grant.role_level if grant else InterlockAccessGrant.LEVEL_NONE


class AccessSystemStatus(APIView):
    """
    get: This method returns the current status of the access system.
    """

    permission_classes = (HasExternalAccessControlAPIKey | permissions.IsAdminUser,)

    def get(self, request):
        statusObject = {
            "doors": [],
            "interlocks": [],
            "memberbucksDevices": [],
        }

        error_if_offline = request.GET.get("errorIfOffline", False)
        a_device_is_offline = False
        total_count, offline_count, online_count, locked_out_count = 0, 0, 0, 0

        def reset_count():
            nonlocal total_count, offline_count, online_count, locked_out_count
            total_count, offline_count, online_count, locked_out_count = 0, 0, 0, 0

        def update_count(device_offline=False, device_locked_out=False):
            nonlocal total_count, offline_count, online_count, locked_out_count
            total_count += 1
            if device_offline:
                offline_count += 1
            else:
                online_count += 1
            if device_locked_out:
                locked_out_count += 1

        def report_count(device_type: str):
            nonlocal total_count, offline_count, online_count, locked_out_count
            metrics.devices_total.labels(type=device_type).set(total_count)
            metrics.devices_online_total.labels(type=device_type).set(online_count)
            metrics.devices_offline_total.labels(type=device_type).set(offline_count)
            metrics.devices_locked_out_total.labels(type=device_type).set(
                locked_out_count
            )

        for door in Doors.objects.all():
            offline = door.get_unavailable()
            update_count(offline, door.locked_out)

            statusObject["doors"].append(
                {
                    "id": door.id,
                    "name": door.name,
                    "lastSeen": door.last_seen,
                    "lockedOut": door.locked_out,
                    "offline": offline,
                }
            )
            if offline and door.report_online_status:
                a_device_is_offline = True

        # report door metrics
        report_count("door")
        reset_count()

        for interlock in Interlock.objects.all():
            offline = interlock.get_unavailable()
            update_count(offline, interlock.locked_out)

            statusObject["interlocks"].append(
                {
                    "id": interlock.id,
                    "name": interlock.name,
                    "lastSeen": interlock.last_seen,
                    "lockedOut": interlock.locked_out,
                    "offline": offline,
                }
            )
            if offline and interlock.report_online_status:
                a_device_is_offline = True

        # report interlock metrics
        report_count("interlock")
        reset_count()

        for memberbucksDevice in MemberbucksDevice.objects.all():
            offline = memberbucksDevice.get_unavailable()
            update_count(offline, memberbucksDevice.locked_out)

            statusObject["memberbucksDevices"].append(
                {
                    "id": memberbucksDevice.id,
                    "name": memberbucksDevice.name,
                    "lastSeen": memberbucksDevice.last_seen,
                    "lockedOut": memberbucksDevice.locked_out,
                    "offline": offline,
                }
            )
            if offline and memberbucksDevice.report_online_status:
                a_device_is_offline = True

        # report spacebucksDevices metrics
        report_count("spacebucksDevice")
        reset_count()

        if error_if_offline and a_device_is_offline:
            return Response(statusObject, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        return Response(statusObject)


class UserAccessPermissions(APIView):
    """
    get: This method returns the current user's access permissions.
    """

    def get(self, request):
        return Response(request.user.profile.get_access_permissions())


class AuthoriseDoor(APIView):
    """
    post: This method authorises a member to access a door.
    """

    permission_classes = (permissions.IsAdminUser,)

    def put(self, request, door_id, user_id):
        member = User.objects.get(pk=user_id)
        door = Doors.objects.get(pk=door_id)

        member.profile.doors.add(door)
        door.sync()

        return Response()


class AuthoriseInterlock(APIView):
    """
    put: This method authorises a member to access an interlock.
    Admins, and trainers on that interlock, may do this.
    """

    permission_classes = (permissions.IsAdminUser | IsInterlockTrainer,)

    def put(self, request, interlock_id, user_id):
        profile = get_object_or_404(Profile, user_id=user_id)
        interlock = get_object_or_404(Interlock, pk=interlock_id)

        # Former members are the admins' to deal with, as in the member search.
        if not request.user.is_staff and profile.state == "inactive":
            return Response(status=status.HTTP_403_FORBIDDEN)

        # An existing grant is kept as it is, along with who made it and, for a
        # trainer, their role.
        had_access = profile.interlock_grants.filter(interlock=interlock).exists()
        try:
            with transaction.atomic():
                profile.interlocks.add(
                    interlock, through_defaults={"granted_by": request.user}
                )
        except IntegrityError:
            # Another request granted the same access between add()'s check and
            # its insert (a custom through model can't ignore the duplicate).
            # That request logs it.
            had_access = True
        if not had_access:
            log_access_change(
                profile,
                interlock,
                request.user,
                "grant",
                f"Access to {interlock.name} granted by "
                f"{display_name(request.user)}.",
            )
        interlock.sync()

        return Response()


class RevokeDoor(APIView):
    """
    put: This method revokes a member's access to a door.
    """

    permission_classes = (permissions.IsAdminUser,)

    def put(self, request, door_id, user_id):
        member = User.objects.get(pk=user_id)
        door = Doors.objects.get(pk=door_id)

        member.profile.doors.remove(door)
        door.sync()

        return Response()


class RevokeInterlock(APIView):
    """
    put: This method revokes a member's access to an interlock.
    Admins may revoke anyone's; trainers on that interlock may revoke plain
    user access, but not a trainer's, an admin's or a former member's.
    """

    permission_classes = (permissions.IsAdminUser | IsInterlockTrainer,)

    def put(self, request, interlock_id, user_id):
        profile = get_object_or_404(Profile, user_id=user_id)
        interlock = get_object_or_404(Interlock, pk=interlock_id)

        # Former members are the admins' to deal with, as for granting, and an
        # admin's access is for another admin to revoke: admins outrank
        # trainers, as trainers outrank plain users.
        if not request.user.is_staff and (
            profile.state == "inactive" or profile.user.is_staff
        ):
            return Response(status=status.HTTP_403_FORBIDDEN)

        grant = InterlockAccessGrant.objects.filter(
            profile=profile, interlock=interlock
        ).first()
        if grant is None:
            return Response()

        if _caller_level(request, interlock) <= grant.role_level:
            return Response(status=status.HTTP_403_FORBIDDEN)

        # Through the relation, so it sends m2m_changed like any access change.
        profile.interlocks.remove(interlock)
        log_access_change(
            profile,
            interlock,
            request.user,
            "revoke",
            f"Access to {interlock.name} revoked by {display_name(request.user)}.",
            role=grant.role,
            granted_by=grant.granted_by_id,
            granted_by_name=grant.granted_by_name,
            granted_date=grant.granted_date.isoformat() if grant.granted_date else None,
        )
        interlock.sync()

        return Response()


class AssignInterlockTrainer(APIView):
    """
    put: Makes a member a trainer on an interlock, granting them access to it
    if they didn't have it.
    """

    permission_classes = (permissions.IsAdminUser,)

    def put(self, request, interlock_id, user_id):
        profile = get_object_or_404(Profile, user_id=user_id)
        interlock = get_object_or_404(Interlock, pk=interlock_id)

        grant, created = InterlockAccessGrant.objects.get_or_create(
            profile=profile,
            interlock=interlock,
            defaults={
                "granted_by": request.user,
                "role": InterlockAccessGrant.ROLE_TRAINER,
            },
        )
        previous_role = None if created else grant.role
        if grant.role != InterlockAccessGrant.ROLE_TRAINER:
            # Only the role changes: who first gave them access, and when, is
            # training history worth keeping.
            grant.role = InterlockAccessGrant.ROLE_TRAINER
            grant.save(update_fields=["role"])
        if previous_role != InterlockAccessGrant.ROLE_TRAINER:
            log_access_change(
                profile,
                interlock,
                request.user,
                "make_trainer",
                f"Made a trainer on {interlock.name} by "
                f"{display_name(request.user)}.",
                previous_role=previous_role,
            )

        interlock.sync()
        return Response()


class RevokeInterlockTrainer(APIView):
    """
    put: Stops a member being a trainer on an interlock. They keep plain access
    to it; revoke that separately.
    """

    permission_classes = (permissions.IsAdminUser,)

    def put(self, request, interlock_id, user_id):
        profile = get_object_or_404(Profile, user_id=user_id)
        interlock = get_object_or_404(Interlock, pk=interlock_id)

        demoted = InterlockAccessGrant.objects.filter(
            profile=profile,
            interlock=interlock,
            role=InterlockAccessGrant.ROLE_TRAINER,
        ).update(role=InterlockAccessGrant.ROLE_USER)
        if demoted:
            log_access_change(
                profile,
                interlock,
                request.user,
                "remove_trainer",
                f"Removed as a trainer on {interlock.name} by "
                f"{display_name(request.user)}; keeps access.",
            )

        return Response()


class ManagedInterlocks(APIView):
    """
    get: The interlocks the caller is a trainer on, with who may use each.
    """

    def get(self, request):
        trained = InterlockAccessGrant.trainer_grants_for(request.user).select_related(
            "interlock"
        )

        result = []
        for mine in trained:
            grants = (
                InterlockAccessGrant.objects.filter(interlock=mine.interlock)
                # Former members' details stay with the admins.
                .exclude(profile__state="inactive")
                .select_related("profile__user", "granted_by__profile")
                .order_by(F("granted_date").desc(nulls_last=True), "-id")
            )
            result.append(
                {
                    "id": mine.interlock.id,
                    "name": mine.interlock.name,
                    "description": mine.interlock.description,
                    "users": [
                        g.get_object()
                        for g in grants
                        if g.role == InterlockAccessGrant.ROLE_USER
                    ],
                    "trainers": [
                        g.get_object()
                        for g in grants
                        if g.role == InterlockAccessGrant.ROLE_TRAINER
                    ],
                }
            )

        return Response(result)


class MemberSearch(APIView):
    """
    get: Members matching ?q= (two characters or more), for admins and trainers
    picking who to grant access to. Each word of q must appear in the first
    name, last name or email.

    ?exclude_interlock=<id> leaves out members who already hold a grant on
    that interlock, and adding ?exclude_role=<role> narrows that to grants of
    that role (so a member with plain access can still be found to promote to
    trainer). Only admins and that interlock's trainers may exclude by it, as
    the exclusion would otherwise reveal who has access to it.
    """

    permission_classes = (permissions.IsAdminUser | IsAnyInterlockTrainer,)

    def get(self, request):
        q = request.GET.get("q", "").strip()
        exclude_interlock = request.GET.get("exclude_interlock")
        exclude_role = request.GET.get("exclude_role") or None

        if exclude_role and exclude_interlock is None:
            # A role only narrows an interlock's exclusion.
            return Response(status=status.HTTP_400_BAD_REQUEST)
        if exclude_interlock is not None:
            # isascii: isdigit() also accepts digits such as "²" that the ORM
            # can't turn into an id.
            valid_id = exclude_interlock.isascii() and exclude_interlock.isdigit()
            if not valid_id or exclude_role not in (
                None,
                *InterlockAccessGrant.ROLE_LEVELS,
            ):
                return Response(status=status.HTTP_400_BAD_REQUEST)
            if not request.user.is_staff and not (
                InterlockAccessGrant.trainer_grants_for(request.user)
                .filter(interlock_id=exclude_interlock)
                .exists()
            ):
                return Response(status=status.HTTP_403_FORBIDDEN)

        if len(q) < 2:
            return Response([])

        # Every word has to match a name or the email, so a full name such as
        # "tess trai" finds Tess Trainer.
        terms = q.split()
        profiles = Profile.objects.all()
        for term in terms:
            profiles = profiles.filter(
                Q(first_name__icontains=term)
                | Q(last_name__icontains=term)
                | Q(user__email__icontains=term)
            )
        if not request.user.is_staff:
            # Trainers grant access to current and joining members; former
            # members' details stay with the admins.
            profiles = profiles.exclude(state="inactive")
        if exclude_interlock is not None:
            # One subquery of matching grants, so the interlock and role have
            # to match the same grant. Two conditions in a plain exclude() on
            # this multi-valued relation would be tested separately, hiding a
            # member who holds plain access here and trains somewhere else.
            held = InterlockAccessGrant.objects.filter(interlock_id=exclude_interlock)
            if exclude_role:
                held = held.filter(role=exclude_role)
            profiles = profiles.exclude(interlock_grants__in=held)

        profiles = (
            profiles.select_related("user")
            # A name that starts with the query is most likely who's meant:
            # "ian" should offer Ian before Brian.
            .annotate(
                rank=Case(
                    When(
                        Q(first_name__istartswith=terms[0])
                        | Q(last_name__istartswith=terms[0]),
                        then=Value(0),
                    ),
                    default=Value(1),
                    output_field=IntegerField(),
                )
            ).order_by("rank", "first_name", "last_name", "id")[:20]
        )
        return Response(
            [
                {"id": p.user.id, "name": p.get_full_name(), "email": p.user.email}
                for p in profiles
            ]
        )


class RebootInterlock(APIView):
    """
    post: This method will reboot the specified interlock.
    """

    permission_classes = (permissions.IsAdminUser,)

    def post(self, request, interlock_id):
        interlock = Interlock.objects.get(pk=interlock_id)
        interlock.log_force_rebooted()

        return Response({"success": interlock.reboot()})


class SyncDoor(APIView):
    """
    post: This method will force sync the specified door.
    """

    permission_classes = (permissions.IsAdminUser,)

    def post(self, request, door_id):
        door = Doors.objects.get(pk=door_id)
        door.log_force_sync()

        return Response({"success": door.sync(request=request)})


class RebootDoor(APIView):
    """
    post: This method will reboot the specified door.
    """

    permission_classes = (permissions.IsAdminUser,)

    def post(self, request, door_id):
        door = Doors.objects.get(pk=door_id)
        door.log_force_rebooted()

        return Response({"success": door.reboot(request=request)})


class BumpDoor(APIView):
    """
    post: This method will 'bump' the specified door. Note this MAY be called externally with an API key.
    """

    permission_classes = (HasExternalAccessControlAPIKey | permissions.IsAdminUser,)

    def post(self, request, door_id):
        # at this point the credentials been authorised by the permissions classes above
        # BUT we still need to check if the API is enabled or it's a user making the request
        if config.ENABLE_DOOR_BUMP_API or request.user.is_authenticated:
            door = Doors.objects.get(pk=door_id)
            bumped = door.bump(request)
            door.log_force_bump()
            return Response({"success": bumped})
        else:
            return Response(
                {"success": False, "error": "This API is disabled in the config."},
                status=status.HTTP_403_FORBIDDEN,
            )


class LockDevice(APIView):
    """
    post: This method will 'lock' the specified device. Note this MAY be called externally with an API key.
    """

    permission_classes = (HasExternalAccessControlAPIKey | permissions.IsAdminUser,)

    def post(self, request, door_id=None, interlock_id=None):
        # at this point the credentials been authorised by the permissions classes above
        # BUT we still need to check if the API is enabled or it's a user making the request
        if config.ENABLE_DOOR_BUMP_API or request.user.is_authenticated:
            device = (
                Doors.objects.get(pk=door_id)
                if door_id
                else Interlock.objects.get(pk=interlock_id)
            )
            locked = device.lock(request)
            device.log_force_lock()
            return Response({"success": locked})
        else:
            return Response(
                {"success": False, "error": "This API is disabled in the config."},
                status=status.HTTP_403_FORBIDDEN,
            )


class UnlockDevice(APIView):
    """
    post: This method will 'unlock' the specified device. Note this MAY be called externally with an API key.
    """

    permission_classes = (HasExternalAccessControlAPIKey | permissions.IsAdminUser,)

    def post(self, request, door_id=None, interlock_id=None):
        # at this point the credentials been authorised by the permissions classes above
        # BUT we still need to check if the API is enabled or it's a user making the request
        if config.ENABLE_DOOR_BUMP_API or request.user.is_authenticated:
            device = (
                Doors.objects.get(pk=door_id)
                if door_id
                else Interlock.objects.get(pk=interlock_id)
            )
            unlocked = device.unlock(request)
            device.log_force_unlock()
            return Response({"success": unlocked})
        else:
            return Response(
                {"success": False, "error": "This API is disabled in the config."},
                status=status.HTTP_403_FORBIDDEN,
            )
