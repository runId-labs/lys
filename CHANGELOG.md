# Changelog

All notable changes to this project will be documented in this file.

Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versioning follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.71.0] - 2026-12-05

### Added
- `organization_api_key` app: a client's programs call webservices with
  `Authorization: Bearer <prefix><secret>`. A key belongs to one client, carries roles flagged
  `api_key_assignable`, may expire, and is revoked, never deleted; only its name changes. The
  secret is shown once and stored as its SHA-256 digest. Webservices
  `all_organization_api_keys`, `create_organization_api_key`, `rename_organization_api_key`,
  `revoke_organization_api_key`; role `ORGANIZATION_API_KEY_ADMIN_ROLE`; access level
  `ORGANIZATION_API_KEY`; `OrganizationApiKeyAuthMiddleware`, `OrganizationApiKeyPermission`.
  Plugin options `secret_prefix` (default `lys_`) and `shared_roles` (default off: API roles
  are refused to users, user roles to keys).
- `RoleService.validate_user_roles`: hook called by every path giving roles to a user, held
  globally or in a client.
- `Webservice.declares_access_level`: SQL condition "the webservice declares this enabled access
  level", used by every claim builder and accessible-webservice listing.
- Rate limit: a caller another middleware authenticates without a connected user is counted in
  its own bucket at the per-user limit (`request.state.rate_limit_subject`).

### Changed
- **BREAKING** — JWT claims: a role held globally grants only the webservices it lists that
  declare `ROLE`; a role held in a client, only those declaring `ORGANIZATION_ROLE`. A role
  listing a webservice without that level no longer grants it, as the accessible-webservice
  listings already did.

## [0.70.1] - 2026-12-01

### Fixed
- AI streaming: a stream counts as started only once a chunk carries text, reasoning or a tool
  call (`AIService.chat_stream_with_purpose`). A provider that stalls right after its role-only
  opening chunk now goes to the endpoint's fallback instead of failing the call.

## [0.70.0] - 2026-11-30

### Added
- Organization: `utils.resolve_current_client` resolves the client a connected user acts for
  from the JWT `organizations` claim and the page's `clientId` (a `ClientNode` GlobalID, or a
  raw id among the user's own organisations); `claims_only=True` ignores the request for a
  user without organisations. `consts.CLIENT_NODE_TYPE`.

## [0.69.0] - 2026-11-29

### Added
- Whiteboard: a drafted link running through a box other than its two ends is a
  `link_crosses` issue (`scene.crossing_links`), sent back to the drafter with the other
  checks; a table and a chart count as boxes.

### Changed
- An elbow link bends where its run crosses no box (`scene._elbow`, `consts.ELBOW_BENDS`):
  its middle first, then nearer an end, then along the other axis.
- A kpi's value is written on one line: smaller in a card of a set width, never below the
  label's size. A card too narrow for its value at that size is refused
  (`WHITEBOARD_INVALID_GEOMETRY`) with the width to give.

## [0.68.0] - 2026-11-28

### Added
- Agents: `report_schema` is optional (`AgentRunResult.analysis`, `succeeded`); a report may be
  written from the readings (`report_source=AGENT_REPORT_FROM_READINGS`) and checked field by
  field (`run(report_check=...)`); `figures_check` looks every figure of the analysis up in
  the run (`utils/sourced_figures.py`); a run may be followed up by its own caller
  (`AIAgentService.continuation`, `AgentDefinition.continuation_ttl`, errors
  `AGENT_RUN_NOT_FOUND` / `AGENT_RUN_NOT_CONTINUABLE`). New `ai_agent_run` columns
  `tool_defaults` and `continued_from_id` (migration required).
- `AIAgentService.record`: a specialist that runs no agent loop is traced in `ai_agent_run`
  (`utils/tracing.py`: `traced_call`). Structured calls report their tokens
  (`AIJsonResponse.usage`, `AIProvider.chat_json_with_usage`), an agent's report call included.
- The tool calls of a round run together: every call of an agent, the GraphQL queries asked in
  a row by the chatbot (`ToolExecutor.runs_alongside`), at most `executor.max_parallel_calls`
  at once (default 8, `ToolExecutor.run_together`).
- A tool may name its audience: `generate_tool` takes a list of AI endpoint purposes, stored in
  the new `webservice.ai_tool_consumers` column (migration required) and applied by
  `AIToolService.get_accessible_tools(connected_user, consumer=...)`.
- Webservice option `tool_timeout`: seconds a call of the tool waits for the API, in place of
  `executor.timeout` (`GraphQLClient.execute(timeout=...)`).
- `advise_navigation` special tool (`utils/navigation_advice.py`), offered once the
  `navigation_advice` endpoint is configured: the page that answers a question, its filters
  and how to do it there, checked against the user's routes.
- Provenance of figures (`utils/provenance.py`): a tool states where its figures come from,
  and `calculate` warns of a step setting figures of different bases against each other.
- `lys.core.utils.spreadsheet`: detection of the tables of an .xlsx / .xlsm workbook
  (`detect_tables`, `detect_workbook_tables`, `detect_sheet_tables`), with its agent guide
  `spreadsheet.md`.
- Whiteboard: drafted drawings (`conversation/drafting.py`, `whiteboard_drafting` endpoint)
  checked in code and corrected once; components `kpi`, `callout` and `steps`; `tone` colours
  from a configurable palette (`BoardStyle`: `palette`, `corners`, `note_background`); slide
  `zone` and `slot`; link `path`, `head` and `pattern`; `references` on a line chart.

### Changed
- A free text given a width narrower than its line is a block of that width
  (`autoResize` off), its lines broken to it; rewritten or resized, it is broken again and its
  height follows.
- A labelled shape keeps `LABEL_MARGIN` around its label and grows to hold its widest word.
- A chart's figures are bounded by `MAX_CHART_VALUE` instead of `MAX_COORDINATE`.

### Fixed
- An input object passed as a tool argument declares its fields under their GraphQL names
  (camelCase), and a `@oneOf` input declares that it takes exactly one key.
- The `order_by` description of a connection lists the sort fields under their GraphQL names.
- A link running left or up is measured from its points, not from its origin and width.

## [0.67.0] - 2026-11-25

### Added
- `AIAgentService` (`ai_agent_run`): an agent works one task through tools on its own
  endpoint and returns a report validated against a Pydantic schema (`AgentDefinition`,
  `AgentRunResult`). Read only (a declared mutation raises), under the user's token
  (`AGENT_REQUIRES_USER_TOKEN`), tools limited to the declared webservices the user may
  call, caller's scope pinned over the model's ids (`tool_defaults`). Optional
  `analysis_check` opens one correction round. Each run is traced in the new
  `ai_agent_run` table, written in transactions of its own and closed whatever the end.
- `calculate` special tool (`utils/calculator.py`): exact decimal arithmetic over named
  steps, parsed against an AST whitelist and bounded; offered on every chatbot turn and
  to every agent.
- `chatbot.max_tool_iterations` plugin setting (default 10). The last model call of a turn
  is made with tool calls refused (`tool_calls_allowed=False` on `chat`, `chat_stream` and
  the providers) and an instruction to answer from what the tools returned.
- Webservice option `tool_on_request`: heavy fields left out of a tool's selection unless
  the model sets the tool's boolean flag.
- Connection tools declare `first` / `after`, select `page_info`, and read
  `DEFAULT_TOOL_PAGE_SIZE` (25) rows when `first` is left out.
- `GraphQLToolExecutor(pin_ids=True)`: pin the `*_id` page params with a user bearer too.
- `AIRateLimitError.retry_after`, read from the `Retry-After` header (Anthropic, Mistral).

### Changed
- A chat stream refused before its first chunk is retried: a rate limit with waits of 2 s
  then 8 s (or `Retry-After`, capped at 30 s), a server error, then the endpoint's
  fallback, as on a connection error or a timeout.

### Fixed
- List arguments of generated tools declare their exact GraphQL type (`[String!]`); the
  executor sent `[String]`, refused by the server.
- ID list arguments are validated as GlobalIDs, item by item.
- Mistral usage: `prompt_tokens` no longer counts the cached tokens, which were counted
  twice (compaction triggered at half its threshold). `tokens_in` of earlier Mistral
  messages keeps the former meaning.

### Removed
- **BREAKING**: the `limit` argument of every `lys_connection` field. It was applied on top
  of the Relay pagination and duplicated `first`; a client passing `limit` is now refused
  by the schema. Page with `first` / `after`.

## [0.66.0] - 2026-11-23

### Added
- `AIService.delete_batch_files` (and `_sync`): delete the input, output and error files a
  batch job in a final state leaves in the provider workspace — they hold the prompts and
  answers. Refuses a job not yet final (`ValueError`); best-effort per file (a failure is
  logged, not raised); returns the number of the job's files gone. A file already deleted
  (404) counts as gone, so a retried call neither warns nor miscounts. Call it only once
  the results are recorded. Implemented on Mistral.

## [0.65.1] - 2026-11-21

### Fixed
- Mistral batch jobs: the requests are uploaded as a JSONL file (`/v1/files`, purpose
  `batch`) and the job created on it, instead of inline — the API refused an inline job
  of 500 structured requests (~10 MB) with a bare 400. The API's per-job limits are
  checked before any upload: `MAX_BATCH_REQUESTS` (now 100,000) and the new
  `MAX_BATCH_FILE_BYTES` (512 MB) raise `ValueError`. The input file of a job the API
  refuses is deleted. Results are read from the output and error files first, inline
  only when the job has none.

## [0.65.0] - 2026-11-21

### Added
- `AIService.submit_json_batch` / `get_batch` / `get_json_batch_results` / `cancel_batch`
  (and `_sync` twins): structured JSON calls sent as one asynchronous batch job, polled
  until final. Each request is the one `chat_json` sends (system prompt, options, strict
  schema); results are validated like a `chat_json` answer, `maxLength` cut included.
  Runs on the endpoint given, without fallback chain; lys stores no job state. Reading
  the results of a job not yet final raises `ValueError`.
- `AIBatchRequest`, `AIBatchJob`, `AIBatchResult`, `AIBatchState` in
  `lys.apps.ai.utils.providers`. Optional provider capability: implemented on Mistral
  (inline requests, up to `MistralProvider.MAX_BATCH_REQUESTS` = 10,000 per job);
  other providers raise `NotImplementedError`.

## [0.64.0] - 2026-11-17

### Added
- `Whiteboard.archived_at` / `Whiteboard.pinned_at` (timezone-aware, nullable): new
  columns on `whiteboard` — consuming projects must generate a migration. Exposed on
  `WhiteboardNode`; `pinnedAt` sortable via `orderBy`. Existing rows start neither
  archived nor pinned; to align boards with conversations already archived or pinned,
  run once after the migration (PostgreSQL):
  ```sql
  UPDATE whiteboard w SET archived_at = c.first_at
  FROM (SELECT whiteboard_id, user_id, MIN(archived_at) AS first_at FROM ai_conversation
        WHERE archived_at IS NOT NULL GROUP BY whiteboard_id, user_id) c
  WHERE c.whiteboard_id = w.id AND c.user_id = w.user_id AND w.archived_at IS NULL;

  UPDATE whiteboard w SET pinned_at = c.first_at
  FROM (SELECT whiteboard_id, user_id, MIN(pinned_at) AS first_at FROM ai_conversation
        WHERE pinned_at IS NOT NULL GROUP BY whiteboard_id, user_id) c
  WHERE c.whiteboard_id = w.id AND c.user_id = w.user_id AND w.pinned_at IS NULL;
  ```
- `archive_whiteboard` / `unarchive_whiteboard` / `pin_whiteboard` / `unpin_whiteboard`
  (OWNER). A board and the conversations pointing at it stay in step: a flag set from
  either side lands on both. Flags never move a board's `updated_at`.
- `all_whiteboards` gains `user_id` (super user only), `archived` (default `false`,
  active only) and `pinned` filters, same semantics as `all_ai_conversations`.
- `update_whiteboard_title` (OWNER): renames a board.
- `duplicate_whiteboard` (OWNER): copies a board into a new one attached to no
  conversation; optional `inputs.title`, validated like a rename.
- `WhiteboardService.copy_for_user`; `draw_on_whiteboard` gains `copy_from`: a new board
  opens as a copy of the named one, becomes the conversation's board, and the call's
  patch lands on the copy.

### Changed
- **Breaking**: `AIConversationService.archive(conversation_id, session) -> bool` becomes
  `archive(conversation, session) -> AIConversation`; `unarchive`, `pin` and `unpin`
  join it on the service. The mutations call the service, so the whiteboard app can keep
  the conversation's board in step.
- **Breaking**: `all_ai_conversations` and `all_ai_conversation_messages` no longer
  accept `ROLE_ACCESS_LEVEL`: a conversation is personal content. Only the owner, and
  the super user (audited), reach it. Roles granting these webservices lose access.
- **Breaking**: the whiteboard tools take and return `WhiteboardNode` GlobalIDs; a raw
  uuid or another node type's id is refused with `INVALID_WHITEBOARD_ID`. Results carry
  `conversation_board`.
- **Breaking**: a board named by `whiteboard_id` is edited in place and no longer becomes
  the conversation's board.

## [0.63.0] - 2026-11-15

### Added
- `AIService.get_global_chatbot_prompt()`: reads the app-level `globalPrompt` at
  the root of the routes manifest (what holds on every page — a side panel, a
  shared menu, an export). Returns None when absent, blank or not a string.
- The chatbot puts this prompt first in the leading system block, cacheable and
  ahead of the consumer's stable layer.

## [0.62.0] - 2026-11-15

### Added
- `AIConversation.pinned_at` (timezone-aware, nullable): new column on
  `ai_conversation` — consuming projects must generate a migration. Exposed on
  `AIConversationNode` and sortable via `orderBy: {pinnedAt: …}`.
