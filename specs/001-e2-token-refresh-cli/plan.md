# Implementation Plan: CLI support for E2 OAuth2 token refresh in `weni channel`

**Branch**: `001-e2-token-refresh-cli` | **Date**: 2026-12-01 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-e2-token-refresh-cli/spec.md`

## Summary

`weni channel create` and `weni channel update --config-file` send the E2 token-refresh keys to the CLI
backend without validation or type coercion. A YAML boolean or number, a malformed `token_refresh_config`
or a missing cross-field value makes Courier ignore the feature or fail every send. `weni channel get`
also masks the wrong keys. This plan adds one pure validator module
(`weni_cli/validators/channel_token_refresh.py`) that normalizes the seven refresh keys and applies
Courier's parsing rules. `create` runs it before the API call. `update` fetches the channel only when the
file carries a refresh-related key, validates the merged config, and sends only the file's keys. `get`
gets explicit masking rules for E2. Docs, glossary, changelog and the version move to `3.11.0`.

Technical approach (from the spec and verified in `research.md`): duplicate the parse core rather than
extract it from the ticketer; validate only `channels[0]` on `create`; exit 1 through `SystemExit` because
`cli.py` swallows `Exception`.

## Technical Context

**Language/Version**: Python `^3.10` (CI matrix 3.10 to 3.13, per `.github/workflows/ci.yaml`); local
environment verified on 3.12.10

**Primary Dependencies**: `click` / `rich-click`, `rich` (Formatter panels), `requests` (via `CLIClient`),
`pyyaml` (`yaml.safe_load`). No new runtime dependency.

**Storage**: none added. `~/.weni_cli` is unchanged; tests must not read or write it.

**Testing**: `pytest` with `pytest-mock` and `requests-mock`, `CliRunner` for flows. Quality gates:
`black --check` (line length 119), `flake8 weni_cli`, `mypy .`. Baseline verified: `tests/test_channel_get.py`
and `tests/test_channel_update.py` pass (22 tests).

**Target Platform**: cross-platform Python CLI published to PyPI as `weni-cli`, entry point `weni`.

**Project Type**: cli (single project, Click command group with handlers, clients, validators)

**Performance Goals**: no new load beyond spec. At most one extra `GET api/v1/channels/<uuid>` per
`weni channel update --config-file` that carries a refresh-related key. No extra request in `create` or `get`.

**Constraints**:
- No secret in any output, error, warning or log (Constitution II, XIII).
- Validation before any write, with exit code 1 and no HTTP write on failure.
- Byte-for-byte unchanged behavior for definitions and files without the activating keys, and for non-E2 channels (AC-06).
- Warnings never block (AC-07).
- `POST` and `PATCH` are not retried (Constitution XVI project exception).

**Scale/Scope**: single-user process; a handful of new validator functions; 3 command handlers touched;
1 help-text edit in `weni_cli/cli.py`; docs and changelog.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Constitution: `.specify/memory/constitution.md` (Weni CLI Constitution 1.0.0, backend domain).
The engineering spec has no product spec, so Principle XI uses the origin format, which the spec opens with.

**Phase 0 gate: PASS.** No unresolved `NEEDS CLARIFICATION`; every principle the change touches has a row below.

| Principle | Status | How the plan complies / exception |
|-----------|--------|-----------------------------------|
| I. Version Control and Review | Pass | Delivered by PR into `main`; branch protection is outside this repo (open TODO in constitution). |
| II. Security and Secrets | Pass | Masking extended (`send_authorization`, E2 `token_refresh_config` parts); errors carry no input values; `yaml.safe_load`; no new dependency. |
| III. Observability and Diagnosable Errors | Pass with departure | Errors are reported with context and exit 1. No correlation id is added because `CLIClient.get_channel` drops `request_id` today; that wrapper is outside this change (Principle VII). Recorded in spec. |
| IV. Code Clarity and Language | Pass | English messages, help text and docs; comments explain why (e.g. the `int()` vs Go `ParseInt` difference). |
| V. Proportional Design | Pass | One validator module following the existing layering; no configuration flag; duplication of the ticketer core chosen over premature coupling (`research.md` 1, 2). |
| VI. Explicit Over Clever | Pass | Named constants for the enabled set, off set, `Bearer ` prefix, always-masked keys, `****`, 1e9 threshold, status codes 401/403, `expires_in` pattern, seven key names. |
| VII. Contained Changes | Pass | `ticketer_definition.py`, `cli_client.py`, `channel_list.py`, `channel_delete.py` untouched; `cli.py` edit is help text only. |
| VIII. Verification Integrity | Pass | New flow tests stub only `requests_mock` and `Store` and do not mock the validator, handler or client. Existing tests that patch `CLIClient` stay as they are, plus the regression cases the spec names. |
| IX. Tests Exercise Flows | Pass | `create`, `update` and `get` each get `CliRunner` flow tests covering success, failure and refusal paths (no token, no project, 401/403/404 on `GET`). `create` gains its first test file. |
| X. Versioned Contracts | Pass with departure | Additive keys and behavior are a minor bump to `3.11.0`. `get` now masks `send_authorization`, a documented fix of Principle II, restored by `--show-secrets` (spec, Constitution Alignment X). |
| XI. Specification Traceability | Pass | Spec opens with `## Origin Without Product Spec` in the required format. |
| XIII. Never Trust External Input | Pass | File, `GET` response and arguments are validated in `weni_cli/validators/` before any write. `parse_constant` rejects `NaN` and `Infinity`. |
| XIV. Explicit, Scoped Authorization | Pass | Authorization stays server-side; no 401/403 workaround; no destructive action added. |
| XV. Fail Gracefully and Predictably | Pass with departure | Validation failures are error panels with exit 1; the extra `GET` fails cleanly with no `PATCH`. Departure: the extra `GET` inherits the existing `(10, None)` timeout, a known gap outside this change. |
| XVI. Bounded Retry Over REST | Pass with departure | `POST` and `PATCH` are not retried (project exception). Departure: the extra idempotent `GET` is not retried, because the repository has no retry policy; the failure aborts before any write and is recoverable by re-running. |
| XVII. Bounded Load and Scalability | Pass | At most one extra `GET` per `update`; no fan-out; project exception for the single-user process. |
| XVIII. Commit Messages | Pass | Conventional Commits, atomic commits per delivery step (see Delivery Sequence). |
| XIX. Changelog Maintenance | Pass | `CHANGELOG.md` entry `[3.11.0]` in Keep a Changelog format, matching `pyproject.toml`. |

