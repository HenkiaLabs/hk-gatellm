# Henkia SSO integration for the gateway

Integrates the gateway with Henkia SSO (Keycloak, realm `henkia`) using only
MIT/OSS features. It does not use, unlock, or modify LiteLLM's enterprise-gated
`/sso/*` UI login. Two paths, one trust mechanism:

- **API / governed access** (apps, services, tokened users): the gateway validates
  Henkia SSO access tokens natively with OSS JWT auth (`enable_jwt_auth`), against
  the realm JWKS, and maps Keycloak groups to gateway roles.
- **Dashboard login** (human operators in a browser): Henkia SSO sits in front as
  an edge proxy (oauth2-proxy). After login it forwards the Keycloak token upstream
  as `Authorization: Bearer`, which the gateway validates with the same JWT auth.

```
browser ──▶ oauth2-proxy (Henkia SSO / Keycloak login) ──▶ gateway ─┐
apps/services ──────── Bearer Keycloak access token ──────▶ gateway ─┴─▶ JWT auth
                                                                          (JWKS verify
                                                                           + group→role)
```

## Role mapping

| Henkia SSO group           | Gateway role         |
| -------------------------- | -------------------- |
| `/henkia-gatellm/admin`    | proxy_admin          |
| `/henkia-gatellm/operator` | internal_user        |
| `/henkia-gatellm/viewer`   | internal_user_viewer |

Users in no group fall back to the default team (`HENKIA_SSO_DEFAULT_TEAM_ID`).

## Files

- `gateway/henkia-sso.config.yaml` - merge into the proxy config (`general_settings`).
- `gateway/henkia-sso.env.example` - issuer, JWKS, audience, default team.
- `keycloak/henkia-gatellm-client.md` - the Keycloak client, groups, roles, and
  claim mappers to declare on the henkia_sso side (`keycloak/tofu/apps.tf`).
- `edge/oauth2-proxy.cfg`, `edge/docker-compose.henkia-sso.yml` - the dashboard edge.
- `test/mint_test_jwt.py` - mint Henkia-shaped JWTs against a local JWKS to test the
  gateway side without the real Keycloak.

## Setup

1. On the henkia_sso side, declare the `henkia-gatellm` client, groups, and mappers
   (see `keycloak/henkia-gatellm-client.md`) and apply them.
2. On the gateway, set the env from `gateway/henkia-sso.env.example` and load
   `gateway/henkia-sso.config.yaml` into your proxy config.
3. For the dashboard, run the edge proxy (`edge/docker-compose.henkia-sso.yml`) in
   front of the gateway and give it the client secret and cookie secret.

## Live test

Not run in this checkout: the gateway needs a Rust native build that does not
compile in the authoring environment, and the real Keycloak needs the company VPN.
Run it where the gateway builds and Keycloak is reachable.

### A. Gateway side in isolation (no real Keycloak)

Proves JWKS verification, audience, and the admin/operator/viewer mapping.

```bash
cd litellm/henkia/sso/test
pip install pyjwt cryptography
python mint_test_jwt.py genkey
python -m http.server 9400 &          # serves jwks.json

# point the gateway at the local issuer/JWKS, then start it
export HENKIA_SSO_ISSUER=http://localhost:9400
export HENKIA_SSO_JWKS_URL=http://localhost:9400/jwks.json
export HENKIA_SSO_AUDIENCE=henkia-gatellm
export HENKIA_SSO_DEFAULT_TEAM_ID=henkia-default
python litellm/proxy/proxy_cli.py --config <your config + henkia-sso.config.yaml> --detailed_debug

# in another shell, call the gateway as each role and confirm the mapping
for role in admin operator viewer; do
  TOKEN=$(python litellm/henkia/sso/test/mint_test_jwt.py token --role $role)
  echo "== $role =="
  curl -s http://localhost:4000/user/info -H "Authorization: Bearer $TOKEN" | head
done
```

Expect: admin resolves to proxy_admin (full access), operator to internal_user,
viewer to internal_user_viewer (read-only). Decode a token's middle segment to see
the exact claims the gateway reads, and adjust the field names in
`gateway/henkia-sso.config.yaml` if your Keycloak emits them under different names.

### B. End to end with Henkia SSO

With the henkia_sso stack up (`make up`, Keycloak at `http://localhost:8700`) and
the `henkia-gatellm` client applied:

```bash
export HENKIA_SSO_ISSUER=http://localhost:8700/realms/henkia
export HENKIA_SSO_JWKS_URL=$HENKIA_SSO_ISSUER/protocol/openid-connect/certs
export HENKIA_SSO_AUDIENCE=henkia-gatellm
# start the gateway with henkia-sso.config.yaml, then:
# 1. API: get a token for a lab user in /henkia-gatellm/operator and call the
#    gateway with it as Bearer; confirm the role.
# 2. Dashboard: run the edge proxy, open its URL, log in via Henkia SSO, and
#    confirm you land in the gateway UI with the mapped role.
```

Record the token claims and the gateway responses in the integration notes.
