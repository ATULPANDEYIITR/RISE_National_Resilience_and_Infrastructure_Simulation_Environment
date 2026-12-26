"""Seed permissions and default role-to-permission mappings."""
from __future__ import annotations

ROLE_DEFINITIONS = {
    "administrator": {
        "name": "Administrator",
        "description": "Full platform, user, role, case, and audit administration.",
        "permissions": {
            "users:read", "users:create", "users:update", "roles:read",
            "cases:create", "cases:read:any", "cases:update:any", "cases:assign",
            "notes:create:any", "notes:read:any", "audit:read",
            "simulations:run",
        },
    },
    "case_manager": {
        "name": "Case manager",
        "description": "Manage cases, assignments, case notes, and operational audit records.",
        "permissions": {
            "users:read", "roles:read", "cases:create", "cases:read:any",
            "cases:update:any", "cases:assign", "notes:create:any",
            "notes:read:any", "audit:read", "simulations:run",
        },
    },
    "investigator": {
        "name": "Investigator",
        "description": "Work on assigned cases, add notes, and run simulations.",
        "permissions": {
            "cases:read:assigned", "cases:update:assigned",
            "notes:create:assigned", "notes:read:assigned", "simulations:run",
        },
    },
    "analyst": {
        "name": "Analyst",
        "description": "Read assigned internal cases and run simulations.",
        "permissions": {"cases:read:assigned", "notes:read:assigned", "simulations:run"},
    },
    "viewer": {
        "name": "Viewer",
        "description": "Read assigned internal cases and their notes.",
        "permissions": {"cases:read:assigned", "notes:read:assigned"},
    },
}

PERMISSION_DESCRIPTIONS = {
    "users:read": "List named users and account status.",
    "users:create": "Provision named user accounts.",
    "users:update": "Change account status and role membership.",
    "roles:read": "View system roles and their permissions.",
    "cases:create": "Create investigation cases.",
    "cases:read:any": "Read all investigation cases.",
    "cases:read:assigned": "Read cases assigned to or created by the current user, subject to classification.",
    "cases:update:any": "Update any investigation case.",
    "cases:update:assigned": "Update cases assigned to or created by the current user.",
    "cases:assign": "Assign eligible users to investigation cases.",
    "notes:create:any": "Add notes to any readable investigation case.",
    "notes:create:assigned": "Add notes to assigned or created investigation cases.",
    "notes:read:any": "Read notes on any investigation case.",
    "notes:read:assigned": "Read notes on assigned or created investigation cases.",
    "audit:read": "Read the append-only audit event stream.",
    "simulations:run": "Validate and execute resilience simulations and comparisons.",
}


def permission_codes(user) -> set[str]:
    return {
        permission.code
        for role in user.roles
        for permission in role.permissions
    }


def role_slugs(user) -> set[str]:
    return {role.slug for role in user.roles}
