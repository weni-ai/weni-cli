# Data Model: E2 OAuth2 token refresh in `weni channel`

**Feature**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md) | **Contract**: [contracts/channel-token-refresh.md](./contracts/channel-token-refresh.md)

This feature persists nothing locally. `~/.weni_cli` is unchanged. The data below is the in-memory
shape that the validator works on and the remote channel config that the CLI writes through the
CLI backend to Flows (read by Courier).

## Entities

### Refresh keys (E2 channel config)

The seven keys the feature recognizes in `channels[0].config` (create) or in the update config file.

| Key | Type sent to API | Role |
|-----|------------------|------|
| `token_refresh_enabled` | string `"true"` / `"false"` (or `"1"` / `"0"` when given as `0`/`1`) | Activating key |
| `token_refresh_type` | string `custom` or `refresh` (as written) | Activating key |
| `token_refresh_config` | compact JSON object string | Activating key; refresh request description |
| `refresh_token` | string | Credential; Courier rewrites it after each refresh |
| `expires_in` | decimal int64 string | Absolute unix timestamp (seconds); Courier rewrites it |
| `client_id` | string | Credential-like, visible in `get` |
| `client_secret` | string | Credential, masked in `get` |

`refresh_token`, `client_id` and `client_secret` are generic names, so they never activate the feature
alone. The activating keys are the first three.

### TokenRefreshConfig (value of `token_refresh_config`)

A JSON object. Typed fields (checked at layer 1, also when disabled; `null` or absent means unset):

| Field | Type | Checked where |
|-------|------|---------------|
| `when` | object | layer 1 |
| `when.match` | string; empty or `any` when enabled | layer 1 type, layer 2 value |
| `when.status_codes` | list of integers (not bool, float or numeric string) | layer 1 |
| `when.body_contains` | list of strings | layer 1 |
| `when.expired` | bool (not the string `"true"`) | layer 1 |
| `method`, `url`, `body`, `token_field`, `refresh_token_field`, `expires_in_field` | string | layer 1; `url` must start with `http://` or `https://` (layer 2) |
| `headers` | map of strings | layer 1 |
| `expires_in_default` | integer (not float, not bool, not string) | layer 1 |

Key names are matched case-sensitively in lower case. Unknown keys are kept as written.

### ChannelRefreshState (the effective config the rules run on)

Derived, never stored:

- **Configured**: at least one of `token_refresh_enabled`, `token_refresh_type`, `token_refresh_config`
  is present in the config under inspection.
- **Enabled**: after trim and lower-casing, `token_refresh_enabled` is `true`, `1` or `yes`. A non-string
  stored value counts as absent.
- **Effective config**:
  - create: the normalized `channels[0].config`.
  - update: `{**stored, **normalized_file}`.

### ValidationResult

- `error`: one message, or none. Format: `Channel at index <i>: 'config.<path>' <what is wrong> in the
  channel definition file` (create), or `'config.<path>' <what is wrong> in the config file` / `... in the
  config after merging with the stored channel config` (update). Never contains an input value.
- `warnings`: list of up to five texts (see contract). Computed only when enabled, after both layers pass.

## Validation rules

### Layer 1: normalize supplied keys

Runs on what the user supplies (create: whole config; update: file keys) for any configured config.

1. `token_refresh_enabled`: string (trim, lower) in `{true, 1, yes, false, 0, no}`, or bool, or integer `0`/`1`.
   Sent as `true`/`false` for bool/integer, string unchanged otherwise. Other values rejected.
2. `token_refresh_type`: must be a string. When enabled, after trim and lower-casing, `custom` or `refresh`.
3. `token_refresh_config`: mapping, or a string that decodes to a JSON object. Other types, invalid JSON,
   non-object JSON, non-string keys, values JSON cannot represent, and typed-field violations are rejected.
   Output: compact JSON, `separators=(",", ":")`, `ensure_ascii=False`, key order kept.
   `json.loads` rejects `NaN` and `Infinity` via `parse_constant`.
4. `refresh_token`, `client_id`, `client_secret`: must be strings. Non-strings rejected with a hint to quote.
5. `expires_in`: string or integer (not bool). Integer becomes its decimal string. Strings must match
   `[+-]?[0-9]+` after trim and fit int64. Floats and bools rejected. Empty string counts as absent.

### Layer 2: parsing rules on the effective config

Runs only when the effective config is enabled, in this order (first failure wins):

1. Type is `custom` or `refresh`.
2. `token_refresh_config` is a non-empty JSON object decoding into the typed fields.
3. `url` is required and starts with `http://` or `https://`.
4. `when.match` is empty or `any`.
5. `custom` requires a non-empty (after trim) `body`.
6. `refresh` requires a non-empty (after trim) `refresh_token`.
7. `expires_in`, when non-empty, is a base-10 int64 string.

### Warnings (only when enabled, after both layers pass)

1. `send_authorization` empty or not starting with `Bearer `.
2. `when.expired` true, with neither a non-empty `expires_in_field` (after trim) nor a positive integer
   `expires_in_default`.
3. `when.status_codes` contains a code other than 401 or 403.
4. `expires_in` below 1000000000 (looks like a duration).
5. Update only: the file sets `send_authorization`, `refresh_token` or `expires_in`, the stored config was
   enabled, and the merged config is enabled.

## State transitions

The CLI performs no state machine. The only transition the CLI writes is the initial state of a channel:

```
(no refresh keys) --create/update with enabled + type + config--> (enabled)
(enabled)         --update with token_refresh_enabled false-----> (disabled; no layer-2 checks)
```

Courier owns the runtime transitions (refreshing `send_authorization`, `refresh_token`, `expires_in`).
The CLI never writes these after a refresh; `update` sends only the file's keys.

## Relationships

- `create`: definition file -> `channels[0].config` -> layer 1 -> layer 2 -> normalized config -> POST.
- `update`: config file + stored config (GET) -> layer 1 on file keys -> layer 2 on merged -> delta
  (normalized file keys only) -> PATCH.
- `get`: stored config (GET) -> display masking (E2 refresh rules, `send_authorization`, generic markers).
