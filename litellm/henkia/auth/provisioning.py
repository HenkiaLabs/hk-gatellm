"""Provisions the LiteLLM user behind a Henkia SSO identity and mints its UI-session key.

Uses only the OSS management primitives the username/password login already uses. The flow matches
the gateway's own ``/login``: find or create the user keyed by the stable Keycloak subject, keep the
role in step with what SSO says (Keycloak is authoritative), then generate a short-lived virtual key
scoped to the UI session. New users are created inside ``free_sso_user_creation`` exactly as the OSS
SSO path does, so the seat gate behaves identically. It never calls the enterprise-gated ``/sso/*``.
"""

from typing import Final

from henkia_sso_kit import User

from litellm.proxy.auth.login_utils import LoginResult
from litellm.types.proxy.auth.user_roles import LitellmUserRoles


async def provision_sso_login(user: User, role: LitellmUserRoles, default_team_id: str | None) -> LoginResult:
    """Find or create the user for ``user.subject``, refresh its role, and mint its UI-session key."""
    import litellm
    from litellm.constants import LITELLM_UI_SESSION_DURATION
    from litellm.proxy._types import ProxyErrorTypes, ProxyException, UpdateUserRequest, UserAPIKeyAuth
    from litellm.proxy.management_endpoints.internal_user_endpoints import new_user, user_update
    from litellm.proxy.management_endpoints.key_management_endpoints import generate_key_helper_fn
    from litellm.proxy.proxy_server import premium_user, prisma_client
    from litellm.repositories.user_repository import UserRepository, free_sso_user_creation
    from litellm.types.proxy.management_endpoints.user_requests import NewUserRequest

    if prisma_client is None:
        raise ProxyException(
            message="No database connected. Set DATABASE_URL in .env to use Henkia SSO login.",
            type=ProxyErrorTypes.auth_error,
            param="DATABASE_URL",
            code=500,
        )

    admin: Final = UserAPIKeyAuth(user_role=LitellmUserRoles.PROXY_ADMIN)
    existing: Final = await UserRepository(prisma_client).find_by_id(user.subject)
    if existing is None:
        with free_sso_user_creation(user.subject, enabled=premium_user is not True):
            await new_user(
                data=NewUserRequest(
                    user_id=user.subject,
                    user_email=user.email,
                    user_alias=user.name,
                    user_role=role,
                    sso_user_id=user.subject,
                    teams=[default_team_id] if default_team_id is not None else None,
                    auto_create_key=False,
                ),
                user_api_key_dict=admin,
            )
    else:
        await user_update(
            data=UpdateUserRequest(user_id=user.subject, user_role=role, user_email=user.email),
            user_api_key_dict=admin,
        )

    key_response: Final = await generate_key_helper_fn(
        request_type="key",
        user_role=role,
        duration=LITELLM_UI_SESSION_DURATION,
        key_max_budget=litellm.max_ui_session_budget,
        spend=0,
        user_id=user.subject,
        team_id="litellm-dashboard",
    )
    return LoginResult(
        user_id=user.subject,
        key=key_response["token"],
        user_email=user.email,
        user_role=str(role),
        login_method="sso",
    )
