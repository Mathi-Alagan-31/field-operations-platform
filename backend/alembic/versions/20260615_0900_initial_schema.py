"""initial schema: agents, tasks, location_pings, reports

Revision ID: 0001_initial
Revises:
Create Date: 2026-06-15

Hand-authored so `alembic upgrade head` works on a fresh DB without needing a live
connection to autogenerate. Once your DB is up you can also verify it round-trips:
    alembic revision --autogenerate -m "verify"   # should produce an EMPTY migration
An empty autogenerate diff means this file perfectly matches the ORM models.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── agents ──────────────────────────────────────────────────────────────────
    op.create_table(
        "agents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_agents_email", "agents", ["email"], unique=True)

    # ── tasks ───────────────────────────────────────────────────────────────────
    op.create_table(
        "tasks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("assigned_agent_id", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "pending", "in_progress", "completed", "cancelled",
                name="taskstatus", native_enum=False, length=20,
            ),
            nullable=False,
            server_default="pending",
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True),
            server_default=sa.text("now()"), nullable=False,
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True),
            server_default=sa.text("now()"), nullable=False,
        ),
        sa.ForeignKeyConstraint(["assigned_agent_id"], ["agents.id"]),
    )
    op.create_index("ix_tasks_assigned_agent_id", "tasks", ["assigned_agent_id"])

    # ── location_pings ──────────────────────────────────────────────────────────
    op.create_table(
        "location_pings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("agent_id", sa.Integer(), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "synced_at", sa.DateTime(timezone=True),
            server_default=sa.text("now()"), nullable=False,
        ),
        sa.Column("client_id", sa.String(length=36), nullable=False),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"]),
        sa.UniqueConstraint("client_id", name="uq_location_pings_client_id"),
    )
    # The composite index — DESC matches the dashboard query's ORDER BY recorded_at DESC.
    op.create_index(
        "idx_location_agent_time",
        "location_pings",
        ["agent_id", sa.text("recorded_at DESC")],
    )

    # ── reports ─────────────────────────────────────────────────────────────────
    op.create_table(
        "reports",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "type",
            sa.Enum(
                "daily_activity", "coverage",
                name="reporttype", native_enum=False, length=30,
            ),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "queued", "processing", "completed", "failed",
                name="reportstatus", native_enum=False, length=20,
            ),
            nullable=False,
            server_default="queued",
        ),
        sa.Column("result_url", sa.String(length=500), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True),
            server_default=sa.text("now()"), nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["created_by"], ["agents.id"]),
    )


def downgrade() -> None:
    # Reverse order — children before parents (FK dependencies).
    op.drop_table("reports")
    op.drop_index("idx_location_agent_time", table_name="location_pings")
    op.drop_table("location_pings")
    op.drop_index("ix_tasks_assigned_agent_id", table_name="tasks")
    op.drop_table("tasks")
    op.drop_index("ix_agents_email", table_name="agents")
    op.drop_table("agents")
