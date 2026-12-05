"""
Integration tests for OrganizationApiKeyService and the role filter of the organization_api_key app.

Tests cover:
- create_key: secret shown once, stored hashed; refused client, roles and expiry
- resolve_caller: valid key, unknown secret, revoked and expired keys, roles no longer assignable
- revoke is idempotent, delete is refused, record_use is throttled
- visible_roles_statement filters on api_key_assignable
"""
from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from sqlalchemy import select, update

from lys.apps.organization_api_key import errors
from lys.core.errors import LysError
from lys.core.utils.datetime import now_utc


async def _setup(app_manager, *, assignable=True, supervisor_only=False, enabled=True):
    """A client, and a role granting one webservice; return (client_id, owner_id, role_id, webservice_id)."""
    suffix = uuid4().hex[:8]
    async with app_manager.database.get_session() as session:
        client = await app_manager.get_service("client").create_client_with_owner(
            session=session,
            client_name=f"OrganizationApiKey-Corp-{suffix}",
            email=f"apikey-owner-{suffix}@example.com",
            password="Password123!",
            language_id="en",
            send_verification_email=False,
        )
        role = await app_manager.get_service("role").create(
            session=session, id=f"KEY_ROLE_{suffix.upper()}", enabled=enabled,
            supervisor_only=supervisor_only, api_key_assignable=assignable,
        )
        webservice_id = f"ws_{suffix}"
        session.add(app_manager.get_entity("role_webservice")(role_id=role.id, webservice_id=webservice_id))
        await session.commit()
        return client.id, client.owner_id, role.id, webservice_id


async def _issue(app_manager, client_id, owner_id, role_ids, expires_at=None):
    async with app_manager.database.get_session() as session:
        key = await app_manager.get_service("organization_api_key").create_key(
            client_id, owner_id, "Import script", role_ids, expires_at, session
        )
        await session.commit()
        return key.id, key.issued_secret


class TestCreateKey:

    @pytest.mark.asyncio
    async def test_secret_is_shown_once_and_stored_hashed(self, organization_api_key_app_manager):
        service = organization_api_key_app_manager.get_service("organization_api_key")
        client_id, owner_id, role_id, _ = await _setup(organization_api_key_app_manager)
        key_id, secret = await _issue(organization_api_key_app_manager, client_id, owner_id, [role_id])

        async with organization_api_key_app_manager.database.get_session() as session:
            key = await service.get_by_id(key_id, session)
            assert secret.startswith(service.secret_prefix())
            assert key.secret_hash == service.hash_secret(secret)
            assert secret not in (key.secret_hash, key.hint)
            assert key.hint.endswith(secret[-4:])
            assert key.issued_secret is None
            assert [role.id for role in key.roles] == [role_id]

    @pytest.mark.asyncio
    @pytest.mark.parametrize("role_kwargs", [
        {"assignable": False}, {"supervisor_only": True}, {"enabled": False},
    ])
    async def test_role_a_key_may_not_carry_is_refused(self, organization_api_key_app_manager, role_kwargs):
        client_id, owner_id, role_id, _ = await _setup(organization_api_key_app_manager, **role_kwargs)
        with pytest.raises(LysError) as raised:
            await _issue(organization_api_key_app_manager, client_id, owner_id, [role_id])
        assert raised.value.detail == errors.ORGANIZATION_API_KEY_ROLE_NOT_ASSIGNABLE[1]

    @pytest.mark.asyncio
    @pytest.mark.parametrize("roles, expected", [
        ([], errors.ORGANIZATION_API_KEY_ROLES_REQUIRED),
        (["NO_SUCH_ROLE"], errors.ORGANIZATION_API_KEY_ROLE_NOT_FOUND),
    ])
    async def test_missing_or_unknown_roles_are_refused(self, organization_api_key_app_manager, roles, expected):
        client_id, owner_id, _, _ = await _setup(organization_api_key_app_manager)
        with pytest.raises(LysError) as raised:
            await _issue(organization_api_key_app_manager, client_id, owner_id, roles)
        assert raised.value.detail == expected[1]

    @pytest.mark.asyncio
    async def test_unknown_client_and_past_expiry_are_refused(self, organization_api_key_app_manager):
        client_id, owner_id, role_id, _ = await _setup(organization_api_key_app_manager)
        with pytest.raises(LysError) as raised:
            await _issue(organization_api_key_app_manager, str(uuid4()), owner_id, [role_id])
        assert raised.value.detail == errors.ORGANIZATION_API_KEY_CLIENT_NOT_FOUND[1]
        with pytest.raises(LysError) as raised:
            await _issue(
                organization_api_key_app_manager, client_id, owner_id, [role_id], now_utc() - timedelta(minutes=1)
            )
        assert raised.value.detail == errors.ORGANIZATION_API_KEY_EXPIRY_IN_PAST[1]


