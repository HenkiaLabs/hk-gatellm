# Henkia SSO integration for the gateway

Integrates the gateway with Henkia SSO (Keycloak, realm `henkia`) using only
MIT/OSS features. It does not use, unlock, or modify LiteLLM's enterprise-gated
`/sso/*` UI login. Two independent paths share one trust mechanism (the realm's
tokens, verified against its JWKS):

- **Dashboard login** (human operators in a browser): the native Henkia SSO login
  built into the gateway. The dashboard sends the operator to `/henkia/sso/login`,
  which runs the OIDC Authorization Code + PKCE flow and redirects to the company's
  branded Keycloak login. On return the gateway validates the id token once, maps
  the SSO role, provisions the gateway user, and mints its own UI-session cookie,
  the same credential every other login path uses. This mirrors henkia_rag: validate
  SSO once, then use the gateway's own credential per request.
- **API / governed access** (apps, services, tokened users): the gateway validates
  Henkia SSO access tokens natively with OSS JWT auth (`enable_jwt_auth`), against
  the realm JWKS, and maps Keycloak groups to gateway roles.

```
browser ─▶ /henkia/sso/login ─▶ Keycloak branded login ─▶ /henkia/sso/callback ─┐
                                                      (validate id token once,  │
                                                       provision user, mint the │
                                                       token cookie) ───────────┴─▶ dashboard

apps/services ───── Bearer Keycloak access token ─────▶ gateway JWT auth (JWKS verify + group→role)
```

The interactive login is the primary dashboard path. The edge proxy under `edge/`
(oauth2-proxy forwarding a Bearer token upstream) is an alternative for deployments
that prefer to terminate auth at the edge, and is not needed when the native login
is used.

## Role mapping

The native login reads the id token's `roles` claim (a list). Each value is matched
by its last path segment against a fixed whitelist, and the highest privilege wins:

| Henkia SSO role (any path) | Gateway role           |
| -------------------------- | ---------------------- |
| `admin`                    | `proxy_admin`          |
| `operator`                 | `internal_user`        |
| `viewer`                   | `internal_user_viewer` |

A login carrying none of these roles is refused and no account is provisioned. New
users join `HENKIA_SSO_DEFAULT_TEAM_ID` when it is set. The JWT API path maps the
same three names; see `keycloak/henkia-gatellm-client.md` for the mapper that emits
a flat `roles` claim from the operator's groups or client roles.

## Files

- `gateway/henkia-sso.env.example` - all `HENKIA_SSO_*` variables, for both paths.
- `gateway/henkia-sso.config.yaml` - merge into the proxy config for the JWT API path
  (`general_settings`). The native login needs no config file, only the env below.
- `keycloak/henkia-gatellm-client.md` - the Keycloak client, groups, roles, and claim
  mappers to declare on the henkia_sso side (`keycloak/tofu/apps.tf`). The native login
  needs a confidential client with the redirect URI `<PUBLIC_URL>/henkia/sso/callback`
  and a mapper that emits the `roles` claim.
- `edge/oauth2-proxy.cfg`, `edge/docker-compose.henkia-sso.yml` - the optional edge.
- `test/mint_test_jwt.py` - mint Henkia-shaped JWTs against a local JWKS to test the
  JWT API path without the real Keycloak.

The native login code lives under `litellm/henkia/auth/` (settings, role mapping,
user provisioning, the router, and the startup mount). It depends on the private
`henkia_sso_kit` package, installed out of band (see Setup), not from the base lock.

## Setup (native dashboard login)

1. On the henkia_sso side, declare the `henkia-gatellm` confidential client with the
   redirect URI `<PUBLIC_URL>/henkia/sso/callback`, the groups, and a mapper that emits
   a `roles` claim (see `keycloak/henkia-gatellm-client.md`). Apply it.
2. Install the SSO kit into the gateway environment, pinned to a specific commit (it is
   a private package, not on PyPI, and is kept out of the base lock so a stock build never
   needs the private repo):
   ```bash
   uv pip install "git+https://github.com/HenkiaLabs/henkia_sso@e4d1d10ec6aee5744883629deb6ec20556d20090#subdirectory=packages/sso-python"
   ```
   The mount is a no-op when the kit is absent, so this step is only needed where the
   native login is enabled.
3. Set the `HENKIA_SSO_*` env from `gateway/henkia-sso.env.example` (at least ISSUER,
   CLIENT_ID, CLIENT_SECRET, PUBLIC_URL, COOKIE_KEY). The router mounts automatically at
   startup when these are present.
4. Build the dashboard with `NEXT_PUBLIC_HENKIA_SSO_LOGIN_PATH=/henkia/sso/login` so the
   login page sends operators to the company SSO.

## Live test

Not run in the authoring checkout: the gateway needs a Rust native build that does
not compile there, and the real Keycloak needs the company VPN. Run it where the
gateway builds and Keycloak is reachable. What ran in the authoring environment: the
Python role-mapping and settings logic, and the dashboard's redirect/error logic, as
unit tests (`tests/unit/henkia/auth/`, `src/app/login/henkiaSso.test.ts`).

### Native dashboard login, end to end

With the henkia_sso stack up (Keycloak reachable) and the `henkia-gatellm` client
applied:

```bash
export HENKIA_SSO_ISSUER=https://sso.henkia.com/realms/henkia
export HENKIA_SSO_CLIENT_ID=henkia-gatellm
export HENKIA_SSO_CLIENT_SECRET=...        # from the Keycloak client, via your secrets store
export HENKIA_SSO_PUBLIC_URL=https://gate.henkia.com
export HENKIA_SSO_COOKIE_KEY=$(openssl rand -base64 32)   # 32 bytes, for the pending cookie
export HENKIA_SSO_DEFAULT_TEAM_ID=henkia-default
# start the gateway (with LITELLM_MASTER_KEY and DATABASE_URL set), then:
```

1. Open the dashboard. Confirm it redirects to the company's branded Keycloak login
   (not the LiteLLM username/password form).
2. Sign in as a user in `/henkia-gatellm/admin`. Confirm you land in the gateway UI as
   an admin, and that a user row and a UI-session key were provisioned for your subject.
3. Repeat for `operator` (internal_user) and `viewer` (internal_user_viewer) and confirm
   the UI permissions match.
4. Sign in as a user with no mapped role. Confirm the login is refused and the dashboard
   shows the `sso_error` message rather than looping back to Keycloak.
5. Reload the dashboard with a live session. Confirm it does not bounce through Keycloak
   again (the `token` cookie is the session).

Record the observed role for each case and the provisioned user/key in the integration
notes.

### JWT API path in isolation (no real Keycloak)

Proves JWKS verification, audience, and the admin/operator/viewer mapping for the API
path.

```bash
cd litellm/henkia/sso/test
pip install pyjwt cryptography
python mint_test_jwt.py genkey
python -m http.server 9400 &          # serves jwks.json

export HENKIA_SSO_ISSUER=http://localhost:9400
export HENKIA_SSO_JWKS_URL=http://localhost:9400/jwks.json
export HENKIA_SSO_AUDIENCE=henkia-gatellm
export HENKIA_SSO_DEFAULT_TEAM_ID=henkia-default
python litellm/proxy/proxy_cli.py --config <your config + henkia-sso.config.yaml> --detailed_debug

for role in admin operator viewer; do
  TOKEN=$(python litellm/henkia/sso/test/mint_test_jwt.py token --role $role)
  echo "== $role =="
  curl -s http://localhost:4000/user/info -H "Authorization: Bearer $TOKEN" | head
done
```

Expect: admin resolves to proxy_admin, operator to internal_user, viewer to
internal_user_viewer.
