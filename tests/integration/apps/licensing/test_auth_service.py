"""
Integration tests for LicensingAuthService.

Tests cover:
- generate_access_claims with subscription claims
- _get_subscription_claims for owned clients
- _get_client_subscription_claim with active plan
- Super user skips subscription claims
- "owner" claims on licensed webservices dropped for unlicensed users
"""

import pytest
from uuid import uuid4
from unittest.mock import patch, AsyncMock

from lys.apps.licensing.consts import FREE_PLAN, MAX_USERS
from tests.integration.apps.licensing.conftest import (
    DEMO_QUOTA_RULE, LICENSED_PROFILES, create_license_profile_users, register_owner_webservices
)


class TestLicensingAuthServiceClaims:
    """Test LicensingAuthService.generate_access_claims."""

    @pytest.mark.asyncio
    async def test_generate_access_claims_with_subscription(self, licensing_app_manager):
        """Test claims include subscription data for client owner."""
        client_service = licensing_app_manager.get_service("client")
        auth_service = licensing_app_manager.get_service("auth")
        user_service = licensing_app_manager.get_service("user")

        async with licensing_app_manager.database.get_session() as session:
            client = await client_service.create_client_with_owner(
                session=session,
                client_name=f"LicAuth-Corp-{uuid4().hex[:8]}",
                email=f"licauth-{uuid4().hex[:8]}@example.com",
                password="Password123!",
                language_id="en",
                send_verification_email=False
            )
            await session.commit()
            owner_id = client.owner_id

        async with licensing_app_manager.database.get_session() as session:
            owner = await user_service.get_by_id(owner_id, session)
            claims = await auth_service.generate_access_claims(owner, session)

            assert "subscriptions" in claims
            assert isinstance(claims["subscriptions"], dict)
            # Owner's client should have subscription data
            assert client.id in claims["subscriptions"]
            sub_claim = claims["subscriptions"][client.id]
            assert "plan_id" in sub_claim
            assert sub_claim["plan_id"] == FREE_PLAN

    @pytest.mark.asyncio
    async def test_generate_access_claims_super_user_skips_subscriptions(self, licensing_app_manager):
        """Test super user claims skip subscription resolution."""
        user_service = licensing_app_manager.get_service("user")
        auth_service = licensing_app_manager.get_service("auth")

        email = f"superlic-{uuid4().hex[:8]}@example.com"
        async with licensing_app_manager.database.get_session() as session:
            user = await user_service._create_user_internal(
                session=session,
                email=email,
                password="Password123!",
                language_id="en",
                is_super_user=True,
                send_verification_email=False
            )
            await session.commit()

        async with licensing_app_manager.database.get_session() as session:
            user = await user_service.get_by_id(user.id, session)
            claims = await auth_service.generate_access_claims(user, session)

            assert claims["is_super_user"] is True
            # Super user should not have subscriptions resolved
            assert "subscriptions" not in claims or claims.get("subscriptions") is None


class TestLicensingAuthServiceSubscriptionClaims:
    """Test LicensingAuthService._get_subscription_claims."""

    @pytest.mark.asyncio
    async def test_get_subscription_claims_for_owner(self, licensing_app_manager):
        """Test subscription claims include plan rules."""
        client_service = licensing_app_manager.get_service("client")
        auth_service = licensing_app_manager.get_service("auth")

        async with licensing_app_manager.database.get_session() as session:
            client = await client_service.create_client_with_owner(
                session=session,
                client_name=f"SubClaims-Corp-{uuid4().hex[:8]}",
                email=f"subclaims-{uuid4().hex[:8]}@example.com",
                password="Password123!",
                language_id="en",
                send_verification_email=False
            )
            await session.commit()
            owner_id = client.owner_id

        async with licensing_app_manager.database.get_session() as session:
            sub_claims = await auth_service._get_subscription_claims(owner_id, session)

            assert isinstance(sub_claims, dict)
            assert client.id in sub_claims
            claim = sub_claims[client.id]
            assert "rules" in claim
            # FREE plan has MAX_USERS=5 and DEMO_QUOTA_RULE=3
            assert MAX_USERS in claim["rules"]
            assert claim["rules"][MAX_USERS] == 5

    @pytest.mark.asyncio
    async def test_get_subscription_claims_no_client(self, licensing_app_manager):
        """Test subscription claims empty for user without clients."""
        user_service = licensing_app_manager.get_service("user")
        auth_service = licensing_app_manager.get_service("auth")

        email = f"noclient-{uuid4().hex[:8]}@example.com"
        async with licensing_app_manager.database.get_session() as session:
            user = await user_service.create_user(
                session=session,
                email=email,
                password="Password123!",
                language_id="en",
                send_verification_email=False,
            )
            await session.commit()

        async with licensing_app_manager.database.get_session() as session:
            sub_claims = await auth_service._get_subscription_claims(user.id, session)
            assert isinstance(sub_claims, dict)
            assert len(sub_claims) == 0