class TestResolveCaller:

    @pytest.mark.asyncio
    async def test_valid_key_resolves_to_its_client_and_webservices(self, organization_api_key_app_manager):
        service = organization_api_key_app_manager.get_service("organization_api_key")
        client_id, owner_id, role_id, webservice_id = await _setup(organization_api_key_app_manager)
        key_id, secret = await _issue(organization_api_key_app_manager, client_id, owner_id, [role_id])

        async with organization_api_key_app_manager.database.get_session() as session:
            caller = await service.resolve_caller(secret, session)
            assert caller.key_id == key_id and caller.client_id == client_id
            assert caller.webservices == frozenset({webservice_id})
            assert await service.resolve_caller(secret + "x", session) is None

    @pytest.mark.asyncio
    async def test_licence_is_the_client_subscription_and_free_without_licensing(
        self, organization_api_key_app_manager
    ):
        # The service registry is per process: whether "subscription" is registered depends on
        # what the test run imported, so every case is set explicitly.
        service = organization_api_key_app_manager.get_service("organization_api_key")
        client_id, owner_id, role_id, _ = await _setup(organization_api_key_app_manager)
        _, secret = await _issue(organization_api_key_app_manager, client_id, owner_id, [role_id])
        # The service reads services through its own app manager
        service_app_manager = service.app_manager
        get_service = service_app_manager.get_service

        def with_subscription_service(subscription_service):
            def resolve(name, nullable=False):
                return subscription_service if name == "subscription" else get_service(name, nullable=nullable)
            return patch.object(service_app_manager, "get_service", side_effect=resolve)

        subscribed, unsubscribed = MagicMock(), MagicMock()
        subscribed.get_client_subscription = AsyncMock(return_value=MagicMock())
        unsubscribed.get_client_subscription = AsyncMock(return_value=None)

        async with organization_api_key_app_manager.database.get_session() as session:
            # Without the licensing app, every client counts as licensed
            with with_subscription_service(None):
                assert (await service.resolve_caller(secret, session)).licensed is True
            # With it, the licence is the client's subscription, read from the licensing service
            with with_subscription_service(subscribed):
                assert (await service.resolve_caller(secret, session)).licensed is True
            subscribed.get_client_subscription.assert_awaited_once_with(client_id, session)
            with with_subscription_service(unsubscribed):
                assert (await service.resolve_caller(secret, session)).licensed is False

    @pytest.mark.asyncio
    async def test_revoked_and_expired_keys_resolve_to_nothing(self, organization_api_key_app_manager):
        service = organization_api_key_app_manager.get_service("organization_api_key")
        client_id, owner_id, role_id, _ = await _setup(organization_api_key_app_manager)
        revoked_id, revoked_secret = await _issue(organization_api_key_app_manager, client_id, owner_id, [role_id])
        expired_id, expired_secret = await _issue(
            organization_api_key_app_manager, client_id, owner_id, [role_id], now_utc() + timedelta(minutes=1)
        )

        async with organization_api_key_app_manager.database.get_session() as session:
            await service.revoke(await service.get_by_id(revoked_id, session), session)
            await session.execute(
                update(service.entity_class).where(service.entity_class.id == expired_id)
                .values(expires_at=now_utc() - timedelta(seconds=1))
            )
            await session.commit()

        async with organization_api_key_app_manager.database.get_session() as session:
            assert await service.resolve_caller(revoked_secret, session) is None
            assert await service.resolve_caller(expired_secret, session) is None

    @pytest.mark.asyncio
    async def test_role_withdrawn_from_keys_grants_nothing_anymore(self, organization_api_key_app_manager):
        service = organization_api_key_app_manager.get_service("organization_api_key")
        role_entity = organization_api_key_app_manager.get_entity("role")
        client_id, owner_id, role_id, _ = await _setup(organization_api_key_app_manager)
        _, secret = await _issue(organization_api_key_app_manager, client_id, owner_id, [role_id])

        async with organization_api_key_app_manager.database.get_session() as session:
            await session.execute(update(role_entity).where(role_entity.id == role_id).values(api_key_assignable=False))
            await session.commit()

        async with organization_api_key_app_manager.database.get_session() as session:
            assert (await service.resolve_caller(secret, session)).webservices == frozenset()