**Phase 1 re-check: PASS.** Design artifacts (`data-model.md`, `contracts/channel-token-refresh.md`,
`quickstart.md`) add no principle conflict. The contract keeps the existing option names, and the
delta-only `PATCH` avoids overwriting Courier-maintained state.

## Project Structure

### Documentation (this feature)

```text
specs/001-e2-token-refresh-cli/
├── spec.md              # Engineering spec (input)
├── plan.md              # This file (/speckit-plan output)
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output (validation guide)
├── contracts/
│   └── channel-token-refresh.md   # Phase 1 output (YAML + CLI output contract)
├── checklists/
│   └── requirements.md  # Existing spec quality checklist
└── tasks.md             # Phase 2 output (/speckit-tasks; NOT created here)
```

### Source Code (repository root)

Single project (Python CLI). Layout below is the real one; only the marked files change.

```text
weni_cli/
├── cli.py                          # MODIFIED: help text of `channel update` and `channel get --show-secrets`
├── commands/
│   ├── channel_create.py           # MODIFIED: run refresh validation on channels[0] for E2; warnings; exit 1
│   ├── channel_update.py           # MODIFIED: conditional GET, merge-validate, delta PATCH, overwrite warning
│   ├── channel_get.py              # MODIFIED: send_authorization always masked; E2 refresh display rules
│   ├── channel_list.py             # unchanged
│   └── channel_delete.py           # unchanged
├── clients/
│   └── cli_client.py               # unchanged (get_channel, create_channel, update_channel are enough)
├── formatter/
│   └── formatter.py                # unchanged (print_warning_panel already exists)
└── validators/
    ├── channel_definition.py       # unchanged (load_yaml_file reused; validate_channel_definition_schema NOT called)
    ├── channel_token_refresh.py    # NEW: layer 1, layer 2, warnings, masking helpers; pure, no I/O
    ├── ticketer_definition.py      # unchanged (read for reference only)
    └── tests/
        └── test_channel_token_refresh.py   # NEW: unit tests of every rule, coercion and warning

tests/
├── test_channel_create.py          # NEW: first create test file (flows: success, validation failure, refusal)
├── test_channel_token_refresh.py   # NEW: CliRunner + requests_mock flows for create, update, get
├── test_channel_get.py             # MODIFIED: regression case pinning send_authorization masked on WAC
└── test_channel_update.py          # MODIFIED: regression case pinning AC-06 (no GET without refresh keys)

docs/
├── user-guide/channels.md          # MODIFIED: "OAuth2 token refresh (E2)" section, get/update subsections
└── utils/commands-glossary.md      # MODIFIED: rows for channel get and update; channel create updated

CHANGELOG.md                        # MODIFIED: [3.11.0] entry
pyproject.toml                      # MODIFIED: version 3.10.1 -> 3.11.0
```

