from lys.apps.organization_api_key.consts import ORGANIZATION_API_KEY_ADMIN_ROLE
from lys.apps.organization_api_key.modules.role.models import OrganizationApiKeyRoleFixturesModel
from lys.apps.user_role.modules.role.fixtures import RoleFixtures
from lys.core.registries import register_fixture


ORGANIZATION_API_KEY_ADMIN_ROLE_WEBSERVICES = [
    "all_organization_api_keys",
    "create_organization_api_key",
    "rename_organization_api_key",
    "revoke_organization_api_key",
]


# Loaded after OrganizationRoleFixtures, the last role fixture that disables the roles it does
# not declare: loaded before it, this role would be disabled at every boot.
@register_fixture(depends_on=["OrganizationRoleFixtures"])
class OrganizationApiKeyRoleFixtures(RoleFixtures):
    """
    Adds ORGANIZATION_API_KEY_ADMIN_ROLE without touching the roles other fixtures declare.
    """

    model = OrganizationApiKeyRoleFixturesModel
    delete_previous_data = False

    data_list = [
        {
            "id": ORGANIZATION_API_KEY_ADMIN_ROLE,
            "attributes": {
                "enabled": True,
                "description": "Manages the organization's API keys: lists, creates, renames and revokes them.",
                "role_webservices": ORGANIZATION_API_KEY_ADMIN_ROLE_WEBSERVICES,
                "supervisor_only": False,
                # Managing keys is a person's act: a key never issues or revokes keys
                "api_key_assignable": False
            }
        }
    ]
