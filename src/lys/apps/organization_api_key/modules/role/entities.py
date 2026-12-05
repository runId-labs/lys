from sqlalchemy import false
from sqlalchemy.orm import Mapped, mapped_column

from lys.apps.user_role.modules.role.entities import Role as BaseRole
from lys.core.registries import register_entity


@register_entity()
class Role(BaseRole):
    """
    Role extended with whether it is granted to API keys.

    By default roles are separate: a role flagged api_key_assignable is an API role, given
    to keys only, and the other roles are given to users only. A project sharing roles
    between both (plugin option shared_roles) gives a flagged role to users too.
    """
    __tablename__ = "role"
    __table_args__ = {"extend_existing": True}

    api_key_assignable: Mapped[bool] = mapped_column(
        default=False,
        server_default=false(),
        nullable=False,
        comment="If True, this role can be granted to an API key"
    )
