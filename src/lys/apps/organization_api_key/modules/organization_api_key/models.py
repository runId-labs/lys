from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator
from strawberry import relay

from lys.apps.organization_api_key.consts import ORGANIZATION_API_KEY_NAME_MAX_LENGTH
from lys.apps.organization_api_key.errors import (
    INVALID_ORGANIZATION_API_KEY_CLIENT_ID,
    INVALID_ORGANIZATION_API_KEY_NAME,
)
from lys.core.errors import LysError
from lys.core.utils.validators import check_global_id_type, validate_uuid


def clean_key_name(value: str) -> str:
    """A key name, trimmed: required and bounded, refused otherwise."""
    name = (value or "").strip()
    if not name or len(name) > ORGANIZATION_API_KEY_NAME_MAX_LENGTH:
        raise LysError(
            INVALID_ORGANIZATION_API_KEY_NAME,
            f"An API key name is required, {ORGANIZATION_API_KEY_NAME_MAX_LENGTH} characters at most"
        )
    return name


class CreateOrganizationApiKeyInputModel(BaseModel):
    client_id: str = Field(..., description="Client the key belongs to")
    name: str = Field(..., description="What the key is for, so its holders know it")
    role_codes: list[str] = Field(..., min_length=1, description="Roles granted to the key")
    expires_at: Optional[datetime] = Field(None, description="Expiry date; none for a key that does not expire")

    @field_validator("client_id", mode="before")
    @classmethod
    def validate_client_id(cls, value: relay.GlobalID | dict) -> str:
        if isinstance(value, dict):
            client_id = value.get("node_id")
        else:
            check_global_id_type(value, "ClientNode", "clientId")
            client_id = value.node_id
        validate_uuid(client_id, INVALID_ORGANIZATION_API_KEY_CLIENT_ID)
        return client_id

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return clean_key_name(value)

    @field_validator("expires_at")
    @classmethod
    def validate_expires_at(cls, value: Optional[datetime]) -> Optional[datetime]:
        """A date given without a time zone is read as UTC, the time zone every date is stored in."""
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value


class RenameOrganizationApiKeyInputModel(BaseModel):
    name: str = Field(..., description="New name of the key")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return clean_key_name(value)


@dataclass(frozen=True)
class OrganizationApiKeyCaller:
    """
    The key a request authenticated with, and what it may call.

    Resolved once per request by the authentication middleware, read by the permission.

    Attributes:
        key_id: The key
        client_id: Client the key acts for; the only one whose data it reaches
        webservices: Webservices granted by the key's roles that may still go to a key
        licensed: Whether the client holds a licence, for the licensed webservices
    """
    key_id: str
    client_id: str
    webservices: frozenset[str]
    licensed: bool