class TestLifecycle:

    @pytest.mark.asyncio
    async def test_revoke_keeps_the_first_date_and_delete_is_refused(self, organization_api_key_app_manager):
        service = organization_api_key_app_manager.get_service("organization_api_key")
        client_id, owner_id, role_id, _ = await _setup(organization_api_key_app_manager)
        key_id, _ = await _issue(organization_api_key_app_manager, client_id, owner_id, [role_id])

        async with organization_api_key_app_manager.database.get_session() as session:
            key = await service.get_by_id(key_id, session)
            first = (await service.revoke(key, session)).revoked_at
            assert (await service.revoke(key, session)).revoked_at == first
            with pytest.raises(LysError) as raised:
                await service.delete(key_id, session)
            assert raised.value.detail == errors.ORGANIZATION_API_KEY_NOT_DELETABLE[1]

    @pytest.mark.asyncio
    async def test_record_use_writes_at_most_once_per_window(self, organization_api_key_app_manager):
        service = organization_api_key_app_manager.get_service("organization_api_key")
        client_id, owner_id, role_id, _ = await _setup(organization_api_key_app_manager)
        key_id, _ = await _issue(organization_api_key_app_manager, client_id, owner_id, [role_id])

        async with organization_api_key_app_manager.database.get_session() as session:
            await service.record_use(key_id, session)
            first = await session.scalar(select(service.entity_class.last_used_at).where(
                service.entity_class.id == key_id))
            await service.record_use(key_id, session)
            second = await session.scalar(select(service.entity_class.last_used_at).where(
                service.entity_class.id == key_id))
            assert first is not None and second == first


class TestRename:

    @pytest.mark.asyncio
    async def test_rename_changes_the_name_only(self, organization_api_key_app_manager):
        service = organization_api_key_app_manager.get_service("organization_api_key")
        client_id, owner_id, role_id, _ = await _setup(organization_api_key_app_manager)
        key_id, _ = await _issue(organization_api_key_app_manager, client_id, owner_id, [role_id])

        async with organization_api_key_app_manager.database.get_session() as session:
            key = await service.get_by_id(key_id, session)
            hint, roles = key.hint, [role.id for role in key.roles]
            await service.rename(key, "Nightly tracking upload", session)
            assert key.name == "Nightly tracking upload"
            assert key.hint == hint and [role.id for role in key.roles] == roles

    @pytest.mark.asyncio
    async def test_a_revoked_key_is_not_renamed(self, organization_api_key_app_manager):
        service = organization_api_key_app_manager.get_service("organization_api_key")
        client_id, owner_id, role_id, _ = await _setup(organization_api_key_app_manager)
        key_id, _ = await _issue(organization_api_key_app_manager, client_id, owner_id, [role_id])

        async with organization_api_key_app_manager.database.get_session() as session:
            key = await service.get_by_id(key_id, session)
            await service.revoke(key, session)
            with pytest.raises(LysError) as raised:
                await service.rename(key, "Another name", session)
            assert raised.value.detail == errors.ORGANIZATION_API_KEY_REVOKED[1]
            assert key.name == "Import script"


class TestRoleFilter:

    @pytest.mark.asyncio
    async def test_roles_filter_on_api_key_assignable(self, organization_api_key_app_manager):
        role_service = organization_api_key_app_manager.get_service("role")
        _, _, assignable_id, _ = await _setup(organization_api_key_app_manager, assignable=True)
        _, _, other_id, _ = await _setup(organization_api_key_app_manager, assignable=False)

        async with organization_api_key_app_manager.database.get_session() as session:
            listed = {}
            for flag in (True, False, None):
                stmt = await role_service.visible_roles_statement(session, None, api_key_assignable=flag)
                listed[flag] = set((await session.execute(stmt)).scalars().all())
            ids = {flag: {role.id for role in roles} for flag, roles in listed.items()}

        assert assignable_id in ids[True] and other_id not in ids[True]
        assert other_id in ids[False] and assignable_id not in ids[False]
        assert {assignable_id, other_id} <= ids[None]
