from lys.apps.organization_api_key.consts import ORGANIZATION_API_KEY_ACCESS_LEVEL
from lys.apps.base.modules.access_level.services import AccessLevelService
from lys.core.fixtures import EntityFixtures
from lys.core.models.fixtures import ParametricEntityFixturesModel
from lys.core.registries import register_fixture


@register_fixture()
class OrganizationApiKeyAccessLevelFixtures(EntityFixtures[AccessLevelService]):
    """
    Adds the ORGANIZATION_API_KEY access level without touching the levels other apps declare.
    """

    model = ParametricEntityFixturesModel
    delete_previous_data = False

    data_list = [
        {
            "id": ORGANIZATION_API_KEY_ACCESS_LEVEL,
            "attributes": {
                "enabled": True,
                "description": "Grants access to a client's programs authenticated with an API key, "
                               "within the webservices of the key's roles."
            }
        }
    ]
