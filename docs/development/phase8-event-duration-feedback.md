# Event Type Duration Feedback Correction

Date: 2026-11-28, America/New_York. Scope: clarify unsupported requested durations
without changing provider selection, authorization, configuration or scheduling data.

Previously, an empty duration match and an ambiguous event-type selection shared a
prompt that listed the entire catalog. This could invite a user seeking a 60-minute
meeting to select types supporting only 15 or 30 minutes.

The conversation now handles an empty compatible match separately. For example:

> No compatible Cal.com event type is available for a 60-minute meeting. Please
> create or update an event type in Cal.com to support 60 minutes, then try again.

This response offers no incompatible choices and prepares no action. If compatible
choices exist but require disambiguation, only supported types matching the requested
duration are listed. Flexible-duration types display the requested supported duration,
rather than their potentially different default duration. Catalog cache behavior is
unchanged; an owner-side configuration update may take up to its existing 120-second
cache lifetime to appear. Provider availability still requires fresh validation.

Five added Mock integration cases cover an empty catalog, shorter-only types,
unsupported types, multiple compatible types including flexible durations, and a
nonmatching title preference. They verify no availability request or prepared action
before a valid event-type selection. All data and providers in these tests are synthetic.

No frontend source, dependency, migration, owner .env or normal running service was
changed by this correction. No paid model call or real scheduling operation was run.
Earlier full-stack image/browser evidence remains historical for its recorded source;
this update does not claim a new deployment or remote CI result.

## Actual local verification

- `make check`: PASS, including 223 offline tests, Ruff lint/format, strict mypy,
  Markdown/repository checks and validation of the frozen 50-case dataset. Dataset
  validation is not a new workflow evaluation or model-quality measurement.
- `make test-integration`: PASS, 111 tests against dedicated PostgreSQL/Redis with
  Mock scheduling only; two existing Redis dependency deprecation warnings remain.
- Final diff reviewed; `git diff --check` passes. Owner .env remains ignored,
  untracked and unstaged. No dependency or migration changes were introduced.
- Only the disposable integration services were stopped after verification; volumes
  were retained. The normal application was not rebuilt or restarted in this update.
