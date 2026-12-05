"""
Pytest configuration for user_role integration tests.

Provides a session-scoped AppManager with user_role app loaded,
including roles for testing role assignment and user services.
"""

import pytest_asyncio

from lys.core.configs import LysAppSettings
from lys.core.consts.component_types import AppComponentTypeEnum
from lys.apps.user_role.consts import ROLE_ACCESS_LEVEL
from lys.core.managers.app import AppManager
from lys.core.models.webservices import WebserviceFixturesModel
from tests.fixtures.database import create_all_tables


@pytest_asyncio.fixture(scope="session")
async def user_role_app_manager():
    """Create AppManager with user_role app loaded."""
    settings = LysAppSettings()
    settings.database.configure(
        type="sqlite",
        database=":memory:",
        echo=False
    )
    settings.apps = [
        "lys.apps.base",
        "lys.apps.user_auth",
        "lys.apps.user_role",
    ]

    app_manager = AppManager(settings=settings)
    app_manager.configure_component_types([
        AppComponentTypeEnum.ENTITIES,
        AppComponentTypeEnum.SERVICES,
    ])
    app_manager.load_all_components()
    await create_all_tables(app_manager.database)

    # Seed base parametric data
    async with app_manager.database.get_session() as session:
        # Languages
        language_service = app_manager.get_service("language")
        await language_service.create(session=session, id="en", enabled=True)
        await language_service.create(session=session, id="fr", enabled=True)

        # Genders
        gender_service = app_manager.get_service("gender")
        await gender_service.create(session=session, id="M", enabled=True)
        await gender_service.create(session=session, id="F", enabled=True)

        # Emailing types
        from lys.apps.user_auth.modules.emailing.consts import USER_PASSWORD_RESET_EMAILING_TYPE
        emailing_type_service = app_manager.get_service("emailing_type")
        await emailing_type_service.create(
            session=session, id=USER_PASSWORD_RESET_EMAILING_TYPE,
            enabled=True, subject="Password Reset", template="password_reset",
            context_description={}
        )

        # Emailing statuses
        emailing_status_service = app_manager.get_service("emailing_status")
        await emailing_status_service.create(session=session, id="PENDING", enabled=True)
        await emailing_status_service.create(session=session, id="SENT", enabled=True)

        # One-time token types
        from lys.apps.base.modules.one_time_token.consts import (
            PASSWORD_RESET_TOKEN_TYPE, EMAIL_VERIFICATION_TOKEN_TYPE
        )
        one_time_token_type_service = app_manager.get_service("one_time_token_type")
        await one_time_token_type_service.create(
            session=session, id=PASSWORD_RESET_TOKEN_TYPE, enabled=True, duration=30
        )
        await one_time_token_type_service.create(
            session=session, id=EMAIL_VERIFICATION_TOKEN_TYPE, enabled=True, duration=1440
        )

        # One-time token statuses
        from lys.apps.base.modules.one_time_token.consts import (
            PENDING_TOKEN_STATUS, USED_TOKEN_STATUS, REVOKED_TOKEN_STATUS
        )
        one_time_token_status_service = app_manager.get_service("one_time_token_status")
        await one_time_token_status_service.create(session=session, id=PENDING_TOKEN_STATUS, enabled=True)
        await one_time_token_status_service.create(session=session, id=USED_TOKEN_STATUS, enabled=True)
        await one_time_token_status_service.create(session=session, id=REVOKED_TOKEN_STATUS, enabled=True)

        # User statuses
        from lys.apps.user_auth.modules.user.consts import (
            ENABLED_USER_STATUS, DISABLED_USER_STATUS, REVOKED_USER_STATUS, DELETED_USER_STATUS
        )
        user_status_service = app_manager.get_service("user_status")
        await user_status_service.create(session=session, id=ENABLED_USER_STATUS, enabled=True)
        await user_status_service.create(session=session, id=DISABLED_USER_STATUS, enabled=True)
        await user_status_service.create(session=session, id=REVOKED_USER_STATUS, enabled=True)
        await user_status_service.create(session=session, id=DELETED_USER_STATUS, enabled=True)

        # User audit log types
        from lys.apps.user_auth.modules.user.consts import (
            STATUS_CHANGE_LOG_TYPE, ANONYMIZATION_LOG_TYPE, OBSERVATION_LOG_TYPE
        )
        user_audit_log_type_service = app_manager.get_service("user_audit_log_type")
        await user_audit_log_type_service.create(session=session, id=STATUS_CHANGE_LOG_TYPE, enabled=True)
        await user_audit_log_type_service.create(session=session, id=ANONYMIZATION_LOG_TYPE, enabled=True)
        await user_audit_log_type_service.create(session=session, id=OBSERVATION_LOG_TYPE, enabled=True)

        # Login attempt statuses
        from lys.apps.user_auth.modules.auth.consts import (
            FAILED_LOGIN_ATTEMPT_STATUS, SUCCEED_LOGIN_ATTEMPT_STATUS
        )
        login_attempt_status_service = app_manager.get_service("login_attempt_status")
        await login_attempt_status_service.create(session=session, id=FAILED_LOGIN_ATTEMPT_STATUS, enabled=True)
        await login_attempt_status_service.create(session=session, id=SUCCEED_LOGIN_ATTEMPT_STATUS, enabled=True)

        # Roles for testing
        role_service = app_manager.get_service("role")
        role_webservice_entity = app_manager.get_entity("role_webservice")

        role_a = await role_service.create(
            session=session, id="ROLE_A", enabled=True, supervisor_only=False
        )
        rw_a = role_webservice_entity(role_id=role_a.id, webservice_id="ws_a")
        session.add(rw_a)

        role_b = await role_service.create(
            session=session, id="ROLE_B", enabled=True, supervisor_only=False
        )
        rw_b = role_webservice_entity(role_id=role_b.id, webservice_id="ws_b")
        session.add(rw_b)

        await role_service.create(
            session=session, id="SUPERVISOR_ONLY_ROLE", enabled=True, supervisor_only=True
        )

        # The webservices the roles list: a role held globally grants only those declaring ROLE.
        # ws_not_role declares another level, so a role listing it grants nothing.
        access_level_service = app_manager.get_service("access_level")
        await access_level_service.create(session=session, id=ROLE_ACCESS_LEVEL, enabled=True)
        await access_level_service.create(session=session, id="OTHER_LEVEL", enabled=True)
        await app_manager.get_service("webservice").register_webservices(
            [
                WebserviceFixturesModel(
                    id=ws_id,
                    attributes=WebserviceFixturesModel.AttributesModel(
                        public_type=None,
                        is_licenced=False,
                        enabled=True,
                        access_levels=access_levels,
                        operation_type="query",
                        ai_tool=None,
                    ),
                )
                for ws_id, access_levels in (
                    ("ws_a", [ROLE_ACCESS_LEVEL]),
                    ("ws_b", [ROLE_ACCESS_LEVEL]),
                    ("ws_not_role", ["OTHER_LEVEL"]),
                )
            ],
            "test_app",
            session,
        )

        await session.commit()

    yield app_manager
    await app_manager.database.close()
