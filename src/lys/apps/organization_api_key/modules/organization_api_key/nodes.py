from datetime import datetime
from typing import Any, Dict, Optional

import strawberry
from sqlalchemy.util import classproperty
from strawberry import relay

from lys.apps.organization_api_key.modules.organization_api_key.entities import OrganizationApiKey
from lys.apps.organization_api_key.modules.organization_api_key.services import OrganizationApiKeyService
from lys.apps.user_role.modules.role.nodes import RoleNode
from lys.core.contexts import Info
from lys.core.graphql.nodes import EntityNode
from lys.core.registries import register_node


@register_node()
class OrganizationApiKeyNode(EntityNode[OrganizationApiKeyService], relay.Node):
    """GraphQL node for an API key. The secret itself is only readable in the creation response."""
    id: relay.NodeID[str]
    name: str
    hint: str
    expires_at: Optional[datetime]
    last_used_at: Optional[datetime]
    revoked_at: Optional[datetime]
    created_at: datetime
    updated_at: Optional[datetime]
    _entity: strawberry.Private[OrganizationApiKey]

    @strawberry.field
    def client_id(self) -> relay.GlobalID:
        return relay.GlobalID("ClientNode", self._entity.client_id)

    @strawberry.field
    def created_by_id(self) -> relay.GlobalID:
        return relay.GlobalID("UserNode", self._entity.created_by_id)

    @strawberry.field(
        description="The secret in clear. Set only in the response of the creation, null afterwards: "
                    "it is not stored and cannot be read again"
    )
    def secret(self) -> Optional[str]:
        return self._entity.issued_secret

    @strawberry.field(description="Roles granted to the key")
    async def roles(self, info: Info) -> list[RoleNode]:
        return await self._lazy_load_relation_list("roles", RoleNode, info)

    @classproperty
    def order_by_attribute_map(self) -> Dict[str, Any]:
        return {
            "name": self.entity_class.name,
            "created_at": self.entity_class.created_at,
            "expires_at": self.entity_class.expires_at,
            "last_used_at": self.entity_class.last_used_at,
            "revoked_at": self.entity_class.revoked_at,
        }