- `AIConversationMutation.pin_ai_conversation` / `unpin_ai_conversation` (OWNER).
  Pinning is idempotent (a repeat call keeps the original date) and orthogonal to
  archiving.
- `all_ai_conversations` gains a `pinned` filter: `true` pinned only, `false`
  unpinned only, `null` (default) ignores the pin.

## [0.61.0] - 2026-11-13

### Added
- `lys.core.utils.validators.check_global_id_type`: refuses a GlobalID argument of
  another node type with `WRONG_GLOBAL_ID_TYPE_ERROR` (400), instead of letting its
  node_id read as an empty result. `None` passes (optional argument left out).
- `WRONG_GLOBAL_ID_TYPE_ERROR` in `lys.core.consts.errors`.
- Rules guide: a GlobalID argument checks its type.

## [0.60.0] - 2026-11-13

### Added
- `AuthService.issue_delegated_access_token`: mints an access token carrying an
  already-resolved user's claims (fresh `exp` and `xsrf_token`, never set as a cookie),
  for server-side work run on that user's behalf beyond a single request.
- AI plugin `executor.turn_token_ttl` (default 1800 s): upper bound of a chat turn's
  access token.
- `Context.access_token` setter.
- `anyio` declared as a direct dependency.

### Fixed
- AI tools called the API back with the browser's access token, which expires within
  minutes and is revoked by every refresh: a long turn, or a refresh from another tab,
  made the tools fail with `ACCESS_DENIED_ERROR` mid-turn. A chat turn (streaming or not)
  now runs on a delegated token of its own, revoked when the turn ends — including when
  the client disconnects (shielded revocation, bounded by
  `TURN_TOKEN_REVOKE_TIMEOUT_SECONDS`). Without a store, the turn runs on the caller's
  token as before.

## [0.59.0] - 2026-11-13

### Added
- `all_client_users` (organization and licensing) takes `ids`: keeps only the given users
  (UserNode GlobalIDs); an empty list returns none.
- Licensing `all_client_users` takes `include_owners` (`false` by default): also returns the
  client owners.
- Both `all_client_users` are open to internal services (`INTERNAL_SERVICE_ACCESS_LEVEL`).
- `AuthWebserviceService._owner_access_condition` (SQL) / `_can_access_as_owner` (Python):
  hook pair deciding whether a connected user reaches a webservice through OWNER. Open to
  every connected user by default; an app narrows both together.
- `LicensingWebserviceService.user_is_licensed`: a user holds a license when they are in
  `subscription_user` or own a client that has a subscription.

### Fixed
- OWNER, granted to every connected user, opened licensed webservices to users without a
  license. With `licensing`, OWNER on a licensed webservice now requires a license: the
  `"owner"` claim is dropped from the JWT, and `accessible_webservices` /
  `get_user_access_levels` leave the OWNER path out. `"full"` claims are unaffected.
- `Entity.check_permission` checked the owner key before the organization key with an
  `elif`: as every connected user carries the owner key on a webservice declaring OWNER,
  a non-owner was refused a row of their organization. The keys now combine with OR, as
  the query filters already did.
- `LicensingWebserviceService` called `RoleWebserviceService` directly, so the parent
  logic ran with the wrong `cls` and skipped the licensing overrides; it now uses `super()`.

## [0.58.0] - 2026-11-05

### Added
- `AIMessage.is_client_generated` (non-null, `false` by default; needs a migration): a user
  row the client sent on its own — a continuation, a login briefing — rather than the user.
  Sent as `client_generated` (`AIMessageInputModel` / `sendAiMessage` `clientGenerated`,
  `chat_with_tools[_streaming](client_generated=...)`) and exposed as
  `AIConversationMessageNode.isClientGenerated`. The model reads it as any user turn. Set on
  `tool_answers`, which write no message, it is refused (`INVALID_CHAT_INPUT`).
- `draw_on_whiteboard` takes `title`: the name of a board the call opens. The board falls
  back to the conversation title only when the model gives none.

### Changed
- Titling fires on the first message the user wrote and titles from it; a client-generated
  row never triggers it nor serves as its source.
- `displayTitle` falls back to the first message the user wrote, and is null while there is
  none (a conversation the client opened on its own).
- Client-generated rows are neither indexed nor embedded, and `search_conversation` never
  returns them.
- **Breaking for overrides**: `_prepare_chat_context` is now called with
  `client_generated`; a consumer overriding it must accept the argument and forward it to
  `super()`.
- A chatbot GraphQL tool whose call returns `NOT_FOUND` tells the model the id is wrong
  rather than handing it the bare code, which it read as "no data". The other errors of the
  response are still passed along.

### Fixed
- A GraphQL operation whose non-null field failed while a sibling field was still querying
  closed its session under that query, and returned the connection to the pool inside a
  transaction: the next request checking it out failed, whoever made it. The session now
  ends once no resolver uses it (`ThreadSafeSessionProxy.end`), refuses any operation
  afterwards (synchronous methods included), and a connection left in an unknown state is
  invalidated instead of pooled. A cancelled operation (timeout, closed socket) now releases
  its connection too.

## [0.57.0] - 2026-10-29

### Added
- `AIConversationService.user_answered_tools`: a call of such a tool that put a frontend
  action in front of the user is left open — no result written, the turn ends after the
  tool batch, and its actions carry `toolCallId`. The client posts the user's answers as
  `tool_answers` (`AIToolAnswerModel`, bounded by `MAX_TOOL_ANSWER_LENGTH`, at most
  `MAX_TOOL_ANSWERS` per request) with no message; the service checks them against the
  open calls under a row lock on the conversation, writes them as the calls' results and
  resumes the model on them. A resume writes no user message; its answers stay recorded
  if the model then fails, and the next message reads them.
- A new message sent while calls are open closes them with `UNANSWERED_TOOL_RESULT`.
- `sendAiMessage` takes `toolAnswers` (`AIToolAnswerInput`); `FrontendAction.toolCallId`.
- Errors `INVALID_CHAT_INPUT` (both or neither of a message and tool answers) and
  `INVALID_TOOL_ANSWERS` in `lys.apps.ai.errors`.

### Changed
- `AIMessageInput.message` is optional: a turn carries either a message or tool answers.

## [0.56.0] - 2026-10-16

### Added
- `ai_whiteboard` decks: frames are presented as slides in reading order (rows top to
  bottom, left to right; `consts.SLIDE_ROW_OVERLAP_SHARE`). `scene.slides` /
  `WhiteboardService.slides` list them, and `read_whiteboard` and the drawing result
  return `slides`. The `draw_on_whiteboard` description tells the model to draw a story as
  one frame per step with speaker notes in a `notes-<frame>` sticky note.
- Coordinates inside a frame count from the frame's corner (add, update, read-back); an
  unplaced element lands in its frame's grid. `frame` on an update moves an element and
  its parts into a frame (empty string: out of any); without `x`/`y` it lands in the
  frame's grid. Frames do not nest.
- Board theme: a `theme` patch operation (`background`, `stroke` clean/sketch) kept in
  the scene's `appState` (`THEME_STROKE_KEY`), returned by `read_whiteboard`. Theme keys
  saved by the editor are read back with a fallback on the default.
- Named element looks: `size` (small/normal/large/title, default `large` in a frame),
  `align` (left/center/right), `stroke`, `corners`, `thickness`. A look asked for a
  bare text is refused. Tables align like a financial table by default (headers
  centred, figures right, labels left).
- A table or chart redrawn from new data, a new `size` or a new `align` keeps its frame,
  colours, look and layout (`customData.whiteboardLayout`), stored apart from its data.

### Changed
- New whiteboard elements are drawn with ruled lines (`stroke: clean`) unless the
  board's theme says `sketch`; elements already on a board are unchanged.
- `draw_on_whiteboard` refuses a non-string `frame`, `size`, `align`, `stroke`, `corners`
  or `thickness` with `WHITEBOARD_INVALID_OPERATION`.

## [0.55.1] - 2026-10-14

### Changed
- `SSO_USER_BLOCKED` is declared in `lys.apps.sso.errors` with the other SSO errors;
  `SSOAuthService.handle_login` builds its `?error=SSO_USER_BLOCKED` redirect from it
  instead of a literal. The redirect is unchanged.

## [0.55.0] - 2026-10-14

### Added
- `UserNode.previous_login_at`: the successful login before the one that opened the
  current session. Null on a first login, and null for anyone but the user themselves
  (login history is personal: an administrator listing users does not read it). Read
  once when the session opens and carried by its tokens — a login on another device
  does not shift it: stored on `user_refresh_token.previous_login_at` (copied on each
  refresh) and exposed as the `previous_login_at` access-token claim. Sessions opened
  before the upgrade answer null until the next login. **Migration**: new nullable
  column `user_refresh_token.previous_login_at`.
- `all_notifications(created_after)`: only the notifications created after an instant —
  what happened since a given moment, such as the previous login.
- `AuthService.record_successful_login`: the success row of the login history, shared
  by every credential path.
- `AuthService.open_session(user, response, session)`: issues the refresh and access
  tokens of a new session and sets the cookies — shared by the password and SSO logins.
  `UserRefreshTokenService.generate` and `AuthService.generate_access_token` take an
  optional `previous_login_at`.
- Index `ix_user_login_attempt_user_id_created_at` on `user_login_attempt (user_id,
  created_at)`: every login reads the user's latest attempts. **Migration**: new index.
- `load_routes_manifest` logs a warning when no route declares `main_webservices`
  (a manifest older than lys-front 0.21.0): the `navigate` tool then lists every page
  to every user.

### Fixed
- A disabled user could log in by SSO: `SSOAuthService.handle_login` never checked the
  account status, which the password and refresh paths do. The login is now refused
  with a redirect to `?error=SSO_USER_BLOCKED`, no session and no login-history row.
- An SSO login left no row in the login history (`user_login_attempt`), which only the
  password path wrote: the history now records every login, whatever the credential.
- `filter_routes_by_permissions` (the pages the `navigate` tool lists) reads the
  route's `main_webservices` — the page's access gate as the routes manifest
  emits it, any-of — instead of a `webservice` key the manifest never carried, which
  let every route through for every user. A page the menu hides from a user is now
  absent from the assistant's page list too. Needs a manifest generated with
  lys-front ≥ 0.21.0; an older manifest (no `main_webservices`) keeps every page listed.

## [0.54.0] - 2026-10-13

### Added
- `all_roles` is generated as an AI tool (`generate_tool`): read-only, it lets the
  assistant explain a role or advise which roles fit a person, never assign them.
- `RoleService.visible_roles_statement(session, connected_user, enabled, supervisor_only)`
  builds the `all_roles` statement; `all_roles` delegates to it. Apps narrow the list
  by overriding it.
- `OrganizationRoleService` (organization app) hides supervisor-only roles from
  organization members (client users and client owners, read from the database). The
  filter is added to the caller's own: a member asking for `supervisor_only=true` gets
  an empty list. Supervisors and super users keep the full list.

### Changed
- `USER_ADMIN` role fixture description rewritten to state what the role allows.

## [0.53.2] - 2026-10-10

### Fixed
- `PubSubManager` logged its Redis URL with the password in clear when initialised
  (`redis://:password@host:6379/0`). The password is now shown as `***`
  (`redacted_url`), the host part (case, IPv6 brackets, port) left as configured.

## [0.53.1] - 2026-10-07

### Fixed
- A whiteboard patch item carrying a field the drawing tool does not declare was applied
  with that field skipped and reported as a success: a link sent as `{"arrow": {"from":
  ..., "to": ...}}` drew a free stroke with no ends. Such a patch is now refused
  (`WHITEBOARD_INVALID_OPERATION`), naming the unknown fields and the ones the item takes
  (`ADD_ITEM_FIELDS` / `UPDATE_ITEM_FIELDS`).
- A `kind` sent on an existing element (an update, or an add reusing a name) was ignored:
  asking a note to become an ellipse reported success and changed nothing. The current
  kind is still accepted; a different one is refused, a change of kind being a delete
  then an add.

## [0.53.0] - 2026-10-06

### Added
- `set_page_params` accepts `null` for a writable param, meaning "remove this filter":
  the front drops the key and the page falls back to its default (`{"companyId": null}`
  returns to the whole perimeter). Without it, the model could narrow a page but never
  widen it back. The writable grant is still required; `navigate` arrival filters keep
  refusing `null` (`writable_page_params(..., allow_clear=False)`, the default).

### Fixed
- Generated AI tools declared a `date` argument as `String`: the query was refused by the
  server ("String! used in position expecting Date!"), so every tool taking a calendar
  date failed whenever the model passed one. `date` now maps to the `Date` scalar.
- The model could not send JSON null to a tool: optional arguments were declared as plain
  types, so it wrote the text "null" — which failed the argument's validation (a GlobalID,
  a date), and, once dropped, let the page focus be injected in its place. Optional
  arguments of a query are now declared nullable in the generated schema (`"type":
  ["string", "null"]`, `anyOf` gains `{"type": "null"}`); a mutation's are not, a field
  left out staying as it is (`extract_tool_from_field(..., operation_type=)`). A JSON
  null on an OPTIONAL argument is an explicit None, kept over the page-context injection;
  required arguments are left alone. The text "null" (or "none") is still read the same
  way, for a model that writes it anyway. In a mutation a null that still arrives is
  dropped — an edit writes a None and would clear the field the model meant to leave as is.

## [0.52.0] - 2026-10-05

### Changed
- **Breaking**: `AbstractImportService.perform_import` reports an import that raises
  under the `INTERNAL_ERROR` global error code instead of `NO_FILE`. `NO_FILE` is now
  only used when the import has no stored file. Clients that matched `NO_FILE` to
  display import failures must also match `INTERNAL_ERROR`.