**Structure Decision**: single project. Validation stays in `weni_cli/validators/`, orchestration in
`weni_cli/commands/`, HTTP in the existing `CLIClient`. The new validator is a standalone module
because the E2 contract diverges from the ticketer's (`research.md` 2).

## Complexity Tracking

> Fill ONLY if Constitution Check has violations that must be justified

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| Duplicated parse/validate core (ticketer vs channel) | The E2 and ticketer contracts diverge on at least five rules, and come from separate services (Courier vs Mailroom) | Shared module with per-contract flags violates Principle V; editing the ticketer path violates Principle VII |
| `SystemExit(1)` raised from handlers | `cli.py` catches `Exception` and exits 0; a non-zero exit is required (AC-02) | `click.exceptions.Exit` is a `RuntimeError` and is swallowed the same way |
| Extra `GET` in `update` | Validation of the merged config needs the stored config (layer 2 reads it) | Sending the merged config would overwrite Courier-maintained keys; validating without the stored config would give false results |

## Inherited Context

- Product Spec: none
- Engineering Spec: [specs/001-e2-token-refresh-cli/spec.md](./spec.md)

## Peak Load Plan

- Declared peak: not applicable as a service peak. Principle XVII project exception: the CLI is a single-user process and adds no long-running component (spec, Non-Functional Requirements).
- How this plan sustains it: at most one extra `GET` per `update` that carries a refresh-related key; none in `create` or `get`; no fan-out, no cache, no retry loop.
- How it is verified: `requests_mock` history in the flow tests asserts the number of requests (zero `GET` when no refresh key; exactly one `GET` before `PATCH` when there is one).

## Delivery Sequence

The steps below are ordered so that each commit is atomic and passes the suite on its own (Principle XVIII).

1. `weni_cli/validators/channel_token_refresh.py` and `weni_cli/validators/tests/test_channel_token_refresh.py`: pure rules, no caller yet. Must come first because every command depends on it.
2. `channel_create.py` wiring plus `tests/test_channel_create.py` and `tests/test_channel_token_refresh.py` create cases: validation before POST, exit 1, warnings. Needs step 1.
3. `channel_update.py` wiring (conditional GET, merge, validation, delta, overwrite warning) plus its flow tests. Needs step 1. Independent of step 2.
4. `channel_get.py` masking (`send_authorization` always masked; E2 refresh display) plus the regression cases in `tests/test_channel_get.py` and `tests/test_channel_update.py`. Needs step 1 for the E2 rendering helpers.
5. `weni_cli/cli.py` help text for `update` and `get --show-secrets`. Independent of the rest.
6. Docs (`docs/user-guide/channels.md`, `docs/utils/commands-glossary.md`), `CHANGELOG.md` `[3.11.0]` and the `pyproject.toml` bump, last, so the docs describe the shipped behavior. The AC-09 test asserts version equals the changelog heading.

**Cross-repository coordination**: the Courier release that contains `weni-ai/courier` PR #343 (pinned
commit `227ad237b576265d2dd7f157ad2302a5b7b24125`) must be deployed before anyone enables the keys. The CLI
can ship first, because an older Courier ignores the keys (assumption A3). The docs state this prerequisite.
No Flows or CLI backend change is required (assumptions A1, A2).

## Observability Plan

- Structured logs added: none. The CLI logs nothing today and this change adds no logging (spec, Observability).
- Correlation identifier: none added. `CLIClient.get_channel` re-raises `RequestError` without `request_id`; surfacing it is outside this change (Principle III departure, recorded in spec).
- Error reports: none. The CLI has no error-tracking integration.
- Signals watched after rollout: user-reported failures of `weni channel create` / `update` with exit 1 and the Courier logs for channels configured with refresh (the pilot channel described in the spec's Rollout). Courier send logs show `Authorization: [REDACTED]` for E2 (documented in the docs).

## Rollout and Rollback Plan

- Rollout: direct release by SemVer tag after merge (`publish.yaml`). No feature flag and no staged enablement in the CLI; the feature is inert unless a user writes the activating keys. First real use: one pilot channel, observed with `weni channel get` and the Courier logs.
- Backward compatibility window: a definition without the activating keys is untouched in `create`; `update` without refresh keys makes no extra request; `get` changes are a stated, documented exception (`send_authorization` masked; `--show-secrets` restores it). The previous CLI version keeps working with channels configured by this one, because the stored shape is Courier's own. Older Courier ignores the keys.
- Rollback: `pip install weni-cli==3.10.1`. Configured channels keep working. The old `get` shows `send_authorization` and masks the `token_*` keys again. No migration to reverse.
- Migration reversibility: no schema or store migration. Nothing to reverse.

## Divergence Gate

Removed: the spec has no product spec, so nothing is inherited and no divergence check applies
(template instruction). Constitution Principle XII applies only to engineering specs derived from a product spec.
