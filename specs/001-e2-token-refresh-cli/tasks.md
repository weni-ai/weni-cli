# Tasks: CLI support for E2 OAuth2 token refresh in `weni channel`

**Input**: Design documents from `/specs/001-e2-token-refresh-cli/`

**Prerequisites**: plan.md (required), spec.md (required, acceptance criteria AC-01 to AC-09), research.md, data-model.md, contracts/channel-token-refresh.md, quickstart.md

**Tests**: Included. The spec's Test Strategy requires unit tests for every rule and `CliRunner` + `requests_mock` flow tests for `create`, `update` and `get`.

**Organization**: Tasks are grouped by user story. The spec does not assign priorities to its stories; P1 / P2 / P3 below follow the plan's Delivery Sequence (create, then update, then get).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependency on an incomplete task)
- **[Story]**: User story the task belongs to (US1, US2, US3)
- Every task names the exact file it touches

## Path Conventions

Single project (Python CLI): `weni_cli/`, `tests/`, `weni_cli/validators/tests/`, `docs/` at repository root.

---

## Phase 1: Setup (Baseline)

**Purpose**: Confirm the starting state before any change

- [X] T001 Confirm the baseline is green: run `poetry run pytest -q tests/test_channel_get.py tests/test_channel_update.py` (22 tests, per research.md section 8) before editing anything

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: The pure validator module that every command depends on. MUST be complete before any user story work.

**CRITICAL**: No user story work can begin until this phase is complete

- [X] T002 Create `weni_cli/validators/channel_token_refresh.py` with named constants: the seven key names, enabled values `true`/`1`/`yes`, off values `false`/`0`/`no`, the `Bearer ` prefix, the always-masked key set (`send_authorization`), the `****` mask, the 1e9 duration threshold, the allowed status codes (401, 403), and the `expires_in` pattern `[+-]?[0-9]+` (ASCII only)
- [X] T003 Implement in `weni_cli/validators/channel_token_refresh.py` the configured and enabled detection. Configured: at least one of `token_refresh_enabled`, `token_refresh_type`, `token_refresh_config` is present. Enabled: after trim and lower-casing, `token_refresh_enabled` is `true`, `1` or `yes`; a non-string stored value counts as absent
- [X] T004 Implement layer 1 in `weni_cli/validators/channel_token_refresh.py`: normalize the supplied keys. Cover `token_refresh_enabled` coercion (bool and integer 0/1 converted, other types and values rejected), `token_refresh_type` shape, `token_refresh_config` as mapping or JSON-object string (parsed with `json.loads` using `parse_constant` to reject NaN and Infinity; output compact JSON with `separators=(",", ":")`, `ensure_ascii=False`, key order kept), typed-field checks for `when`, `when.match`, `when.status_codes`, `when.body_contains`, `when.expired`, the string fields, `headers`, `expires_in_default`, credentials as strings only (with the quote hint), and `expires_in` integer-to-decimal-string coercion (bool and float rejected). Error messages name the field and never include an input value
- [X] T005 Implement layer 2 in `weni_cli/validators/channel_token_refresh.py`, in Courier's order, first failure wins, enabled configs only: type is `custom` or `refresh`; `token_refresh_config` is a non-empty object; `url` is required and starts with `http://` or `https://`; `when.match` is empty or `any`; `custom` requires a non-empty (trimmed) `body`; `refresh` requires a non-empty (trimmed) `refresh_token`; `expires_in`, when non-empty, is an int64 string
- [X] T006 Implement in `weni_cli/validators/channel_token_refresh.py` the warnings: the four shared conditions (`send_authorization` empty or not starting with `Bearer `; `when.expired` true without a non-empty `expires_in_field` or a positive `expires_in_default`; `when.status_codes` containing a code besides 401 and 403; `expires_in` below 1000000000) and the update-only overwrite condition (file sets `send_authorization`, `refresh_token` or `expires_in`, stored config enabled, merged config enabled). Warnings are computed only when enabled and after both layers pass; warning text never contains a secret or input value
- [X] T007 Implement in `weni_cli/validators/channel_token_refresh.py` the display helper for E2 `token_refresh_config`: parse to an object; mask `body` (when non-empty), every `headers` value, URL user info, and every URL query-parameter value; keep names, host, path, `when`, `method`, field names (`token_field`, `refresh_token_field`, `expires_in_field`), and `expires_in_default` visible. No generic marker recursion inside this value. Unparsable value renders as `****` by default and as the raw string under show-secrets
- [X] T008 Write layer 1 unit tests in `weni_cli/validators/tests/test_channel_token_refresh.py`: `token_refresh_enabled` bool true/false, integer 1/0, and `yes` accepted; `"on"` and integer 2 rejected; `expires_in` integer becomes decimal string, float and bool rejected; `client_id`, `client_secret`, `refresh_token` as number or bool rejected with quote hint; mapping and JSON-string `token_refresh_config` produce identical compact JSON; invalid JSON, non-object JSON, non-string keys, and typed-field violations (`status_codes` with bool, float or string; `expired: "true"`; `headers` with a non-string value; `when` as a string; `expires_in_default: 7200.0`) rejected. Covers AC-02 and AC-03 at layer 1
- [X] T009 Add parametrized layer 2 unit tests in `weni_cli/validators/tests/test_channel_token_refresh.py`: missing or invalid type; empty or invalid config; missing `url`; non-http `url`; `when.match: all`; `custom` without body (empty and whitespace-only); `refresh` without `refresh_token`; `expires_in` non-int64, with underscore, non-ASCII digit, out of range; a config breaking two rules reports the earlier one; a disabled config skips layer 2. Covers AC-02
- [X] T010 Add unit tests in `weni_cli/validators/tests/test_channel_token_refresh.py` for the four shared warnings and the overwrite warning, each positive and negative, plus one combined case that triggers all four; assert warning strings contain no fixture secret (`fake-client-secret`, `fake-refresh-token`). Covers AC-07
- [X] T011 Add unit tests in `weni_cli/validators/tests/test_channel_token_refresh.py` for the display helper: `body`, header values, URL user info and query values masked; `token_field`, `when`, `method`, `expires_in_default`, host and path kept; unparsable value gives `****` by default and the raw string under show-secrets. Covers AC-05 at unit level

