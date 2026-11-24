"""profile/0028 moves interlock access onto access.InterlockAccessGrant.

Production runs PostgreSQL, so the data step must not lean on SQLite-only SQL;
this replays it on whichever backend the suite runs on. It needs real
migrations, so it only runs on the --migrations leg.
"""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from access.models import InterlockAccessGrant
from tests.factories import InterlockFactory, ProfileFactory, UserFactory

pytestmark = pytest.mark.django_db(transaction=True)

OLD_TABLE = "profile_profile_interlocks"
BEFORE = [
    ("profile", "0027_digital_id_token_expire_aware_default"),
    ("access", "0021_char32_uuid_fields"),
]


def migrate(targets=None):
    executor = MigrationExecutor(connection)
    executor.migrate(targets or executor.loader.graph.leaf_nodes())


def old_rows():
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT profile_id, interlock_id FROM {OLD_TABLE}")
        return set(cursor.fetchall())


def insert_old_row(profile, interlock):
    with connection.cursor() as cursor:
        cursor.execute(
            f"INSERT INTO {OLD_TABLE} (profile_id, interlock_id) VALUES (%s, %s)",
            [profile.id, interlock.id],
        )


@pytest.fixture
def migrations_leg(request):
    if request.config.getoption("nomigrations"):
        pytest.skip("needs real migrations; runs on the --migrations leg")
    yield
    migrate()  # leave the full schema for the tests that follow


def test_existing_access_survives_the_move(migrations_leg):
    member = ProfileFactory()
    lathe, mill = InterlockFactory(), InterlockFactory()
    migrate(BEFORE)
    insert_old_row(member, lathe)
    insert_old_row(member, mill)

    migrate()

    assert OLD_TABLE not in connection.introspection.table_names()
    grants = InterlockAccessGrant.objects.filter(profile=member)
    assert {g.interlock_id for g in grants} == {lathe.id, mill.id}
    # Nobody recorded who granted these or when, so the move doesn't invent it.
    assert {(g.granted_by, g.granted_date) for g in grants} == {(None, None)}
    assert set(member.interlocks.all()) == {lathe, mill}


def test_rolling_back_restores_access_with_its_history_dropped(migrations_leg):
    member, other = ProfileFactory(), ProfileFactory()
    lathe, mill = InterlockFactory(), InterlockFactory()
    InterlockAccessGrant.objects.create(
        profile=member, interlock=lathe, granted_by=UserFactory()
    )
    InterlockAccessGrant.objects.create(profile=other, interlock=mill)

    migrate(BEFORE)

    assert "access_interlockaccessgrant" not in connection.introspection.table_names()
    assert old_rows() == {(member.id, lathe.id), (other.id, mill.id)}


def test_a_database_already_moved_by_an_earlier_version_is_left_alone(
    migrations_leg,
):
    migrate(BEFORE)
    with connection.schema_editor() as editor:
        editor.execute(editor.sql_delete_table % {"table": OLD_TABLE})

    migrate()

    assert not InterlockAccessGrant.objects.exists()
