# Permissions (back) — chain, levels, row filtering

Stateless and claim-based: authorization decisions read the JWT (and the
webservice registry), never the database. Read before touching `access_levels`
or a tenant entity.

## The chain (settings.py order matters)

```
InternalServicePermission   → service-to-service (Authorization: Service <token>)
AnonymousPermission         → no JWT: grants only is_public webservices
JWTPermission               → JWT claims: super user / webservices claim
OrganizationPermission      → organizations claim → tenant row filtering
OrganizationApiKeyPermission → (organization_api_key app) key → its client's rows; declared last
```

Each permission returns one of:

| Result | Meaning |
|--------|---------|
| `(True, None)` | granted — chain stops |
| `(False, error)` | denied — chain stops |
| `(None, None)` | no opinion — next |
| `({keys}, None)` | conditional — dicts merge, chain continues (row filtering) |

## Access levels (on the webservice decorator)

| Level | Constant (from) | Grants |
|-------|-----------------|--------|
| Owner | `OWNER_ACCESS_LEVEL` (`lys.core.consts.webservices`) | own rows only — with `licensing`, a licensed webservice requires a license too |
| Role | `ROLE_ACCESS_LEVEL` (`lys.apps.user_role.consts`) | webservice in the list of a role the user holds globally |
| Organization | `ORGANIZATION_ROLE_ACCESS_LEVEL` (`lys.apps.organization.consts`) | webservice in the list of a role the user holds in a client — rows of that client; every webservice declaring it for a client's owner |
| Internal | `INTERNAL_SERVICE_ACCESS_LEVEL` (`lys.core.consts.webservices`) | service-to-service caller |
| Organization API key | `ORGANIZATION_API_KEY_ACCESS_LEVEL` (`lys.apps.organization_api_key.consts`) | webservice in the list of a role of the key — rows of the key's client |

**A role opens only what the webservice declares.** A role lists webservices, but it
grants one only through the level it is held at: held globally, the webservices
declaring ROLE; held in a client, those declaring ORGANIZATION_ROLE; carried by an API
key, those declaring ORGANIZATION_API_KEY. A webservice listed by a role without that level is not
granted there (`Webservice.declares_access_level`, the one SQL condition shared by the
claim builders and the accessible-webservice listings). So `access_levels=[ORGANIZATION_API_KEY_ACCESS_LEVEL]` alone is callable by
keys only, whatever the roles list, and ROLE alone is never reached by a client member.

Combined with OR: `access_levels=[ROLE_ACCESS_LEVEL, ORGANIZATION_ROLE_ACCESS_LEVEL]`.
Every connected user carries the owner key on a webservice declaring OWNER, so on
`[OWNER_ACCESS_LEVEL, ORGANIZATION_ROLE_ACCESS_LEVEL]` the access_type holds both
keys: a row is granted when the user owns it **or** it belongs to one of their
organizations — on the query filters and in `check_permission` alike.

OWNER and licensing: OWNER is open to every connected user, so on a licensed
webservice (`is_licenced=True`) the `licensing` app opens it only to licensed
users (in `subscription_user`, or owner of a client with a subscription): the
`"owner"` claim is dropped from the JWT and `accessible_webservices` /
`get_user_access_levels` leave OWNER out. Another app narrows the OWNER path by
overriding the pair `_owner_access_condition` (SQL) / `_can_access_as_owner`
(Python) on its webservice service — the two must agree.

## JWT claims (shape your rules reason about)

```json
{
  "sub": "user-uuid", "is_super_user": false,
  "webservices": {"product": "owner", "all_products": "full"},
  "organizations": {"client-uuid": {"level": "client", "webservices": ["all_products"]}}
}
```

`"full"` = unconditional; `"owner"` = own rows (OWNER_ACCESS_KEY in access_type).

The client a request acts for (an AI assistant's tools, a quota) is resolved by
`lys.apps.organization.utils.resolve_current_client(connected_user, requested_client_id)`:
a member of organisations gets the requested one when it is theirs, else their
only one, else `None`; a user with none (super user, platform role) gets the
requested `ClientNode` GlobalID. It resolves, it does not authorise: the
webservice's own access check still decides. Pass `claims_only=True` for a value
the client must not choose (the client a quota is counted on).

## Organization API keys (`lys.apps.organization_api_key`)

A client's programs call webservices with `Authorization: Bearer <prefix><secret>` (prefix
`lys_` by default, `configure_plugin("organization_api_key", secret_prefix=…)`). A key
belongs to one client, carries roles flagged `api_key_assignable` (never supervisor-only),
may expire, and is revoked, never deleted. Its name (what it is for) is required and is the
only attribute that changes (`renameOrganizationApiKey`): its roles, expiry and secret never do.

