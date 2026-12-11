"""Role-based permission matrix. Enforced server-side on every protected route."""

# Roles seeded in the database (names must match the seed data).
ROLE_ADMIN = "System Administrator"
ROLE_SAFETY_MANAGER = "Safety Manager"
ROLE_SUPERVISOR = "Supervisor / Safety Officer"
ROLE_EXECUTIVE = "Executive / Site Manager"
ROLE_AUDITOR = "Auditor"
ROLE_AI_ENGINEER = "AI / ML Engineer"

ALL_ROLES = [
    ROLE_ADMIN,
    ROLE_SAFETY_MANAGER,
    ROLE_SUPERVISOR,
    ROLE_EXECUTIVE,
    ROLE_AUDITOR,
    ROLE_AI_ENGINEER,
]

# Read-only roles cannot mutate operational data.
READ_ONLY_ROLES = {ROLE_AUDITOR, ROLE_EXECUTIVE}

# Permission keys -> set of role names allowed.
PERMISSIONS: dict[str, set[str]] = {
    "users:read": set(ALL_ROLES),
    "users:write": {ROLE_ADMIN},
    "users:delete": {ROLE_ADMIN},

    "cameras:read": set(ALL_ROLES),
    "cameras:write": {ROLE_ADMIN, ROLE_SAFETY_MANAGER, ROLE_AI_ENGINEER},

    "incidents:read": set(ALL_ROLES),
    "incidents:write": {ROLE_ADMIN, ROLE_SAFETY_MANAGER, ROLE_SUPERVISOR},
    "incidents:export": {ROLE_ADMIN, ROLE_SAFETY_MANAGER, ROLE_AUDITOR, ROLE_EXECUTIVE},
    "incidents:evidence": {ROLE_ADMIN, ROLE_SAFETY_MANAGER, ROLE_SUPERVISOR, ROLE_AUDITOR, ROLE_EXECUTIVE},

    "alerts:read": set(ALL_ROLES),
    "alerts:write": {ROLE_ADMIN, ROLE_SAFETY_MANAGER, ROLE_SUPERVISOR},

    "detections:read": {ROLE_ADMIN, ROLE_SAFETY_MANAGER, ROLE_SUPERVISOR, ROLE_AUDITOR, ROLE_AI_ENGINEER},

    "rules:read": set(ALL_ROLES),
    "rules:write": {ROLE_ADMIN, ROLE_SAFETY_MANAGER, ROLE_AI_ENGINEER},

    "zones:read": set(ALL_ROLES),
    "zones:write": {ROLE_ADMIN, ROLE_SAFETY_MANAGER, ROLE_SUPERVISOR, ROLE_AI_ENGINEER},

    "analytics:read": {ROLE_ADMIN, ROLE_SAFETY_MANAGER, ROLE_EXECUTIVE, ROLE_AUDITOR},

    "notifications:read": set(ALL_ROLES),
    "notifications:write": set(ALL_ROLES),  # own notifications only (enforced in service)

    "audit:read": {ROLE_ADMIN, ROLE_AUDITOR},

    "conferences:read": set(ALL_ROLES),
    "conferences:write": {ROLE_ADMIN, ROLE_SAFETY_MANAGER, ROLE_SUPERVISOR},

    "uploads:write": {ROLE_ADMIN, ROLE_SAFETY_MANAGER, ROLE_SUPERVISOR, ROLE_AI_ENGINEER},
    "uploads:read": {ROLE_ADMIN, ROLE_SAFETY_MANAGER, ROLE_SUPERVISOR, ROLE_AUDITOR, ROLE_EXECUTIVE},
}