**Checkpoint**: Validator module and its unit tests are complete. User stories can start.

---

## Phase 3: User Story 1 - Create validates E2 refresh config (Priority: P1) MVP

**Goal**: `weni channel create` validates, normalizes and warns on the E2 refresh keys before any API call, and exits 1 on a validation error.

**Independent Test**: Run `weni channel create` on a YAML file with refresh keys. A valid file sends a normalized `POST` body (`token_refresh_config` as compact JSON string, other keys as strings). An invalid file prints an error naming the field, exits 1, and sends no `POST`.

### Tests for User Story 1

- [X] T012 [P] [US1] Create `tests/test_channel_create.py` (the first create test file) with `CliRunner` flows against `requests_mock`: success path captures the `POST api/v1/channels` body; validation failure exits 1 with no `POST`; refusal paths (no token, no project selected) follow the existing behavior of the command
- [X] T013 [US1] Create `tests/test_channel_token_refresh.py` and add create success flows: AC-01, a nested-object `token_refresh_config` and a JSON-string `token_refresh_config` both produce the same compact JSON string in the POST body (custom and refresh examples); AC-03, `token_refresh_enabled: true` and `expires_in: 1774132800` arrive as strings; AC-06, a definition without activating keys (including `client_id: 123`) sends the loaded mapping byte for byte, and a non-E2 definition with refresh keys is untouched; AC-07, a config triggering all four warnings still POSTs, exits 0, and shows one warning panel with four bullets
- [X] T014 [US1] Add create failure flows to `tests/test_channel_token_refresh.py`: AC-02, a representative subset (wrong type, `refresh` without `refresh_token`, non-http `url`) asserts exit 1, an error panel naming the field, and no `POST`; AC-08, fixture secrets (`fake-client-secret`, `fake-refresh-token`, `fake-body-secret`, `fake-header-secret`, `fake-url-password`) appear in no create output

