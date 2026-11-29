# Submission Checklist

Status: **PENDING_OWNER_ACTION**, not unconditionally ready for submission.
Use the [final verification](final-verification.md) and
[Phase 8 report](../development/phase8-report.md) for evidence and limits.

## Completed preparation

- [x] Four required scheduling operations implemented with shared deterministic services.
- [x] Explicit independent mutation approval, durable claims and conservative recovery.
- [x] Credential-free Mock quickstart and isolated reviewer configuration.
- [x] Reviewer-oriented README, architecture links and capability/evidence matrix.
- [x] Historical real Cal.com read/lifecycle evidence preserved with sanitized identities.
- [x] Model results, source qualification and prior failures retained accurately.
- [x] Actual synthetic product screenshots captured and visually reviewed.
- [x] Practical 3–5 minute English demo script prepared.
- [x] Default CI inspected: no paid models, real scheduling or tracing upload.

## Required owner actions

1. **Current Live browser acceptance:** authorize a fresh bounded model test session,
   then follow the manual lifecycle. Approve each real mutation independently. Supply
   only sanitized release/model/approval/outcome evidence; verify final cancellation.
2. **Actual demo recording:** record, review and host a 3–5 minute video. Label Mock
   clearly if using the credential-free script. Add the real link only after it exists.
3. **Release commit, repository accessibility and remote CI:** review/stage the intended
   delivery files, commit and push explicitly; inspect every CI job for that exact SHA.
   Confirm the intended reviewer can clone the repository and access the video.

These are the smallest remaining mandatory delivery actions. Historical live evidence
already covers the original provider-integration requirement, but does not replace the
current-version browser release check. Do not submit while a mandatory artifact or a
material safety problem remains unresolved.

## Commit, push and CI

Commands below are an owner-operated procedure; none is run automatically by delivery
preparation. Keep .env and private evidence outside the index. From the repository root:

```sh
git status --short
git diff --check
git check-ignore .env
git ls-files -- .env
git diff --cached --name-only -- .env
```

The final two commands must show no .env entry. Review the full diff, including new
screenshots and files. Stage only the intended Phase 8 paths:

```sh
git add -- README.md AGENTS.md compose.review.yml docs/delivery docs/development/phase8-report.md docs/development/phase8-feedback-report.md backend/app backend/tests/integration/test_acceptance_feedback.py frontend/src frontend/tests docs/development/roadmap.md docs/development/requirements.md docs/architecture/system-architecture.md docs/architecture/agent-implementation.md docs/architecture/advanced-agent-features.md docs/architecture/web-application.md docs/architecture/evaluation-and-observability.md
git diff --cached --check
git diff --cached --stat
git diff --cached --name-only -- .env
git commit -m "fix(workspace): refine scheduling reviews and agenda navigation"
git push origin HEAD
git rev-parse HEAD
```

The inspected starting branch is main and origin is the existing project repository.
Do not force-push or rewrite history. If the owner chooses a new review branch, use a
codex/ prefix and follow the repository's normal review process. Preserve other changes
and adjust the explicit staged list only after review. Private live evidence or the
recording itself must not be swept into Git.

Open [GitHub Actions](https://github.com/Real-Zzy/smart-scheduler/actions) and locate that
exact pushed SHA. Inspect all five jobs: quality, integration, build, frontend and
browser. Wait for actual completed conclusions and record the run URL, release SHA and
each job result. Queued/in-progress, skipped, cancelled or absent runs are not a passing
release gate. Investigate actual logs without disabling assertions or meaningful checks.
Do not confuse historical/local evidence with this release-commit run.

After successful owner checks, update the pending rows in final-verification.md and the
Phase 8 report with sanitized actual evidence, then review the resulting documentation
commit and its CI. No current Phase 8 remote run is claimed by this checklist.

## Optional follow-ups

- [ ] Authorize the synthetic metadata-only LangSmith diagnostic, then inspect actual
  calpilot-sanitized dashboard delivery. Optional; not a sole challenge-submission blocker.
- [ ] Separately approve an actual additional-guest lifecycle if desired. Mock/HTTP-mocked
  support and provider documentation are not live guest verification.
- [ ] Confirm final recording link, repository visibility and reviewer permissions.

Do not restart broad prompt optimization, spend the unused Phase 7.1 budget, publish
an unauthenticated local application or delete persistent volumes as delivery cleanup.
