"""The three routes Henkia SSO mounts on the gateway: ``/login``, ``/callback`` and ``/logout``.

``/login`` starts the Authorization Code + PKCE flow and redirects to the company's branded Keycloak
login. ``/callback`` validates the returned id token once, maps the SSO role, provisions the gateway
user and mints the ``token`` session cookie the dashboard reads, then redirects to the UI. ``/logout``
clears that cookie. The OIDC completion is modelled as a value (authenticated, refused or provider
unavailable) so the callback can map each outcome to the right redirect without exceptions for
control flow. The exchange mirrors the sso-kit's own, including the RFC 9207 issuer check.
"""

import hmac
import time
from dataclasses import dataclass
from typing import Final
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from henkia_sso_kit import OidcClient, ProviderUnavailable, SignInRejected, TokenRejected, User
from henkia_sso_kit.errors import PendingSignInRejected
from henkia_sso_kit.flow import PENDING_MAX_AGE_SECONDS, PendingCookieCodec, PendingSignIn, pkce_challenge

from litellm._logging import verbose_proxy_logger
from litellm.henkia.auth.provisioning import provision_sso_login
from litellm.henkia.auth.roles import resolve_litellm_role
from litellm.henkia.auth.settings import HENKIA_SSO_DASHBOARD_PATH, HenkiaSsoSettings
from litellm.proxy.auth.login_utils import create_ui_token_object, encode_ui_session_jwt

_NO_STORE: Final = {"Cache-Control": "no-store"}
_UI_SESSION_COOKIE: Final = "token"


@dataclass(frozen=True, slots=True)
class _Authenticated:
    user: User
    return_to: str


@dataclass(frozen=True, slots=True)
class _Refused:
    reason: str


@dataclass(frozen=True, slots=True)
class _Unavailable:
    reason: str


_Outcome = _Authenticated | _Refused | _Unavailable


def _same(received: str, expected: str) -> bool:
    return hmac.compare_digest(received.encode(), expected.encode())


