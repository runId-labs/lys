# Attribute of request.state naming the authenticated caller of a request that no user is
# connected on, set by the middleware that authenticated it. The rate limit counts that
# caller's requests in a bucket of its own, at the per-user limit, instead of the anonymous
# bucket of its IP. The value must be unique across caller kinds: prefix it with the kind
# ("<kind>:<id>").
RATE_LIMIT_SUBJECT_STATE_KEY = "rate_limit_subject"
