# Keycloak setup for the gateway (henkia_sso side)

This is the configuration to apply in the `henkia_sso` repo's Keycloak (realm
`henkia`) so the gateway can validate Henkia SSO tokens and the edge proxy can log
operators in. Register it the way that repo registers apps: declare it in
`keycloak/tofu/apps.tf` (`declared_apps`) and let `keycloak-config` apply it with
OpenTofu (ADR 0015 of henkia_sso). The values below describe what that client and
its mappers must contain.

## Client

- Client id: `henkia-gatellm`
- Access type: confidential (the edge proxy does the authorization-code + PKCE flow)
- Standard flow enabled, with the edge proxy callback as a valid redirect URI:
  - local: `http://localhost:4180/oauth2/callback`
  - prod:  `https://gateway.henkia.com/oauth2/callback`
- The gateway backend itself validates tokens only for the JWT API path, so there it
  needs no client secret, just the realm JWKS.
- For the native interactive dashboard login the gateway runs the code exchange itself,
  so it also needs the client secret (`HENKIA_SSO_CLIENT_SECRET`) and one more redirect
  URI, `<HENKIA_SSO_PUBLIC_URL>/henkia/sso/callback`.

In `apps.tf` terms this is the same shape as the other apps: a public URL
(`OS_PUBLIC_URL` = the edge proxy URL), a backchannel URL, and an OIDC client
secret (`OS_OIDC_CLIENT_SECRET`) that the edge proxy also carries in its env. If the
two secrets differ, the code exchange fails.

## Permission groups

Follow the henkia_sso model: permissions are groups, never direct role
assignments (ADR 0010). Create under the client:

- `/henkia-gatellm/admin`    -> full gateway administrator
- `/henkia-gatellm/operator` -> create and use keys
- `/henkia-gatellm/viewer`   -> read-only

## Roles and claim mappers

The gateway reads two things from the access token: an admin scope, and a role
claim for non-admins. Configure these client roles on `henkia-gatellm` and assign
them to the groups:

| Group                      | Client role           | Becomes in the gateway     |
| -------------------------- | --------------------- | -------------------------- |
| `/henkia-gatellm/admin`    | `litellm_proxy_admin` | proxy_admin                |
| `/henkia-gatellm/operator` | `internal_user`       | internal_user              |
| `/henkia-gatellm/viewer`   | `internal_user_viewer`| internal_user_viewer (RO)  |

Protocol mappers on the client:

1. Audience mapper: add `henkia-gatellm` to `aud` (the gateway validates audience).
2. Client scope `litellm_proxy_admin` assigned to the `/henkia-gatellm/admin` group,
   so admin tokens carry it in the `scope` claim. This satisfies the gateway's
   `admin_jwt_scope: litellm_proxy_admin`.
3. User Client Role mapper -> token claim `litellm_role` (multivalued), emitting
   the client roles above. This satisfies the gateway's
   `user_roles_jwt_field: litellm_role`, mapping operator/viewer.
4. Optional: a mapper that emits `litellm_teams` (list of team ids) if you scope
   users to gateway teams.
5. For the native interactive login only: a Group Membership mapper -> token claim
   `roles` (full group path on), so the id token carries `/henkia-gatellm/admin` and
   the like. The native login reads the `roles` claim and matches each value by its
   last path segment against admin, operator, and viewer. The `litellm_role` claim
   above is for the JWT API path and is not read by the native login.

The exact claim the gateway reads (`scope` vs `roles` vs a custom claim) is
confirmed against a real token during the live test in ../README.md, by decoding a
token minted for a test user in each group. Adjust the mapper or the gateway field
names in ../gateway/henkia-sso.config.yaml to match what the token actually carries.