class _HenkiaSsoRoutes:
    """Holds the OIDC client and pending-cookie codec, and serves the three login routes."""

    def __init__(self, settings: HenkiaSsoSettings, http: httpx.AsyncClient) -> None:
        self._settings: Final = settings
        self._kit: Final = settings.kit
        self._oidc: Final = OidcClient(settings.kit, http, lambda: int(time.time()))
        self._pending: Final = PendingCookieCodec(settings.kit.key_bytes)

    def _error_redirect(self, reason: str, *, clear_pending: bool = False) -> RedirectResponse:
        url: Final = f"{self._kit.public_url}{HENKIA_SSO_DASHBOARD_PATH}?sso_error={quote(reason)}"
        response: Final = RedirectResponse(url, status_code=302, headers=_NO_STORE)
        if clear_pending:
            response.delete_cookie(self._kit.pending_cookie_name, path="/")
        return response

    async def _authenticate(self, request: Request, code: str | None, state: str | None, error: str | None) -> _Outcome:
        if error is not None:
            return _Refused("provider-error")
        try:
            pending = self._pending.open(request.cookies.get(self._kit.pending_cookie_name), int(time.time()))
        except PendingSignInRejected as rejected:
            return _Refused(f"pending-{rejected}")
        if not code or not state or not _same(state, pending.state):
            return _Refused("state")
        try:
            metadata = await self._oidc.metadata()
            received_iss = request.query_params.get("iss")
            if (metadata.iss_parameter_supported or received_iss is not None) and received_iss != self._kit.issuer:
                return _Refused("iss")
            id_token = await self._oidc.exchange_code(code=code, code_verifier=pending.verifier)
            user = await self._oidc.validate_id_token(id_token, pending.nonce)
        except SignInRejected:
            return _Refused("token-endpoint-refused")
        except TokenRejected as rejected:
            return _Refused(f"id-token-{rejected.reason}")
        except ProviderUnavailable as unavailable:
            return _Unavailable(type(unavailable).__name__)
        return _Authenticated(user=user, return_to=pending.return_to)

    async def _complete(self, authenticated: _Authenticated) -> Response:
        from litellm.proxy.proxy_server import general_settings, master_key, premium_user

        user: Final = authenticated.user
        role: Final = resolve_litellm_role(user.roles)
        if role is None:
            verbose_proxy_logger.warning("Henkia SSO user %s carries no mapped role", user.subject)
            return self._error_redirect("forbidden", clear_pending=True)
        if master_key is None:
            verbose_proxy_logger.error("Henkia SSO login needs a configured master key")
            return self._error_redirect("server_misconfigured", clear_pending=True)
        login_result: Final = await provision_sso_login(user, role, self._settings.default_team_id)
        token_object: Final = create_ui_token_object(login_result, dict(general_settings), bool(premium_user))
        jwt_token: Final = encode_ui_session_jwt(token_object, master_key)
        response: Final = RedirectResponse(
            f"{self._kit.public_url}{authenticated.return_to}", status_code=303, headers=_NO_STORE
        )
        # The dashboard reads this cookie via document.cookie to set its Authorization header, so it
        # cannot be HttpOnly; this matches the gateway's own set_session_token_cookie for every path.
        response.set_cookie(
            key=_UI_SESSION_COOKIE,
            value=jwt_token,
            secure=self._kit.secure_cookies,
            httponly=False,
            samesite="lax",
        )
        response.delete_cookie(self._kit.pending_cookie_name, path="/")
        return response

    async def login(self, return_to: str | None = None) -> Response:
        pending: Final = PendingSignIn.start(return_to, int(time.time()))
        try:
            url: Final = await self._oidc.authorization_url(
                state=pending.state, nonce=pending.nonce, code_challenge=pkce_challenge(pending.verifier)
            )
        except ProviderUnavailable:
            verbose_proxy_logger.warning("Henkia SSO provider unavailable at login")
            return self._error_redirect("sign_in_unavailable")
        response: Final = RedirectResponse(url, status_code=302, headers=_NO_STORE)
        response.set_cookie(
            key=self._kit.pending_cookie_name,
            value=self._pending.seal(pending),
            max_age=PENDING_MAX_AGE_SECONDS,
            path="/",
            secure=self._kit.secure_cookies,
            httponly=True,
            samesite="lax",
        )
        return response

    async def callback(
        self, request: Request, code: str | None = None, state: str | None = None, error: str | None = None
    ) -> Response:
        outcome: Final = await self._authenticate(request, code, state, error)
        match outcome:
            case _Unavailable(reason=reason):
                verbose_proxy_logger.warning("Henkia SSO callback: provider unavailable (%s)", reason)
                return self._error_redirect("sign_in_unavailable", clear_pending=True)
            case _Refused(reason=reason):
                verbose_proxy_logger.warning("Henkia SSO callback refused: %s", reason)
                return self._error_redirect("sign_in_failed", clear_pending=True)
            case _Authenticated():
                return await self._complete(outcome)

    def logout(self) -> Response:
        from litellm.proxy.utils import get_server_root_path

        response: Final = JSONResponse(
            {"logout_url": f"{self._kit.public_url}{self._kit.post_logout_path}"}, headers=_NO_STORE
        )
        response.delete_cookie(_UI_SESSION_COOKIE)
        response.delete_cookie(_UI_SESSION_COOKIE, path=f"{get_server_root_path().rstrip('/')}/ui")
        return response


def build_henkia_sso_router(settings: HenkiaSsoSettings, *, http: httpx.AsyncClient | None = None) -> APIRouter:
    routes: Final = _HenkiaSsoRoutes(settings, http or httpx.AsyncClient(timeout=10.0, follow_redirects=False))
    router: Final = APIRouter(prefix=settings.kit.routes_prefix, tags=["henkia-sso"], include_in_schema=False)
    router.add_api_route("/login", routes.login, methods=["GET"])
    router.add_api_route("/callback", routes.callback, methods=["GET"])
    router.add_api_route("/logout", routes.logout, methods=["POST"])
    return router
