"""Extend durable action vocabulary for explicitly approved event-type creation."""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def constraints(create: bool) -> None:
    extra = ",'create_event_type'" if create else ""
    op.execute("ALTER TABLE tasks DROP CONSTRAINT task_intent")
    op.execute("ALTER TABLE actions DROP CONSTRAINT action_type")
    width = 17 if create else 15
    op.execute(f"ALTER TABLE tasks ALTER COLUMN intent TYPE VARCHAR({width})")
    op.execute(f"ALTER TABLE actions ALTER COLUMN kind TYPE VARCHAR({width})")
    op.execute(
        "ALTER TABLE tasks ADD CONSTRAINT task_intent CHECK "
        "(intent IN ('book','list','cancel','reschedule','edit_event_type'" + extra + "))"
    )
    op.execute(
        "ALTER TABLE actions ADD CONSTRAINT action_type CHECK "
        "(kind IN ('book','cancel','reschedule','edit_event_type'" + extra + "))"
    )


def upgrade() -> None:
    constraints(True)


def downgrade() -> None:
    op.execute("""DO $$ BEGIN
        IF EXISTS (SELECT 1 FROM actions WHERE kind = 'create_event_type')
           OR EXISTS (SELECT 1 FROM tasks WHERE intent = 'create_event_type') THEN
            RAISE EXCEPTION 'Event-type creation history prevents this downgrade';
        END IF;
    END $$""")
    constraints(False)
