from enum import StrEnum

class ModeratorPermission(StrEnum):
    MOVIES = "movies"
    REVIEWS = "reviews"
    CORRECTIONS = "corrections"
    CREDITS = "credits"
    
ALL_MODERATOR_PERMISSIONS = frozenset(permission.value for permission in ModeratorPermission)

def effective_permissions(user) -> list[str]:
    if user.role == "admin":
        return sorted(ALL_MODERATOR_PERMISSIONS)
    if user.role != "moderator":
        return []
    # Compatibility with moderator accounts that predate the migration.
    if user.moderator_permissions is None:
        return sorted(ALL_MODERATOR_PERMISSIONS)
    return sorted(ALL_MODERATOR_PERMISSIONS.intersection(user.moderator_permissions))