### Implementation for User Story 1

- [X] T015 [US1] Modify `weni_cli/commands/channel_create.py`: after `load_channel_definition`, when `channels` is a non-empty list and `channels[0]` is a mapping with `channel_type == "E2"` and a mapping `config` that is configured, run layer 1 then layer 2 on `channels[0].config`. On error, print the error panel through `Formatter` and `raise SystemExit(1)` before any `CLIClient` is constructed. Any other shape passes through untouched
- [X] T016 [US1] Modify `weni_cli/commands/channel_create.py`: on success, replace `channels[0].config` with the normalized mapping, print one warning panel via `Formatter.print_warning_panel` when there are warnings, then call `CLIClient.create_channel` as today

**Checkpoint**: `weni channel create` behaves per AC-01, AC-02, AC-03, AC-06 (create), AC-07 (create) and AC-08 (create). User Story 1 is independently testable.

---

## Phase 4: User Story 2 - Update merges, validates and sends only the delta (Priority: P2)

**Goal**: `weni channel update --config-file` fetches the channel only when the file carries a refresh-related key, validates the merged config, sends only the file's keys (normalized), and warns when a stale Courier-maintained value would overwrite a refreshed one.

**Independent Test**: On an E2 channel with refresh enabled, update with `send_authorization` in the file: one `GET`, then a `PATCH` whose `config` equals the file's keys only, plus the overwrite warning. A file without refresh keys: no `GET`.

### Tests for User Story 2

- [X] T017 [P] [US2] Add a regression case to `tests/test_channel_update.py`: a file with no refresh-related key and no `send_authorization` makes no `GET` and sends the same `PATCH` as today; a non-E2 channel with a refresh key sends the file as written with no validation (AC-06)
- [X] T018 [US2] Add update flows to `tests/test_channel_token_refresh.py`: AC-04 (a) stored enabled `refresh` with `refresh_token`, file sets only `token_refresh_enabled: "true"`, passes; (b) stored config lacks `url`, file enables with type, fails on the `url` error with no `PATCH`; (c) file switches type to `refresh` while stored `refresh_token` is empty, fails; (d) file carries `send_authorization` on an enabled channel, `PATCH` body equals the file's keys (not the merged config) and the overwrite warning is printed; (e) same file on a channel not yet enabled while the file enables it, no overwrite warning; (f) file disables refresh, no layer-2 checks; (g) `GET` returns 401, 403, 404 or 500, exit 1, no `PATCH`. Also covers a non-mapping `config` in the `GET` response, treated as empty

### Implementation for User Story 2

- [X] T019 [US2] Modify `weni_cli/commands/channel_update.py`: when `--config-file` is given and the file has any of the seven keys or `send_authorization`, call `CLIClient.get_channel(uuid)` under the existing spinner. On `RequestError`, print the error panel with its message and `raise SystemExit(1)` before any `PATCH`. Otherwise keep today's flow unchanged
- [X] T020 [US2] Modify `weni_cli/commands/channel_update.py`: when the stored `channel_type` is `E2`, normalize the file's seven keys (layer 1), then validate `{**stored, **normalized_file}` with layer 2. On failure, print the error panel (message names "after merging with the stored channel config"), exit 1, no `PATCH`. Non-E2 channels are sent as written
- [X] T021 [US2] Modify `weni_cli/commands/channel_update.py`: send the `PATCH` with `config` equal to the normalized file mapping (never the merged config), other keys as written. Print the overwrite warning panel (shared condition from T006) when it applies

**Checkpoint**: `weni channel update` behaves per AC-04, AC-06 (update), AC-07 (overwrite warning) and AC-08 (update). User Story 2 is independently testable.

---

## Phase 5: User Story 3 - Get masks by default with an explicit E2 display (Priority: P3)

