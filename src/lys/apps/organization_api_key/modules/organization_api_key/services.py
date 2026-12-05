import hashlib
import secrets
from datetime import datetime, timedelta

from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from lys.apps.organization_api_key.consts import (
    ORGANIZATION_API_KEY_HINT_MAX_LENGTH,
    ORGANIZATION_API_KEY_HINT_SEPARATOR,
    ORGANIZATION_API_KEY_HINT_TAIL_LENGTH,
    ORGANIZATION_API_KEY_LAST_USED_WINDOW_SECONDS,
    ORGANIZATION_API_KEY_PLUGIN_KEY,
    ORGANIZATION_API_KEY_SECRET_BYTES,
    ORGANIZATION_API_KEY_SECRET_PREFIX_KEY,
    ORGANIZATION_API_KEY_SHARED_ROLES_KEY,
    DEFAULT_ORGANIZATION_API_KEY_SECRET_PREFIX,
    DEFAULT_ORGANIZATION_API_KEY_SHARED_ROLES,
)
from lys.apps.organization_api_key.errors import (
    ORGANIZATION_API_KEY_CLIENT_NOT_FOUND,
    ORGANIZATION_API_KEY_EXPIRY_IN_PAST,
    ORGANIZATION_API_KEY_NOT_DELETABLE,
    ORGANIZATION_API_KEY_REVOKED,
    ORGANIZATION_API_KEY_ROLE_NOT_ASSIGNABLE,
    ORGANIZATION_API_KEY_ROLE_NOT_FOUND,
    ORGANIZATION_API_KEY_ROLES_REQUIRED,
)
from lys.apps.organization_api_key.modules.organization_api_key.entities import (
    OrganizationApiKey,
    organization_api_key_role,
)
from lys.apps.organization_api_key.modules.organization_api_key.models import OrganizationApiKeyCaller
from lys.apps.organization_api_key.permissions import OrganizationApiKeyPermission
from lys.apps.organization.permissions import OrganizationPermission
from lys.core.errors import LysError
from lys.core.registries import register_service
from lys.core.services import EntityService
from lys.core.utils.datetime import now_utc


