"""
Role service for the organization_api_key app.

Extends the organization role service with the roles that may be granted to an API key,
and keeps them away from users unless roles are shared.
"""
from typing import Any

from sqlalchemy import Select
from sqlalchemy.ext.asyncio import AsyncSession

from lys.apps.organization_api_key.errors import ORGANIZATION_API_KEY_ROLE_NOT_FOR_USERS
from lys.apps.organization_api_key.modules.role.entities import Role
from lys.apps.organization.modules.role.services import OrganizationRoleService
from lys.core.errors import LysError
from lys.core.registries import register_service


@register_service()
class OrganizationApiKeyRoleService(OrganizationRoleService):
    @classmethod
    async def visible_roles_statement(
            cls,
            session: AsyncSession,
            connected_user: dict[str, Any] | None,
            enabled: bool | None = None,
            supervisor_only: bool | None = None,
            api_key_assignable: bool | None = None
    ) -> Select:
        """
        Build the statement listing the roles the connected user may see.

        Extends parent with a filter on the roles that may be granted to an API key, added
        to the caller's own filters and to the visibility rules of the parent, never
        substituted for them.

        Args:
            session: Database session
            connected_user: JWT claims of the caller, or None
            enabled: When set, keep only roles with this enabled status
            supervisor_only: When set, keep only roles with this supervisor_only flag
            api_key_assignable: When set, keep only roles with this api_key_assignable flag

        Returns:
            Select: roles ordered by code
        """
        stmt = await super().visible_roles_statement(session, connected_user, enabled, supervisor_only)
        if api_key_assignable is not None:
            stmt = stmt.where(cls.entity_class.api_key_assignable.is_(api_key_assignable))
        return stmt

    @classmethod
    def validate_user_roles(cls, roles: list[Role]) -> None:
        """
        Refuse the API roles to a user, unless the project shares roles (option shared_roles).

        Extends parent. With separate roles, the default, a role flagged api_key_assignable
        belongs to API keys alone: giving it to a user, globally or in a client, is refused.
        """
        super().validate_user_roles(roles)
        if cls.app_manager.get_service("organization_api_key").shared_roles():
            return

        api_roles = sorted(role.id for role in roles if role.api_key_assignable)
        if api_roles:
            raise LysError(
                ORGANIZATION_API_KEY_ROLE_NOT_FOR_USERS,
                f"API roles cannot be given to a user: {', '.join(api_roles)}"
            )
