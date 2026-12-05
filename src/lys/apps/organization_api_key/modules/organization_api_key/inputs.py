import strawberry
from strawberry import relay

from lys.apps.organization_api_key.modules.organization_api_key.models import (
    CreateOrganizationApiKeyInputModel,
    RenameOrganizationApiKeyInputModel,
)


@strawberry.experimental.pydantic.input(model=CreateOrganizationApiKeyInputModel)
class CreateOrganizationApiKeyInput:
    client_id: relay.GlobalID = strawberry.field(description="GlobalID of the client the key belongs to")
    name: strawberry.auto = strawberry.field(description="What the key is for (required, 100 characters at most)")
    role_codes: strawberry.auto = strawberry.field(
        description="Codes of the roles granted to the key; each must be assignable to an API key"
    )
    expires_at: strawberry.auto = strawberry.field(
        description="Expiry date; leave empty for a key that does not expire"
    )


@strawberry.experimental.pydantic.input(model=RenameOrganizationApiKeyInputModel)
class RenameOrganizationApiKeyInput:
    name: strawberry.auto = strawberry.field(description="New name of the key (required, 100 characters at most)")