@register_service()
class OrganizationApiKeyService(EntityService[OrganizationApiKey]):
    """
    Issues, revokes and resolves API keys.

    The secret exists in clear only in the return value of `create_key`: the database
    keeps its SHA-256 digest, so a key that is lost is revoked and issued again.
    """

    @classmethod
    async def on_initialize(cls):
        """
        Refuse to start on a configuration keys cannot work with.

        - The key permission grants a member's access to the key's client and leaves the row
          filter to the organization permission. Without it in the chain, a listing would come
          back empty for every key: a misconfiguration, said at boot rather than read as data.
        - The secret prefix tells a key from a session token, so it cannot be empty, and it
          is kept in the hint, so it must fit the hint column.
        """
        prefix = cls.secret_prefix()
        max_prefix_length = (
            ORGANIZATION_API_KEY_HINT_MAX_LENGTH
            - len(ORGANIZATION_API_KEY_HINT_SEPARATOR)
            - ORGANIZATION_API_KEY_HINT_TAIL_LENGTH
        )
        if not prefix or len(prefix) > max_prefix_length:
            raise RuntimeError(
                f"organization_api_key secret_prefix must be 1 to {max_prefix_length} characters long"
            )

        permissions = cls.app_manager.permissions
        if any(issubclass(permission, OrganizationApiKeyPermission) for permission in permissions) and not any(
            issubclass(permission, OrganizationPermission) for permission in permissions
        ):
            raise RuntimeError(
                "OrganizationApiKeyPermission needs an OrganizationPermission in settings.permissions: "
                "it applies the key's client scope to the rows a key lists"
            )

    @classmethod
    def secret_prefix(cls) -> str:
        """Text every secret starts with, configurable per project."""
        config = cls.app_manager.settings.get_plugin_config(ORGANIZATION_API_KEY_PLUGIN_KEY)
        return config.get(ORGANIZATION_API_KEY_SECRET_PREFIX_KEY, DEFAULT_ORGANIZATION_API_KEY_SECRET_PREFIX)

    @classmethod
    def shared_roles(cls) -> bool:
        """Whether a role may be held by users and keys alike (plugin option, off by default)."""
        config = cls.app_manager.settings.get_plugin_config(ORGANIZATION_API_KEY_PLUGIN_KEY)
        return bool(config.get(ORGANIZATION_API_KEY_SHARED_ROLES_KEY, DEFAULT_ORGANIZATION_API_KEY_SHARED_ROLES))

    @staticmethod
    def hash_secret(secret: str) -> str:
        """Hex SHA-256 digest of a secret, the only form the database stores."""
        return hashlib.sha256(secret.encode("utf-8")).hexdigest()

    @classmethod
    async def create_key(
        cls,
        client_id: str,
        created_by_id: str,
        name: str,
        role_codes: list[str],
        expires_at: datetime | None,
        session: AsyncSession
    ) -> OrganizationApiKey:
        """
        Issue a key for a client.

        Args:
            client_id: Client the key belongs to
            created_by_id: User issuing the key
            name: What the key is for, already validated (clean_key_name)
            role_codes: Roles granted to the key; each must be assignable to a key
            expires_at: Expiry date, or None for a key that does not expire
            session: Database session

        Returns:
            The key, its secret in clear in `issued_secret`: shown once, never stored

        Raises:
            LysError: unknown client, no role, unknown or non-assignable role,
                expiry date already past
        """
        if await cls.app_manager.get_service("client").get_by_id(client_id, session) is None:
            raise LysError(ORGANIZATION_API_KEY_CLIENT_NOT_FOUND, f"Client {client_id} does not exist")

        if expires_at is not None and expires_at <= now_utc():
            raise LysError(ORGANIZATION_API_KEY_EXPIRY_IN_PAST, "The expiry date of an API key must be in the future")

        roles = await cls._assignable_roles(role_codes, session)

        prefix = cls.secret_prefix()
        secret = prefix + secrets.token_urlsafe(ORGANIZATION_API_KEY_SECRET_BYTES)
        organization_api_key = cls.entity_class(
            client_id=client_id,
            created_by_id=created_by_id,
            name=name,
            secret_hash=cls.hash_secret(secret),
            hint=f"{prefix}{ORGANIZATION_API_KEY_HINT_SEPARATOR}{secret[-ORGANIZATION_API_KEY_HINT_TAIL_LENGTH:]}",
            expires_at=expires_at,
            roles=roles,
        )
        session.add(organization_api_key)
        await session.flush()
        organization_api_key.issued_secret = secret
        return organization_api_key

    @classmethod
    async def _assignable_roles(cls, role_codes: list[str], session: AsyncSession) -> list:
        """
        Load the roles to grant to a key, refusing any it may not carry.

        A key acts for a client, so a supervisor-only role is refused even when it is
        flagged assignable, as it is for a client user.
        """
        codes = set(role_codes)
        if not codes:
            raise LysError(ORGANIZATION_API_KEY_ROLES_REQUIRED, "An API key needs at least one role")

        role_entity = cls.app_manager.get_entity("role")
        result = await session.execute(select(role_entity).where(role_entity.id.in_(codes)))
        roles = list(result.scalars().all())

        missing = codes - {role.id for role in roles}
        if missing:
            raise LysError(ORGANIZATION_API_KEY_ROLE_NOT_FOUND, f"Unknown roles: {', '.join(sorted(missing))}")

        refused = [role.id for role in roles
                   if not role.enabled or not role.api_key_assignable or role.supervisor_only]
        if refused:
            raise LysError(
                ORGANIZATION_API_KEY_ROLE_NOT_ASSIGNABLE,
                f"Roles not assignable to an API key: {', '.join(sorted(refused))}"
            )
        return roles

    @classmethod
    async def rename(cls, organization_api_key: OrganizationApiKey, name: str,
                     session: AsyncSession) -> OrganizationApiKey:
        """
        Rename a key: its name is the only attribute that changes, its rights never do.

        Raises:
            LysError: the key is revoked (it is kept as it was)
        """
        if organization_api_key.revoked_at is not None:
            raise LysError(ORGANIZATION_API_KEY_REVOKED, "A revoked API key is not renamed")
        organization_api_key.name = name
        await session.flush()
        return organization_api_key

    @classmethod
    async def revoke(cls, organization_api_key: OrganizationApiKey, session: AsyncSession) -> OrganizationApiKey:
        """
        Revoke a key: it is refused from now on, and its row is kept.

        Revoking an already revoked key keeps its first revocation date.
        """
        if organization_api_key.revoked_at is None:
            organization_api_key.revoked_at = now_utc()
            await session.flush()
        return organization_api_key

    @classmethod
    async def delete(cls, entity_id: str, session: AsyncSession) -> bool:
        """Refused: a key is revoked, never deleted, so what it wrote stays attributable."""
        raise LysError(ORGANIZATION_API_KEY_NOT_DELETABLE, "An API key is revoked, not deleted")

    @classmethod
    async def resolve_caller(cls, secret: str, session: AsyncSession) -> OrganizationApiKeyCaller | None:
        """
        Resolve the key a secret belongs to, and what it may call right now.

        Read on every request, so revoking a key or withdrawing a role from keys applies
        to the very next call.

        Returns:
            None for an unknown secret, a revoked or expired key, and a key whose client
            no longer exists (client_id is a soft reference, nothing cascades)
        """
        organization_api_key = cls.entity_class
        client_entity = cls.app_manager.get_entity("client")
        result = await session.execute(
            select(organization_api_key.id, organization_api_key.client_id)
            .where(
                organization_api_key.secret_hash == cls.hash_secret(secret),
                organization_api_key.revoked_at.is_(None),
                or_(organization_api_key.expires_at.is_(None), organization_api_key.expires_at > now_utc()),
                select(client_entity.id).where(client_entity.id == organization_api_key.client_id).exists(),
            )
        )
        row = result.one_or_none()
        if row is None:
            return None

        return OrganizationApiKeyCaller(
            key_id=row.id,
            client_id=row.client_id,
            webservices=await cls._granted_webservices(row.id, session),
            licensed=await cls._client_licensed(row.client_id, session),
        )

    @classmethod
    async def _granted_webservices(cls, organization_api_key_id: str, session: AsyncSession) -> frozenset[str]:
        """
        Webservices the key's roles grant, counting only the roles that may still go to a key.

        The conditions `_assignable_roles` checks at creation hold for the key's whole life:
        a role disabled, no longer assignable to a key or reserved to supervisors since then
        grants the key nothing.
        """
        role_entity = cls.app_manager.get_entity("role")
        role_webservice_entity = cls.app_manager.get_entity("role_webservice")
        result = await session.execute(
            select(role_webservice_entity.webservice_id)
            .distinct()
            .join(role_entity, role_entity.id == role_webservice_entity.role_id)
            .join(organization_api_key_role, organization_api_key_role.c.role_id == role_entity.id)
            .where(
                organization_api_key_role.c.organization_api_key_id == organization_api_key_id,
                role_entity.enabled.is_(True),
                role_entity.api_key_assignable.is_(True),
                role_entity.supervisor_only.is_not(True),
            )
        )
        return frozenset(result.scalars().all())

    @classmethod
    async def _client_licensed(cls, client_id: str, session: AsyncSession) -> bool:
        """
        Whether a key's client holds a licence.

        A key takes no seat, so the rule is the one applied to the client's owner, read from
        the licensing app: the client has a subscription. Without the licensing app no
        licence is enforced for anyone, and every client counts as licensed.
        """
        subscription_service = cls.app_manager.get_service("subscription", nullable=True)
        if subscription_service is None:
            return True
        return await subscription_service.get_client_subscription(client_id, session) is not None

    @classmethod
    async def record_use(cls, organization_api_key_id: str, session: AsyncSession) -> None:
        """
        Stamp the last use of a key.

        Written at most once per window, so a key calling in a loop does not turn every
        read into a write on the same row.
        """
        now = now_utc()
        threshold = now - timedelta(seconds=ORGANIZATION_API_KEY_LAST_USED_WINDOW_SECONDS)
        await session.execute(
            update(cls.entity_class)
            .where(
                cls.entity_class.id == organization_api_key_id,
                or_(cls.entity_class.last_used_at.is_(None), cls.entity_class.last_used_at < threshold),
            )
            .values(last_used_at=now)
        )
