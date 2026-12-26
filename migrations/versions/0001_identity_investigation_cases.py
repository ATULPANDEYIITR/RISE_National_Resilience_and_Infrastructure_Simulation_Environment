"""Create named users, roles, investigation cases, notes, and audit events.

Revision ID: 0001_rise_identity_cases
Revises:
"""
from __future__ import annotations

from uuid import uuid4

import sqlalchemy as sa
from alembic import op

revision = "0001_rise_identity_cases"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("username", sa.String(64), nullable=False),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("full_name", sa.String(160), nullable=False),
        sa.Column("password_hash", sa.String(512), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("must_change_password", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("failed_login_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("auth_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("username", name="uq_users_username"),
        sa.UniqueConstraint("email", name="uq_users_email"),
        sa.CheckConstraint("length(username) >= 3", name="ck_users_username_length"),
    )
    op.create_table(
        "roles",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("slug", sa.String(48), nullable=False, unique=True),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("description", sa.String(240), nullable=False),
        sa.Column("is_system", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_table(
        "permissions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("code", sa.String(96), nullable=False, unique=True),
        sa.Column("description", sa.String(240), nullable=False),
    )
    op.create_table(
        "user_roles",
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("role_id", sa.Uuid(), sa.ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
    )
    op.create_table(
        "role_permissions",
        sa.Column("role_id", sa.Uuid(), sa.ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("permission_id", sa.Uuid(), sa.ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True),
    )
    op.create_table(
        "investigation_cases",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("case_number", sa.String(40), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("category", sa.String(80), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="open"),
        sa.Column("priority", sa.String(16), nullable=False, server_default="normal"),
        sa.Column("classification", sa.String(16), nullable=False, server_default="internal"),
        sa.Column("assigned_to_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("case_number", name="uq_investigation_cases_case_number"),
        sa.CheckConstraint("status IN ('open','in_progress','closed','archived')", name="ck_cases_status"),
        sa.CheckConstraint("priority IN ('low','normal','high','critical')", name="ck_cases_priority"),
        sa.CheckConstraint("classification IN ('internal','restricted','confidential')", name="ck_cases_classification"),
    )
    op.create_index("ix_cases_status_created", "investigation_cases", ["status", "created_at"])
    op.create_index("ix_cases_priority", "investigation_cases", ["priority"])
    op.create_index("ix_cases_assigned_to", "investigation_cases", ["assigned_to_user_id"])
    op.create_index("ix_cases_created_by", "investigation_cases", ["created_by_user_id"])
    op.create_table(
        "case_notes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("case_id", sa.Uuid(), sa.ForeignKey("investigation_cases.id", ondelete="CASCADE"), nullable=False),
        sa.Column("author_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_case_notes_case_created", "case_notes", ["case_id", "created_at"])
    op.create_table(
        "audit_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("actor_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("resource_type", sa.String(48), nullable=False),
        sa.Column("resource_id", sa.String(80), nullable=True),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_audit_resource_created", "audit_events", ["resource_type", "resource_id", "created_at"])
    op.create_index("ix_audit_actor_created", "audit_events", ["actor_user_id", "created_at"])

    roles = {
        "administrator": ("Administrator", "Full platform, user, role, case, and audit administration."),
        "case_manager": ("Case manager", "Manage cases, assignments, case notes, and operational audit records."),
        "investigator": ("Investigator", "Work on assigned cases, add notes, and run simulations."),
        "analyst": ("Analyst", "Read assigned internal cases and run simulations."),
        "viewer": ("Viewer", "Read assigned internal cases and their notes."),
    }
    permissions = {
        "users:read": "List named users and account status.",
        "users:create": "Provision named user accounts.",
        "users:update": "Change account status and role membership.",
        "roles:read": "View system roles and their permissions.",
        "cases:create": "Create investigation cases.",
        "cases:read:any": "Read all investigation cases.",
        "cases:read:assigned": "Read assigned or created cases subject to classification.",
        "cases:update:any": "Update any investigation case.",
        "cases:update:assigned": "Update assigned or created cases.",
        "cases:assign": "Assign eligible users to investigation cases.",
        "cases:delete": "Reserved permission; case deletion is not exposed.",
        "notes:create:any": "Add notes to any readable case.",
        "notes:create:assigned": "Add notes to assigned or created cases.",
        "notes:read:any": "Read notes on any case.",
        "notes:read:assigned": "Read notes on assigned or created cases.",
        "audit:read": "Read the append-only audit event stream.",
        "simulations:run": "Validate and execute resilience simulations and comparisons.",
    }
    role_permissions = {
        "administrator": set(permissions) - {"cases:delete"},
        "case_manager": {
            "users:read", "roles:read", "cases:create", "cases:read:any",
            "cases:update:any", "cases:assign", "notes:create:any",
            "notes:read:any", "audit:read", "simulations:run",
        },
        "investigator": {
            "cases:read:assigned", "cases:update:assigned",
            "notes:create:assigned", "notes:read:assigned", "simulations:run",
        },
        "analyst": {"cases:read:assigned", "notes:read:assigned", "simulations:run"},
        "viewer": {"cases:read:assigned", "notes:read:assigned"},
    }
    role_ids = {slug: uuid4() for slug in roles}
    permission_ids = {code: uuid4() for code in permissions}
    connection = op.get_bind()
    roles_table = sa.table(
        "roles",
        sa.column("id", sa.Uuid()),
        sa.column("slug", sa.String(48)),
        sa.column("name", sa.String(80)),
        sa.column("description", sa.String(240)),
        sa.column("is_system", sa.Boolean()),
    )
    permissions_table = sa.table(
        "permissions",
        sa.column("id", sa.Uuid()),
        sa.column("code", sa.String(96)),
        sa.column("description", sa.String(240)),
    )
    role_permissions_table = sa.table(
        "role_permissions",
        sa.column("role_id", sa.Uuid()),
        sa.column("permission_id", sa.Uuid()),
    )
    connection.execute(
        roles_table.insert(),
        [
            {"id": role_ids[slug], "slug": slug, "name": name, "description": description, "is_system": True}
            for slug, (name, description) in roles.items()
        ],
    )
    connection.execute(
        permissions_table.insert(),
        [
            {"id": permission_ids[code], "code": code, "description": description}
            for code, description in permissions.items()
        ],
    )
    connection.execute(
        role_permissions_table.insert(),
        [
            {"role_id": role_ids[slug], "permission_id": permission_ids[code]}
            for slug, codes in role_permissions.items()
            for code in codes
        ],
    )


def downgrade() -> None:
    op.drop_index("ix_audit_actor_created", table_name="audit_events")
    op.drop_index("ix_audit_resource_created", table_name="audit_events")
    op.drop_table("audit_events")
    op.drop_index("ix_case_notes_case_created", table_name="case_notes")
    op.drop_table("case_notes")
    op.drop_index("ix_cases_created_by", table_name="investigation_cases")
    op.drop_index("ix_cases_assigned_to", table_name="investigation_cases")
    op.drop_index("ix_cases_priority", table_name="investigation_cases")
    op.drop_index("ix_cases_status_created", table_name="investigation_cases")
    op.drop_table("investigation_cases")
    op.drop_table("role_permissions")
    op.drop_table("user_roles")
    op.drop_table("permissions")
    op.drop_table("roles")
    op.drop_table("users")