- `OrganizationApiKeyAuthMiddleware` resolves the key on every request (revocation and role changes
  apply to the next call), only when no user is connected — a user always wins. Declare
  it after `RateLimitMiddleware` and before `UserAuthMiddleware`: it reads the connected
  user, and the rate limit counts the key in its own bucket (`rate_limit_subject`, at the
  per-user limit). A key that resolves to nothing is flagged, never raised there, so the
  attempt still goes through the rate limit.
- `OrganizationApiKeyPermission` grants a webservice declaring ORGANIZATION_API_KEY that a role of the key lists,
  and a licensed one only if the client has a subscription (no seat: a key holds none).
  It returns a client member's access type, `{"organization_role": {"client": [id]}}`, so
  rows are filtered by `OrganizationPermission` and objects by `check_permission`, as for
  a member — the boot refuses a chain without `OrganizationPermission`. A refused key
  answers `INVALID_ORGANIZATION_API_KEY` on every non-public webservice (a public one is
  granted as to an anonymous caller): declare the permission last so that message is the one returned.
- A webservice open to keys must not read `connected_user["sub"]` unguarded: there is no
  connected user.
- **Roles are separate by default.** A role flagged `api_key_assignable` is an API role:
  giving it to a user — globally or in a client — is refused (`ORGANIZATION_API_KEY_ROLE_NOT_FOR_USERS`),
  and the other roles are refused to keys (`ORGANIZATION_API_KEY_ROLE_NOT_ASSIGNABLE`). The check is the
  `RoleService.validate_user_roles` hook, called by every path giving roles to a user; an app
  restricting who may hold a role overrides it. A project sharing roles between users and
  keys opts in with `configure_plugin("organization_api_key", shared_roles=True)`.
- `all_roles(api_key_assignable=…)` lists the API roles (`true`) or the user roles
  (`false`); the flag itself is not on `RoleNode`.

## Row-level filtering — how it reaches the query

- `lys_connection` / `lys_getter` pass the merged access_type dict to
  `add_statement_access_constraints()` of each permission → WHERE conditions
  (owner: `owner_id == user_id`; org: `client_id IN (…)`).
- Instance operations (`lys_edition`, `lys_delete`, instance `lys_getter`)
  call the entity's `check_permission(user_id, access_type)` after fetch.
- **The entity provides the columns**: `accessing_users()`,
  `accessing_organizations()`, `user_accessing_filters()`,
  `organization_accessing_filters()` — see `entity.md` R4.

## RULES

- **R1 — Declarative, never imperative.** Access = decorator flags + chain +
  entity filter methods. An `if` on a role inside a webservice is a bug.
- **R2 — Tenant guard is a startup error**: an entity with `client_id` (or any
  `DEFAULT_TENANT_COLUMNS` column) that doesn't implement
  `organization_accessing_filters()` crashes the boot — that guard is the
  point; never bypass it, implement the filter. Extra tenant columns →
  subclass `OrganizationPermission` with a wider set and register the subclass
  in settings.
- **R3 — is_public surfaces are rare and deliberate** (login, activate…).
  Everything else requires the chain.
- **R4 — Custom permission**: implement `PermissionInterface`
  (`lys.core.interfaces.permissions`) —
  `check_webservice_permission(webservice_id, context)` +
  `add_statement_access_constraints(access_type, entity_class, stmt, or_where,
  context)` — and add it to the settings chain (after the built-ins unless it
  must pre-empt them).
- **R5 — Service-to-service**: generate short-lived tokens with
  `ServiceAuthUtils(secret_key=settings.secret_key).generate_token(service_name=…,
  expiration_minutes=1)` and call with `Authorization: Service <token>`;
  the callee sets `info.context.service_caller`. Reserve for genuine
  service-to-service calls — the api↔worker share the database and don't need it.
