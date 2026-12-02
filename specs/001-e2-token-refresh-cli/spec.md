# Engineering Specification: CLI support for ExternalV2 (E2) OAuth2 token refresh in `weni channel`

**Repository**: weni-cli (weni-ai/weni-cli) — backend (Python CLI; no server component)

**Feature Branch**: `001-e2-token-refresh-cli`

**Created**: 2026-12-01

**Status**: Draft (no open questions; Flows internal API assumptions verified in code)

## Origin Without Product Spec

- Product Spec: none
- Problem: Courier is adding opt-in OAuth2 access-token refresh for ExternalV2 (`E2`) channels, driven by new string keys in the channel config (weni-ai/courier PR #343). Today `weni channel create` and `update` send those keys unvalidated and uncoerced, so a YAML boolean, a YAML number, a wrongly typed `token_refresh_config` field or a missing cross-field value makes Courier ignore the feature silently or fail every send permanently, and `weni channel get` cannot display the keys safely (`send_authorization` is unmasked while `token_refresh_enabled` and `token_refresh_type` are masked).
- Acceptance criteria:
  - **AC-01**: `weni channel create` with token refresh configured as a YAML object sends `token_refresh_config` as a compact JSON string and every other refresh key as a string.
  - **AC-02**: Each invalid refresh configuration (Courier parsing rules 2 to 8 and the typed `token_refresh_config` fields) is rejected before any API call, with a message that names the field, and the command exits non-zero.
  - **AC-03**: A YAML boolean or number given for a string-typed refresh key never reaches the API as a non-string: it is converted to a string or rejected with a message that names the key.
  - **AC-04**: `weni channel update --config-file` validates the config merged with the stored one and sends only the file's keys (normalized). It warns, without blocking, when the file would overwrite `send_authorization`, `refresh_token` or `expires_in` on a channel that already has refresh enabled.
  - **AC-05**: `weni channel get` masks `send_authorization` and the secret parts of `token_refresh_config` by default, shows `token_refresh_enabled` and `token_refresh_type` unmasked, and shows everything with `--show-secrets`.
  - **AC-06**: A channel definition or config file that carries none of the `token_refresh_enabled`, `token_refresh_type` and `token_refresh_config` keys, and any channel that is not `E2`, behaves exactly as today in `create` and `update` (no new validation, no rewritten value) and as today in `get`, except that `send_authorization` is masked. `update` without any refresh-related key in the file makes no extra request.
  - **AC-07**: Four conditions produce a warning and never fail the command: `send_authorization` not starting with `Bearer `, `when.expired` true without `expires_in_field` or `expires_in_default`, `status_codes` containing a code other than 401 and 403, and an `expires_in` that looks like a duration (below 1e9).
  - **AC-08**: No error, warning or default output of this feature prints a secret (`client_secret`, `refresh_token`, access token, `body`, header values, credentials in the token URL) and nothing is logged.
  - **AC-09**: `docs/user-guide/channels.md`, `docs/utils/commands-glossary.md` and `CHANGELOG.md` are updated, and the `pyproject.toml` version is bumped to the matching minor.

## Scope in This Repository

**This repository implements**:

- Validation and normalization of the E2 token-refresh keys in `weni channel create` (channel definition YAML) and `weni channel update --config-file` (YAML or JSON), including the fetch-merge-validate step of `update`.
- Non-blocking warnings for the four conditions of AC-07.
- Display rules of `weni channel get` for `send_authorization`, `token_refresh_enabled`, `token_refresh_type` and `token_refresh_config`.
- Documentation, glossary, changelog and version bump.

**Out of scope here**:

- Calling the token endpoint and any `weni channel refresh` command (the CLI only writes the initial state and displays it).
- Courier, Mailroom, Flows and the CLI backend (`weni-ai/weni-cli-backend`) code. Courier owns the runtime behavior; the Courier `Authorization: [REDACTED]` send-log change is mentioned in docs only.
- Channel types other than `E2`; OAuth flows other than `custom` and `refresh`.
- Calling the full `validate_channel_definition_schema` from `create` (see Implementation Decisions).
- Any change to ticketer behavior or to `weni_cli/validators/ticketer_definition.py`.
- `list` and `delete`.

**Depends on** (contract owned elsewhere, pinned):

- Courier contract, commit `227ad237b576265d2dd7f157ad2302a5b7b24125` of weni-ai/courier, which is the source of truth for keys, types, rules and error texts: [`specs/009-externalv2-oauth2-refresh/spec.md`](https://github.com/weni-ai/courier/blob/227ad237b576265d2dd7f157ad2302a5b7b24125/specs/009-externalv2-oauth2-refresh/spec.md) (Contracts, Parsing rules, Header format change), [`data-model.md`](https://github.com/weni-ai/courier/blob/227ad237b576265d2dd7f157ad2302a5b7b24125/specs/009-externalv2-oauth2-refresh/data-model.md), [`contracts/e2-token-refresh.md`](https://github.com/weni-ai/courier/blob/227ad237b576265d2dd7f157ad2302a5b7b24125/specs/009-externalv2-oauth2-refresh/contracts/e2-token-refresh.md), [`handlers/externalv2/token_refresh.go`](https://github.com/weni-ai/courier/blob/227ad237b576265d2dd7f157ad2302a5b7b24125/handlers/externalv2/token_refresh.go), [`handlers/externalv2/doc.md`](https://github.com/weni-ai/courier/blob/227ad237b576265d2dd7f157ad2302a5b7b24125/handlers/externalv2/doc.md). A later Courier change to these rules requires an amendment of this spec.
- Assumption A1 (verified in `weni-cli-backend` at `e8a0799`, `app/api/v1/routers/channels.py`, `app/api/v1/models/requests.py`, `app/clients/flows_client.py`): the CLI backend does not allowlist or coerce config keys. `CreateChannelRequestModel.channel_definition` and `UpdateChannelRequestModel.config` are `dict[str, Any]`; create forwards `json.dumps(config)` as the `data` form field to the Flows internal endpoint; GET proxies the Flows channel unmasked; PATCH proxies `config` to Flows and relies on Flows to merge. It also binds every channel call to `X-Project-Uuid` (`_load_project_channel`).
- Assumption A2 (verified in code): the Flows internal channel API keeps unknown E2 config keys on create, and merges a PATCHed `config` shallowly by top-level key without coercing values.
  - Create: `weni/internal/channel/serializers.py` (`CreateChannelSerializer`) posts the `data` JSON to the type's claim view; the E2 claim view (`temba/channels/types/externalv2/views.py`, weni-ai/flows at `557f212cbf2ef700089156939458e10347adb3da`) does `config.update(<data object>)` and stores `config` as is, with no allowlist and no coercion. JSON types are preserved, so a string stays a string and a number stays a number. That is why the CLI has to send strings.
  - Update: `UpdateChannelSerializer.update` (weni-ai/rapidpro-apps at `ba7801aa36ad79813b990c425ffb5c66f571d589`, `weni/internal/channel/serializers.py`) runs `merged = dict(instance.config or {}); merged.update(validated_config)` on PATCH, which is a shallow merge by top-level key. A PUT would replace the whole config, but the CLI backend always uses PATCH (`FlowsClient.update_channel`), so a nested `token_refresh_config` is replaced as a whole string and keys not sent are kept.
  - Read: `ChannelSerializer` returns `config` unmasked (supports A4).
  - If the CLI backend ever switched `update_channel` to PUT, the delta design would break and this spec would need an amendment.
- Assumption A3: the Courier release with PR #343 is deployed before anyone enables the keys; an older Courier ignores them silently. The CLI can ship before Courier because writing the keys is harmless to an older Courier. Docs state the prerequisite.
- Assumption A4: `GET api/v1/channels/<uuid>` returns the stored config with secrets in clear. `weni channel get --show-secrets` already relies on it (masking is client-side, `mask_secrets` in `weni_cli/commands/channel_get.py`), and the proxy in A1 adds no masking.

## Current State

- `weni_cli/commands/channel_create.py` — `ChannelCreateHandler.execute` loads the YAML with `load_channel_definition` and calls `CLIClient.create_channel` with the loaded mapping. It does not call `validate_channel_definition_schema`. `CLIClient.create_channel` (`weni_cli/clients/cli_client.py:371`) sends only `channels[0]` to `POST api/v1/channels`.
- `weni_cli/validators/channel_definition.py` — `validate_channel_definition_schema` (not called by `create`), `load_yaml_file` (uses `yaml.safe_load`), `load_channel_definition`. `AVAILABLE_CHANNEL_TYPES = ["E2"]`.
- `weni_cli/commands/channel_update.py` — loads the config file with `load_yaml_file`, requires a non-empty mapping, and sends it as is through `CLIClient.update_channel` (`cli_client.py:411`, `PATCH api/v1/channels/<uuid>`). No fetch, no validation.
- `weni_cli/commands/channel_get.py` — `mask_secrets` replaces, at any depth, the value of any key containing `token`, `secret`, `password` or `key` with `****`, unless `--show-secrets` is passed. Hence `send_authorization` is shown, and `token_refresh_enabled`, `token_refresh_type` and the whole `token_refresh_config` are masked.
- `weni_cli/validators/ticketer_definition.py` — the precedent: `_validate_and_serialize_token_refresh`, `_parse_token_refresh_config`, `_validate_int64_string`, `token_refresh_enabled`. It differs from the E2 contract in ways listed under Implementation Decisions, so it is read for reference and not imported.
- `weni_cli/formatter/formatter.py` — `Formatter.print_error_panel` and `print_warning_panel` already exist; the warning panel is currently unused by the channel commands.
- `weni_cli/cli.py:192` — `update` help text says config keys are merged; `get` help describes `--show-secrets` as masking "tokens, secrets or keys".
- Error exit behavior today: handlers print an error panel and `return`; `weni_cli/cli.py` catches `Exception` around every handler and echoes it. Both paths exit with code 0 (`tests/test_channel_get.py::test_get_channel_command_reports_errors` asserts it).
- Tests: `tests/test_channel_get.py`, `tests/test_channel_update.py` patch `CLIClient` and `Formatter`; there is no `tests/test_channel_create.py`. `weni_cli/validators/tests/test_ticketer_definition.py` is the nearest analogue for refresh-rule tests. `requests_mock` is already used in `tests/test_project_push.py` and `weni_cli/clients/tests/test_cli_client.py`.
- Docs: `docs/user-guide/channels.md` documents only `create`; `docs/utils/commands-glossary.md` lists only `weni channel create`; `docs/user-guide/ticketers.md` "OAuth2 token refresh" is the text to adapt, not copy.
- Version `3.10.1` in `pyproject.toml`; latest changelog entry `[3.10.1]`.

## Technical Approach

### Components Affected

| Component | Change | Why |
|-----------|--------|-----|
| `weni_cli/validators/channel_token_refresh.py` | new | Pure functions: detect whether token refresh is configured, normalize the seven keys, apply the Courier parsing rules to a config, and collect warnings. Returns `(result, error)` / `list[str]`; no I/O, no printing. |
| `weni_cli/commands/channel_create.py` | modified | After loading the YAML, run the refresh step on `channels[0].config` when `channel_type == "E2"`; print warnings; on error print the error panel and exit 1 before creating `CLIClient`. |
| `weni_cli/commands/channel_update.py` | modified | When the file contains a refresh-related key, `GET` the channel, and for `E2` normalize, merge, validate, warn; send only the normalized file keys. |
| `weni_cli/commands/channel_get.py` | modified | `send_authorization` always masked; for `E2`, `token_refresh_enabled` and `token_refresh_type` exempt from the marker rule; `token_refresh_config` parsed and partially masked. |
| `weni_cli/cli.py` | modified | Help text of `channel update` and `channel get --show-secrets` only. |
| `weni_cli/validators/tests/test_channel_token_refresh.py` | new | Unit tests of every rule, coercion and warning. |
| `tests/test_channel_token_refresh.py` | new | Command-flow tests (`CliRunner`, `requests_mock`) for `create`, `update`, `get`. |
| `tests/test_channel_get.py`, `tests/test_channel_update.py` | modified | Regression cases that pin AC-06 and the new masking of `send_authorization`. |
| `docs/user-guide/channels.md`, `docs/utils/commands-glossary.md`, `CHANGELOG.md`, `pyproject.toml` | modified | AC-09. |

Not modified: `weni_cli/validators/ticketer_definition.py`, `weni_cli/clients/cli_client.py` (the existing `get_channel`, `create_channel`, `update_channel` are enough), `channel_list.py`, `channel_delete.py`.

### Flow

Shared definitions (in `channel_token_refresh.py`):

- The **seven keys**: `token_refresh_enabled`, `token_refresh_type`, `token_refresh_config`, `refresh_token`, `expires_in`, `client_id`, `client_secret`.
- **Configured**: a config is configured when at least one of `token_refresh_enabled`, `token_refresh_type`, `token_refresh_config` is present. `refresh_token`, `expires_in`, `client_id` and `client_secret` are generic names, so they alone never activate the feature. A config that is not configured is returned untouched (AC-06).
- **Enabled**: after trim and lower-casing, `token_refresh_enabled` is `true`, `1` or `yes` (Courier's set). A non-string stored value counts as absent, as it does in Courier.
- **Layer 1, normalize the supplied keys** (create: the whole config; update: the file's keys). Always applies to a configured config, even when disabled: type shape, `token_refresh_config` syntax and typed fields, `expires_in` format, `token_refresh_enabled` value set. Output: the normalized mapping, or a field-specific error.
- **Layer 2, parsing rules on the effective config** (create: the normalized config; update: stored config overlaid with the normalized file keys). Applies only when the effective config is enabled, in Courier's order: (2) type is `custom` or `refresh`; (3) `token_refresh_config` non-empty JSON object that decodes into the typed fields; (4) `url` required; (5) `when.match` empty or `any`; (6) `custom` requires a non-empty `body`; (7) `refresh` requires a non-empty `refresh_token`; (8) `expires_in`, when non-empty, is a base-10 int64 string. Disabled or absent means no layer-2 check (rule 1).
- **Warnings** (AC-07) are computed on the effective config, only when enabled, after both layers pass.

`weni channel create <file>`:

1. Existing: project check, `load_channel_definition`.
2. If `channels` is a non-empty list, `channels[0]` is a mapping with `channel_type == "E2"` and a mapping `config`, and the config is configured: run layer 1 then layer 2 on `channels[0].config`. Any other shape goes through untouched, exactly as today (`CLIClient.create_channel` keeps raising its existing `ValueError`).
3. Error: error panel, exit 1, no `CLIClient` created. Success: replace `channels[0].config` with the normalized mapping, print one warning panel when there are warnings, then call `create_channel` as today.

`weni channel update <uuid> --config-file <file>`:

1. Existing checks and file load. If the file has none of the seven keys or `send_authorization`, or no `--config-file` is given, the flow is exactly today's (no extra request).
2. Otherwise `CLIClient.get_channel(uuid)` under the existing spinner. A `RequestError` (including 401 and 404) prints an error panel with the message and exits 1; no PATCH is sent.
3. If the channel's `channel_type` is not `E2`, send the file as is. If it is `E2` and the merged config `{**stored, **file}` is configured: layer 1 on the file's seven keys, then layer 2 on `{**stored, **normalized_file}`.
4. Overwrite warning: when the stored config was enabled, the merged config is enabled, and the file contains `send_authorization`, `refresh_token` or `expires_in`. The message names the keys and says Courier rewrites them after each refresh and that a stale value can break a rotating refresh-token chain.
5. `PATCH` with `config` equal to the file's mapping, with the seven keys normalized and every other key as written. Never the merged config.

`weni channel get <uuid>` renders the config as JSON in the existing panel, with these changes:

- `send_authorization` is added to an explicit always-masked key set (any channel type, any depth).
- For `channel_type == "E2"`: `token_refresh_enabled` and `token_refresh_type` are shown as stored (default mode); `token_refresh_config` is parsed and rendered as a nested object, with these parts masked as `****`: `body` (when non-empty), every value of `headers` (names stay), the user info and every query-parameter value of `url` (host, path, parameter names stay). Everything else (`when`, `method`, field names such as `token_field`, `expires_in_default`) is shown. The generic marker rule is not applied inside it, otherwise `token_field` would be masked. A value that cannot be parsed as a JSON object is rendered as `****` by default and as written with `--show-secrets`.
- `refresh_token` and `client_secret` stay masked by the existing marker rule; `expires_in` and `client_id` stay visible.
- With `--show-secrets` nothing is masked; `token_refresh_config` is still rendered parsed.
- Other channel types: unchanged apart from `send_authorization`.

### Rejected Alternatives

- **Extract a shared core used by the ticketer and channel validators**: see Implementation Decisions (duplication chosen, with justification).
- **Call the full `validate_channel_definition_schema` from `create`**: it would start rejecting definitions the backend accepts today (it requires `schemes`, `receive_template` and others), a behavior change unrelated to this feature (Principle VII).
- **Send the merged config on `update`**: the backend would receive stale copies of `send_authorization`, `refresh_token` and `expires_in` that Courier rewrites after each refresh, overwriting refreshed state. Only the delta is sent.
- **Always fetch the channel on `update`**: would add a request to every config update, including channels without refresh, against AC-06.
- **Mask by adding an `authorization` marker to `SECRET_KEY_MARKERS`**: substring markers are broad and would change the masking of unrelated keys of other channel types; an explicit key set is precise.
- **Reuse the generic `mask_secrets` recursion for `token_refresh_config`**: it would mask `token_field`, `refresh_token_field` and `expires_in_field`, hiding the field names the operator needs to read.
- **Validate stored values of the merged config again with layer 1**: stored values written out of band (a JSON number, for example) would block unrelated updates. Layer 1 runs only on what the user supplies; layer 2 reads stored values with Courier's semantics.

## Contracts

| Interface | Change | Version impact | Backward compatible |
|-----------|--------|----------------|---------------------|
| Channel definition YAML (`channels[0].config`, `E2`): `token_refresh_enabled`, `token_refresh_type`, `token_refresh_config` (object or JSON string), `refresh_token`, `expires_in`, `client_id`, `client_secret` | added, optional | minor | yes: a definition without the three activating keys is untouched |
| `weni channel create`: token-refresh validation, normalization, warnings, non-zero exit on its validation errors | modified | minor | yes: only definitions that carry the new keys are affected, and those did not work before |
| `weni channel update --config-file`: same keys, merge-validate, delta, overwrite warning, extra `GET` when the file has a refresh-related key or `send_authorization`, non-zero exit on its errors | modified | minor | yes: files without those keys behave as today |
| `weni channel get` output: `send_authorization` masked by default | modified | minor | yes with a stated exception: the value was shown before and is now `****`. It is a credential, so this is a fix of Principle II, not an interface to preserve; `--show-secrets` restores the old output |
| `weni channel get` output: `E2` `token_refresh_enabled` and `token_refresh_type` readable; `token_refresh_config` parsed with partial masking | modified | minor | yes: these keys were masked before, so nothing that was readable disappears |
| `weni channel get --show-secrets` shows `token_refresh_config` as a nested object instead of a string | modified | minor | yes for readers of the text; a script that parsed the string must read an object (documented in the changelog) |
| Python import surface | added: `weni_cli.validators.channel_token_refresh` | minor | yes |
| `weni channel create/update/get` option names, argument names | unchanged | none | yes |

**Normalization contract** (the part of this change that is a schema). Values sent to the API for the seven keys:

| Key | Accepted input | Sent as | Rejected with an error naming the key |
|-----|----------------|---------|----------------------------------------|
| `token_refresh_enabled` | string; bool; integer `0` or `1` | the string unchanged; `true` / `false`; `"1"` / `"0"` | a string that, after trim and lower-casing, is not one of `true`, `1`, `yes`, `false`, `0`, `no`; any other type or integer |
| `token_refresh_type` | string | as written | a non-string; (enabled only) a value that is not `custom` or `refresh` after trim and lower-casing |
| `token_refresh_config` | mapping, or a string holding a JSON object | compact JSON string: `json.dumps(obj, separators=(",", ":"), ensure_ascii=False)`, key order kept | any other type; a string that is not valid JSON, or not a JSON object; a mapping with non-string keys or a value JSON cannot represent (an unquoted YAML date, for example); a typed-field violation (below) |
| `refresh_token`, `client_id`, `client_secret` | string | as written | any non-string, with the hint to quote the value |
| `expires_in` | string; integer (not bool) | the string unchanged; the decimal string of the integer | a float, a bool, a string that is not an ASCII base-10 integer (`[+-]?[0-9]+` after trim), a value outside int64; an empty string counts as absent |

Why only two keys are converted: YAML 1.1 scalar parsing is lossy for unquoted credentials (`007` becomes `7`, `010` becomes `8`, `1e3` becomes a float, `yes` becomes `true`). Converting a number into a credential would silently send a wrong secret, so credentials must be quoted. `token_refresh_enabled` and `expires_in` are the two keys where a bare scalar is the natural way to write them and the conversion is lossless.

`token_refresh_config` typed fields (a wrong type is a permanent send error at Courier, so each is checked at layer 1, also when disabled; `null` or absent means unset):

| Field | Type | Notes |
|-------|------|-------|
| `when` | object | |
| `when.match` | string | layer 2 (enabled): empty or `any`, case-insensitive, trimmed |
| `when.status_codes` | list of integers | not bool, not float, not numeric string |
| `when.body_contains` | list of strings | |
| `when.expired` | bool | not the string `"true"` |
| `method`, `url`, `body`, `token_field`, `refresh_token_field`, `expires_in_field` | string | `url` must start with `http://` or `https://` (layer 2); anything else cannot be called by Courier |
| `headers` | map of strings | |
| `expires_in_default` | integer | not float (`7200.0` fails Courier's int64 decode), not bool, not string |

Key names inside `token_refresh_config` are matched case-sensitively in lower case. Courier's Go decoder matches them case-insensitively; the CLI requires the canonical spelling so that `URL` is reported as a missing `url` rather than accepted on one side and not the other. Unknown keys are kept as written.

**Error message format**: `Channel at index <i>: 'config.<path>' <what is wrong> in the channel definition file` for `create` (matching `validate_channel_definition_schema`), and `'config.<path>' <what is wrong> in the config file` or `... in the config after merging with the stored channel config` for `update`. A message never includes a value from the input (Principle II).

**Warning texts** (one panel, one bullet per condition, English, `Formatter.print_warning_panel`):

1. `send_authorization` is empty or does not start with `Bearer `. With refresh enabled Courier always sends `Authorization: Bearer <raw token>`, so a value such as `Basic xyz` is sent as `Bearer Basic xyz`.
2. `token_refresh_config.when.expired` is true but neither `expires_in_field` nor a positive `expires_in_default` is set. The stored expiry never moves forward and every message triggers a refresh.
3. `when.status_codes` contains <codes> besides 401 and 403. Listing other statuses can deliver the same message twice.
4. `expires_in` (<value>) is below 1000000000, which looks like a duration. It must be an absolute unix timestamp in seconds.
5. (update only) The file sets <keys>, which Courier rewrites after each refresh. A stale value overwrites the refreshed state and can break a rotating refresh-token chain.

**Consumers affected**: users of `weni channel create`, `update` and `get` and their CI scripts; they are told through `CHANGELOG.md` and the docs. Nothing else consumes these interfaces.

## Data Model and Migrations

- **Local state (`~/.weni_cli`)**: unchanged. No store key is added, renamed or removed.
- **Remote channel config** (written through the CLI backend to Flows, read by Courier): the seven keys above, all strings, `token_refresh_config` compact JSON. `update` sends a delta, so every other stored key, and the values Courier rewrites after a refresh, are untouched (depends on the shallow PATCH merge, A2).

**Migrations**: none. A channel configured by this CLI version is readable by the previous CLI version (it displays the keys with the old masking) and by an older Courier (which ignores the keys).

## Non-Functional Requirements

### Peak Load

Not applicable as a service peak: Principle XVII's project exception applies, because the CLI is a single-user process and this change adds no long-running component. The added load is bounded per invocation: at most one extra `GET api/v1/channels/<uuid>` in `weni channel update --config-file`, and none in `create` and `get`. No time window applies.

### Observability

The CLI logs nothing and this change adds no logging. Results are reported through `Formatter` panels: error panel on failure, warning panel for the non-blocking conditions, success panel as today. No error, warning or output carries a secret or a value from the input; messages name fields, key names, status codes and the non-secret `expires_in` number only. The failure of the extra `GET` surfaces the existing `RequestError` message (`Failed to get channel: ...`). No new correlation identifier is introduced; `request_id` handling in `CLIClient` is unchanged (see Constitution Alignment, III).

### Failure Handling

- **Validation failures** (layers 1 and 2): error panel, exit code 1, before any request. Safe to re-run.
- **Extra `GET` in `update`**: uses `CLIClient._make_request`, whose timeout is the existing `(10, None)`. A `RequestError` (401, 403, 404, 5xx) is caught by the handler, printed in an error panel, and aborts the command with exit code 1 and no PATCH. Any other exception (a `requests` connection error, for example) propagates to the existing `except Exception` in `weni_cli/cli.py`, as in every command today. There is no retry: the repository has no retry policy yet and adding one is outside this change; the failure is recoverable by re-running (Constitution Alignment, XVI).
- **`PATCH` and `POST`**: unchanged; not retried (non-idempotent without a deduplication key, per the Principle XVI project exception).
- **Check-then-act race in `update`**: Courier can refresh between the `GET` and the `PATCH`. The consequence is limited to validating against a slightly stale config, because the delta never contains the keys the file did not carry, except those the user chose to write (covered by warning 5).
- **Malformed responses**: a `GET` response whose `config` is not a mapping is treated as an empty config for display and merge; a `token_refresh_config` that cannot be parsed is rendered `****` in `get` and read as absent-or-invalid (a layer-2 error when enabled) in `update`.

### Security and Authorization

- **Trust boundary**: the YAML/JSON file (`yaml.safe_load`, existing `load_yaml_file`), the `GET` response (parsed with `json.loads` and type checks, never evaluated) and the command arguments. Everything is validated in `weni_cli/validators/channel_token_refresh.py` before the API call (Principle XIII). `json.loads` is called with `parse_constant` rejecting `NaN` and `Infinity`, which Go's decoder also rejects.
- **No outbound call to the token URL**: the CLI never contacts `token_refresh_config.url`, so the URL needs no SSRF handling here. It is only checked for an `http(s)://` prefix.
- **Authorization**: enforced server-side. The CLI backend binds each channel call to `X-Project-Uuid` and checks the channel's org (A1); the CLI does not work around a 401 or 403 (Principle XIV). No destructive action is added.
- **Secrets**: `client_secret`, `refresh_token`, access tokens, `body`, header values and URL credentials are masked by default in `get`, never echoed by errors or warnings, and never logged. The URL path is not masked because the CLI cannot tell a secret segment from a normal one; the docs say so. Fixtures use obviously fake values.

## Test Strategy

| Success / acceptance criterion | How this repository proves it |
|--------------------------------|-------------------------------|
| AC-01 compact JSON and string values | Flow: `CliRunner` invokes `weni channel create` on a YAML file with `token_refresh_config` as a nested object (`custom` and `refresh` examples); `requests_mock` captures `POST api/v1/channels` and the test asserts `channel_definition.config.token_refresh_config` is the exact compact JSON string and the other keys are strings. A second case passes `token_refresh_config` as a JSON string and expects the same output. |
| AC-02 each invalid configuration rejected | Unit, parametrized over each Courier rule and each typed field: missing/invalid type; empty or invalid JSON; non-object JSON; missing `url`; non-http `url`; `when.match: all`; `custom` without `body` (empty and whitespace); `refresh` without `refresh_token`; `expires_in` non-int64, underscore, non-ASCII digit, float, out of range; each typed field with a wrong type (`status_codes` with bool, float, string; `expires_in_default: 7200.0`; `expired: "true"`; `headers` with a non-string value; `when` as a string). Flow: for `create` and for `update`, a representative subset asserts that no HTTP call is made (`requests_mock` history empty or GET only), the error panel names the field, and the exit code is 1. Rule order is covered by a config that violates two rules and expects the earlier one. |
| AC-03 bool/number coercion | Unit: `token_refresh_enabled` bool true/false, int 1/0, `"yes"`, `"on"` rejected, int 2 rejected; `expires_in` int becomes decimal string, float and bool rejected; `client_id`, `client_secret`, `refresh_token` given as number or bool rejected with the quote hint. Flow: a YAML with `token_refresh_enabled: true` and `expires_in: 1774132800` shows strings in the captured POST body. |
| AC-04 update merge, delta, overwrite warning | Flow with `requests_mock` for `GET` and `PATCH`: (a) stored channel enabled `refresh` with `refresh_token`, file sets only `token_refresh_enabled: "true"` and passes; (b) stored channel has no `url`, file sets enabled and type, command fails with the `url` error and no PATCH; (c) file switches type to `refresh` while stored `refresh_token` is empty, fails; (d) file carries `send_authorization` on an enabled channel: PATCH happens, the body is exactly the file's keys (not the merged config), and the warning panel is printed; (e) same file on a channel that is not yet enabled while the file enables it: no overwrite warning; (f) file disables refresh: no layer-2 checks; (g) `GET` returns 401/403/404/500: exit 1, no PATCH. |
| AC-05 get masking | Flow and unit: default output masks `send_authorization`, `refresh_token`, `client_secret`, `body`, header values, URL user info and query values; shows `token_refresh_enabled`, `token_refresh_type`, `when`, `method`, `token_field`, `refresh_token_field`, `expires_in_field`, host, path, `expires_in`, `client_id`. `--show-secrets` shows all, with the config as a nested object. An unparsable `token_refresh_config` is `****` by default and raw with `--show-secrets`. |
| AC-06 unchanged behavior | Flow and regression: `create` on a definition with no activating key (including one carrying `client_id: 123` as a number) sends the loaded mapping byte for byte; a non-`E2` definition with refresh keys is untouched; `update` with a file without refresh-related keys makes no GET (`requests_mock` history); `update` on a `WAC` channel with a refresh key sends the file as is; `get` on a `WAC` channel with `token_refresh_enabled` still masks it; existing `tests/test_channel_get.py` and `tests/test_channel_update.py` stay green, and a new case pins `send_authorization` masked on a `WAC` channel. |
| AC-07 warnings never block | Unit: each of the four conditions (and its negative) on create and update configs, plus a combined case. Flow: a config triggering all four still succeeds (POST sent), exit code 0, one warning panel listing four bullets. |
| AC-08 no secret in output | Flow: fixture secrets (`fake-client-secret`, `fake-refresh-token`, `fake-body-secret`, `fake-header-secret`, `fake-url-password`) must not appear in the captured output of any error, warning or default `get` case. A unit test asserts error strings are built without input values. |
| AC-09 docs, glossary, changelog, version | A test reads `pyproject.toml` and asserts the version equals the top `CHANGELOG.md` heading (`3.11.0`), and that the glossary contains `weni channel get` and `weni channel update`. Docs content is checked in review against the list in Rollout. |

**Flow coverage**: `create` from YAML file to the captured POST body; `update` from config file through GET, merge, validation, warnings and the captured PATCH body; `get` from the stubbed GET to the rendered panel; each end to end through `CliRunner` against the `weni` group.

**Failure paths covered**: every validation rule at layers 1 and 2; GET failure in `update` (401, 403, 404, 500 as `RequestError`, exit 1, no PATCH); missing project; missing token; non-mapping config in the GET response; unparsable stored `token_refresh_config`; refusal paths required by Principle IX (no token, no project selected, 401/403 from the API) for the two commands that gain a request or a validation step.

**Stubbed at the boundary**: the CLI backend, at the HTTP layer with `requests_mock` (`POST`, `GET`, `PATCH` on `api/v1/channels`), and `Store` as the existing tests do, so the real `~/.weni_cli` is never read or written. The existing channel tests that patch `CLIClient` stay as they are; the new flow tests do not mock the validator, the handler or the client.

## Rollout and Rollback

- **Order**: ship the CLI by pushing a SemVer tag after merge. The CLI may release before the Courier release that contains PR #343, because older Courier ignores the keys. The docs state that enabling refresh requires that Courier release, The Flows pass-through of the keys and the shallow merge are verified (A2), so no Flows change is needed.
- **Staged enablement**: none needed in the CLI; the feature is inert unless the user writes the keys. First real use should be one pilot channel, observed with `weni channel get` and the Courier logs.
- **Rollback**: downgrade the CLI (`pip install weni-cli==3.10.1`). Channels already configured keep working because the stored shape is Courier's own. The old `get` shows `send_authorization` and masks the three `token_*` keys again. No migration to reverse.
- **Done means in production**: a user configures an E2 channel with refresh through the released CLI, and the channel keeps sending past the access token's expiry with no manual rotation, while the refreshed keys survive a later `weni channel update` that does not carry them.
- **Release**: version `3.11.0` in `pyproject.toml`, `CHANGELOG.md` entry `[3.11.0] - <date>` with Added (create/update validation and normalization, warnings, `get` display, docs) and Changed (`get` masks `send_authorization`; `--show-secrets` shows `token_refresh_config` as an object), referencing the pull request (Principle XIX).
- **Documentation content** (AC-09): `docs/user-guide/channels.md` gains "OAuth2 token refresh (E2)" with: prerequisite (Courier release); the seven keys and types; the `token_refresh_config` shape with the E2 semantics; the `custom` and `refresh` examples adapted from the Courier contract; the normalization and quoting rules; `update` merge, delta and overwrite behavior; `get` masking and `--show-secrets`; the four warnings; and these caveats: the header is always `Bearer <raw token>`; `when.body_contains` matches only non-2xx partner responses; `expires_in` is an absolute unix timestamp; `expires_in_field` must be a positive whole JSON number in the token response and a JSON string such as `"3600"` counts as absent, so `expires_in_default` applies; only 401 and 403 are recommended in `status_codes`; Courier rewrites `send_authorization`, `refresh_token` and `expires_in`; refresh-token rotation across Courier workers is last-write-wins; URL path segments are not masked; Courier stores the `Authorization` header as `[REDACTED]` in E2 send logs. It adds short `get` and `update` subsections for the commands the file did not cover. The glossary row of `channel create` is updated and rows for `channel get` and `channel update` are added. The `list` and `delete` rows are out of scope.

## Constitution Alignment

| Principle | How this spec complies | Exception + justification |
|-----------|------------------------|---------------------------|
| II. Security and Secrets | Secrets are masked by default in `get`, including the new `send_authorization` and the secret parts of `token_refresh_config`; errors and warnings never echo input values; nothing is logged; no new dependency; YAML parsed with `yaml.safe_load`. | none |
| III. Observability and Diagnosable Errors | Every failure is reported with context and a non-zero exit; nothing is swallowed. | Departure: no correlation identifier is added, and `CLIClient.get_channel` re-raises `RequestError` without `request_id` today. That wrapper is existing code outside this change (Principle VII); the identifier is surfaced wherever the existing client already carries it. |
| IV. Code Clarity and Language | All messages, help text, docs and comments in English; comments explain why (for example, why Python's `int()` is not used for `expires_in`). | none |
| V. Proportional Design | One new validator module, no framework, no configuration flag; layering respected (Click command in `cli.py`, handler in `commands/`, validation in `validators/`, existing client). Duplication of the ticketer core is chosen over a premature shared abstraction. | none |
| VI. Explicit Over Clever | Named constants for the type set, enabled values, off values, the `Bearer ` prefix, the always-masked key set, the `****` mask, the 1e9 duration threshold, the allowed status codes (401, 403), `expires_in` regex and the seven key names. | none |
| VII. Contained Changes | The ticketer module, `cli_client.py`, `list` and `delete` are untouched; the full schema validation of `create` is explicitly not enabled. The `cli.py` edit is help text only. | none |
| VIII. Verification Integrity | New flow tests stub only the HTTP boundary (`requests_mock`) and `Store`, and exercise the real validator, handler and client. Hermetic, no real `~/.weni_cli`. | none. Existing channel tests that patch `CLIClient` are not modified beyond the stated regression cases. |
| IX. Tests Exercise Flows | `create`, `update` and `get` each have `CliRunner` flow tests covering success, failure and refusal paths (no token, no project, 401/403). `create` gains its first test file. | none |
| X. Versioned Contracts | Additive keys and behavior are a minor bump (`3.11.0`) with a changelog entry; the schema is backward compatible for every definition without the activating keys. | Departure: `get` now masks `send_authorization`, which changes output that was readable. Justification: the value is a credential and Principle II requires masking; `--show-secrets` restores it; the changelog lists it under Changed. |
| XIII. Never Trust External Input | The file, the GET response and the arguments are validated for type, format, range and business rules in `weni_cli/validators/` before any write call. | none |
| XIV. Explicit, Scoped Authorization | Authorization stays on the server (project-bound CLI backend); no 401/403 workaround; no destructive action added. | none |
| XV. Fail Gracefully and Predictably | Validation errors are human-readable panels with exit code 1; the extra request fails the command cleanly, with no PATCH. | Departure: the extra `GET` inherits the existing `(10, None)` timeout (read timeout unbounded), a known gap listed in the constitution. Changing `CLIClient` timeouts is outside this change and would affect every command. |
| XVI. Bounded Retry Over REST | `POST` and `PATCH` are not retried, per the project exception. | Departure: the extra `GET` is idempotent and the rule says transient failures MUST be retried, but the repository has no retry policy (a known gap) and building one is a cross-cutting change. The failure aborts before any write and is recoverable by re-running. |
| XVII. Bounded Load and Scalability | At most one extra `GET` per `update`; no fan-out. | Project exception for the stateless and peak-load rules applies (single-user process). |
| XIX. Changelog Maintenance | `CHANGELOG.md` entry `3.11.0` in Keep a Changelog format, matching `pyproject.toml` and the release tag. | none |

## Implementation Decisions

- **Duplicate the parse/validate core instead of extracting a shared module.** Chosen: a self-contained `weni_cli/validators/channel_token_refresh.py`; `ticketer_definition.py` is not touched. Justification, all verified in code: (1) the two contracts diverge on at least five rules, so a shared core would need a flag or hook for each: `body_contains` matches any status for the ticketer and only non-2xx for E2; the ticketer pops `body` and injects `Content-Type` for `refresh`, Courier ignores `body` and sets the default itself; the ticketer checks only the type of `headers`, E2 checks every typed field; the ticketer reads `expires_in` with Python `int()`, which accepts `1_000` and non-ASCII digits that Go's `ParseInt` rejects; the messages carry a ticketer index prefix. (2) The two come from separate services (Mailroom and Courier) whose contracts evolve independently; Courier's own spec rejects a shared package with Mailroom for the same reason. (3) Sharing would require editing the ticketer path to preserve its exact behavior, a refactor outside this change (Principle VII). (4) The remaining common part is small: a set of three strings and a few lines of JSON handling. Principle V allows incidental duplication when extraction creates premature coupling. If a third consumer appears, extraction is revisited then. The stricter E2-only rules (typed fields for every field, integer-only `expires_in_default`, ASCII int64, `http(s)` URL) live in the channel validator.
- **`create` validates only the token-refresh part, only for `channels[0]` of type `E2`.** `CLIClient.create_channel` sends only `channels[0]`, so only it is checked. `validate_channel_definition_schema` is not called, because it could reject definitions the backend accepts today. Enabling it is a separate change.
- **Coercion policy**: see the Normalization contract. Convert `token_refresh_enabled` (bool, 0/1) and `expires_in` (int) only; reject everything else that is not a string; never convert a credential.
- **Explicit off values are accepted, other unknown values are rejected.** Courier treats any value other than `true`, `1`, `yes` as off, so `token_refresh_enabled: enabled` or `"on"` would silently disable the feature. The keys are new, so rejecting them cannot break an existing definition.
- **Layers, "configured" and merge**: as in Flow. `update` merges shallowly by top-level key, mirroring the backend (A2); `token_refresh_config` in the file replaces the stored string as a whole.
- **`update` sends the normalized file mapping, not the merged config**, and fetches the channel only when the file has a seven-key or `send_authorization` entry.
- **Non-zero exit for the new error paths**: after printing the panel the handler raises `SystemExit(1)`. `click.exceptions.Exit` cannot be used because it subclasses `RuntimeError` and `weni_cli/cli.py` catches `Exception` and exits 0. Existing error paths in these handlers keep their current behavior; aligning them is a separate change.
- **Overwrite warning condition**: stored enabled, merged enabled, and the file contains one of the three Courier-maintained keys. Seeding the initial state while enabling is not a warning, and setting a manual token on a channel the same file disables is not either.
- **Exactly the four requested warnings plus the overwrite warning**. Considered and not added: unknown keys inside `token_refresh_config` (typos such as `status_code` are ignored by Courier), and `when.expired` true with no `expires_in` stored (no proactive refresh happens until a response matches). Both are cheap to add later without changing any contract.
- **`when.expired` without a default**: `expires_in_field` counts as set when it is a non-empty string after trim; `expires_in_default` counts as set when it is a positive integer. A zero or negative default is treated as unset, as Courier does.
- **`custom` body check**: non-empty after trim. Courier tests `body == ""`, so a whitespace-only body would pass there; it can never be a valid token request, so the CLI rejects it (the ticketer does the same).
- **`refresh_token` check**: non-empty after trim, as in Courier.
- **`refresh` with a `body` in the config is kept as written.** It is ignored by Courier; `get` masks it by default. The CLI does not strip it, unlike the ticketer.
- **`expires_in_field` strictness is a response-time rule.** Courier ignores a JSON string like `"3600"` in the token response. The CLI cannot see the response, so this is documented rather than validated; the config-time strictness is the typed-field table.
- **Display**: the refresh-aware `get` rules apply only to `E2` channels. `send_authorization` masking applies to every channel type, because the key exists for E2 only and masking a credential never loses information.
- **Warnings are printed before the API call** and only after validation passes, in one panel.
- **Stored values read with Courier's semantics** in layer 2: a non-string stored value counts as absent.
- **Changelog PR reference** is filled when the pull request is opened.
