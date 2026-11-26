# Phase 0 Tooling and Compatibility

The repository intentionally installs only tooling and dependencies used now.
Application dependency selection is deferred to the phase that introduces it.
Do not infer FastAPI/LangGraph/AsyncRedisSaver/Redis compatibility from Phase 0
HTTP smoke tests. Phase 1 must resolve and test the server, driver, checkpoint
package and Redis image together, including Search/JSON capabilities. Frontend npm
lockfiles begin with actual frontend implementation.

## Resolved environment

On 2026-11-25, uv 0.10.4 resolved `uv.lock` for Python >=3.13,<3.14 and installed
successfully using CPython 3.13.9 on macOS arm64. Direct dependency constraints
select a stable HTTPX release line and bounded tool release lines. Actual resolved
versions were HTTPX 0.28.1, python-dotenv 1.2.4, Pytest 8.4.2, respx 0.22.0,
Ruff 0.14.14, mypy 1.20.2, pre-commit 4.7.0 and pymarkdownlnt 0.9.42.
The lock includes transitive versions and artifact hashes; `uv sync --locked`
installed 39 packages successfully. No hand-authored lockfile or speculative
production dependencies were added. Default dev dependencies are included in sync.

The root `pyproject.toml` owns Phase 0 utilities; no empty backend package exists.
Python 3.13 was selected from supported installed interpreters, not the host's
newest 3.14 default. This bounds compatibility checks honestly to one interpreter
line. CI pins uv 0.10.4 and provisions Python 3.13 on Linux; that remote run has not
been observed. See [uv locking documentation](https://docs.astral.sh/uv/concepts/projects/sync/),
[HTTPX documentation](https://www.python-httpx.org/compatibility/) and
[Ruff installation documentation](https://docs.astral.sh/ruff/installation/).

## Current checks

`make check` runs Ruff lint, strict mypy on scripts, Pytest/respx, Markdown quality,
local Markdown link and required-document checks, diagram inventory, high-confidence
secret patterns, and Ruff formatting verification. Formatting is applied with
`make format`; `make check` does not rewrite files. Optional `make hooks` installs
local pre-commit hooks using the same locked tools. Hook configuration is validated
locally; hook installation is left to the repository owner.

The secret guard is intentionally narrow: long Cal.com/OpenAI token patterns and
private key headers. It suppresses values and complements ignore rules and human
review; it cannot establish absence of every possible secret. English-only content
is a review requirement rather than a runtime restriction on user/external data.
The checks do not attempt to classify or reject multilingual scheduling content.

Markdown checks disable line-length enforcement for readable tables, duplicate
heading enforcement for repeated document sections, HTML restrictions and table
spacing enforcement. Other standard structural rules remain enabled. PR templates
are checked with the same rules. Repository checks cover required files, eight ADRs,
sixteen ordered diagrams and existing local link targets; they are not a substitute
for Mermaid syntax validation.

## Mermaid validation

A temporary external tool installation used `mermaid@11.12.2` and `jsdom@26.1.0`
with the existing Node 20.3.1. It did not create a frontend or npm dependencies in
the repository. The validation script extracted all sixteen Mermaid fenced blocks,
initialized Mermaid in a DOM environment and awaited `mermaid.parse` for each.
Temporary dependencies and parser script reside under `/private/tmp/calpilot-mermaid`.
This syntax check does not establish visual rendering quality. GitHub rendering
was not inspected. Review actual diagrams visually before final presentation.

## CI expansion

Phase 0 CI triggers on push and pull request, grants read-only contents access,
installs the lockfile, runs `make check` and `git diff --check`, and has a ten-minute
job timeout. It needs no secrets, databases or external scheduling calls.
Later phases add backend integrations with PostgreSQL/Redis, frontend lint/type/unit
checks, builds, Playwright and deterministic Agent evaluations when those components
exist. Mock providers remain the default, and live mutation verification is never
part of ordinary CI. Remote workflow results must be observed before claiming success.
