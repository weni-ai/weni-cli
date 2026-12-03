# Engineering Spec Quality Checklist: CLI support for E2 OAuth2 token refresh in `weni channel`

**Purpose**: Validate the engineering spec before planning or implementation
**Created**: 2026-12-01
**Feature**: [spec.md](../spec.md)

## Origin

- [x] Product Spec is `none`, and the origin section matches the format required by the constitution, field for field
- [x] Problem and acceptance criteria are concrete and observable
- [x] Every acceptance criterion maps to a test in this repository

## Technical Completeness

- [x] Scope in this repository is bounded, and what other repos own is named
- [x] Current state references real paths in this codebase
- [x] Technical approach names the components affected and the flow between them
- [x] Every changed public interface appears in Contracts with its SemVer impact
- [x] Backward compatibility or a deprecation path is stated for each breaking change
- [x] Data model and migration reversibility are covered, or the feature persists nothing
- [x] Peak load is declared as a peak, with its window (Principle XVII project exception: single-user process, at most one extra `GET` per `update`)
- [x] Observability states what is logged, with which context, and which correlation identifier (nothing logged, no new identifier, departure recorded in Constitution Alignment III)
- [x] Failure handling states timeouts, retriable failures, bounds and idempotency
- [x] The trust boundary and the server-side authorization check are identified

## Verifiability

- [x] Every success or acceptance criterion maps to a test in this repository
- [x] Flow coverage covers complete use cases, not only isolated methods
- [x] Failure paths are covered, not only the success path
- [x] Rollout and rollback are described, and rollback is safe

## Constitution

- [x] Every principle this feature touches has a row in Constitution Alignment
- [x] Every departure from a MUST is justified in the spec, not left to the code
- [x] No obligation of the constitution is left as an unfilled placeholder

## Notes

- The two former open questions (Flows internal API) are resolved by reading the code: create keeps arbitrary E2 config keys and PATCH merges `config` shallowly (spec assumption A2, with pinned commits).
- Departures recorded in the spec: Principles III (no `request_id` in the wrapped `get_channel` error), X (`get` now masks `send_authorization`), XV (inherited `(10, None)` timeout), XVI (no retry on the extra `GET`).