- `DatabaseManager._build_url` and `DatabaseManager._get_engine_kwargs` are renamed
  `build_url` and `get_engine_kwargs`: they are used outside the class (migrations).

### Fixed
- `AbstractImportService.perform_import`: an import that raises is now rolled back
  before it is marked FAILED. The error path used to commit on top of what the import
  had written, persisting a half-done import (rows already replaced or deleted, others
  never written). A failure raised by the database left the session in an aborted
  transaction, so the FAILED status could not be saved and the import stayed in
  progress with no error.
- `AbstractImportService.perform_import`: a database error is reported as
  `INTERNAL_ERROR` without details. Its message carries the SQL statement and its
  parameters, which were stored in the import report.
- Database engines are created with `hide_parameters=True`: bound query values no
  longer appear in SQLAlchemy error messages, and so no longer reach logs or error
  trackers. New `DatabaseSettings.hide_parameters` setting (default `True`) to show
  them again for local debugging.
- `configure_alembic_env`: the migration engine now uses the same SSL settings
  (`ssl_mode`, `connect_args`) and `hide_parameters` as the application engines.
  It used to ignore them, so migrations connected to PostgreSQL without SSL even
  with `ssl_mode="require"`.

## [0.51.1] - 2026-10-04

### Fixed
- `draw_on_whiteboard`: an `update` (or an `add` on an existing table) carrying only
  `rows` or only `headers` now redraws the table, keeping the half it leaves out
  from the table on the board. It used to succeed while changing nothing, and the
  model, reading its own correction as done, repeated it. Table data aimed at an
  element that is not a table is now refused with `WHITEBOARD_INVALID_TABLE` instead
  of being dropped. The `update` schema of `headers` and `rows` now says which half
  is kept and that `rows` replaces every line.

## [0.51.0] - 2026-10-01

### Added
- The whiteboard update signal carries `focus`: the names of the elements the
  editor should bring into view. A patch names what it drew; a caller can name
  something else with the new `focus` argument of `draw_on_whiteboard`, and
  given alone - no add, update or delete - it shows what is already on the
  board without writing anything (`WhiteboardService.show`, no revision bump,
  never opens a board). An editor save carries no `focus`.

- `draw_on_whiteboard` reports the overlaps it created: its result carries
  `overlaps` (`element`, `with`, overlapping `width` and `height`) when an
  element the patch drew sits on another one, so the model can move it in the
  same turn. Links are not reported, nor is an element lying inside a frame.

- A whiteboard link goes round the elements standing between its two ends
  instead of through them: out of the source, along a lane clear of the row
  (or of the column), into the target. A return arrow from the last box of a
  row to the first used to run through the boxes in between, on top of their
  own arrows, with its label written across the middle one. With no free lane
  within reach the link stays straight.

### Changed
- Whiteboard text is written in Liberation Sans (Excalidraw font family 9, a
  plain sans-serif metric-compatible with Arial that the editor bundles)
  instead of the hand-drawn face, with that face's line height (1.15 instead
  of 1.25): a board is read as a document, and the hand-drawn face cost
  legibility on figures and small labels. `font_metrics.py` is regenerated
  for it and its table renamed `CHAR_WIDTHS`; `scripts/generate_font_metrics.py`
  now takes any font file and names the face it read. Boards already drawn
  keep the face their elements were stored with.
- A bar chart writes each figure above its bar and the name alone under it
  (they shared one caption under the bar, which lost its last line whenever a
  name wrapped). Figures are grouped by thousands and never switch to an
  exponent (`1 234 567`, not `1.23457e+06`).

### Fixed
- The text a chatbot turn writes before a tool call and the text it writes
  after are no longer glued together in the stream ("...readable.The note...").
  The tokens of every iteration land in one bubble and one voice; a paragraph
  break is now streamed between two stretches of text. Stored messages are
  unchanged.
- A bar chart is positioned by its top-left corner like every other element.
  Its anchor is its baseline, so its described position was the baseline with
  a height of zero, an update of `x`/`y` put the baseline there, and every
  redraw from new data moved the chart down by its own height.
- A diamond or an ellipse is sized for the room the editor really gives its
  label: the padding was added after the shape factor instead of being scaled
  by it, and a diamond came out too narrow for its text, which the editor
  broke in the middle of a word. The diamond factor is the editor's (2).
- A whiteboard frame drawn with an empty `text` is a bare zone: it no longer
  shows its internal identifier as a label.
- A whiteboard text held in a fixed-width box - a table cell, a name under a
  bar - is written with its line breaks. The editor draws such a text as
  stored and never wraps it on load, so a long cell ran out of its column and
  over the next one although its row had been sized for two lines. The
  unbroken text is kept in `originalText`.
- Redrawing a table or a bar chart from new data left the old rules or
  baseline in the scene under the rebuilt ones (same ids twice), dropped the
  label of any arrow attached to the figure, and left that arrow bound on one
  side only. The figure's own lines now go with it, and its links come through
  whole.

## [0.50.2] - 2026-10-01

### Fixed
- GraphQL mutations are atomic. A resolver that raised after writing left its
  writes behind: the error is caught by the GraphQL layer to be reported, so
  the request session was committed anyway — a mutation refusing its third
  write persisted the first two and told the caller it failed. `lys_creation`,
  `lys_edition`, `lys_delete` and a `lys_field` resolved as a mutation's root
  field now run inside a savepoint (`lys.core.graphql.atomic.run_atomic`),
  rolled back on any error. One savepoint per mutation, so a mutation that
  succeeded is not undone by a later one failing in the same operation.
  Side effects of the same change: the access check `lys_edition` runs after
  the edit now undoes the edit when it refuses, and a constraint violation on
  a `lys_delete` is reported as the mutation's error instead of being lost at
  the final commit. A resolver that must persist before refusing keeps doing
  so by committing explicitly (`await session.commit()`), as the login does
  for failed attempts.

## [0.50.1] - 2026-09-30

### Fixed
- AI conversation: a `navigate` with `continue_action` ends the turn once the
  tools of that iteration have run — `done` carries the actions, no further
  model call — so the model no longer writes an answer for the page it is
  leaving, then repeats or contradicts it on arrival. The client sends the
  continuation once the new page is loaded (see `agents/guides/ai.md`).

## [0.50.0] - 2026-09-30

### Added
- `lys.apps.ai_whiteboard`: an Excalidraw whiteboard the chatbot draws on and the user edits by hand. `whiteboard` entity (owner, scene, revision), `draw_on_whiteboard` / `read_whiteboard` chatbot tools applying semantic patches (notes, shapes, arrows, frames, tables, charts), `whiteboard` / `allWhiteboards` queries, `saveWhiteboardScene` (optimistic revision check) and `deleteWhiteboard` mutations, `WHITEBOARD_UPDATED` signal published after commit, and `AIConversation.whiteboard_id`. Scenes saved by the editor are validated and bounded by `ai_whiteboard.max_scene_bytes` (default 10 MiB); writes lock the row so concurrent writers cannot overwrite each other
- Whiteboard text is measured with the Virgil advance widths the editor's canvas itself sums (`font_metrics.py`, generated by `scripts/generate_font_metrics.py`) instead of a flat character ratio. Tables are sized from their content: each column is as wide as its widest cell demands within `TABLE_COLUMN_MIN_WIDTH`/`TABLE_COLUMN_MAX_WIDTH`, each row as tall as its tallest wrapped cell — the uniform grid it replaces starved the narrow columns and overflowed the wide ones
- Special tool handlers receive `conversation_id` in their execution context (`AIConversationService._tool_context`)
- Speech synthesis in the provider contract: `AIProvider.synthesize` / `synthesize_sync` / `synthesize_stream` (optional, `NotImplementedError` by default), implemented for Mistral (`/audio/speech`, plus its SSE stream of `speech.audio.delta` PCM chunks). `AIService.synthesize*` walk the fallback chain; the streaming variant does not retry a provider that already yielded audio, so two voices cannot be spliced mid-word
- `chat_with_tools_streaming(voice=True)` speaks the answer while it generates, from a `tts` endpoint naming a voice in its `options`. The model writes ONE answer: the same text streams as `token` events and is synthesized sentence by sentence into `voice` events (base64 PCM) — the written stream IS the speech, there is no second rendition and nothing derived is persisted. `voice` events may follow `done`. A voice the deployment cannot serve (unconfigured purpose, unresolvable API key, no voice named) is dropped and logged — it never fails the turn
- `chatbot.spoken_block.enabled` turns the voice on and `normalize_speech` makes the written answer honest to read aloud: markdown stripped, and — when `chatbot.spoken_block.language` selects a `SpeechVocabulary` — figures said in words (optional `num2words`, in the `ai` extra), currency symbols, scale prefixes and abbreviated months spelled. The framework speaks no language by default: declaring none leaves the markdown strip alone rather than another language's words, and `fr` is the vocabulary shipped. Normalization strips marks, never content — a bare URL keeps its scheme, a time its colon, and a hyphen inside a date, a range or an identifier is not spoken as a minus sign. A decimal figure is said the way a person reads it — "1,48" as "un virgule quarante-huit", each side of the separator spoken as a number rather than digit by digit, with the leading zeros of the decimal part keeping their place ("1,05" as "un virgule zéro cinq")
- Page params are declared, and only what is declared reaches the prompt. A route in the routes manifest declares its params under `params` with a type (`global_id`, `uuid`, `int`, `bool`, `date`, `enum`, `text`, any of them `multiple`); `lys.apps.ai.utils.page_params.validate_page_params` keeps only what matches and `AIService.get_page_params_schema` reads the declaration. Fails closed everywhere — undeclared page, undeclared key, unknown type, unparsable value — and a dropped param is logged by key, never by value
- `AIConversationService._page_params_context` renders the declared params as a generic volatile segment ahead of `_get_volatile_context`, composed by `_composed_volatile_context`, so a consumer override cannot lose them. `text` is the only type that can carry prose, and it is the framework that bounds it: the cap is injected into every text declaration once, as the routes manifest is cached (`sanitize_page_params_schema`), so a page never states it — declared per page, the number lived in two places, the schema and whatever bounds the input that fills it, and one of the two eventually got forgotten. A `max_length` a manifest still carries is ignored and logged, a `text` param declared `multiple` is dropped at load and logged by page and param (a list multiplies the prose it brings, and what legitimately comes in several — tags, companies, statuses — is a closed type), and anything that is not a schema reads as a page declaring nothing, which refuses every param. The segment header frames the JSON as data, not instructions, and is not configurable
- The chatbot can WRITE the page filters, under a per-param declaration. A param marked `writable: true` may be set by the model through the new `set_page_params` tool (the page the user is on) or through the `params` argument of `navigate` (the target page, on arrival). Both validate against the manifest — types, and the `writable` flag — and refuse the whole call when one key is undeclared, read-only or malformed, so a partial filter set never reaches the screen. A page declaring no writable param never sees the tool. Params marked `internal` are routed to the page context as `internalParams`, the others to the URL
- Streaming chat emits a `frontend_actions` SSE event as soon as the tool that produced the actions returns, carrying `fromIndex` (their position in the full list `done` still sends). The screen therefore moves BEFORE the written and spoken answer that comments on it: until now a navigation, a filter change or a pre-filled form only reached the client with `done`, so the user was told about a page, a card or a form that was not there yet. A client that ignores the event keeps its current behaviour; one that handles it skips those indexes in `done`
- `lys.core.graphql.client.decode_global_id`: the strict, non-raising GlobalID decoder, now the single place stating the `"TypeName:id"` shape
- `lys.core.utils.routes.route_page_params` / `writable_param_names`: the one accessor pair for a route's declared params, used by the AI service, the navigate tool and the manifest description alike
- `chatbot.options.page_params.max_text_length`: the `text` cap for a whole deployment, for pages filtering on file names or email addresses. A value that is not a positive integer is refused at load and the default applies — injected as is, it would make every `text` param of every page fail validation silently. Above `MAX_CONFIGURABLE_TEXT_LENGTH` (2000) it is clamped: the page params are re-rendered on every turn, so a deployment does not get to unbound them
- `lys.core.consts.validation.MAX_SEARCH_LENGTH`, the input-size constant moved out of `lys.core.utils.validators` (which still re-exports it). That module imports app errors and app consts, so reading a number from it dragged `user_auth` into any component that needed one

### Changed
- The navigation confirmation a special tool returns when it needs the user to change page is now in English (`Navigate to {page} to perform this action?`), matching its sibling messages and the project language. It was the only user-facing string the framework hardcoded in French
- **BREAKING** — the GraphQL tool executor rejects an id argument that is not a GlobalID instead of wrapping a raw uuid with a type prefix guessed from the parameter name. That coercion fabricated ids the caller never had (a company uuid passed as `client_id` read back as an empty result, with no error to recover from). The tool now returns an LLM-actionable error dict. A consuming project whose tools or page context pass raw uuids must pass GlobalIDs

### Fixed
- `read_whiteboard` no longer opens a board. One opened there lived in the turn's transaction, uncommitted and therefore invisible to `draw_on_whiteboard`, which commits apart and opened a SECOND board: the conversation ended up pointing at the drawing while an empty board, already announced to the browser, was left behind. With no board yet the tool returns `NO_WHITEBOARD`, and drawing is what opens one. `WhiteboardService.find_for_conversation` is the new resolver both tools share — it resolves a target, never creates one
- `draw_on_whiteboard` falls back to the turn's session on a single-writer backend (SQLite). Its own transaction was opened while the turn still held the one that wrote the user message, so the second writer waited for a lock only the caller could release. PostgreSQL and MySQL keep the separate commit, so the board still reaches the browser while the answer streams; on SQLite it appears at the end of the turn, which is late but not deadlocked
- `SpeechVocabulary.decimal_separator` sits last among the required fields. Inserted mid-dataclass, it silently shifted every positional argument after it in any vocabulary a consuming project declares

