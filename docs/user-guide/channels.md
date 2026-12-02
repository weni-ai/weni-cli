# Channel Management

Channels are the communication pathways through which your agents interact with users. The Weni CLI allows you to create and configure custom external channels to extend your agent's reach beyond the standard platforms.

## What are Channels?

Channels represent the various communication platforms or custom endpoints where your agents can send and receive messages. While Weni Platform natively supports popular channels like WhatsApp, Instagram, and Facebook, you can also create custom external channels to integrate with proprietary systems or third-party services.

## Channel Types

Currently, the Weni CLI supports the following channel type:

- **E2 (External v2)**: Custom external channels that allow you to integrate with any API endpoint for sending and receiving messages.

## Creating a Channel

To create a new channel, you'll need to:

1. Create a channel definition file in YAML format
2. Have a project selected (use `weni project use <project_uuid>`)
3. Run the channel creation command

### Command

```bash
weni channel create <channel_definition_file>
```

**Arguments:**

- `channel_definition_file`: Path to the YAML file containing your channel configuration

### Channel Definition Structure

A channel definition file must follow this structure:

```yaml
channels:
  - name: "My Custom Channel"
    channel_type: "E2"
    schemes:
      - "external"
    config:
      mo_response_content_type: "application/json"
      mo_response: '{"status": "ok"}'
      mt_response_check: ""
      send_url: "https://api.example.com/messages/send"
      send_method: "POST"
      send_template: |
        {
          "to": "{{to}}",
          "message": "{{text}}",
          "from": "{{channel}}"
        }
      content_type: "application/json"
      receive_template: |
        {
          "from": "{{from}}",
          "text": "{{body.message}}",
          "date": "{{date}}"
        }
      send_authorization: "Bearer YOUR_API_TOKEN"
```

### Configuration Fields

#### Root Fields

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `name` | string | Yes | The name of your channel (max 100 characters) |
| `channel_type` | string | Yes | Type of channel. Currently supports: `E2` |
| `schemes` | array | Yes | Communication schemes. Currently supports: `external` |
| `config` | object | Yes | Channel configuration object |