**Goal**: `weni channel get` masks `send_authorization` for every channel type, shows the E2 activation keys, and renders E2 `token_refresh_config` as a nested object with partial masking. `--show-secrets` shows everything.

**Independent Test**: `weni channel get` on an E2 channel with refresh config: `send_authorization`, `refresh_token`, `client_secret`, `body`, header values and URL query values are `****`; `token_refresh_enabled`, `token_refresh_type` and the rest are visible. With `--show-secrets`, nothing is masked and `token_refresh_config` is still a nested object.

### Tests for User Story 3

- [X] T022 [P] [US3] Add regression cases to `tests/test_channel_get.py`: `send_authorization` masked on a non-E2 (`WAC`) channel; `token_refresh_enabled` still masked on a `WAC` channel (AC-06); the existing `test_get_channel_command_reports_errors` stays green
- [X] T023 [US3] Add get flows to `tests/test_channel_token_refresh.py`: default output masks `send_authorization`, `refresh_token`, `client_secret`, `body`, header values, URL user info and query values; shows `token_refresh_enabled`, `token_refresh_type`, `when`, `method`, `token_field`, `refresh_token_field`, `expires_in_field`, host, path, `expires_in` and `client_id`; `--show-secrets` shows all, with `token_refresh_config` as a nested object; unparsable `token_refresh_config` is `****` by default and raw under `--show-secrets`; fixture secrets absent from default output (AC-08); refusal paths (no token, no project, 401, 403, 404) per Principle IX

### Implementation for User Story 3

- [X] T024 [US3] Modify `weni_cli/commands/channel_get.py`: add the always-masked key set (`send_authorization`), applied at any depth for every channel type, on top of the existing `mask_secrets` marker rule. Behavior with `--show-secrets` stays unchanged
- [X] T025 [US3] Modify `weni_cli/commands/channel_get.py`: for `channel_type == "E2"`, exempt `token_refresh_enabled` and `token_refresh_type` from the marker rule; render `token_refresh_config` through the display helper from T007 (masked by default, unmasked under `--show-secrets`). Keep `refresh_token` and `client_secret` under the marker rule. Other channel types are unchanged apart from T024

**Checkpoint**: `weni channel get` behaves per AC-05, AC-06 (get) and AC-08 (get). User Story 3 is independently testable.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Help text, docs, changelog, version, and the release-consistency test (AC-09) and quality gates