## [0.49.0] - 2026-09-21

### Added
- `AIService.chat_json_with_metadata` / `chat_json_with_metadata_sync`: same as `chat_json`, but return an `AIJsonResponse` (`data`, `model`, `provider`) naming the endpoint that actually answered — after a fallback, the caller's `config.model` names the primary, not the model that produced the result. `chat_json` / `chat_json_sync` are unchanged
- The sync structured-output fallback chain now logs which endpoint it falls back to, as the async one does

### Changed
- Structured output (`chat_json*`) treats a string field whose length reaches its schema `maxLength` (declared through `max_length` or `json_schema_extra`, including on the string branch of an `Optional`, in `dict` values and in `anyOf` / `oneOf` union branches selected by their `Literal` constants) as a truncation: constrained decoding cuts such a field mid-word while the JSON stays valid. The chain raises `AIResponseTruncatedError` and falls back without retrying, instead of returning the cut text. Detection lives in `lys.apps.ai.utils.schema_limits.find_fields_at_max_length`

## [0.48.0] - 2026-09-20

### Added
- `AIService` versions the endpoint config keys a consumer lists under `prompt_segments` (e.g. conversation segment headers) into `ai_prompt_version` as `"<purpose>:<key>"`; a missing or non-string key, or a malformed declaration, warns at boot. `AIService.get_prompt_segment(purpose, key)` reads a segment

### Fixed
- Celery workers now run the services' `on_initialize` hooks once at boot (`worker_init`, main process), as the API lifespan does; previously prompt versioning, legal document publication and other hooks never ran in workers. The async engine used by the hooks is disposed before prefork so children do not inherit pooled connections

## [0.47.0] - 2026-09-19

### Added
- `AIMessage.prompt_version_id`: links each user turn to the exact system-prompt version that produced its answer, via a new `ai_prompt_version` entity (immutable, append-only, deduplicated per purpose by content hash). Populated at boot by `AIService.on_initialize`, which versions both each endpoint's `system_prompt` and the routes manifest (as a single document); the lookup used when stamping a turn (`AIService.get_prompt_version_id`) is best-effort and never fails the turn

### Changed
- Routes-manifest helpers (`get_routes_manifest`, `get_page_webservices`, `get_page_chatbot_behaviour`) moved from `AIConversationService` to `AIService`, which now also needs them for the prompt-versioning boot hook

## [0.46.2] - 2026-09-19

### Fixed
- `AIMessage.request_context["options"]` now only records the option names the resolved provider actually sends (`AIProvider.VALID_OPTIONS`), instead of the endpoint's raw `options` dict — a consumer can park its own settings there (a filesystem path, an internal URL) that never reach the model but would otherwise be persisted, on every user row, in a table built to be read back and exported
- Fixed a falsy-set trap in that filtering: a provider declaring an explicit, empty `VALID_OPTIONS` now correctly records no options, instead of falling back to recording all of them

## [0.46.1] - 2026-09-19

### Fixed
- The page prompt, the consumer's volatile context layer, and the per-turn `context_tools` data are now emitted as system segments placed AFTER the conversation history instead of in front of it (`AIConversationService._build_turn_context`), so a page change or a per-turn data refresh no longer busts the prompt cache on the whole history — only the cacheable stable-context/summary block stays ahead of it (`_build_system_prompt`)
- `message_sanitizer.sanitize_llm_messages` no longer hoists a `system` message placed after the history to the leading header: it is kept in place and rebuilt as an explicitly non-cacheable segment (`[{"text": ..., "cache": False}]`), so a provider that infers cacheability from plain-string content (Anthropic) never marks turn-scoped, ever-changing content as cacheable by accident

## [0.46.0] - 2026-09-18

### Added
- `AIMessage.request_context`: records, on the user row of each turn, what varied for that call — the page context, the tools offered (names only), the endpoint options in effect, and the volatile system-prompt segment — for later replay and evaluation. Best-effort: a turn is never failed because its trace could not be built
- User turns and tool results are now stamped, when sent to the model, with `<sent_at>`/`<read_at>` tags derived from `AIMessage.created_at` — so a conversation resumed long after it happened doesn't read as current, while the stamp stays stable across sends (prompt-cache-friendly since it never depends on "now")
- `AIMessage.latency_ms` is now also recorded on the streaming chat path (time to the last token), matching what the non-streaming path already measured

