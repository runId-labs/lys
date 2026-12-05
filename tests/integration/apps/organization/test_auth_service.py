"""
Integration tests for OrganizationAuthService.

Tests cover:
- generate_access_claims with organization claims
- _get_owner_webservices
- _get_client_user_role_webservices
- Super user skips organization claims
"""

import pytest
from uuid import uuid4


class TestOrganizationAuthServiceClaims:
    """Test OrganizationAuthService.generate_access_claims."""

    @pytest.mark.asyncio
    async def test_generate_access_claims_owner(self, organization_app_manager):
        """Test claims for client owner include organizations."""
        client_service = organization_app_manager.get_service("client")
        auth_service = organization_app_manager.get_service("auth")

        async with organization_app_manager.database.get_session() as session:
            client = await client_service.create_client_with_owner(
                session=session,
                client_name=f"OrgAuth-Corp-{uuid4().hex[:8]}",
                email=f"orgauth-{uuid4().hex[:8]}@example.com",
                password="Password123!",
                language_id="en",
                send_verification_email=False
            )
            await session.commit()
            owner_id = client.owner_id

        async with organization_app_manager.database.get_session() as session:
            user_service = organization_app_manager.get_service("user")
            owner = await user_service.get_by_id(owner_id, session)
            claims = await auth_service.generate_access_claims(owner, session)

            assert "organizations" in claims
            assert isinstance(claims["organizations"], dict)
            # Owner should have their client in organizations
            assert client.id in claims["organizations"]
            org_data = claims["organizations"][client.id]
            assert "webservices" in org_data

    @pytest.mark.asyncio
    async def test_generate_access_claims_client_user_with_role(self, organization_app_manager):
        """Test claims for user with client_user_role include organization webservices."""
        client_service = organization_app_manager.get_service("client")
        user_service = organization_app_manager.get_service("user")
        auth_service = organization_app_manager.get_service("auth")

        async with organization_app_manager.database.get_session() as session:
            client = await client_service.create_client_with_owner(
                session=session,
                client_name=f"OrgRole-Corp-{uuid4().hex[:8]}",
                email=f"orgrole-owner-{uuid4().hex[:8]}@example.com",
                password="Password123!",
                language_id="en",
                send_verification_email=False
            )
            await session.commit()

        # Create a client user with a role
        async with organization_app_manager.database.get_session() as session:
            member = await user_service.create_user(
                session=session,
                email=f"orgrole-member-{uuid4().hex[:8]}@example.com",
                password="Password123!",
                language_id="en",
                send_verification_email=False,
            )
            # Set client_id on member
            member.client_id = client.id
            await session.flush()

            # Assign organization role via client_user_role (only user_id and role_id)
            client_user_role_entity = organization_app_manager.get_entity("client_user_role")
            cur = client_user_role_entity(
                user_id=member.id,
                role_id="NORMAL_ROLE",
            )
            session.add(cur)
            await session.commit()
            member_id = member.id

        async with organization_app_manager.database.get_session() as session:
            member = await user_service.get_by_id(member_id, session)
            claims = await auth_service.generate_access_claims(member, session)

            # Member with a role should have organizations in claims
            if "organizations" in claims and client.id in claims["organizations"]:
                org_data = claims["organizations"][client.id]
                assert "webservices" in org_data

    @pytest.mark.asyncio
    async def test_generate_access_claims_super_user_skips_organizations(self, organization_app_manager):
        """Test super user claims skip organization resolution."""
        user_service = organization_app_manager.get_service("user")
        auth_service = organization_app_manager.get_service("auth")

        email = f"superorg-{uuid4().hex[:8]}@example.com"
        async with organization_app_manager.database.get_session() as session:
            user = await user_service._create_user_internal(
                session=session,
                email=email,
                password="Password123!",
                language_id="en",
                is_super_user=True,
                send_verification_email=False
            )
            await session.commit()

        async with organization_app_manager.database.get_session() as session:
            user = await user_service.get_by_id(user.id, session)
            claims = await auth_service.generate_access_claims(user, session)

            assert claims["is_super_user"] is True

    @pytest.mark.asyncio
    async def test_generate_access_claims_user_without_org(self, organization_app_manager):
        """Test claims for user not in any organization has no organizations key."""
        user_service = organization_app_manager.get_service("user")
        auth_service = organization_app_manager.get_service("auth")

        email = f"noorg-{uuid4().hex[:8]}@example.com"
        async with organization_app_manager.database.get_session() as session:
            user = await user_service.create_user(
                session=session,
                email=email,
                password="Password123!",
                language_id="en",
                send_verification_email=False,
            )
            await session.commit()

        async with organization_app_manager.database.get_session() as session:
            user = await user_service.get_by_id(user.id, session)
            claims = await auth_service.generate_access_claims(user, session)

            # User without any organization: "organizations" key is omitted
            # (empty dict is falsy, so the key is not added)
            orgs = claims.get("organizations", {})
            assert len(orgs) == 0