#### Config Fields

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `mo_response_content_type` | string | Yes | Content type for Mobile Originated (incoming) message responses. Options: `application/json`, `application/x-www-form-urlencoded`, `multipart/form-data` |
| `mo_response` | string | No | Response body to send when receiving messages from external source |
| `mt_response_check` | string | No | Expression to validate Mobile Terminated (outgoing) message responses |
| `send_url` | string | Yes | The API endpoint URL to send messages to (must start with http:// or https://) |
| `send_method` | string | Yes | HTTP method to use for sending messages. Options: `POST`, `GET`, `PUT`, `PATCH` |
| `send_template` | string | Yes | JSON template for the message payload when sending messages. Use variables like `{{to}}`, `{{text}}`, `{{channel}}` |
| `content_type` | string | Yes | Content type for outgoing messages. Options: `application/json`, `application/x-www-form-urlencoded`, `multipart/form-data` |
| `receive_template` | string | Yes | JSON template mapping the incoming message format. Use variables like `{{from}}`, `{{body.message}}`, `{{date}}` |
| `send_authorization` | string | No | Authorization header value for authenticating with the external API |

### Template Variables

**Send Template Variables** (for outgoing messages):
- `{{to}}`: Recipient identifier
- `{{text}}`: Message text content
- `{{channel}}`: Channel identifier
- `{{id}}`: Message ID

**Receive Template Variables** (for incoming messages):
- `{{from}}`: Sender identifier
- `{{body.*}}`: Access fields from the incoming request body
- `{{date}}`: Message timestamp

## Example: Creating a Custom API Channel

Let's create a channel to integrate with a custom messaging API:

### Step 1: Create the channel definition file

Create a file named `my_channel.yaml`:

```yaml
channels:
  - name: "Custom API Channel"
    channel_type: "E2"
    schemes:
      - "external"
    config:
      mo_response_content_type: "application/json"
      mo_response: '{"success": true}'
      mt_response_check: ""
      send_url: "https://messaging.example.com/api/v1/send"
      send_method: "POST"
      send_template: |
        {
          "recipient": "{{to}}",
          "content": "{{text}}",
          "sender_id": "{{channel}}"
        }
      content_type: "application/json"
      receive_template: |
        {
          "from": "{{body.sender}}",
          "text": "{{body.content}}",
          "date": "{{body.timestamp}}"
        }
      send_authorization: "Bearer abc123xyz456"
```

### Step 2: Ensure you have a project selected

```bash
weni project list
weni project use <your_project_uuid>
```

### Step 3: Create the channel

```bash
weni channel create my_channel.yaml
```

## OAuth2 token refresh (E2)

Some partner APIs issue access tokens that expire. E2 channels can renew the access token on their own: when a partner response matches your refresh rule, Courier calls your token endpoint and stores the new token in `send_authorization`. You enable this with extra keys in `config`, and the CLI validates them before anything is sent.

> **Prerequisite**: enabling refresh requires a Courier release that contains [weni-ai/courier PR #343](https://github.com/weni-ai/courier/pull/343) (pinned commit `227ad237b576265d2dd7f157ad2302a5b7b24125`). An older Courier ignores these keys silently, so writing them is harmless, but the token is not renewed until Courier is updated.

The CLI never calls your token URL. It only writes the initial state (`send_authorization`, `refresh_token`, `expires_in`) and shows it back with `weni channel get`.

### Refresh keys

All keys go in the E2 channel `config`. The CLI sends each of them to the API as a string.

| Key | You may write | Sent as | Description |
|-----|---------------|---------|-------------|
| `token_refresh_enabled` | `true`, `false`, `1`, `0`, `yes`, `no` (a string, a YAML boolean, or the number `0` or `1`) | a string | Turns refresh on or off. Courier enables it only for `true`, `1` or `yes` |
| `token_refresh_type` | `custom` or `refresh` | as written | `custom`: you describe the whole token request in `body`. `refresh`: Courier builds the request from `refresh_token` |
| `token_refresh_config` | an object, or a string holding a JSON object | compact JSON string | Describes the token request and when to refresh (see below) |
| `refresh_token` | a quoted string | as written | Required for `refresh`. Courier rewrites it after each refresh |
| `expires_in` | an integer, or a string holding an integer | a decimal string | When the current token expires, as an **absolute unix timestamp in seconds** (for example `1774132800`). Courier rewrites it after each refresh |
| `client_id` | a quoted string | as written | OAuth client identifier |
| `client_secret` | a quoted string | as written | OAuth client secret. Masked by `weni channel get` |

Refresh is configured when at least one of `token_refresh_enabled`, `token_refresh_type` or `token_refresh_config` is present. `refresh_token`, `expires_in`, `client_id` and `client_secret` are generic names, so they never turn the feature on by themselves. A definition without those three keys is sent exactly as written, and so is any channel that is not `E2`.

### `token_refresh_config`

| Field | Type | Description |
|-------|------|-------------|
| `url` | string | **Required** when enabled. Must start with `http://` or `https://` |
| `method` | string | HTTP method of the token request |
| `headers` | object | Request headers. Every value must be a string |
| `body` | string | **Required** for `custom` (not empty). Ignored for `refresh`. Treat it as a secret |
| `when.match` | string | Empty or `any`. `all` is not supported |
| `when.status_codes` | list of integers | Partner response statuses that trigger a refresh. Use `401` and `403` only |
| `when.body_contains` | list of strings | Substrings that trigger a refresh. They are matched only against non-2xx partner responses |
| `when.expired` | boolean | Also refresh when the stored `expires_in` has passed |
| `token_field` | string | Field of the token response that holds the access token |
| `refresh_token_field` | string | Field of the token response that holds a new refresh token |
| `expires_in_field` | string | Field of the token response that holds the token lifetime in seconds |
| `expires_in_default` | integer | Lifetime in seconds to use when the response has no `expires_in_field` |

Field names inside `token_refresh_config` are case-sensitive and lower case (`url`, not `URL`). Other keys are kept as written.

Every typed field is checked, even when refresh is disabled, because a wrong type makes every send fail at Courier. For example `status_codes: ["401"]`, `expired: "true"`, `expires_in_default: 7200.0` and a header with a number value are rejected.

### Example: `refresh` type

```yaml
channels:
  - name: "Partner API"
    channel_type: "E2"
    schemes:
      - "external"
    config:
      mo_response_content_type: "application/json"
      send_url: "https://partner.example.com/messages/send"
      send_method: "POST"
      send_template: '{"to": "{{to}}", "message": "{{text}}"}'
      content_type: "application/json"
      receive_template: '{"from": "{{from}}", "text": "{{body.message}}", "date": "{{date}}"}'
      send_authorization: "Bearer <current-access-token>"
      token_refresh_enabled: true
      token_refresh_type: refresh
      token_refresh_config:
        method: POST
        url: "https://partner.example.com/oauth/token"
        headers:
          Content-Type: application/x-www-form-urlencoded
        when:
          match: any
          status_codes: [401]
        token_field: access_token
        expires_in_field: expires_in
      refresh_token: "<quoted-refresh-token>"
      expires_in: 1774132800
      client_id: "<quoted-client-id>"
      client_secret: "<quoted-client-secret>"
```

### Example: `custom` type

With `custom`, you describe the whole token request. The `body` is sent as written, so it carries the credentials. Keep that file out of version control.

```yaml
    config:
      # ... the same E2 fields as above ...
      send_authorization: "Bearer <current-access-token>"
      token_refresh_enabled: "true"
      token_refresh_type: custom
      token_refresh_config:
        method: POST
        url: "https://partner.example.com/oauth/token"
        headers:
          Content-Type: application/json
        body: '{"grant_type": "client_credentials", "client_id": "<id>", "client_secret": "<secret>"}'
        when:
          match: any
          status_codes: [401, 403]
        token_field: access_token
        expires_in_default: 3600
```

### How values are normalized

- `token_refresh_config` can be an object or a JSON string. Either way it is sent as compact JSON (`{"url":"https://..."}`), with the key order you wrote.
- `token_refresh_enabled: true` (a YAML boolean) is sent as `"true"`, and the numbers `1` and `0` as `"1"` and `"0"`. Other strings such as `'on'` or `enabled` are rejected, because Courier would read them as "off" and silently disable the feature. (An unquoted `on` is a YAML boolean, so YAML turns it into `true` before the CLI sees it.)
- `expires_in: 1774132800` is sent as `"1774132800"`. It must be a whole number that fits in 64 bits, with ASCII digits only. Floats, booleans, `1_000` and `1e9` are rejected.
- `refresh_token`, `client_id` and `client_secret` are **never converted**. YAML is lossy for unquoted values (`007` becomes `7`, `yes` becomes `true`), and sending a wrong secret silently is worse than an error. Always quote them. A number or boolean is rejected with a message that tells you to quote the value.

### What is checked

When refresh is enabled, the CLI applies Courier's parsing rules in Courier's order and stops at the first problem:

1. `token_refresh_type` is `custom` or `refresh`.
2. `token_refresh_config` is a non-empty JSON object.
3. `url` is present and starts with `http://` or `https://`.
4. `when.match` is empty or `any`.
5. `custom` has a non-empty `body`.
6. `refresh` has a non-empty `refresh_token`.
7. `expires_in`, when set, is a base-10 integer that fits in 64 bits.

Errors name the field and the rule, never the value you wrote:

```text
Channel at index 0: 'config.refresh_token' is required when token_refresh_type is 'refresh' in the channel definition file
```

On `create`, an error stops the command with **exit code 1** before any request is sent. Only the first channel of the file is checked, because it is the only one `create` sends.

### Warnings

These conditions do not block the command (it still exits 0), but the CLI prints one warning panel before sending:

- `send_authorization` is empty or does not start with `Bearer `. With refresh enabled, Courier always sends `Authorization: Bearer <raw token>`, so a value such as `Basic xyz` is sent as `Bearer Basic xyz`.
- `when.expired` is true but neither `expires_in_field` nor a positive `expires_in_default` is set. The stored expiry never moves forward, so every message triggers a refresh.
- `when.status_codes` contains a code besides `401` and `403`. Other statuses can deliver the same message twice.
- `expires_in` is below `1000000000`, which looks like a duration (`3600`) instead of an absolute timestamp.
- `update` only: the file sets `send_authorization`, `refresh_token` or `expires_in` on a channel that already has refresh enabled (see below).

### Things to know

- The header is always `Bearer <raw token>`. Put only the token after `Bearer ` in `send_authorization`.
- `when.body_contains` is matched only against non-2xx partner responses.
- `expires_in` is an absolute unix timestamp in seconds, not a duration.
- `expires_in_field` must point to a positive whole JSON number in the token response. A JSON string such as `"3600"` counts as absent, so `expires_in_default` applies.
- List only `401` and `403` in `status_codes`.
- Courier rewrites `send_authorization`, `refresh_token` and `expires_in` after each refresh.
- When several Courier workers refresh at the same time, the last write wins. A rotating refresh token can be lost in that race.
- The URL path is not masked by `weni channel get`, because the CLI cannot tell a secret path segment from a normal one. Do not put secrets in the path. Use headers, the body, or query parameters.
- Courier stores the `Authorization` header as `[REDACTED]` in E2 send logs.

## Getting a Channel

```bash
weni channel get <channel_uuid> [--show-secrets]
```

Shows the channel details and its `config` as JSON. By default:

- values of keys that contain `token`, `secret`, `password` or `key` are shown as `****`;
- `send_authorization` is shown as `****` for every channel type;
- on E2 channels, `token_refresh_enabled` and `token_refresh_type` are shown as stored, and `token_refresh_config` is shown as a nested object where only `body` (when not empty), every header value, the user info of the URL and every URL query-parameter value are `****`. The URL host, path and parameter names, `when`, `method`, `token_field`, `refresh_token_field`, `expires_in_field` and `expires_in_default` stay visible;
- `refresh_token` and `client_secret` are `****`, and `expires_in` and `client_id` are shown;
- a `token_refresh_config` that cannot be read as a JSON object is shown as `****`.

With `--show-secrets` nothing is masked, and `token_refresh_config` is still shown as a nested object (a value that cannot be parsed is shown as written).

Other channel types are masked as before, except that `send_authorization` is now masked too.

## Updating a Channel

```bash
weni channel update <channel_uuid> [--name NAME] [--address ADDRESS] [--config-file FILE]
```

Config keys from the YAML or JSON file are merged into the stored config. Keys not in the file stay unchanged.

When the file contains one of the seven refresh keys or `send_authorization`, the CLI first fetches the channel (one extra request) so it can check the result of the merge:

- On an `E2` channel, the file's refresh keys are normalized as described above, and the **stored config overlaid with the file** is validated with the same rules as `create`. For example, a file that only sets `token_refresh_enabled: true` passes when the stored config already has a valid type, URL and `refresh_token`, and fails with a message that names the missing field otherwise. A file that sets `token_refresh_enabled: false` is not checked against the refresh rules.
- The request sends **only the keys in your file** (normalized), never the merged config. Sending the merged config would overwrite the values Courier rewrites after each refresh with stale copies.
- If the file sets `send_authorization`, `refresh_token` or `expires_in` on a channel that already has refresh enabled, the CLI warns that Courier rewrites those keys and that a stale value can break a rotating refresh-token chain. Setting them while you turn refresh on is not a warning.
- If the fetch fails (for example 401, 403 or 404), the command prints the error, exits with code 1 and updates nothing.
- Channels that are not `E2` receive the file as written, with no validation.
- A file without any of those keys makes no extra request and behaves as before.

## Best Practices

1. **Test your endpoint first**: Before creating a channel, ensure your API endpoint is working correctly
2. **Secure your credentials**: Never commit channel definition files with real API tokens to version control
3. **Use environment-specific files**: Maintain separate channel definitions for development, staging, and production
4. **Validate JSON templates**: Ensure your `send_template` and `receive_template` are valid JSON
5. **Document your mappings**: Keep notes on how your external API fields map to Weni's expected format

## Common Use Cases

- **Legacy system integration**: Connect agents to existing internal messaging systems
- **Custom notification services**: Integrate with specialized notification providers
- **Multi-channel aggregation**: Route messages through a custom aggregation service
- **Testing and development**: Create mock channels for local development and testing

## Troubleshooting

### "Channel definition path is required"
Make sure you provide the path to your YAML file as an argument to the command.

### "No project selected, please select a project first"
You need to select a project first using `weni project use <project_uuid>`.

### "Invalid channel definition"
Check that your YAML file follows the correct structure and all required fields are present. Review the configuration fields table above.

### URL validation errors
Ensure your `send_url` starts with `http://` or `https://`.

### "'config.client_secret' must be a string; quote the value in the file"
`refresh_token`, `client_id` and `client_secret` are never converted from numbers or booleans. Wrap the value in quotes in the YAML file.

### "'config.token_refresh_enabled' must be one of true, false, 1, 0, yes or no"
Use one of the accepted values. Courier reads anything other than `true`, `1` or `yes` as "off", so the CLI rejects the other strings instead of letting them silently disable refresh.

### "'config.token_refresh_config.url' is required" or "... must start with http:// or https://"
Add the token endpoint as `url` inside `token_refresh_config`. On `update`, the message ends with "in the config after merging with the stored channel config" when the problem comes from the combination of the file and the stored config.

### "Failed to get channel: ..." when updating
`weni channel update` fetches the channel when the file has refresh keys or `send_authorization`. Check the UUID and your access to the project, then run the command again. Nothing was updated.

## Next Steps

After creating a channel:

1. Test the integration by sending a message through your agent
2. Monitor the channel's behavior in the Weni Platform dashboard
3. Configure your agents to use the new channel
4. Set up proper error handling and logging on your external endpoint

For more information about configuring agents to use specific channels, see the [Agents documentation](agents.md).

