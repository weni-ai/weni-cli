# Contract: E2 token refresh in `weni channel`

**Feature**: [spec.md](../spec.md) | **Data model**: [data-model.md](../data-model.md)

This CLI exposes its interface through the channel definition YAML, the `update` config file, and
command output. This file defines the parts this feature adds or changes. Option and argument names of
`weni channel create`, `update` and `get` are unchanged.

## 1. Channel definition YAML (`weni channel create`)

Applies to `channels[0]` when `channel_type` is `E2`. Keys are optional. A definition without
`token_refresh_enabled`, `token_refresh_type` and `token_refresh_config` is untouched.

```yaml
channels:
  - name: "Partner API"
    channel_type: E2
    schemes: ["external"]
    config:
      # ... existing required E2 fields ...
      token_refresh_enabled: "true"
      token_refresh_type: refresh            # custom | refresh
      token_refresh_config:                  # object or JSON string
        method: POST
        url: "https://partner.example.com/oauth/token"
        headers:
          Content-Type: application/x-www-form-urlencoded
        when:
          match: any
          status_codes: [401]
        token_field: access_token
        expires_in_field: expires_in
      refresh_token: "<quoted-value>"
      expires_in: 1774132800                  # absolute unix timestamp, seconds
      client_id: "<quoted-value>"
      client_secret: "<quoted-value>"
      send_authorization: "Bearer <token>"
```

### Accepted input and what is sent

| Key | Accepted input | Sent as |
|-----|----------------|---------|
| `token_refresh_enabled` | string `true`/`1`/`yes`/`false`/`0`/`no` (case-insensitive, trimmed); bool; integer `0` or `1` | string unchanged, or `"true"`/`"false"`, or `"1"`/`"0"` |
| `token_refresh_type` | string | as written (enabled: must be `custom` or `refresh`) |
| `token_refresh_config` | mapping, or string holding a JSON object | compact JSON string |
| `refresh_token`, `client_id`, `client_secret` | string | as written |
| `expires_in` | string matching `[+-]?[0-9]+` after trim and fitting int64; integer (not bool) | string |

Rejected: any other type for these keys. Credentials are never converted, because YAML 1.1 is lossy for
unquoted values (`007` becomes `7`, `yes` becomes `true`).

## 2. `weni channel create`

| Situation | Result |
|-----------|--------|
| No activating key, or not `E2` | Request body is the loaded mapping, byte for byte as today. No new validation. |
| Layer 1 or layer 2 fails | Error panel naming the field, exit code 1, no `POST`. |
| Valid, with warnings | Warning panel (one panel, one bullet per warning), then `POST` with normalized config, success panel, exit 0. |
| Valid, no warnings | `POST` with normalized config, success panel, exit 0. |

## 3. `weni channel update <uuid> --config-file <file>`

| Situation | HTTP requests | Result |
|-----------|---------------|--------|
| File has none of the seven keys and no `send_authorization` | `PATCH` only, as today | Unchanged behavior. |
| File has a refresh-related key, channel is not `E2` | `GET`, then `PATCH` with the file as written | Unchanged; no validation. |
| File has a refresh-related key, channel is `E2`, validation fails | `GET` only | Error panel naming the field, exit 1, no `PATCH`. |
| `GET` fails (401, 403, 404, 5xx) | `GET` only | Error panel with `Failed to get channel: ...`, exit 1, no `PATCH`. |
| Valid | `GET`, then `PATCH` with the normalized file keys only (never the merged config) | Success panel, exit 0; overwrite warning printed when condition 5 applies. |

The `PATCH` body is `{"config": <normalized file mapping>}` plus any `name`/`address` given on the command line.

## 4. `weni channel get <uuid>`

Config is rendered as indented JSON inside the existing panel.

| Key | Default output | `--show-secrets` |
|-----|----------------|------------------|
| `send_authorization` | `****` (any channel type, any depth) | value |
| `token_refresh_enabled`, `token_refresh_type` (E2 only) | as stored | as stored |
| `token_refresh_config` (E2 only) | parsed object; masked parts: `body` (when non-empty), every `headers` value, URL user info, every URL query value | parsed object, nothing masked |
| `token_refresh_config` not parseable as an object | `****` | as written |
| `refresh_token`, `client_secret` | `****` (existing marker rule) | value |
| `expires_in`, `client_id` | as stored | as stored |
| Other keys, non-E2 channels | existing marker rule | existing behavior |

Shown unmasked by default: `when`, `method`, field names (`token_field`, `refresh_token_field`,
`expires_in_field`), `expires_in_default`, URL host, URL path, parameter names.

The URL path is not masked, because the CLI cannot tell a secret path segment from a normal one. The
docs state this.

## 5. Warnings (never block; exit 0)

1. `send_authorization` is empty or does not start with `Bearer `. Courier always sends `Authorization: Bearer <raw token>`.
2. `token_refresh_config.when.expired` is true, but neither `expires_in_field` nor a positive `expires_in_default` is set.
3. `when.status_codes` contains `<codes>` besides 401 and 403.
4. `expires_in` (`<value>`) is below 1000000000. It must be an absolute unix timestamp in seconds.
5. (`update` only) The file sets `<keys>`, which Courier rewrites after each refresh. A stale value can break a rotating refresh-token chain.

Warning text never contains a secret, a header value, a body or a token. `<value>` in warning 4 is the non-secret timestamp.

## 6. Error messages

- Format: `Channel at index <i>: 'config.<path>' <what is wrong> in the channel definition file` for create.
- Format: `'config.<path>' <what is wrong> in the config file` or `... in the config after merging with the stored channel config` for update.
- Messages name the field and the rule. They never include an input value (Constitution II).
