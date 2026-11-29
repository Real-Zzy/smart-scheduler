"""Allow authorized event-type edits without modifying the frozen initial revision."""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE tasks DROP CONSTRAINT task_intent")
    op.execute("ALTER TABLE actions DROP CONSTRAINT action_type")
    op.execute("ALTER TABLE tasks ALTER COLUMN intent TYPE VARCHAR(15)")
    op.execute("ALTER TABLE actions ALTER COLUMN kind TYPE VARCHAR(15)")
    op.execute(
        "ALTER TABLE tasks ADD CONSTRAINT task_intent CHECK "
        "(intent IN ('book','list','cancel','reschedule','edit_event_type'))"
    )
    op.execute(
        "ALTER TABLE actions ADD CONSTRAINT action_type CHECK "
        "(kind IN ('book','cancel','reschedule','edit_event_type'))"
    )


def downgrade() -> None:
    # Refuse to erase or strand durable edit records during a downgrade.
    op.execute("""DO $$ BEGIN
        IF EXISTS (SELECT 1 FROM actions WHERE kind = 'edit_event_type')
           OR EXISTS (SELECT 1 FROM tasks WHERE intent = 'edit_event_type') THEN
            RAISE EXCEPTION 'Event-type edit history prevents this downgrade';
        END IF;
    END $$""")
    op.execute("ALTER TABLE tasks DROP CONSTRAINT task_intent")
    op.execute("ALTER TABLE actions DROP CONSTRAINT action_type")
    op.execute("ALTER TABLE tasks ALTER COLUMN intent TYPE VARCHAR(10)")
    op.execute("ALTER TABLE actions ALTER COLUMN kind TYPE VARCHAR(10)")
    op.execute(
        "ALTER TABLE tasks ADD CONSTRAINT task_intent CHECK "
        "(intent IN ('book','list','cancel','reschedule'))"
    )
    op.execute(
        "ALTER TABLE actions ADD CONSTRAINT action_type CHECK "
        "(kind IN ('book','cancel','reschedule'))"
    )
