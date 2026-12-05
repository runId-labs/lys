"""
Integration tests for the separation of API roles and user roles (plugin option shared_roles).

Tests cover:
- by default, an API role (api_key_assignable) is refused to a user: client user creation, client
  user role update, global user creation and global role update
- a user role stays refused to a key whatever the option
- with shared_roles on, an API role may be given to a user
"""
from unittest.mock import patch
from uuid import uuid4

import pytest

from lys.apps.organization_api_key import errors
from lys.core.errors import LysError


async def _client_and_role(app_manager, assignable=True):
    suffix = uuid4().hex[:8]
    async with app_manager.database.get_session() as session:
        client = await app_manager.get_service("client").create_client_with_owner(
            session=session,
            client_name=f"Dedicated-Corp-{suffix}",
            email=f"dedicated-owner-{suffix}@example.com",
            password="Password123!",
            language_id="en",
            send_verification_email=False,
        )
        role = await app_manager.get_service("role").create(
            session=session, id=f"API_ROLE_{suffix.upper()}", enabled=True,
            supervisor_only=False, api_key_assignable=assignable,
        )
        await session.commit()
        return client.id, client.owner_id, role.id


async def _create_client_user(app_manager, client_id, role_codes):
    async with app_manager.database.get_session() as session:
        user = await app_manager.get_service("user").create_client_user(
            session=session, client_id=client_id, email=f"member-{uuid4().hex[:8]}@example.com",
            language_id="en", role_codes=role_codes,
        )
        await session.commit()
        return user.id


def _shared_roles(app_manager, shared):
    return patch.object(app_manager.get_service("organization_api_key"), "shared_roles", return_value=shared)


class TestApiRolesRefusedToUsers:

    @pytest.mark.asyncio
    async def test_client_user_creation_refuses_an_api_role(self, organization_api_key_app_manager):
        client_id, _, role_id = await _client_and_role(organization_api_key_app_manager)
        with pytest.raises(LysError) as raised:
            await _create_client_user(organization_api_key_app_manager, client_id, [role_id])
        assert raised.value.detail == errors.ORGANIZATION_API_KEY_ROLE_NOT_FOR_USERS[1]

    @pytest.mark.asyncio
    async def test_client_user_role_update_refuses_an_api_role(self, organization_api_key_app_manager):
        user_service = organization_api_key_app_manager.get_service("user")
        client_id, _, role_id = await _client_and_role(organization_api_key_app_manager)
        user_id = await _create_client_user(organization_api_key_app_manager, client_id, [])

        async with organization_api_key_app_manager.database.get_session() as session:
            user = await user_service.get_by_id(user_id, session)
            await session.refresh(user, ["client_user_roles"])
            with pytest.raises(LysError) as raised:
                await user_service.update_client_user_roles(user, [role_id], session)
        assert raised.value.detail == errors.ORGANIZATION_API_KEY_ROLE_NOT_FOR_USERS[1]

    @pytest.mark.asyncio
    async def test_global_roles_refuse_an_api_role(self, organization_api_key_app_manager):
        user_service = organization_api_key_app_manager.get_service("user")
        _, _, role_id = await _client_and_role(organization_api_key_app_manager)

        async with organization_api_key_app_manager.database.get_session() as session:
            with pytest.raises(LysError) as raised:
                await user_service.create_user(
                    session=session, email=f"global-{uuid4().hex[:8]}@example.com", password="Password123!",
                    language_id="en", send_verification_email=False, roles=[role_id],
                )
            assert raised.value.detail == errors.ORGANIZATION_API_KEY_ROLE_NOT_FOR_USERS[1]

            user = await user_service.create_user(
                session=session, email=f"global-{uuid4().hex[:8]}@example.com", password="Password123!",
                language_id="en", send_verification_email=False,
            )
            await session.refresh(user, ["roles"])
            with pytest.raises(LysError) as raised:
                await user_service.update_user_roles(user, [role_id], session)
            assert raised.value.detail == errors.ORGANIZATION_API_KEY_ROLE_NOT_FOR_USERS[1]

    @pytest.mark.asyncio
    async def test_a_user_role_is_still_given_to_users(self, organization_api_key_app_manager):
        client_id, _, role_id = await _client_and_role(organization_api_key_app_manager, assignable=False)
        assert await _create_client_user(organization_api_key_app_manager, client_id, [role_id])


class TestSharedRoles:

    @pytest.mark.asyncio
    async def test_shared_roles_lets_a_user_hold_an_api_role(self, organization_api_key_app_manager):
        client_id, _, role_id = await _client_and_role(organization_api_key_app_manager)
        with _shared_roles(organization_api_key_app_manager, True):
            assert await _create_client_user(organization_api_key_app_manager, client_id, [role_id])

    @pytest.mark.asyncio
    @pytest.mark.parametrize("shared", [False, True])
    async def test_a_user_role_is_refused_to_a_key_whatever_the_option(self, organization_api_key_app_manager, shared):
        client_id, owner_id, role_id = await _client_and_role(organization_api_key_app_manager, assignable=False)
        with _shared_roles(organization_api_key_app_manager, shared), pytest.raises(LysError) as raised:
            async with organization_api_key_app_manager.database.get_session() as session:
                await organization_api_key_app_manager.get_service("organization_api_key").create_key(
                    client_id, owner_id, "Import script", [role_id], None, session
                )
        assert raised.value.detail == errors.ORGANIZATION_API_KEY_ROLE_NOT_ASSIGNABLE[1]

    def test_separate_roles_by_default(self, organization_api_key_app_manager):
        assert organization_api_key_app_manager.get_service("organization_api_key").shared_roles() is False
