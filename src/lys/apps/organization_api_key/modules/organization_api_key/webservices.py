import logging
from typing import Annotated, Optional

import strawberry
from sqlalchemy import Select, select
from strawberry import relay

from lys.apps.organization_api_key.modules.organization_api_key.entities import OrganizationApiKey
from lys.apps.organization_api_key.modules.organization_api_key.inputs import (
    CreateOrganizationApiKeyInput,
    RenameOrganizationApiKeyInput,
)
from lys.apps.organization_api_key.modules.organization_api_key.nodes import OrganizationApiKeyNode
from lys.apps.organization.consts import ORGANIZATION_ROLE_ACCESS_LEVEL
from lys.apps.user_role.consts import ROLE_ACCESS_LEVEL
from lys.core.contexts import Info
from lys.core.graphql.connection import lys_connection
from lys.core.graphql.create import lys_creation
from lys.core.graphql.edit import lys_edition
from lys.core.graphql.registries import register_mutation, register_query
from lys.core.graphql.types import Mutation, Query
from lys.core.utils.validators import check_global_id_type, validate_search_input

logger = logging.getLogger(__name__)


@register_query()
@strawberry.type
class OrganizationApiKeyQuery(Query):
    @lys_connection(
        OrganizationApiKeyNode,
        is_public=False,
        access_levels=[ROLE_ACCESS_LEVEL, ORGANIZATION_ROLE_ACCESS_LEVEL],
        is_licenced=False,
        description="List API keys, newest first. 'search' looks in the key names, 'client_id' narrows to one "
                    "client, 'role_code' to the keys holding a role. Revoked keys are left out unless "
                    "'include_revoked' is true."
    )
    async def all_organization_api_keys(
        self,
        info: Info,
        search: Annotated[
            Optional[str], strawberry.argument(description="Text searched in the key names")
        ] = None,
        client_id: Annotated[
            Optional[relay.GlobalID], strawberry.argument(description="Only the keys of this client")
        ] = None,
        role_code: Annotated[
            Optional[str], strawberry.argument(description="Only the keys holding this role (code)")
        ] = None,
        include_revoked: Annotated[
            bool, strawberry.argument(description="Also list revoked keys")
        ] = False,
    ) -> Select:
        check_global_id_type(client_id, "ClientNode", "clientId")
        entity = info.context.app_manager.get_entity("organization_api_key")
        stmt = select(entity).order_by(entity.created_at.desc())
        search = validate_search_input(search)
        if search:
            stmt = stmt.where(entity.name.ilike(f"%{search}%"))
        if client_id is not None:
            stmt = stmt.where(entity.client_id == client_id.node_id)
        if role_code is not None:
            stmt = stmt.where(entity.roles.any(id=role_code))
        if not include_revoked:
            stmt = stmt.where(entity.revoked_at.is_(None))
        return stmt


@register_mutation()
@strawberry.type
class OrganizationApiKeyMutation(Mutation):
    @lys_creation(
        OrganizationApiKeyNode,
        is_public=False,
        access_levels=[ROLE_ACCESS_LEVEL, ORGANIZATION_ROLE_ACCESS_LEVEL],
        is_licenced=False,
        description="Issue an API key for a client. Required: client_id, name (what the key is for), role_codes "
                    "(roles assignable to a key). Optional: expires_at. The secret is returned once, in this "
                    "response only."
    )
    async def create_organization_api_key(
        self, inputs: CreateOrganizationApiKeyInput, info: Info
    ) -> OrganizationApiKey:
        input_data = inputs.to_pydantic()
        service = info.context.app_manager.get_service("organization_api_key")
        created_by_id = info.context.connected_user["sub"]

        organization_api_key = await service.create_key(
            client_id=input_data.client_id,
            created_by_id=created_by_id,
            name=input_data.name,
            role_codes=input_data.role_codes,
            expires_at=input_data.expires_at,
            session=info.context.session,
        )

        logger.info(
            f"API key {organization_api_key.id} issued for client {organization_api_key.client_id} by {created_by_id}"
        )
        return organization_api_key

    @lys_edition(
        OrganizationApiKeyNode,
        is_public=False,
        access_levels=[ROLE_ACCESS_LEVEL, ORGANIZATION_ROLE_ACCESS_LEVEL],
        is_licenced=False,
        description="Rename an API key. Its name is the only attribute that changes: its roles, expiry and secret "
                    "never do. A revoked key is not renamed."
    )
    async def rename_organization_api_key(
        self, obj: OrganizationApiKey, inputs: RenameOrganizationApiKeyInput, info: Info
    ) -> OrganizationApiKey:
        service = info.context.app_manager.get_service("organization_api_key")
        await service.rename(obj, inputs.to_pydantic().name, info.context.session)
        return obj

    @lys_edition(
        OrganizationApiKeyNode,
        is_public=False,
        access_levels=[ROLE_ACCESS_LEVEL, ORGANIZATION_ROLE_ACCESS_LEVEL],
        is_licenced=False,
        description="Revoke an API key: it is refused from now on. The key stays listed among revoked keys."
    )
    async def revoke_organization_api_key(self, obj: OrganizationApiKey, info: Info) -> OrganizationApiKey:
        service = info.context.app_manager.get_service("organization_api_key")
        await service.revoke(obj, info.context.session)

        logger.info(f"API key {obj.id} revoked by {info.context.connected_user['sub']}")
        return obj
