from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from lys.apps.user_auth.modules.user.services import UserService as AuthUserService
from lys.apps.user_role.errors import CANNOT_UPDATE_SUPER_USER_ROLES
from lys.apps.user_role.modules.user.entities import User
from lys.core.errors import LysError
from lys.core.registries import register_service


@register_service()
class UserService(AuthUserService):
    """
    Extended UserService with role management capabilities.

    Extends the base UserService from user_auth to add role assignment functionality.
    """

    @classmethod
    async def create_user(
        cls,
        session: AsyncSession,
        email: str,
        language_id: str,
        password: str | None = None,
        send_verification_email: bool = True,
        inviter: "User | None" = None,
        background_tasks=None,
        roles: Optional[List[str]] = None,
        first_name: str | None = None,
        last_name: str | None = None,
        gender_id: str | None = None
    ) -> User:
        """
        Create a new user with optional role assignments.

        This method extends the base create_user from user_auth to support role assignment
        during user creation.

        Args:
            session: Database session for executing queries
            email: Email address for the new user (will be normalized to lowercase)
            language_id: Language ID for the user
            password: Optional plain text password (will be hashed). Left empty for an invited
                user, who sets it through the activation link
            send_verification_email: Whether to send email verification email (default: True)
            inviter: User who creates this account. When provided, an invitation email replaces
                the verification email
            background_tasks: FastAPI BackgroundTasks for scheduling email (optional)
            roles: Optional list of role IDs to assign to the new user
            first_name: Optional first name (GDPR-protected)
            last_name: Optional last name (GDPR-protected)
            gender_id: Optional gender ID (MALE, FEMALE, OTHER)

        Returns:
            User: The created user entity with assigned roles

        Raises:
            LysError: If validation fails (duplicate email, invalid password, etc.)
        """
        # Query role entities if provided
        role_entities = []
        if roles:
            role_service = cls.app_manager.get_service("role")
            role_entity = role_service.entity_class

            stmt = select(role_entity).where(role_entity.id.in_(roles))
            result = await session.execute(stmt)
            role_entities = list(result.scalars().all())
            role_service.validate_user_roles(role_entities)

        # Create user with roles via parent's _create_user_internal
        user = await cls._create_user_internal(
            session=session,
            email=email,
            password=password,
            language_id=language_id,
            is_super_user=False,
            send_verification_email=send_verification_email,
            inviter=inviter,
            background_tasks=background_tasks,
            first_name=first_name,
            last_name=last_name,
            gender_id=gender_id,
            roles=role_entities
        )

        return user

    @classmethod
    async def update_user_roles(
        cls,
        user: User,
        role_codes: List[str],
        session: AsyncSession
    ) -> None:
        """
        Update a user's role assignments by synchronizing with the provided list.

        This method:
        - Validates that the user is not a super user
        - Adds roles that are in the list but not assigned to the user
        - Removes roles that are assigned to the user but not in the list
        - Empty list removes all roles from the user

        Args:
            user: User entity to update roles for
            role_codes: List of role codes to assign to the user
            session: Database session for executing queries

        Raises:
            LysError: If user is a super user (cannot update super user roles via this method)
        """
        # Validate that user is not a super user
        if user.is_super_user:
            raise LysError(
                CANNOT_UPDATE_SUPER_USER_ROLES,
                "Cannot update roles for super users. Super users have all permissions by default."
            )

        # Get current role codes
        current_role_codes = {role.id for role in user.roles}

        # Get target role codes
        target_role_codes = set(role_codes)

        # Determine which roles to add and remove
        roles_to_add = target_role_codes - current_role_codes
        roles_to_remove = current_role_codes - target_role_codes

        # Fetch role entities to add
        if roles_to_add:
            role_service = cls.app_manager.get_service("role")
            role_entity = role_service.entity_class

            stmt = select(role_entity).where(role_entity.id.in_(roles_to_add))
            result = await session.execute(stmt)
            roles_to_add_entities = list(result.scalars().all())
            role_service.validate_user_roles(roles_to_add_entities)

            # Add new roles
            for role in roles_to_add_entities:
                user.roles.append(role)

        # Remove roles that are no longer in the list
        if roles_to_remove:
            user.roles = [role for role in user.roles if role.id not in roles_to_remove]