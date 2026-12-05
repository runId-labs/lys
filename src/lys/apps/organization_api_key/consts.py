ORGANIZATION_API_KEY_PLUGIN_KEY = "organization_api_key"

# Access level a webservice declares to be callable with an API key. A key reaches a
# webservice only when one of its roles grants it AND the webservice declares this level:
# a role shared with users opens to keys only what was meant for programs.
ORGANIZATION_API_KEY_ACCESS_LEVEL = "ORGANIZATION_API_KEY"

# Request state attribute holding the key a request authenticated with (OrganizationApiKeyCaller).
ORGANIZATION_API_KEY_CALLER_STATE_KEY = "organization_api_key_caller"

# Request state attribute: True when the request presented an API key that resolves to no
# valid key (unknown, revoked, expired, deleted client).
ORGANIZATION_API_KEY_REFUSED_STATE_KEY = "organization_api_key_refused"

# Plugin config key: the text every secret starts with. It tells an API key from a session
# token in the Authorization header, and lets secret scanners recognise a leaked key.
ORGANIZATION_API_KEY_SECRET_PREFIX_KEY = "secret_prefix"
DEFAULT_ORGANIZATION_API_KEY_SECRET_PREFIX = "lys_"

# Plugin config key: whether a role may be held by users and API keys alike. Off by default:
# a role flagged api_key_assignable is an API role, refused to users, and the other roles are
# refused to keys, so changing a role never changes what both populations may do at once.
ORGANIZATION_API_KEY_SHARED_ROLES_KEY = "shared_roles"
DEFAULT_ORGANIZATION_API_KEY_SHARED_ROLES = False

# Random bytes drawn for a secret, before URL-safe encoding (43 characters).
ORGANIZATION_API_KEY_SECRET_BYTES = 32

# Longest name a key may be given: what the key is for, shown and searched in its list.
ORGANIZATION_API_KEY_NAME_MAX_LENGTH = 100

# Number of trailing secret characters kept in the hint shown to recognise a key.
ORGANIZATION_API_KEY_HINT_TAIL_LENGTH = 4

# Separator between the prefix and the tail in the hint.
ORGANIZATION_API_KEY_HINT_SEPARATOR = "…"

# Length of the hint column: bounds the secret prefix (prefix + separator + tail).
ORGANIZATION_API_KEY_HINT_MAX_LENGTH = 32

# last_used_at is written at most once per window, not on every call.
ORGANIZATION_API_KEY_LAST_USED_WINDOW_SECONDS = 60

# Organization role managing the client's API keys: lists, creates, renames and revokes them.
ORGANIZATION_API_KEY_ADMIN_ROLE = "ORGANIZATION_API_KEY_ADMIN_ROLE"