- [X] T026 [P] Update `docs/user-guide/channels.md` with an "OAuth2 token refresh (E2)" section: prerequisite (Courier release containing weni-ai/courier PR #343, pinned commit `227ad237b576265d2dd7f157ad2302a5b7b24125`); the seven keys and types; the `token_refresh_config` shape and E2 semantics; `custom` and `refresh` examples; normalization and quoting rules; `update` merge, delta and overwrite behavior; `get` masking and `--show-secrets`; the four warnings; caveats (header is always `Bearer <raw token>`; `when.body_contains` matches only non-2xx responses; `expires_in` is an absolute unix timestamp; `expires_in_field` must be a positive whole JSON number; only 401 and 403 in `status_codes`; Courier rewrites `send_authorization`, `refresh_token` and `expires_in`; last-write-wins rotation across workers; URL path segments are not masked; Courier logs `Authorization` as `[REDACTED]`). Add short `get` and `update` subsections. Adapt, do not copy, `docs/user-guide/ticketers.md`
- [X] T027 [P] Update `docs/utils/commands-glossary.md`: update the `weni channel create` row; add `weni channel get` and `weni channel update` rows. Leave `list` and `delete` untouched
- [X] T028 [P] Bump the version in `pyproject.toml` from `3.10.1` to `3.11.0`
- [X] T029 [P] Add a `## [3.11.0] - <date>` entry at the top of `CHANGELOG.md` in Keep a Changelog format. Added: `create` and `update` validation and normalization, warnings, `get` display of E2 refresh config, docs. Changed: `get` masks `send_authorization`; `--show-secrets` shows `token_refresh_config` as a nested object. Leave the pull request link as a placeholder until the PR is opened
- [X] T030 [P] Update help text only in `weni_cli/cli.py`: the `channel update` help (config keys are validated against the stored config; only the file's keys are sent) and the `channel get --show-secrets` help (now also shows `send_authorization` and E2 `token_refresh_config`)
- [X] T031 Add the AC-09 test to `tests/test_channel_token_refresh.py`: `pyproject.toml` version equals the top `CHANGELOG.md` heading (`3.11.0`), and `docs/utils/commands-glossary.md` contains `weni channel get` and `weni channel update`. Depends on T026 to T029
- [X] T032 Run the quality gates and the suite: `poetry run pytest -q`, `poetry run black --check .`, `poetry run flake8 weni_cli`, `poetry run mypy .`. Confirm no new `# noqa`, `# type: ignore` or skip markers. Confirm `weni_cli/validators/ticketer_definition.py`, `weni_cli/clients/cli_client.py`, `weni_cli/commands/channel_list.py` and `weni_cli/commands/channel_delete.py` are unchanged. Then run the checks in `quickstart.md` sections 2 to 8 with fake values

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: no dependencies
- **Foundational (Phase 2)**: depends on Setup; BLOCKS all user stories
- **User Stories (Phases 3 to 5)**: all depend on Foundational. Recommended order P1 → P2 → P3, matching the plan's Delivery Sequence
- **Polish (Phase 6)**: depends on the user stories it documents. T031 depends on T026 to T029

### User Story Dependencies

- **US1 (create)**: starts after Phase 2. No dependency on other stories
- **US2 (update)**: starts after Phase 2. Shares `tests/test_channel_token_refresh.py` with US1 (sequential edits), no code dependency
- **US3 (get)**: starts after Phase 2. Depends on T007 (display helper). Shares `tests/test_channel_token_refresh.py` with US1 and US2

### Within Each User Story

- Tests are written alongside or before implementation; a failing test is expected before the matching implementation task
- Within a story, implementation tasks that edit the same command file run in the listed order

### Parallel Opportunities

- T012 (US1, `tests/test_channel_create.py`) can run alongside T013 to T016
- T017 (US2, `tests/test_channel_update.py`) and T022 (US3, `tests/test_channel_get.py`) touch different files and can run in parallel with each other and with US1
- T026, T027, T028, T029 and T030 touch different files and can run in parallel in Polish

---

## Parallel Example: User Story 1

```bash
# Different files, can run together:
Task: "T012 [US1] Create tests/test_channel_create.py with CliRunner create flows"
Task: "T013 [US1] Create tests/test_channel_token_refresh.py with create success flows"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (blocks all stories)
3. Complete Phase 3: User Story 1 (`create`)
4. **STOP and VALIDATE**: run `tests/test_channel_create.py` and the create flows in `tests/test_channel_token_refresh.py`, then quickstart sections 2 to 4

### Incremental Delivery

1. Setup + Foundational: validator module tested in isolation
2. Add US1 (create): commit, validate
3. Add US2 (update): commit, validate
4. Add US3 (get): commit, validate
5. Polish (docs, changelog, version, help text, AC-09 test, gates): last, so the docs describe shipped behavior

The plan's Delivery Sequence maps to commits: Phase 2 = step 1, US1 = step 2, US2 = step 3, US3 = step 4, T030 = step 5, Polish docs and release = step 6.

---

## Notes

- `[P]` tasks touch different files and have no dependency on an incomplete task
- `[Story]` labels trace each task to its user story
- Stop at each checkpoint to validate that story on its own
- Principle XVIII: commit per delivery step (Conventional Commits)
- Out of scope, do not touch: `weni_cli/validators/ticketer_definition.py`, `weni_cli/clients/cli_client.py`, `channel_list.py`, `channel_delete.py`, the full `validate_channel_definition_schema` call in `create`
- Avoid: same-file edits in parallel, adding secrets to any fixture, reading or writing the real `~/.weni_cli` in tests
