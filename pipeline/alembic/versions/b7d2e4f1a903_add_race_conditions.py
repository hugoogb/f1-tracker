"""add race conditions

Race control messages and weather samples for a race, from OpenF1 (2023+).
A message can name drivers, held in a link table that goes with the message.

Revision ID: b7d2e4f1a903
Revises: a1c4e7b2d905
Create Date: 2026-12-17 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b7d2e4f1a903"
down_revision: str | Sequence[str] | None = "a1c4e7b2d905"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "race_control_messages",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("race_id", sa.String(), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lap", sa.Integer(), nullable=True),
        sa.Column("category", sa.String(), nullable=False),
        sa.Column("flag", sa.String(), nullable=True),
        sa.Column("scope", sa.String(), nullable=True),
        sa.Column("sector", sa.Integer(), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["race_id"], ["races.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_race_control_messages_race_id", "race_control_messages", ["race_id"], unique=False
    )
    op.create_table(
        "race_control_message_drivers",
        sa.Column("message_id", sa.String(), nullable=False),
        sa.Column("driver_id", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(["message_id"], ["race_control_messages.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["driver_id"], ["drivers.id"]),
        sa.PrimaryKeyConstraint("message_id", "driver_id"),
    )
    op.create_table(
        "race_weather",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("race_id", sa.String(), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lap", sa.Integer(), nullable=True),
        sa.Column("air_c", sa.Float(), nullable=True),
        sa.Column("track_c", sa.Float(), nullable=True),
        sa.Column("humidity", sa.Float(), nullable=True),
        sa.Column("pressure", sa.Float(), nullable=True),
        sa.Column("wind_speed", sa.Float(), nullable=True),
        sa.Column("wind_direction", sa.Integer(), nullable=True),
        sa.Column("rainfall", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["race_id"], ["races.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_race_weather_race_id", "race_weather", ["race_id"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_race_weather_race_id", table_name="race_weather")
    op.drop_table("race_weather")
    op.drop_table("race_control_message_drivers")
    op.drop_index("ix_race_control_messages_race_id", table_name="race_control_messages")
    op.drop_table("race_control_messages")
