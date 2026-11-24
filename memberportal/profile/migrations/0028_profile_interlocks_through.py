# Hand-written: Django can't AlterField an M2M onto a `through` model, so the
# state change and the data move are separated. Both directions read and write
# through the ORM and schema editor rather than raw SQL, so they behave the
# same on SQLite (dev, CI) and PostgreSQL (production).

from django.db import migrations, models


def _old_through(apps):
    # Before this migration Profile.interlocks has Django's auto-created
    # through model (table profile_profile_interlocks). SeparateDatabaseAndState
    # hands both RunPython directions that pre-migration state.
    Profile = apps.get_model("profile", "Profile")
    return Profile._meta.get_field("interlocks").remote_field.through


def copy_to_access_grants(apps, schema_editor):
    OldThrough = _old_through(apps)
    if (
        OldThrough._meta.db_table
        not in schema_editor.connection.introspection.table_names()
    ):
        # Already moved, e.g. by an earlier version of this change.
        return

    InterlockAccessGrant = apps.get_model("access", "InterlockAccessGrant")
    InterlockAccessGrant.objects.bulk_create(
        [
            # Who granted these, and when, was never recorded.
            InterlockAccessGrant(
                profile_id=profile_id,
                interlock_id=interlock_id,
                granted_by=None,
                granted_date=None,
            )
            for profile_id, interlock_id in OldThrough.objects.values_list(
                "profile_id", "interlock_id"
            )
        ],
        ignore_conflicts=True,
    )
    schema_editor.delete_model(OldThrough)


def copy_back_to_profile_interlocks(apps, schema_editor):
    OldThrough = _old_through(apps)
    schema_editor.create_model(OldThrough)

    InterlockAccessGrant = apps.get_model("access", "InterlockAccessGrant")
    OldThrough.objects.bulk_create(
        [
            OldThrough(profile_id=profile_id, interlock_id=interlock_id)
            for profile_id, interlock_id in InterlockAccessGrant.objects.values_list(
                "profile_id", "interlock_id"
            )
        ]
    )


class Migration(migrations.Migration):

    dependencies = [
        ("access", "0022_interlockaccessgrant"),
        ("profile", "0027_digital_id_token_expire_aware_default"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AlterField(
                    model_name="profile",
                    name="interlocks",
                    field=models.ManyToManyField(
                        blank=True,
                        through="access.InterlockAccessGrant",
                        to="access.interlock",
                    ),
                ),
            ],
            database_operations=[
                migrations.RunPython(
                    copy_to_access_grants, copy_back_to_profile_interlocks
                ),
            ],
        ),
    ]
