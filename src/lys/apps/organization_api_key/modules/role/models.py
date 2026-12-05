from lys.apps.user_role.models import RoleFixturesModel


class OrganizationApiKeyRoleFixturesModel(RoleFixturesModel):
    """
    Role fixture model knowing whether a role may be granted to an API key.

    A role fixture setting api_key_assignable uses this model, so the value is validated as
    a boolean like the role's other attributes.
    """

    class AttributesModel(RoleFixturesModel.AttributesModel):
        api_key_assignable: bool = False

    attributes: AttributesModel
