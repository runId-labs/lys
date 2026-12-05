"""
Pytest configuration for organization_api_key integration tests.

Provides a session-scoped AppManager with the organization_api_key app loaded on top of organization.
"""

import pytest_asyncio

from lys.core.configs import LysAppSettings
from lys.core.consts.component_types import AppComponentTypeEnum
from lys.core.managers.app import AppManager
from tests.fixtures.database import create_all_tables
from tests.integration.apps.organization.conftest import seed_organization_data


@pytest_asyncio.fixture(scope="session")
async def organization_api_key_app_manager():
    """Create AppManager with the organization_api_key app loaded."""
    settings = LysAppSettings()
    settings.database.configure(type="sqlite", database=":memory:", echo=False)
    settings.apps = [
        "lys.apps.base",
        "lys.apps.user_auth",
        "lys.apps.user_role",
        "lys.apps.organization",
        "lys.apps.organization_api_key",
    ]

    app_manager = AppManager(settings=settings)
    app_manager.configure_component_types([
        AppComponentTypeEnum.ENTITIES,
        AppComponentTypeEnum.SERVICES,
    ])
    app_manager.load_all_components()
    await create_all_tables(app_manager.database)
    await seed_organization_data(app_manager)

    yield app_manager
    await app_manager.database.close()
