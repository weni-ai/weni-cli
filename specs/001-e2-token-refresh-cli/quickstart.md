# Quickstart: validate E2 token refresh in `weni channel`

**Feature**: [spec.md](./spec.md) | **Contract**: [contracts/channel-token-refresh.md](./contracts/channel-token-refresh.md)

Runnable checks that prove the feature works end to end. Use fake values only; never a real secret.

## Prerequisites

```bash
cd weni-cli
poetry install --with dev
```

Automated coverage is run by the test suite, which stubs the HTTP boundary (`requests_mock`) and `Store`.
The steps below exercise the same commands by hand against a backend you control. The real
`~/.weni_cli` is never needed by the test suite.

## 1. Run the unit and flow tests

```bash
poetry run pytest -q weni_cli/validators/tests/test_channel_token_refresh.py \
  tests/test_channel_token_refresh.py tests/test_channel_get.py tests/test_channel_update.py
```

Expected: all pass. The flow tests cover create, update and get through `CliRunner`.

## 2. Create: valid config is normalized and sent

Save as `e2-refresh.yaml`:

```yaml
channels:
  - name: "Demo E2"
    channel_type: E2
    schemes: ["external"]
    config:
      mo_response_content_type: application/json
      send_url: https://partner.example.com/send
      send_method: POST
      send_template: "{}"
      content_type: application/json
      receive_template: "{}"
      send_authorization: "Bearer fake-access-token"
      token_refresh_enabled: true
      token_refresh_type: refresh
      token_refresh_config:
        url: https://partner.example.com/oauth/token
        when:
          match: any
          status_codes: [401]
        token_field: access_token
      refresh_token: "fake-refresh-token"
      expires_in: 1774132800
```

```bash
poetry run weni channel create e2-refresh.yaml
```

Expected: success panel, exit 0. The captured `POST api/v1/channels` body has
`token_refresh_enabled` as `"true"`, `expires_in` as `"1774132800"`, and `token_refresh_config` as a
compact JSON string.

## 3. Create: invalid config is rejected before any request

Change `token_refresh_type` to `refresh` and remove `refresh_token`, then:

```bash
poetry run weni channel create e2-refresh.yaml; echo "exit=$?"
```

Expected: an error panel naming `config.refresh_token`, `exit=1`, and no request sent.

## 4. Create: warnings never block

Set `send_authorization: "Basic xyz"` and `status_codes: [401, 500]`, then re-run step 2.

Expected: a warning panel with one bullet per warning, the same success panel, `exit=0`.

## 5. Update: delta and overwrite warning

```bash
poetry run weni channel update <channel-uuid> --config-file refresh-update.yaml
```

where `refresh-update.yaml` sets `refresh_token` on a channel that already has refresh enabled.

Expected: the `GET` is made, the `PATCH` body contains only the file's keys, and the overwrite warning
names `refresh_token`. A file without refresh-related keys makes no `GET`.

## 6. Update: GET failure stops the command

With the channel UUID returning 404 from the API, the command prints
`Failed to get channel: ...`, exits 1, and sends no `PATCH`.

## 7. Get: masking

```bash
poetry run weni channel get <channel-uuid>
poetry run weni channel get <channel-uuid> --show-secrets
```

Expected default output: `send_authorization` is `****`; `refresh_token` and `client_secret` are `****`;
`token_refresh_enabled` and `token_refresh_type` are visible; `token_refresh_config` is a nested object
with `body`, header values, URL query values and URL user info masked. With `--show-secrets`, nothing is
masked and `token_refresh_config` is still a nested object.

## 8. No secret in output

Run steps 2 to 7 with the fake values `fake-client-secret`, `fake-refresh-token`, `fake-body-secret`,
`fake-header-secret` and `fake-url-password`. None may appear in any error, warning or default `get`
output.

## 9. Full suite and quality gates

```bash
poetry run pytest -q
poetry run black --check .
poetry run flake8 weni_cli
poetry run mypy .
```

Expected: all green, with no new `# noqa`, `# type: ignore` or skip markers.