### Changed
- `AIConversationService._get_focus_context` renamed to `_get_volatile_context` (and `_build_system_prompt`'s `focus_context` parameter to `volatile_context`) to describe what the hook actually carries: whatever legitimately changes from one turn to the next, not only a focus marker

### Fixed
- The per-conversation Mistral `prompt_cache_key` is now propagated through the whole provider fallback chain (`AIEndpointConfig.with_cache_key`); previously, failing over to a fallback provider silently dropped back to the older content-derived key, defeating the fix it was meant to provide
- Resolving the chatbot endpoint for `request_context` now logs a warning on failure instead of silently discarding the error

## [0.45.1] - 2026-09-17

### Fixed
- `AbstractImportService.perform_import` now purges the source file (when `delete_file_after_import` is enabled) on a failed import too, not only on `COMPLETED` — a failed import was previously the one case where the uploaded file was kept forever, since a retry is a new upload and the content-hash idempotency check ignores `FAILED` imports anyway
- The purge is gated on the import outcome being durably committed: if the failure-path `session.commit()` itself fails, the file is left in place instead of being deleted while the database still doesn't reflect the failure

## [0.45.0] - 2026-09-03

### Added
- Conversation search: `search_conversation` tool merges full-text, trigram, and semantic (pgvector) matches by reciprocal rank fusion, offered to the model once a conversation has been compacted (`AIConversationService.search_messages`). Indexing runs off the request path via the periodic `index_pending_messages` Celery task, which also backfills messages predating the feature
- Embeddings support: `AIProvider.embed`/`embed_sync`, `AIService.embed_with_purpose`/`embed_with_purpose_sync`, and a `MistralProvider` implementation against the `/embeddings` endpoint
- Automatic conversation titling from the opening user message (`generate_conversation_title` Celery task, `AI_PURPOSE_CONVERSATION_TITLE`), enqueued once per conversation; a listing falls back to the truncated opening message until the title lands
- `AIConversationQuery.all_ai_conversations` / `AIConversationMessageQuery.all_ai_conversation_messages` (list conversations and replay a conversation's messages) and `AIConversationMutation.update_ai_conversation_title` / `archive_ai_conversation` / `unarchive_ai_conversation`
- `AIConversation.archived_at` is now timezone-aware; `AIConversation`/`AIMessage` gain `user_accessing_filters` for owner-scoped row access

### Changed
- `ai` extra now also requires `langdetect` (language detection for indexing) and `pgvector` (embedding column type)

## [0.44.1] - 2026-09-01

### Fixed
- `LICENSE_ADMIN_ROLE` no longer references the stale webservice names `create_checkout_session` / `create_billing_portal_session` (never valid GraphQL field names); grants `subscribe_to_plan` and `cancel_subscription` instead, so a `ROLE`/`ORGANIZATION_ROLE`-scoped license administrator can actually perform those two acts

## [0.44.0] - 2026-08-31

### Changed
- Administrative user creation no longer carries a password: `createUser` (user_auth and user_role), `createSuperUser` and `createClientUser` drop the `password` input and send an invitation email instead, so the new user sets their own credentials through the existing activation flow and the administrator never knows them. `CreateUserInputModel` loses its `password` field; self-registration keeps it through the new `CreateUserWithPasswordInputModel`, which `CreateClientInputModel` (public `createClient` signup) now extends
- `UserService.create_user` / `create_super_user` take `password` as an optional keyword and a new `inviter` argument; when an inviter is given the invitation email replaces the email-verification one. `UserService.create_client_user` (organization) drops `password` entirely

### Fixed
- The four administrative user-creation webservices (`user_auth` `createUser`/`createSuperUser`, `user_role` `createUser`, `organization` `createClientUser`) now raise `INVITER_NOT_FOUND` instead of silently creating a password-less, unrecoverable account when the connected user can no longer be resolved from the database
- `user_role` `createUser` no longer fetches the connected user entity twice (role validation and invitation email now share the same lookup)

## [0.43.0] - 2026-08-30

### Added
- `all_license_rules` query lists the rule catalogue (`LicenseRuleQuery`), so an interface publishing a plan version can read the rules that exist instead of restating identifiers it happens to know about; restricted to the licensing administrator role, with an `enabled` filter
- `LICENSE_ADMIN_ROLE` is granted `all_license_rules`

### Changed
- `AGENTS.md` hardens the commit/push guard rule (R3, now also covering database DROP/DELETE/TRUNCATE/ALTER and out-of-scope file deletion) and adds a mandatory three-lens review bar (cleanliness, correctness, safety) for all code and reviews

## [0.42.1] - 2026-08-28

### Fixed
- `MistralProvider._build_json_schema_response_format` now normalizes the Pydantic-generated JSON schema for Mistral's strict `json_schema` mode (`_strictify_schema`): every object lists all its properties in `required`, sets `additionalProperties: false`, and drops the `default` keyword, recursively across `$defs`/`properties`/`items`/`anyOf`/`oneOf`/`allOf`, without confusing a field literally named `default` with the JSON Schema keyword of the same name

## [0.42.0] - 2026-08-27

### Added
- Per-topic AI-agent guides (`architecture.md`, `app-creation.md`, `entity.md`, `service.md`, `node.md`, `webservice.md`, `permissions.md`, `fixtures.md`, `emails-events.md`, `tasks.md`, `signals.md`, `ai.md`, `rules.md`) now ship inside the installed package at `lys/agents/guides/` (`package-data` in `pyproject.toml`), so a consuming project's own coding agent can read them directly from the installed dependency instead of duplicating this knowledge

### Changed
- `CLAUDE.md` is replaced by `AGENTS.md`, split into a section for agents working on lys itself and a section for agents working on a consuming project (pointing at the packaged guides above)

## [0.41.3] - 2026-08-27

### Changed
- `UserNode` (`user_role`/`organization`/`licensing`) and `ClientNode` (`licensing`) now extend the node they override by subclassing it instead of redeclaring `id`/`created_at`/`updated_at`/`_entity`/`order_by_attribute_map` at every layer. `AppRegistry.finalize_nodes()` decorates ancestor node classes with `@strawberry.type` before the overriding subclass (required for `dataclasses.dataclass()` to pick up inherited fields), and `EntityNode.from_obj()` now resolves fields via `typing.get_type_hints()` instead of `__annotations__` so inherited fields are mapped correctly

## [0.41.2] - 2026-08-26

### Fixed
- `sso_providers` is now reachable by connected users, not just anonymous ones (`is_public` changed from `"disconnected"` to `True`), so an already-authenticated user can list configured SSO providers to link/unlink their account instead of only seeing them pre-login

## [0.41.1] - 2026-08-26

### Fixed
- Multi-tenant SSO providers now verify the ID token's issuer against that directory's own published metadata (`SSOAuthService._assert_issuer_is_its_own_directory`), scoped to the authority already trusted by the deployment's configured `issuer_url`. Optional `allowed_tenants` restricts sign-in to a pre-approved set of directories; a provider whose discovery document advertises a per-directory issuer while not configured as `multi_tenant` now fails loudly (`SSO_PROVIDER_MISCONFIGURED`) instead of on an opaque token error
- `SSOProviderQuery` no longer lists SSO providers that are declared but missing a `client_id`, avoiding a login button that fails on an unreadable provider error

## [0.41.0] - 2026-08-25

### Added
- New `client_request` module in the `organization` app: `ClientRequest` tracks a request raised by a client through to its outcome (PENDING/PROCESSED/CANCELLED/ERROR), with `ClientRequestService.mark_processed`/`mark_failed`/`mark_cancelled` recording the transition. The request type is left for the consuming application to declare; lys only owns the record and its lifecycle
- `ClientNode.open_requests` GraphQL field: a client's requests still waiting for an action, oldest first
- Anonymizing a user (`organization.UserService.anonymize_user`) now also cancels their open client requests and clears the free-text fields (`contact_phone`, `message`) in the same transaction, via `ClientRequestService.cancel_open_for_anonymized_user`. Settled requests are left untouched — they describe the client, not the person

## [0.40.0] - 2026-08-21

### Added
- `RateLimitMiddleware` now buckets authenticated requests by user (`connected_user["sub"]`) instead of falling into the shared anonymous IP bucket, via a new `user_requests_per_minute` setting (default: 300). Keeps multiple users behind the same IP (NAT, corporate proxy) from sharing — and exhausting — one quota. Requires `UserAuthMiddleware` to be declared **after** `RateLimitMiddleware` in `settings.middlewares` (Starlette runs middlewares in the reverse of their declaration order), documented directly in the class docstring; getting the order wrong fails silently to the anonymous IP bucket

## [0.39.0] - 2026-08-21

### Added
- `extract_text` now also checks the PDF's font table (via `pdffonts`) before trusting `pdftotext`'s char count. A many-page scanned PDF can accumulate enough page-break characters to clear `min_text_chars` while carrying zero real text; an empty font table catches that case and routes to OCR regardless of char count. The check is skipped when the char count already falls under the threshold, since OCR is triggered either way and a second subprocess call would be wasted

## [0.38.1] - 2026-08-21

### Fixed
- `AppManager._register_webservices_to_auth_server` no longer defaults a webservice's `is_licenced` to `False` when the attribute is absent from its registered attributes. The Auth Server gates access on this flag, so a missing value must fail closed (licenced) rather than silently grant licence-free access; the fallback now matches the `True` default used everywhere else `is_licenced` is declared

## [0.38.0] - 2026-08-21

### Added
- Sync counterparts for quota enforcement, usable from Celery task contexts holding a sync `Session` where bridging to an `AsyncSession` isn't practical: `LicenseCheckerService.check_quota_sync` / `enforce_quota_sync`, `SubscriptionService.get_client_subscription_sync`, `LicensePlanVersionRuleService.get_rules_for_version_sync`. A new `SyncValidatorRegistry` (`validators_sync`) and `register_validator_sync` decorator let rule validators be registered for this sync path alongside the existing async `validators` registry

## [0.37.0] - 2026-08-21

### Added
- `AIConversation.client_id`, an optional soft-FK tenant reference stamped on a conversation at creation time. `AIConversationService.get_or_create` and `_prepare_chat_context` accept a `client_id` and forward it through, ignoring it once a conversation already exists. lys stays agnostic about how the value is resolved: a consumer app scoping conversations to a tenant overrides `_prepare_chat_context` to resolve it from its own trust boundary

## [0.36.1] - 2026-08-19

### Fixed
- A structured response cut off by the output token limit is no longer retried. `AIResponseTruncatedError` separates that case from an ordinary schema mismatch: truncation is deterministic, so the same request on the same endpoint hits the same limit, and three attempts per endpoint burnt the tokens of a large payload for nothing. It now falls back immediately, where a model with a different limit may answer
- A schema mismatch is retried on its own endpoint before falling back. A malformed answer says nothing about the provider's health, and moving straight to the fallback took the request off the model it was written for
- Anthropic's forced tool use sometimes nests the arguments one level deeper, under a lone wrapper key holding the whole object, itself sometimes a JSON string. That wrapper carries no information, so it is unwrapped and the otherwise complete response is recovered. Only attempted after validation has already failed, so a legitimate single-field payload is never rewritten
- The error raised once the fallback chain is exhausted now carries the last provider error, both in its message and as `__cause__`. The detail existed only in the logs, and the caller received an opaque `All providers failed`

## [0.36.0] - 2026-08-18

### Added
- Discount module: `LicenseDiscount` declares a reduction the catalogue can offer, `LicenseDiscountUnit` says how its value is read and `LicenseDiscountGrant` how it is obtained. A price is immutable and shared by every subscriber, so a negotiated or promotional reduction cannot be expressed as a price of its own. What entitles a client to a discount is not checked: the conditions are commercial and agreed outside the application
- `SubscriptionDiscount` records the discount a subscription benefits from, carrying the value **as granted**. A discount revised later never rewrites what a client was granted, which is the same promise immutable prices already carry. One row per subscription at most: discounts do not stack
- `Subscription.amount_due` and `Subscription.receipt`. The price says what the catalogue asks, these say what this client pays and on what basis. The receipt repeats the plan, the price, the currency, the discount and the commitment rather than referring to rows that can be revised, so it reads on its own
- `allClaimableLicenseDiscounts` lists what a client may claim when subscribing; `allLicenseDiscounts`, `createLicenseDiscount` and `setLicenseDiscountEnabled` administer the catalogue under `LICENSE_ADMIN_ROLE`; `revokeSubscriptionDiscount` undoes a grant made by mistake
- `subscribeToPlan` and `subscribeClientManually` accept a discount. A claimed discount is taken off the payment at checkout and granted once the payment is confirmed, never before: an abandoned checkout leaves nothing behind
- `allClientLegalAcceptances` lists the acceptance proofs recorded for a client's users, under `LICENSE_ADMIN_ROLE`. Reading what a company signed belongs to the same act as granting a discount against it

### Changed
- A discount claimed by a client is refused unless it is meant to be claimed. A business code is guessable, and both the payment amount and the grant now apply that rule, so a discount reserved to operators can neither be granted nor collected at a reduced price
- A commitment reaching its term removes the discount granted against it, and the subscription renews at the catalogue price. A denounced commitment does the same when its pending change is applied — its only occasion, since clearing the term takes it out of the renewal loop for good
- Every path that changes what is owed now realigns the recurring collection: the provider knows nothing of a discount and would keep charging the reduced amount indefinitely
- A discount is refused on a subscription carrying no price. It would reduce nothing, and with no price there is no commitment to end it

### Fixed
- Plan version fixtures no longer detach the rules they do not list, and set the parent explicitly on rules and prices added to a version already stored. An application refining a version the framework ships kept losing its own rules on the next boot

## [0.35.1] - 2026-08-16

### Fixed
- A commitment already running is no longer restarted by a plan change. Moving a client to another plan raises what they owe, but it must not lock them in for longer than what they signed: a three year term entered two years ago now ends on its original date, whichever plan they move to. A term that has lapsed still opens a new one, which the previous null check never did

## [0.35.0] - 2026-08-16

### Added
- `LicenseBillingMode` parametric entity routing how a subscription is collected: through the payment provider, or outside the application by invoicing. An application usually launches before its payment integration is ready, and entitlements, commitment and renewal already work in the meantime, since they depend on the plan and its price and never on how the money is collected
- `subscribeClientManually`, placing a subscription on a priced plan without taking any payment, and `setSubscriptionBillingMode`, both restricted to `LICENSE_ADMIN_ROLE` and deliberately not opened to organization roles: granting a paid plan is a commercial act, never a client one
- `SubscriptionNode` exposes the billing mode, so a billing team can read who is still to be invoiced

### Changed
- `Subscription.is_free` is derived from the subscribed price instead of the absence of a provider subscription. A paid subscription billed by invoice has no provider subscription and is not free
- The first successful payment records the provider mode, so the mode never claims a collection that has not started. Nothing is switched beforehand: flipping it in advance would stop the invoicing of a subscription nobody is charging
- Routing a subscription as manual is refused while the provider still collects. Switching the mode does not stop the provider subscription, and every provider branch is skipped once manual, so the client would be charged and invoiced at once, and a later cancellation would no longer stop the collection

## [0.34.0] - 2026-08-15

### Added
- Catalogue administration webservices, restricted to `LICENSE_ADMIN_ROLE`: `allLicensePlans` and `allLicensePlanVersions` list disabled and client-specific entries, which the public catalogue deliberately hides; `createLicensePlanVersion` publishes a version with its prices and its rules; `setLicensePlanVersionRule` corrects a limit; `setLicensePlanVersionEnabled` withdraws a version or puts a previous one back. Together they let an application define its commercial offer in preproduction and production, where the development fixtures do not run
- `LicensePlanVersionService.set_enabled`, enforcing that a single version of a plan is offered at a time
- `LicensePlanVersionRuleService.validate_rule`, shared by the publication and the correction paths so the same mistake surfaces the same way
- Integration test building the GraphQL schema with the licensing app loaded: a malformed resolver signature only fails when Strawberry resolves the fields, at application startup, so the whole suite passed while the application could not boot

### Changed
- `create_new_version` takes the version rules and creates them in the same transaction. The new version is offered as soon as it exists, so publishing it without its rules left a live version granting unlimited quotas
- A plan version must declare at least one rule, `NO_RULE_ON_VERSION` otherwise. A quota missing from a version is read as unlimited by the checker, and unlimited has its own representation, a null limit, which must stay deliberate
- `set_rule_limit` validates the version, the rule and the limit instead of relying on foreign keys to raise

### Removed
- `MAX_PROJECTS_PER_MONTH` rule and its validator. The validator always returned valid, since counting projects depends on an entity the framework does not own, so the limit shown in the catalogue was never enforced. A quota the framework cannot count belongs to the application

## [0.33.0] - 2026-08-14

### Changed
- `LicensePlanDevFixtures` no longer disables the plans it does not list. Custom plans negotiated with a single client are created at runtime and appear in no `data_list`, so the sweep silently disabled them and removed them from the catalogue while their subscribers kept their entitlements. Retiring a plan is now an explicit `enabled: False`

### Removed
- `STARTER` and `PRO` plans and their versions. `LicensePlan` is parametric, so these demonstration tiers were loaded in every environment, production included, and competed with the plans of the applications consuming the framework. Only the free plan is shipped, because the framework depends on it: a new client is subscribed to it and a cancellation falls back to it

## [0.32.0] - 2026-08-14

### Added
- `LicenseCommitment` parametric entity carrying the initial duration, the span it is tacitly renewed for and the notice required before the term, so that a commitment is not billed as a periodicity
- `commitment_id` on plan version prices, letting the same plan be priced differently depending on how long the client commits, and `commitment_end_date` on subscriptions
- `commitmentId` argument on the `subscribeToPlan` mutation
- Tacit renewal in `apply_pending_plan_changes`: a commitment reaching its term undenounced is renewed for its own renewal span, or simply ends when it has none
- `SubscriptionNode` exposes the commitment term, the notice deadline and whether a cancellation can still be requested, so a client can know when they may leave
- `subtract_months` deriving a notice deadline from a commitment term, with the same day clamping as `calculate_period_end`

### Changed
- A downgrade or a cancellation requested under commitment is deferred to the commitment term instead of the billing period end, and the recurring collection continues until then; stopping it earlier would have handed out the remaining periods for free
- A downgrade or a cancellation is refused with `NOTICE_PERIOD_EXPIRED_ERROR` once the notice deadline has passed, the commitment being renewed at that point
- `LicensePlanVersionService.create_new_version` rejects a commitment that does not span a whole number of billing periods, which would otherwise leave a partially billed period nobody can settle

## [0.31.0] - 2026-08-13

### Added
- `MollieCheckoutService.update_subscription_amount` and `cancel_provider_subscription`, aligning or stopping a recurring collection without database access, so they can be called from services and background tasks alike
- `major_unit_value` on plan version prices, giving the decimal string payment providers expect and honouring currencies without decimals

### Changed
- `Subscription` references the exact price subscribed to through `plan_version_price_id`, which carries the periodicity, the currency and the amount agreed upon, replacing the `billing_period` column
- `SubscriptionService.change_plan` realigns the subscribed price on the new version when the change is immediate, instead of leaving a price belonging to another version
- `apply_pending_plan_changes` resolves the new price on the terms subscribed to, and skips the change with an error when a paid target carries no such price, rather than granting a plan that cannot be billed

### Fixed
- An upgrade no longer leaves the payment provider charging the previous, lower amount; the recurring collection is realigned when the plan actually changes, including when no prorata payment is needed
- A downgrade to a cheaper plan realigns the recurring collection when the change takes effect, instead of keeping the previous amount
- A downgrade to a free plan stops the recurring collection, instead of charging the client indefinitely for a plan they no longer hold
- `SubscriptionService.cancel` now goes through the downgrade path, so cancelling and downgrading to a free plan can no longer diverge, and it reports a failure when the collection could not be stopped
- Changing the periodicity or the currency of a running subscription returns `BILLING_TERMS_CHANGE_ERROR` instead of computing a prorata between two different cadences

## [0.30.0] - 2026-08-13

### Added
- `LicenseCurrency` and `LicensePricePeriod` parametric entities, with their services, nodes and fixtures
- `LicensePlanVersionPrice` entity holding one price per (plan version, period, currency)
- `currencyId` argument on the `subscribeToPlan` mutation

### Changed
- Plan version pricing moved out of `LicensePlanVersion` into `license_plan_version_price`, so a new periodicity or currency no longer requires a schema migration
- `LicensePlanVersionService.create_new_version` takes a `prices` list and creates version and prices in the same transaction, rejecting duplicate (period, currency) pairs, non-positive amounts and unknown periods or currencies
- `calculate_period_end` takes a number of months instead of a period name, computing any cadence in a single code path
- `subscription.billing_period` is now a foreign key to `license_price_period`
- `BillingPeriod` values are uppercase to match the parametric entity IDs

### Fixed
- `subscribe_to_plan` rejects a paid plan version that carries no price for the requested period and currency; the request previously fell through to the downgrade branch and scheduled the plan change without any payment

### Removed
- `price_monthly`, `price_yearly`, `currency` and `provider_product_id` columns on `LicensePlanVersion`
- Payment provider synchronization hook in the plan version fixtures, which called a service that was never implemented; the Mollie API exposes no product catalog to synchronize

## [0.29.0] - 2026-08-11

### Added
- `lys.core.utils.ingest.extract_text`: stateless document-to-text extraction (bytes + MIME type -> text), with OCR used only when a free extraction path is unavailable. A PDF's embedded text layer is read locally with `pdftotext` (poppler); a text layer shorter than `min_text_chars` means a scanned document and falls back to OCR, as do images. Any other MIME type raises `UnsupportedDocumentError`. The OCR service is injected through an `OcrService` Protocol rather than resolved via `app_manager`, so the module stays usable without the `ai` app loaded. Every `pdftotext` failure mode (missing binary, timeout, non-zero exit) is non-fatal, logged at WARNING, and degrades to OCR; partial output from a failed run is discarded so it cannot skip an OCR pass the document needed. `pdftotext` output is decoded as UTF-8 explicitly, since the process locale would raise on accented text under the `C` locale. Requires the `poppler-utils` OS package in the consuming image — see `docs/FRS/_core/ingest.md`.

## [0.28.1] - 2026-08-10

### Fixed
- `check_access_to_object` raised `MissingGreenlet` when an entity's `check_permission` (or the `accessing_users` / `accessing_organizations` chain it calls) walked an unloaded relationship. The check now runs inside `session.run_sync` when the entity is still attached to a session, so implicit lazy loads resolve; detached entities keep the direct call.

## [0.28.0] - 2026-08-05

### Added
- `FileImportService.stage_document`: single-document counterpart of `stage_zip_documents`, for entry points receiving files one by one through the presigned upload flow. Creates a StoredFile plus a PENDING FileImport, or a SKIPPED FileImport pointing at the original on a content-hash duplicate — in which case the already-uploaded object is purged, since no record will ever reference it. Returns a `StagedDocument`. Extra columns can be routed per record (`stored_file_fields` / `file_import_fields`) or to both (`**entity_fields`); a field colliding with a column the method sets itself (`RESERVED_STAGING_FIELDS`) raises a readable `ValueError`.
- `FileImportService.find_active_import_async`: async counterpart of `find_active_import`, same rule and same best-effort guarantee. Both now share `_active_import_stmt`.
- `StoredFileService.create_from_uploaded` validates the stored object instead of trusting the caller: actual size read via `head_object` and checked against the declared one, optional `max_size`, and optional `validate_zip` checking the ZIP magic bytes on the stored bytes (`ZIP_MAGIC_BYTES`, local file header only — an empty or spanned archive is rejected). A rejected upload is purged. Also accepts a declarative `content_hash` and subclass `entity_fields`.
- `StoredFileService.check_object_key_ownership`: object keys travel through the client during the presigned upload flow, so they come back as untrusted input. Every operation acting on a key on a client's behalf now checks it against `client_id` first.
- `StoredFileService.purge_object`: best-effort removal of an object no record will reference (rejected upload, orphan left by a skipped staging). Failures are logged, never raised, so the caller's own error surfaces.

### Fixed
- `create_from_uploaded` reported every storage failure as "File not found", masking outages, denied calls and credential errors. A missing object is now told apart from a backend failure (`_is_not_found_error`), which is logged and propagated.

## [0.27.0] - 2026-08-05

### Added
- `StoredFile.deleted_at`: soft delete timestamp. A soft-deleted file has its S3 bytes purged but keeps its row as a tombstone, so the `content_hash` still feeds the import idempotency lookup and the audit trail survives. No global read filter is applied — callers serving or listing live files must exclude tombstones, and the schema migration belongs to the consuming application.
- `StoredFileService.soft_delete_file` / `soft_delete_file_sync`: purge the stored bytes and mark the row instead of deleting it. Idempotent on an already tombstoned row. The S3 purge deliberately runs before the commit: on a commit failure the bytes are gone while the row stays unmarked, which is preferable to a row claiming deletion while the bytes remain and the idempotency guard blocks any retry from clearing them.

### Changed
- `AbstractImportService.perform_import` soft deletes the source file after a successful import instead of hard deleting it. The hard delete destroyed the `content_hash`, so `find_active_import` could never match a COMPLETED import and re-imports of the same file were never deduplicated; it also left `FileImport.stored_file_id` dangling.
- The post-import purge no longer runs inside the import's `try` block: the import data is already committed at that point, so a purge failure is logged and swallowed instead of flipping the import to FAILED. A committed import marked FAILED would let a re-import bypass the content-hash idempotency check (FAILED imports are ignored there) and duplicate the data.

### Fixed
- `StoredFileService.delete_file_sync` skipped the S3 purge when the row was already gone, leaving orphaned bytes in the bucket. Both deletion modes now purge the bytes using the detached entity's path when the row cannot be found.

## [0.26.0] - 2026-08-04

### Added
- `AIStreamChunk.reasoning`: reasoning trace of thinking models, carried apart from `content` so it never reaches the user by accident. `MistralProvider._extract_reasoning` reads the `thinking` blocks (both the nested-list and plain-string shapes returned by the API); `_extract_text` still keeps only the `text` blocks.
- Chatbot SSE stream: `reasoning_progress` event carrying only `characters`, the running size of the reasoning trace for the current LLM call (restarts at 0 on each tool iteration). A reasoning model can spend tens of seconds before its first answer token, and the size is enough to prove liveness without publishing the trace. The trace itself is emitted as a `reasoning` event only when `chatbot.expose_reasoning` is set (default `False`): it is a draft naming internal tools and vocabulary a system prompt may forbid showing.
- `MistralProvider._normalize_usage`: maps `usage.prompt_tokens_details.cached_tokens` to the provider-neutral `cache_read_tokens` key already used by the Anthropic provider, so cached-prompt activity is recorded instead of silently reading as zero.
- Anthropic provider: `claude-opus-5`, `claude-sonnet-5` and `claude-fable-5` added to `MODELS`, and to `MODELS_REJECTING_SAMPLING` — the Claude 5 generation rejects `temperature`/`top_p`/`top_k`, which are dropped with a warning instead of forwarded.

### Fixed
- `MistralProvider._cache_key_field` derived `prompt_cache_key` from the whole system prompt, volatile segments included (focus marker, current date, conversation summary, per-turn tool context), so every turn landed in its own cache bucket. The key now hashes only the segments flagged cacheable, and is computed before `_flatten_system` (once flattened, stable and volatile segments cannot be told apart). Several segments with none flagged cacheable yield no key at all, rather than one derived from volatile content.
- `sanitize_llm_messages` preserves system segment boundaries as soon as there are several messages, cacheable or not. Flattening is lossy: a consumer could no longer tell the stable prefix from the volatile tail.
- Anthropic provider: a structured system prompt with no segment flagged cacheable received no `cache_control` breakpoint at all, dropping the system prompt out of the cache — where the single-string shape always caches it. The breakpoint now falls back to the last segment.

## [0.25.0] - 2026-08-01

### Added
- Mistral provider: `reasoning_effort` accepted in `VALID_OPTIONS`, so the option reaches the API instead of being filtered out of the payload. Reasoning models return `content` as a list of typed blocks mixing `thinking` and `text`; `MistralProvider._extract_text` keeps only the `text` blocks, so the reasoning trace never reaches the caller.

### Fixed
- Mistral streaming with reasoning models: a `delta.content` block list was forwarded as-is in `AIStreamChunk.content`, raising `TypeError: can only concatenate str (not "list") to str` in the SSE accumulator and leaking the reasoning trace into the stream. Deltas are now flattened to text; a thinking-only delta yields no content.
- `MistralProvider._parse_response` returns `""` instead of `None` when a response carries no text block (reasoning-only answer, or explicit `content: null`). `AIResponse.content` is typed `str`, and the `len(content)` calls in the non-stop-finish and validation-failure loggers raised a `TypeError` that masked the real `AIValidationError` on truncated reasoning responses.

## [0.24.0] - 2026-07-23

### Added
- `legal` app (`lys.apps.legal`): versioned legal documents with provable, version-bound consent.
  - `LegalDocumentType` (parametric, with a `requires_acceptance` gating flag), `LegalDocumentVersion` (immutable append-only registry, content-hash idempotent publication), `LegalDocumentAcceptance` (append-only consent proof with a self-contained identity snapshot that survives anonymization).
  - Publication at startup via the service `on_initialize` hook (fault-tolerant, per-document session), rendering Markdown to an immutable PDF through `lys.core.utils.pdf` and storing it via the shared storage backend. GDPR data minimization (IP truncation, user-agent capping) applied service-side for all callers.
  - GraphQL: `currentLegalDocument` (public), `acceptLegalDocument` (connected, `lys_creation`), `outstandingLegalAcceptances` (connected). Public REST PDF routes (`/legal/{type}/{language}`, `/legal/versions/{id}`) auto-mounted like the Mollie webhook.
  - Celery tasks: daily anonymization reconciliation (polls `user_auth` over an internal-service GraphQL feed) and retention purge (GDPR art. 17.3.e).
  - `LegalSettings` (`settings.legal`): declared documents (`type → languages → source`), `retention_days`, reconciliation endpoint.
- `user_auth`: internal `anonymizedUsers(since)` relay connection (gated `INTERNAL_SERVICE_ACCESS_LEVEL`) exposing `id` + `anonymized_at`, consumed by the legal reconciliation task.
- `Context.client_ip` / `Context.user_agent`: reusable request-metadata accessors on the GraphQL context.
- `core.utils.storage.get_configured_storage_backend`: shared, memoized backend resolver used by `file_management` and `legal` (removes per-service duplication without coupling the apps).

### Fixed
- `test_graphql_subscription_logic`: annotate the `info` parameter of the subscription test resolver (`info: Info`). Strawberry >= 0.3xx requires the reserved `info` context parameter to be annotated; the unannotated fixture raised `MissingArgumentsAnnotationsError`, breaking the suite on the declared strawberry floor (`>=0.287.0`, used in preprod).

## [0.23.0] - 2026-07-20

### Added
- `lys.core.utils.pdf`: stateless PDF rendering utility. `markdown_to_html` (Python-Markdown with `extra`/`toc`/`sane_lists`), `render_html_to_pdf` (WeasyPrint, optional `base_url` and extra `stylesheets`), `render_markdown_to_pdf` (Markdown → HTML body → Jinja2 layout → PDF), plus the `render_markdown_to_pdf_async` worker-thread wrapper for async callers. Raises `PdfRenderError` (a plain domain exception, not `LysError`) when the optional `pdf` extra is missing or rendering fails.
- `PdfSettings` (`settings.pdf`) with `template_path` (default `/templates/pdf`), resolved like `EmailSettings.template_path`. PDF layout templates load via a Jinja2 `ChoiceLoader`: application templates first, then the lys built-in fallback (`pdf_templates/default.html` + `default.css`, a minimal A4 layout with a `{{ body }}` slot).
- `pdf` optional-dependency extra (`weasyprint>=62`, `markdown>=3.6`), added to the `all` and `test` extras; built-in templates shipped via package data.

## [0.22.0] - 2026-06-26

### Added
- `NotificationService.mark_all_as_read(session, user_id)`: clears every unread notification of a user in a single `UPDATE`, scoped to the user at the database level (independent of frontend pagination). Returns the remaining unread count.
- `mark_all_notifications_as_read` GraphQL mutation (`NotificationMutation`): marks all of the connected user's unread notifications as read. Connected access level, scoped to `connected_user["sub"]`; returns the remaining unread count.

## [0.21.0] - 2026-06-19

### Added
- `AIConversationService._get_focus_context`: overridable hook (returns `None` in the base framework) for a per-turn focus marker — a small, volatile layer-C anchor describing what the user is currently looking at. Injected as the first volatile system segment (after the cacheable layers, before the summary and per-turn context) so it frames the rest without busting the cache.

### Changed
- `ToolExecutor._inject_page_params` now takes `force_ids` (default `True`). `*_id` params are pinned to the page focus only on the service-auth path (no per-user gateway filtering); with a user bearer token (`force_ids=False`) the LLM may override ids to roam across entities, access then being enforced by the user token at the gateway and writes by the confirmation guardrail. `GraphQLToolExecutor` records `_user_authed` at construction and pins ids only when it has no user bearer. Non-id params remain page-focus defaults filled in only when omitted.

### Fixed
- `GraphQLToolExecutor.execute` docstring corrected: it authenticates with the user's bearer token when built with one (gateway applies per-user access filtering), falling back to the service JWT otherwise.

## [0.20.0] - 2026-06-19

### Added
- `AIConversationService._get_stable_context`: overridable hook (returns `None` in the base framework) for a session-stable, cacheable context layer injected as the first system segment, before the page prompt. Consumers override it to push a byte-deterministic per-session map; ordered most-stable-first so a page change does not bust its cache.

### Changed
- `AnthropicProvider` now places one prompt-cache breakpoint per cacheable system layer instead of a single breakpoint on the last cacheable segment. Breakpoints are budgeted under Anthropic's 4-per-request cap (the tools block and the rolling last-message breakpoint each reserve one); when the cacheable layers exceed the remaining budget, the most-stable (earliest) layers keep their breakpoints, since the rolling last-message breakpoint already caches the longest fully-stable prefix.

## [0.19.0] - 2026-06-19

### Added
- Conversation compaction: `AIConversationSummary` entity (`ai_conversation_summary`) holding a rolling summary of older messages, the boundary message it covers (`through_message_id`), the summarization call's cost (model + token/cache fields), and a `completed` flag that doubles as a concurrency guard. `AIConversation.summaries` relationship added.
- `AIConversationService.maybe_enqueue_compaction`: best-effort, off-request-path trigger. When the last turn's real billed prompt size (input + cache read + cache write tokens) exceeds `chatbot.compaction.token_threshold`, a pending summary row is created and a Celery task enqueued. A recent pending row (within `compaction_pending_ttl`) blocks a second enqueue; it never raises so a failure cannot break the turn.
- `AIConversationService.fill_summary` (+ `_load_current_summary`, `_compute_compaction_boundary`, `_render_summary_input`, `discard_pending_summary` / `_sync`): incremental summarization of the slice between the previous and current boundary, merged with the prior summary. `_build_messages` returns only the verbatim window after the current summary boundary; the summary is injected as a volatile (uncached) system segment.
- `summarize_conversation` Celery task: fills a pending summary row off the request path and discards it on failure so the next turn re-enqueues.
- Compaction configuration defaults (locale-neutral, overridable via the ai plugin config): `conversation_summary` endpoint, `chatbot.compaction.{token_threshold, window_messages}`, pending TTL, and a default summary prompt that preserves per-subject facts and writes in the conversation's language.

### Changed
- `AnthropicProvider` rolling cache breakpoint is now gated on the presence of conversation history (a prior assistant turn) rather than on the system-prompt shape, so any multi-turn consumer benefits while one-shot calls pay for no unused cache write.

### Removed
- `cleanup_old_ai_conversations` Celery task and `AIConversationService.delete_old_conversations`: conversation history is now bounded by compaction (summarization) instead of deletion.

## [0.18.0] - 2026-06-18

### Added
- Segmented system prompt with provider prompt-cache breakpoints. `AIConversationService._build_system_prompt` now returns an ordered list of `{"content", "cache"}` segments: the page-specific prompt is stable per page (cacheable) and the dynamic per-request context (company / year / turn) is volatile (uncached), so the volatile tail no longer busts the cache of the stable prefix.
- `sanitize_llm_messages` preserves system-segment boundaries when any segment carries a truthy `cache` flag (content becomes an ordered list of `{"text", "cache"}` blocks); without a cacheable segment it flattens to the historical single string.
- `AnthropicProvider` places cache breakpoints for a structured system: one at the last cacheable system segment, one on the last tool, and a rolling breakpoint on the last message (multi-turn prefix caching). A one-shot string system keeps its single-breakpoint shape.
- `MistralProvider._flatten_system`: flattens a segmented system message back to a single string (Mistral takes a plain string), applied across all chat entry points.

### Removed
- `AIConversationService._get_user_details` / `_get_user_roles_info`: the system prompt no longer injects the user's identity and roles. This removes two DB queries per message and keeps user PII out of cached prompt prefixes (intentional behaviour change).

### Fixed
- `AnthropicProvider.chat_stream` now carries the response model forward from `message_start` to the final chunk, so streamed assistant messages are persisted with their `model` (previously `None` for Anthropic streaming, unlike non-streaming and Mistral).

## [0.17.0] - 2026-06-18

### Added
- `AIMessage.cache_read_tokens` / `AIMessage.cache_write_tokens`: nullable `Integer` columns recording provider prompt-cache usage (Anthropic `cache_read_input_tokens` / `cache_creation_input_tokens`), enabling measurement of cache effectiveness. Provider-agnostic: providers that do not report cache usage leave them `None`.
- `AnthropicProvider` now surfaces prompt-cache token counts in normalized usage (`cache_read_tokens` / `cache_write_tokens`) for both streaming (carried forward from `message_start`) and non-streaming responses. `total_tokens` continues to exclude cache tokens.

### Changed
- `AIConversationService` persists `cache_read_tokens` / `cache_write_tokens` on every assistant message across all chat paths (sync, tool-loop, streaming). Token-column mapping is centralized in the new `AIConversationService._usage_fields(usage)` helper, removing the previously duplicated extraction at each `AIMessage` creation site.

## [0.16.0] - 2026-06-11

### Added
- `StoredFile.content_hash`: nullable, indexed `String(64)` column holding the SHA-256 hex digest of the file content (basis for import idempotency). Null when the content is not available server-side at creation (e.g. presigned-URL upload).
- `StoredFileService.content_hash(data)`: returns the SHA-256 hex digest for in-memory bytes, and `None` for a file-like stream (which is not consumed, to avoid breaking the upload). `upload` / `upload_sync` now populate `content_hash` automatically.
- `StoredFileService.upload` / `upload_sync` accept arbitrary `**entity_fields`, forwarded unchanged to the StoredFile entity (supports subclass-defined columns).
- `FileImportService.find_active_import(session, client_id, content_hash)`: returns the most recent non-failed (PROCESSING/COMPLETED) FileImport for a client whose StoredFile shares the given content hash; returns `None` for a falsy hash. FAILED/SKIPPED/CANCELLED imports are ignored, so a re-import after a failure is always allowed.
- `FileImportService.stage_zip_documents(...)`: generic ZIP import staging engine. Downloads and safely extracts a ZIP (path-traversal / zip-bomb protected), then creates one StoredFile + PENDING FileImport per document. Optional content-hash idempotency (`check_idempotency`) records a SKIPPED FileImport for duplicates (existing in DB or earlier in the same ZIP, the in-batch original taking precedence) instead of re-importing. `max_files` is enforced during extraction (early rejection, bounded memory); per-document errors are isolated so one bad document does not abort the batch; the source ZIP is deleted only on a fully clean run. Idempotency is best-effort (check + insert is not atomic and there is no unique constraint).
- `FILE_IMPORT_STATUS_SKIPPED` file import status constant and fixture.

## [0.15.0] - 2026-06-09

### Added
- Document OCR capability on the AI provider layer. `AIProvider.ocr` / `ocr_sync` are optional methods that default to raising `NotImplementedError`, and `AIService.ocr` / `ocr_sync` walk the endpoint fallback chain — skipping providers that don't support OCR (`NotImplementedError`) or error (`AIError`) — and raise `AIError` only when no provider in the chain succeeds. Takes raw document bytes + MIME type, returns concatenated per-page markdown.
- `MistralProvider.ocr` / `ocr_sync`: OCR via Mistral's dedicated `/ocr` endpoint (model from config, e.g. `mistral-ocr-latest`). Builds a base64 data-URI `document_url` (or `image_url` for `image/*` MIME types) and concatenates the per-page markdown; `include_image_base64` is disabled to keep responses lean.
- `MistralProvider` now sends a stable `prompt_cache_key` (derived from a SHA-1 of the system prompt) on every chat/stream/JSON request. Requests sharing the same system prompt reuse Mistral's prompt cache, lowering cost (cached input billed at ~10%). Omitted when there is no string system message.

## [0.14.0] - 2026-06-09

### Added
- `AnthropicProvider` now sends the system prompt as a `cache_control: {"type": "ephemeral"}` text block, enabling Anthropic prompt caching. When the system block (instructions / catalog / context) is identical across a batch of requests within the 5-minute TTL, cached input tokens are billed at ~10% of the base rate. Sub-minimum prompts simply aren't cached (no error).

### Changed
- `AnthropicProvider` request payload sends `system` as a list of content blocks instead of a bare string (required to attach `cache_control`). No change for callers — the translation is internal.

## [0.13.0] - 2026-06-09

### Added
- `lys.apps.ai.utils.providers.anthropic.AnthropicProvider`: full `AIProvider` implementation for Anthropic's Messages API (chat, chat_sync, streaming, structured JSON). Registered under `provider="anthropic"` in `AIService._providers`; the API key resolves automatically from `_keys["anthropic"]`. Translates the OpenAI/Mistral-shaped flat message list to Anthropic's `system` field + `tool_use`/`tool_result` content blocks in both directions, so no calling code changes when an endpoint switches providers. Structured output uses forced `tool_choice` (Anthropic has no native `response_format`). Known models: `claude-opus-4-8`, `claude-sonnet-4-6`, `claude-haiku-4-5`.

### Fixed
- `AnthropicProvider` drops `temperature`/`top_p`/`top_k` (with a warning) for models that reject them (Opus 4.7+), instead of forwarding them and triggering an HTTP 400; they are still forwarded for models that accept them (e.g. Sonnet 4.6).
- `AnthropicProvider` streaming now carries `input_tokens` from the `message_start` event into the final usage chunk, so streamed responses report complete `prompt_tokens`/`completion_tokens`/`total_tokens` instead of only completion tokens.
- `AnthropicProvider` concatenates multiple `system` messages (blank-line separated, input order preserved) rather than keeping only the last one, matching `sanitize_llm_messages` behavior.

## [0.12.3] - 2026-06-02

### Fixed
- `sanitize_llm_messages` now merges multiple `system` messages into a single index-0 message (contents concatenated with a blank-line separator, input order preserved) instead of keeping the first and silently dropping the rest. This preserves the conversation-level system prompt when an endpoint-level base prompt is prepended on top of it. Empty/falsy system contents are skipped.
- `AIConversationService._build_system_prompt` no longer re-injects `chatbot_config.system_prompt`: it is the same value as `endpoint.system_prompt`, which `AIService` entry points already prepend. With the sanitizer now merging system messages, re-injecting it here would duplicate the base prompt in the final merged system message.

## [0.12.2] - 2026-05-26

### Fixed
- `Entity.created_at` / `updated_at` previously used `server_default=func.now()`, which Postgres resolves to `transaction_timestamp()` (frozen at transaction start). Multiple rows inserted in the same transaction shared the same value, making `ORDER BY created_at` non-deterministic. Replaced with Python-side `default=lambda: datetime.now(UTC)`, evaluated per row at INSERT/UPDATE time. Cross-DB (works on Postgres and SQLite, the latter used by the test suite).
- `AIConversationService._build_messages` now orders by `(created_at, id)` instead of `created_at` alone, providing a stable tiebreaker for rows with identical timestamps. Together with the per-row timestamp fix, this resolves the Mistral "Unexpected role 'tool' after role 'system'" error that surfaced when conversation history rows were replayed in a non-deterministic order.

### Added
- `lys.apps.ai.utils.message_sanitizer.sanitize_llm_messages`: provider-agnostic enforcer of the LLM message-ordering contract (Mistral/OpenAI/Anthropic). Keeps at most one `system` at index 0, reattaches each `tool` message immediately after the `assistant` whose `tool_calls[].id` matches, drops orphan `tool` messages, and injects a synthetic placeholder for any `assistant.tool_calls[]` entry left without a response. Applied as a defense-in-depth boundary in all `AIService.chat*` entry points.

## [0.12.1] - 2026-05-21

### Fixed
- `GraphQLToolExecutor._handle_navigate` stored `created_at` / `expires_at` with the deprecated naive `datetime.utcnow()`, while `AIGuardrailService.confirm_action` compares `expires_at` against `datetime.now(UTC)`. Confirming a pending navigation raised `TypeError: can't compare offset-naive and offset-aware datetimes`. Both fields are now stored as timezone-aware (`datetime.now(UTC)`), matching `guardrails.py`.

## [0.12.0] - 2026-05-21

### Changed
- `UserService.get_by_email` and `AuthService.get_user_from_login` now perform case-insensitive lookups (`func.lower()` on the column compared against a lowercased, stripped input). Recovers legacy mixed-case rows and matches the RFC 5321 convention. Both accept `None` and resolve to no user instead of raising.
- `UserService._validate_and_prepare_user_data` and `UserService.update_email` normalize the address (`strip().lower()`) before persisting, so newly written rows always match the case-insensitive lookup.
- `LoginInputModel.validate_login` lowercases the login at the Pydantic boundary (was strip-only), keeping input normalization consistent with `CreateUserInputModel.validate_email` and `UpdateUserEmailInputModel.validate_email`.
- `UserFixtures.format_email_address` normalizes the seeded address so fixture-loaded rows always match the case-insensitive lookup.
- BREAKING (API): the `requestPasswordReset` GraphQL mutation now takes `inputs: RequestPasswordResetInput!` (with a normalized `EmailStr` field) instead of a bare `email: String!`. Clients must update their queries from `requestPasswordReset(email: $email)` to `requestPasswordReset(inputs: {email: $email})`.

### Added
- `RequestPasswordResetInputModel` (Pydantic) and `RequestPasswordResetInput` (Strawberry): validate the email as `EmailStr` and normalize it at the boundary so the service-layer lookup matches existing rows regardless of input casing.

## [0.11.0] - 2026-05-05

### Changed
- BREAKING (operational): user `access_token` cookie is now an opaque UUID resolved server-side via Redis (`AccessTokenStore`) instead of a JWT carrying claims inline. Fixes silent cookie drop for users whose claims push the JWT past the RFC 6265 4096-byte browser limit. Existing access cookies become invalid on deploy; the refresh flow re-issues a new opaque cookie transparently.
- `UserAuthMiddleware` resolves tokens through `AccessTokenStore` instead of decoding a JWT; XSRF semantics unchanged.
- `AuthService.login` accepts an optional `request` and revokes any stale access token from the previous session before issuing a new one (symmetry with `refresh_access_token`).
- SSO link flow resolves the connected user via `AuthService.resolve_access_token` instead of decoding the cookie inline.

### Added
- `AccessTokenStore` (`lys/apps/user_auth/modules/auth/store.py`): server-side opaque token store keyed under `lys:access_token:` with TTL aligned on `access_token_expire_minutes`.
- `AuthService.resolve_access_token(token_id)` and `AuthService.revoke_access_token(token_id)` public hooks for callers outside the auth module.
- Server-side revocation on logout and refresh: a leaked access cookie cannot be replayed until TTL — it is deleted immediately.

## [0.10.0] - 2026-05-05

### Added
- Add `NotificationSeverity` parametric entity (`INFO` / `SUCCESS` / `WARNING` / `ERROR`) with fixtures, GraphQL node and `allNotificationSeverities` query
- Add `severity_id` FK on `NotificationType` (server_default `INFO`, indexed) and expose `severity` resolver on `NotificationTypeNode`
- Add `is_read` and `severity_id` filters on the `allNotifications` query

### Changed
- BREAKING: `NotificationBatchNode.type_id` scalar replaced by a `type` resolver returning `NotificationTypeNode` (read severity via `type.severity` and id via `type.id`)
- Set licensing notification fixtures' severity (`LICENSE_GRANTED`/`SUBSCRIPTION_PAYMENT_SUCCESS` → SUCCESS, `LICENSE_REVOKED`/`SUBSCRIPTION_CANCELED` → WARNING, `SUBSCRIPTION_PAYMENT_FAILED` → ERROR)

### Fixed
- Relay connection pagination: truncate Strawberry overfetch when its size exceeds `expected + 1` (observed overfetch=21 for expected=10) instead of only handling the `+1` case

## [0.9.1] - 2026-04-27

### Changed
- Expose `finish_reason` field on `AIResponse` and propagate it from `MistralProvider._parse_response` (covers `chat`, `chat_sync`, `chat_json`, `chat_json_sync`)
- Add Mistral structured-output observability: warn when `finish_reason` is non-stop (e.g. `length`, `content_filter`) and log Pydantic validation failures with finish_reason / completion_tokens / content length context

## [0.9.0] - 2026-04-27

### Changed
- Switch `MistralProvider.chat_json` / `chat_json_sync` to Mistral's native `response_format: json_schema` (strict) mode; remove obsolete schema-injection helper `AIProvider._inject_schema_in_messages`

## [0.8.2] - 2026-04-04

### Fixed
- Filter disabled webservices from `accessible_webservices` query, preventing `enabled=False` webservices from appearing in user-accessible lists

## [0.8.1] - 2026-04-03

### Fixed
- Add `id` tiebreaker to Relay connection pagination to guarantee stable ordering across pages

## [0.8.0] - 2026-04-03

### Added
- Add `StoredFileNode` GraphQL node for stored file entity
- Add `FileImportNode`, `FileImportTypeNode`, `FileImportStatusNode`, and `ActiveFileImportsCountNode` GraphQL nodes for file import module
- Add `FileImportQuery` with `all_file_imports` connection and `active_file_imports_count` field
- Add unit tests for file import nodes and webservices

### Changed
- Fix `ActiveFileImportsCountNode` to use `ServiceNode[FileImportService]` instead of `ServiceNode[Service]`

## [0.7.2] - 2026-04-03

### Changed
- Rename `ai_conversations` table to `ai_conversation` and `ai_messages` table to `ai_message` to follow singular naming convention
- Document singular table naming convention as mandatory in Architecture Rules

## [0.7.1] - 2026-04-01

### Fixed
- Re-raise exceptions in `AbstractImportService.perform_import` after setting FAILED status, so Celery correctly detects task failures and can retry

## [0.7.0] - 2026-03-31

### Added
- Add `head_object` and `download_range` methods to `StorageBackend` abstract class and `S3StorageBackend` implementation (async + sync variants)
- Add input validation on byte range parameters in `download_range`
- Add unit tests for all new storage methods (16 tests)

## [0.6.5] - 2026-03-28

### Changed
- Move notification user filtering from webservice query to `Notification.user_accessing_filters` classmethod, leveraging framework OWNER_ACCESS_LEVEL

### Added
- Unit tests for notification entities (NotificationType, NotificationBatch, Notification)

## [0.6.4] - 2026-03-16

### Fixed
- Protect `add_tool_result` DB calls in agent loop with try/except to prevent cascade failures when saving tool errors

## [0.6.3] - 2026-03-13

### Fixed
- Pass `access_token` to context tool functions for authenticated GraphQL calls
- Fix orphaned user message on streaming provider error (delete with error handling)
- Fix Mistral provider streaming error handling (read response body before raising)
- Fix `logger.debug` indentation for context tools when `access_token` is absent

## [0.6.2] - 2026-02-25

### Added
- `ai` and `all` optional dependency groups in pyproject.toml

## [0.6.1] - 2026-02-25

### Fixed
- Fix `AttributeError` in `_ensure_super_user`: call `database.get_session()` instead of non-existent `database.session()`
- Add `spec=DatabaseManager` to database mock in tests to prevent silent attribute errors on MagicMock

## [0.6.0] - 2026-02-24

### Added
- Auto-creation of initial super user at startup via `_ensure_super_user()` in AppManager
- `super_user_email` and `super_user_language` settings in AppSettings for configurable super user provisioning
- Password is randomly generated with `secrets.token_urlsafe`; user must reset via forgot-password flow
- Production-grade code standards section in CLAUDE.md

### Changed
- Removed hardcoded super user from `UserDevFixtures` dev fixture
- Super user creation is now idempotent: skips if user already exists, never updates or deletes

## [0.5.0] - 2026-02-23

### Added
- AI streaming support via `chat_with_tools_streaming` with SSE (Server-Sent Events)
- `AIStreamChunk` dataclass for structured streaming responses from providers
- `MistralProvider.chat_stream()` for async streaming via httpx
- `GraphQLToolExecutor.register_special_tool()` for extensible special tool dispatch
- Guard clauses in `chat_with_tools_streaming` for JWT claim validation
- Unit tests for streaming helpers, providers, special tools, and conversation services

### Changed
- Extracted `_prepare_chat_context()` to eliminate setup duplication between streaming and non-streaming paths
- Refactored `GraphQLToolExecutor` special tools from if/elif chain to dictionary dispatch
- Refactored `MistralProvider._handle_error_status()` out of `_parse_response()`
- Sanitized error messages in `chat_with_tools` and `chat_with_tools_streaming` to prevent internal details leaking to clients
- Downgraded debug-level tool/stream logs from INFO to DEBUG
- Replaced hardcoded `provider="mistral"` with dynamic provider tracking from stream chunks
- Updated coverage badge from 79% to 80%

## [0.4.1] - 2026-02-22

### Changed
- Refactored `lys_delete` to use `create_strawberry_field_config` directly instead of `lys_typed_field`
- Materialized `stream`/`stream_scalars` results in `ThreadSafeSessionProxy` to prevent asyncpg concurrent operation errors
- Exposed `create_strawberry_field_config` as public API in `fields.py`
- Added coverage calculation step (unit + integration + e2e) with README badge update to commit workflow in CLAUDE.md
- `refactor:` commits now trigger a patch version bump

## [0.4.0] - 2026-02-13

### Added
- Alembic migration helper (`lys.core.migrations`) with `configure_alembic_env()` for standardized migration setup
- Alembic CLI wrappers: `run_migrate`, `run_makemigrations`, `run_db_status`, `run_db_stamp` with auto-discovery of `alembic.ini`
- Secure ZIP extraction utility (`lys.core.utils.zip`) with ZIP Slip, ZIP bomb, and per-file size protections
- Configurable `relay_max_results` on `AppSettings` (default 100), passed to `StrawberryConfig`
- `alembic>=1.15.0` dependency
- Unit tests for migrations, Alembic CLI wrappers, ZIP utilities, and relay_max_results
- `create_all_tables()` test helper in `tests/fixtures/database.py`

### Changed
- Removed `initialize_database()` from `DatabaseManager` (Alembic now handles schema migrations)
- Removed database initialization phase from `_app_lifespan`
- XSRF mismatch log no longer exposes token values
- Test fixtures use `create_all_tables()` helper instead of `initialize_database()`
- Updated coverage badge from 77% to 79%
- Updated README testing section with E2E tests and combined coverage commands

## [0.3.0] - 2026-02-12

### Added
- SSO authentication app (`sso`) with Google/Microsoft provider support
- `UserSSOLink` entity linking users to external SSO providers
- `SSOAuthService` with OAuth2 flow, session management via Redis key-value store
- SSO callback REST endpoints (link mode + signup mode)
- `create_client_with_sso_owner` in organization and licensing `ClientService`
- `CreateClientWithSSOInput` / `CreateClientWithSSOInputModel` for SSO signup
- `create_client_with_sso` GraphQL mutation (public, unlicenced)
- PubSubManager key-value operations: `set_key`, `get_key`, `delete_key`, `get_and_delete_key`
- `authlib` and `httpx` dependencies for OAuth2 flows
- Licensing `notification` module registered in `__submodules__`
- Unit tests for SSO endpoints, auth service, models, nodes, and pub/sub KV operations
- Integration tests for SSO link service
- Additional unit tests improving combined coverage to 77%

### Changed
- Email dispatch decoupled from batch creation: `_create_and_send_emails` renamed to `_create_emails`, sending delegated to `send_pending_email` Celery task
- `trigger_event` dispatches `send_pending_email.delay()` per email after session commit
- `send_pending_email` upgraded to `bind=True` with retry logic (`max_retries=3`)
- `UserService.create_user` accepts `password=None` for SSO-only users
- `AuthService.login` handles SSO-only users (no password) with constant-time rejection
- Notification dispatch failures in `trigger_event` now log and continue instead of retrying

## [0.2.0] - 2026-02-11

### Added
- Role-based and organization-scoped email dispatch via `EmailingBatchService` override chain
- `RecipientResolutionMixin` (base), `RoleRecipientResolutionMixin` (user_role), `OrganizationRecipientResolutionMixin` (organization)
- `emailing_type_role` association table linking `EmailingType` to `Role` (many-to-many)
- Extended `EmailingType` entity with `roles` relationship in user_role app
- `EmailingTypeFixtures` base class with `format_roles` for role-aware fixture loading
- `EmailingTypeFixturesModel` Pydantic model for fixture validation with optional `roles`
- Organization-scoped `EmailingBatchService` with `organization_data` parameter
- Per-recipient `private_data` enrichment in `_create_and_send_emails` / `_create_and_send_emails_sync`
- `trigger_event` Celery task: unified event handler for emails and notifications
- Jinja2 base template (`_base.html`) with blocks for consistent email layout
- Licensing emailing fixtures with `context_description` and role assignments
- 5 licensing email templates (EN/FR): license_granted, license_revoked, subscription_payment_success/failed, subscription_canceled
- Minimum 75% combined coverage threshold rule in CLAUDE.md
- Integration tests for role-based and organization-scoped batch dispatch
- Unit tests for all mixins, batch service, emailing entities, templates, fixtures, email context, and trigger_event task (220+ new tests)

### Changed
- Refactored all 16 email templates to extend `_base.html` with block inheritance
- `email_context` in licensing services now includes all template variables (front_url, client_name, plan_name, etc.)
- Registered `emailing` module in `user_role` and `organization` app `__submodules__`
- Updated coverage badge in README.md from 75% to 77%

### Fixed
- `RoleRecipientResolutionMixin` fallback to `Base.metadata.tables` when `user_role` is a raw Table (not a registered entity)
- `EmailingTypeFixturesModel.roles` now optional (default `[]`) to support emailing types without role dispatch
- Missing `await` on `session.execute()` for association table inserts in async context

## [0.1.0] - 2026-02-10

Initial release of the Lys framework.

### Added

**Core Framework**
- Component-based architecture with automatic registration (`@register_entity`, `@register_service`, `@register_fixture`, `@register_node`, `@register_query`, `@register_mutation`)
- `Entity` base class with auto-generated UUID primary keys and audit timestamps
- `ParametricEntity` base class for reference data with string IDs
- `EntityService` with built-in CRUD operations, field validation, and mass-assignment protection
- `EntityFixtures` with parametric (disable strategy) and business (delete strategy) fixture loading
- Component loading order: entities → services → fixtures → nodes → webservices
- Registry locking after each component phase for deterministic behavior
- Last-registered-wins override pattern for app composition
- `override_webservice()` and `disable_webservice()` for metadata modification
- `configure_component_types()` for selective loading (API server vs Celery worker)
- Parallel query execution via `EntityService.execute_parallel()`

**GraphQL API**
- Strawberry GraphQL integration with Relay support (Global IDs, cursor pagination)
- Five operation decorators: `@lys_getter`, `@lys_connection`, `@lys_creation`, `@lys_edition`, `@lys_delete`
- `@parametric_node` for auto-generated ParametricEntity nodes
- `EntityNode` and `ServiceNode` base classes with lazy relationship loading
- Pydantic input validation via Strawberry integration
- Order-by support with `order_by_attribute_map`
- Multiple schema support with automatic routing
- GraphQL federation schema support
- Schema export functionality
- Query depth limiting, alias limiting, schema introspection disabled in production

**Authentication (`user_auth` app)**
- JWT-based authentication with access and refresh tokens
- Cookie-based token transmission (HttpOnly, Secure, SameSite)
- XSRF token validation (enabled by default)
- Refresh token rotation (enabled by default)
- Progressive rate limiting on login attempts
- Login attempt tracking and audit trail
- User status management (enable/disable)
- Password reset with one-time tokens
- Email verification system
- JWT secret key strength validation at startup
- Constant-time password comparison and user enumeration prevention

**Role-Based Access Control (`user_role` app)**
- Role entity with webservice assignments
- Role-based permission checking via JWT claims
- `ROLE_ACCESS_LEVEL` for webservice access control

**Organization & Multi-Tenancy (`organization` app)**
- Client (tenant) entity with owner access
- `ClientUser` and `ClientUserRole` for organization membership
- `OrganizationPermission` with JWT-based organization-scoped access
- Row-level filtering by `client_id` for multi-tenant data isolation
- Tenant column safety check preventing accidental data leaks
- `ORGANIZATION_ROLE_ACCESS_LEVEL` for organization-scoped webservices

**Licensing (`licensing` app)**
- License plans and versioned plan rules
- Subscription management with user quotas
- License verification integrated into JWT claims
- Mollie payment integration
- `LicensingAuthService` filtering webservices by license status

**File Management (`file_management` app)**
- S3 storage integration with presigned URLs
- File import system with status tracking
- Thread-safe GraphQL sessions for file operations

**AI Integration (`ai` app)**
- AI conversation and message management
- GraphQL tool generation from webservices
- AI guardrails with confirmation workflow for risky operations
- Text improvement service
- Frontend navigation and actions support

**Notification System**
- Redis pub/sub for real-time notifications
- GraphQL subscriptions support
- Notification batching

**Service-to-Service Communication**
- `ServiceAuthMiddleware` and `InternalServicePermission`
- `ServiceAuthUtils` for short-lived service JWT tokens with instance identity
- Webservice registration flow at startup
- `INTERNAL_SERVICE_ACCESS_LEVEL` for internal-only endpoints

**Security**
- Pluggable permission chain (Anonymous → JWT → Organization)
- Row-level filtering (OWNER and ORGANIZATION_ROLE access)
- `SecurityHeadersMiddleware` for HTTP security headers
- Global API rate limiting middleware with Redis support
- Secure cookie defaults (HttpOnly, Secure, SameSite=Lax)
- HMAC-based XSRF token comparison
- Debug mode restricted to DEV environment
- SSL/TLS enforcement for PostgreSQL connections
- Audit logging on sensitive entity access and super user bypass
- Search input sanitization before ILIKE queries
- Open redirect and SSRF prevention on success URLs
- Random generation for dev fixture passwords

**Testing**
- 75% combined test coverage (unit + integration)
- pytest-forked integration for SQLAlchemy registry isolation
- Forked coverage collection via monkey-patched `forked_run_report`

**Documentation**
- Developer guides: creating an app, entities and services, GraphQL API, permissions
- FRS documentation: authentication, JWT permissions, internal service communication, webservice management