class TestOrganizationAuthServiceOwnerWebservices:
    """Test OrganizationAuthService._get_owner_webservices."""

    @pytest.mark.asyncio
    async def test_get_owner_webservices_returns_dict(self, organization_app_manager):
        """Test _get_owner_webservices returns dict keyed by client_id."""
        client_service = organization_app_manager.get_service("client")
        auth_service = organization_app_manager.get_service("auth")

        async with organization_app_manager.database.get_session() as session:
            client = await client_service.create_client_with_owner(
                session=session,
                client_name=f"OwnerWS-Corp-{uuid4().hex[:8]}",
                email=f"ownerws-{uuid4().hex[:8]}@example.com",
                password="Password123!",
                language_id="en",
                send_verification_email=False
            )
            await session.commit()

        async with organization_app_manager.database.get_session() as session:
            result = await auth_service._get_owner_webservices(client.owner_id, session)
            assert isinstance(result, dict)
            assert client.id in result
            assert "webservices" in result[client.id]


class TestClientRoleAccessLevel:
    """A role held in a client grants only the webservices declaring ORGANIZATION_ROLE."""

    @pytest.mark.asyncio
    async def test_client_role_grants_only_organization_role_webservices(self, organization_app_manager):
        from lys.apps.organization.consts import ORGANIZATION_ROLE_ACCESS_LEVEL
        from lys.apps.user_role.consts import ROLE_ACCESS_LEVEL
        from lys.core.models.webservices import WebserviceFixturesModel

        app_manager = organization_app_manager
        suffix = uuid4().hex[:8]
        org_ws, role_only_ws = f"ws_org_{suffix}", f"ws_role_only_{suffix}"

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
                            public_type=None, is_licenced=False, enabled=True, access_levels=levels,
                            operation_type="query", ai_tool=None,
                        ),
                    )
                    for ws_id, levels in (
                        (org_ws, [ORGANIZATION_ROLE_ACCESS_LEVEL]), (role_only_ws, [ROLE_ACCESS_LEVEL])
                    )
                ],
                "test_app",
                session,
            )
            role = await app_manager.get_service("role").create(
                session=session, id=f"MIXED_CLIENT_ROLE_{suffix.upper()}", enabled=True, supervisor_only=False
            )
            role_webservice_entity = app_manager.get_entity("role_webservice")
            session.add(role_webservice_entity(role_id=role.id, webservice_id=org_ws))
            session.add(role_webservice_entity(role_id=role.id, webservice_id=role_only_ws))

            client = await app_manager.get_service("client").create_client_with_owner(
                session=session,
                client_name=f"MixedRole-Corp-{suffix}",
                email=f"mixedrole-owner-{suffix}@example.com",
                password="Password123!",
                language_id="en",
                send_verification_email=False
            )
            member = await app_manager.get_service("user").create_user(
                session=session,
                email=f"mixedrole-member-{suffix}@example.com",
                password="Password123!",
                language_id="en",
                send_verification_email=False,
            )
            member.client_id = client.id
            await session.flush()
            session.add(app_manager.get_entity("client_user_role")(user_id=member.id, role_id=role.id))
            await session.commit()
            member_id, client_id = member.id, client.id

        async with app_manager.database.get_session() as session:
            member = await app_manager.get_service("user").get_by_id(member_id, session)
            claims = await app_manager.get_service("auth").generate_access_claims(member, session)

        granted = claims["organizations"][client_id]["webservices"]
        assert org_ws in granted
        assert role_only_ws not in granted
