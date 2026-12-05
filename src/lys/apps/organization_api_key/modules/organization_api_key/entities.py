from datetime import datetime
from typing import Optional

from sqlalchemy import Column, DateTime, ForeignKey, String, Table, Uuid, func
from sqlalchemy.orm import Mapped, declared_attr, mapped_column, relationship

from lys.apps.organization_api_key.consts import (
    ORGANIZATION_API_KEY_HINT_MAX_LENGTH,
    ORGANIZATION_API_KEY_NAME_MAX_LENGTH,
)
from lys.core.entities import Entity
from lys.core.managers.database import Base
from lys.core.registries import register_entity

organization_api_key_role = Table(
    "organization_api_key_role",
    Base.metadata,
    Column("organization_api_key_id", ForeignKey("organization_api_key.id", ondelete="CASCADE"), primary_key=True),
    Column("role_id", ForeignKey("role.id", ondelete="CASCADE"), primary_key=True),
    Column("created_at", DateTime(timezone=True), server_default=func.now())
)


@register_entity()
class OrganizationApiKey(Entity):
    """
    Credential letting a client's programs call webservices without a connected user.

    A key always belongs to a client and only reaches that client's data. Its rights are
    the webservices of its roles that are open to API keys. The secret is never stored:
    only its SHA-256 digest, looked up on each call, and a masked hint to recognise it.
    A key is created and revoked; only its name can be changed. Revoking it cuts access immediately and
    keeps the row, so what the key wrote stays attributed to a key that can still be read.
    """
    __tablename__ = "organization_api_key"
    _sensitive = True

    # Secret in clear, set on the instance by the service that issues the key and never
    # persisted: it lets the creation response show it once, and is None everywhere else.
    issued_secret = None

    client_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        nullable=False,
        index=True,
        comment="Client the key belongs to (soft FK)"
    )
    name: Mapped[str] = mapped_column(
        String(ORGANIZATION_API_KEY_NAME_MAX_LENGTH),
        nullable=False,
        comment="What the key is for, given by its creator; the only attribute that can be changed"
    )
    created_by_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        nullable=False,
        comment="User who created the key (soft FK)"
    )
    secret_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
        comment="Hex SHA-256 digest of the secret"
    )
    hint: Mapped[str] = mapped_column(
        String(ORGANIZATION_API_KEY_HINT_MAX_LENGTH),
        nullable=False,
        comment="Masked secret shown to recognise the key: its prefix and last four characters"
    )
    expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Expiry date (null: never expires)"
    )
    last_used_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Last authenticated call made with the key"
    )
    revoked_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Revocation date (null: active); a revoked key is refused"
    )

    @declared_attr
    def roles(cls):
        return relationship(
            "role",
            secondary=organization_api_key_role,
            lazy="selectin"
        )

    def accessing_users(self) -> list[str]:
        return []

    def accessing_organizations(self) -> dict[str, list[str]]:
        return {"client": [self.client_id]}

    @classmethod
    def organization_accessing_filters(cls, stmt, organization_id_dict):
        return stmt, [cls.client_id.in_(organization_id_dict.get("client", []))]
