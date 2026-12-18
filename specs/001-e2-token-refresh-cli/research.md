# Research: E2 OAuth2 token refresh in `weni channel`

**Feature**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md)

No `NEEDS CLARIFICATION` markers remain in the spec: its "Origin Without Product Spec" section
resolves the Flows internal API questions (assumptions A1 to A4). This file records the decisions
taken while planning and the repository facts they rest on.

## 1. Where the validation lives

- **Decision**: a new module `weni_cli/validators/channel_token_refresh.py`, pure functions, no I/O.
- **Rationale**: Constitution V (layering: validation in `weni_cli/validators/`) and XIII (validate
  before any API call). Pure functions are testable without `CLIClient` or `Store`.
- **Alternatives considered**:
  - Put the rules in `channel_definition.py`: rejected, that module holds the whole-file schema for
    `create`, which the spec deliberately does not call (see 3).
  - Import from `ticketer_definition.py`: rejected, the E2 contract diverges from the ticketer on at
    least five rules (spec, Implementation Decisions). Importing would need flags per rule.

## 2. Reuse of the ticketer refresh code

- **Decision**: duplicate the parse and validate core; do not edit `ticketer_definition.py`.
- **Rationale**: verified in code. `ticketer_definition.py` has `_validate_and_serialize_token_refresh`,
  `_parse_token_refresh_config`, `_validate_int64_string` and `token_refresh_enabled`, but
  `_validate_int64_string` uses Python `int()`, which accepts `1_000` and non-ASCII digits that Go's
  `ParseInt` rejects. The ticketer also pops `body` and injects `Content-Type` for `refresh`, which
  E2 must not do. Changing the ticketer path is outside this change (Constitution VII).
- **Alternatives considered**: a shared core with per-contract flags, rejected under Constitution V
  (no configuration flags for a single concrete use each).

## 3. Scope of `create` validation

- **Decision**: `create` runs only the token-refresh layers on `channels[0].config` when the channel
  is `E2` and the config is configured. It does not call `validate_channel_definition_schema`.
- **Rationale**: verified in code. `CLIClient.create_channel` (`weni_cli/clients/cli_client.py:371`)
  sends only `channels[0]`, so only that entry is checked. The full schema requires `schemes`,
  `receive_template` and others; calling it would reject definitions the backend accepts today, a
  behavior change unrelated to this feature (Constitution VII, X).

## 4. Non-zero exit code on the new error paths

- **Decision**: after printing the error panel, the handler raises `SystemExit(1)`.
- **Rationale**: verified in code. `weni_cli/cli.py` wraps each handler call in `except Exception as e:`
  and only echoes the error, so the process exits 0. `SystemExit` derives from `BaseException`, so it
  is not caught and reaches the shell. `click.exceptions.Exit` is a `RuntimeError` and would be caught
  the same way. Existing error paths keep their current behavior (out of scope).

## 5. Coercion policy

- **Decision**: convert only `token_refresh_enabled` (bool, `0`/`1`) and `expires_in` (int, not bool)
  to strings; reject every other non-string for the seven keys with a message naming the key.
- **Rationale**: YAML 1.1 scalar parsing is lossy for credentials (`007` becomes `7`, `1e3` becomes a
  float, `yes` becomes `true`). Converting a number into a credential would send a wrong secret
  silently (spec, Normalization contract).

## 6. `update` fetch and delta

- **Decision**: `update` calls `CLIClient.get_channel` only when the file contains one of the seven
  keys or `send_authorization`. It validates `{**stored, **normalized_file}` and sends only the
  normalized file mapping in the PATCH.
- **Rationale**: verified in code. `channel_update.py` currently sends the file as is with no GET.
  The backend PATCH merge is shallow by top-level key (spec assumption A2, cited to pinned commits of
  `weni-ai/rapidpro-apps` and `weni-ai/flows`). Sending the merged config would overwrite values that
  Courier rewrites after each refresh (spec, Rejected Alternatives).
- **Verification status**: A1 and A2 cite external repositories at pinned commits. They were not
  re-checked in this session; they are carried from the spec. Re-verify before release if the backend
  changes its PATCH handling.

## 7. Masking in `get`

- **Decision**: an explicit always-masked key set for `send_authorization` (all channel types, any
  depth), and a dedicated rendering for `E2` `token_refresh_config` that masks only `body`, header
  values, URL user info and URL query values.
- **Rationale**: verified in code. `mask_secrets` in `weni_cli/commands/channel_get.py` masks any key
  containing `token`, `secret`, `password` or `key`. Hence `send_authorization` is shown today, while
  `token_refresh_enabled` and `token_refresh_type` are masked by the substring rule. Adding an
  `authorization` marker would mask unrelated keys of other channel types, and running the generic
  recursion on `token_refresh_config` would mask `token_field` (spec, Rejected Alternatives).

## 8. Test infrastructure

- **Decision**: no new test dependencies. Flow tests use `click.testing.CliRunner` against `cli`,
  `requests_mock` at the HTTP boundary, and `Store` patched as the existing channel tests do.
- **Rationale**: verified in code and environment. `pytest`, `pytest-mock` and `requests-mock` are in
  the dev group of `pyproject.toml`. `poetry install --with dev` succeeded and the existing
  `tests/test_channel_get.py` and `tests/test_channel_update.py` pass (22 tests). The existing tests
  patch `CLIClient` and `Formatter`; the new flow tests must not (Constitution VIII, IX).