class TestLicensingAuthServiceClientSubscriptionClaim:
    """Test LicensingAuthService._get_client_subscription_claim."""

    @pytest.mark.asyncio
    async def test_get_client_subscription_claim_active(self, licensing_app_manager):
        """Test getting subscription claim for client with active subscription."""
        client_service = licensing_app_manager.get_service("client")
        auth_service = licensing_app_manager.get_service("auth")

        async with licensing_app_manager.database.get_session() as session:
            client = await client_service.create_client_with_owner(
                session=session,
                client_name=f"ClientSub-Corp-{uuid4().hex[:8]}",
                email=f"clientsub-{uuid4().hex[:8]}@example.com",
                password="Password123!",
                language_id="en",
                send_verification_email=False
            )
            await session.commit()

        async with licensing_app_manager.database.get_session() as session:
            claim = await auth_service._get_client_subscription_claim(client.id, session)

            assert claim is not None
            assert claim["plan_id"] == FREE_PLAN
            assert "plan_version_id" in claim
            assert "status" in claim
            assert "rules" in claim

    @pytest.mark.asyncio
    async def test_get_client_subscription_claim_no_subscription(self, licensing_app_manager):
        """Test getting subscription claim for client without subscription returns None."""
        auth_service = licensing_app_manager.get_service("auth")

        async with licensing_app_manager.database.get_session() as session:
            claim = await auth_service._get_client_subscription_claim(str(uuid4()), session)
            assert claim is None


class TestLicensingAuthServiceOwnerClaims:
    """generate_access_claims: an "owner" claim on a licensed webservice requires a license."""

    @pytest.mark.asyncio
    async def test_owner_claims_by_profile(self, licensing_app_manager):
        users = await create_license_profile_users(licensing_app_manager)
        licensed_ws, free_ws = await register_owner_webservices(licensing_app_manager)
        auth_service = licensing_app_manager.get_service("auth")
        user_service = licensing_app_manager.get_service("user")

        async with licensing_app_manager.database.get_session() as session:
            for profile, has_license in LICENSED_PROFILES.items():
                user = await user_service.get_by_id(users[profile], session)
                webservices = (await auth_service.generate_access_claims(user, session))["webservices"]

                assert webservices.get(free_ws) == "owner", profile
                assert (licensed_ws in webservices) is has_license, profile


class TestLicensingAuthServiceClientRoleAccessLevel:
    """A role held in a client grants only the webservices declaring ORGANIZATION_ROLE, license or not."""

    @pytest.mark.asyncio
    async def test_client_role_grants_only_organization_role_webservices(self, licensing_app_manager):
        from lys.apps.organization.consts import ORGANIZATION_ROLE_ACCESS_LEVEL
        from lys.apps.user_role.consts import ROLE_ACCESS_LEVEL
        from lys.core.models.webservices import WebserviceFixturesModel

        app_manager = licensing_app_manager
        users = await create_license_profile_users(app_manager)
        suffix = uuid4().hex[:8]
        org_ws, licensed_org_ws, role_only_ws = f"ws_org_{suffix}", f"ws_lic_org_{suffix}", f"ws_role_{suffix}"
        webservices = (
            (org_ws, [ORGANIZATION_ROLE_ACCESS_LEVEL], False),
            (licensed_org_ws, [ORGANIZATION_ROLE_ACCESS_LEVEL], True),
            (role_only_ws, [ROLE_ACCESS_LEVEL], False),
        )

        async with app_manager.database.get_session() as session:
            access_level_service = app_manager.get_service("access_level")
            for level in (ORGANIZATION_ROLE_ACCESS_LEVEL, ROLE_ACCESS_LEVEL):
                if await access_level_service.get_by_id(level, session) is None:
                    await access_level_service.create(session=session, id=level, enabled=True)
            await app_manager.get_service("webservice").register_webservices(
                [
                    WebserviceFixturesModel(
                        id=ws_id,
                        attributes=WebserviceFixturesModel.AttributesModel(
                            public_type=None, is_licenced=is_licenced, enabled=True, access_levels=levels,
                            operation_type="query", ai_tool=None,
                        ),
                    )
                    for ws_id, levels, is_licenced in webservices
                ],
                "test_app",
                session,
            )
            role = await app_manager.get_service("role").create(
                session=session, id=f"MIXED_LIC_ROLE_{suffix.upper()}", enabled=True, supervisor_only=False
            )
            role_webservice_entity = app_manager.get_entity("role_webservice")
            for ws_id, _, _ in webservices:
                session.add(role_webservice_entity(role_id=role.id, webservice_id=ws_id))
            client_user_role_entity = app_manager.get_entity("client_user_role")
            for profile in ("licensed_member", "unlicensed_member"):
                session.add(client_user_role_entity(user_id=users[profile], role_id=role.id))
            await session.commit()

        auth_service = app_manager.get_service("auth")
        user_service = app_manager.get_service("user")
        async with app_manager.database.get_session() as session:
            granted = {}
            for profile in ("licensed_member", "unlicensed_member"):
                user = await user_service.get_by_id(users[profile], session)
                claims = await auth_service.generate_access_claims(user, session)
                granted[profile] = claims["organizations"][users["client"]]["webservices"]

        assert org_ws in granted["licensed_member"] and licensed_org_ws in granted["licensed_member"]
        assert org_ws in granted["unlicensed_member"] and licensed_org_ws not in granted["unlicensed_member"]
        assert role_only_ws not in granted["licensed_member"] and role_only_ws not in granted["unlicensed_member"]
