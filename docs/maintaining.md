# Maintaining Shared Factory Objects

This repository contains Warp-published blueprints and the workers they staff.
Staging uses `main`; production uses `release`.

## Published workflow

`warp/core@^1` follows the server base template in
`warp-server/logic/factorysource/defaults/blueprint.go` and its `blueprint/` prompts.
It staffs the foreman, lifecycle worker, and read-only researcher. The researcher
handles bounded informational questions; the same lifecycle worker retains change
work through triage, specification, implementation, security checks, review,
and revisions.

The workflow retains the server’s scoping, spec-approval, and PR-handoff gates.
Worker versions are pinned by major range. The blueprint and all three workers
start at version 1.0.0.
Stage prompts use the existing seeded skills rather than embedding their methods.
Hosted objects do not install skill files. The extending factory supplies the
required skills, including its configured forge, tracker, and chat integrations.

Stage and worker prompts share the server seed workflow, with a bounded security
pass before review for changed security surface and referenced-mock alignment.
Stages retain workflow policy and call skills for methods. Wiring, gates, ownership,
handoff contracts, platform calls, and safety invariants stay fixed. Method,
style, and policy sections use editable defaults; mixed sections stay fixed
with empty `additional_*` slots for additions. Every prompt ends with an empty
`additional_instructions` slot. A text override replaces the slot's default, so use
`additional_instructions` to add guidance without replacing a section. Set it
through `params` on a worker extension, not through the worker's Markdown body.

The lifecycle stages expose `visual_verification` with `always` as the default.
Set it consistently across triage, spec, implementation, and review when
customizing that policy. Triage defaults to reproducing bugs only when the cause
is unclear. The foreman and lifecycle worker expose `autonomy` choices for
discretionary decisions. The researcher remains read-only and has no
computer-use option. These slots customize prompts, not routing or human gates.

The foreman and lifecycle worker also expose `merge_policy`
(`human_only` or `user_authorized`) and `pr_approval_policy` (`no_bot_approval`
or `bot_after_self_review`). Bot approval records the factory's successful
self-review on a human-authored PR; it is not an independent second review.
Defaults retain the existing restrictions. Set matching choices on both
extensions; the permissive choices still require the configured forge policy,
explicit merge authorization, validated current-head approval, and all required
protections. They do not grant credentials, tool access, or permission to merge.
Generic skill resolution and completion rules stay fixed. Use `additional_skills` and
`additional_completion_rules` to extend them. The foreman exposes `handoff_evidence`
and `communication` for presentation. The worker and researcher expose
`additional_communication`; fixed stage procedures and delivery contracts offer
`additional_procedure`, `additional_reentry_rules`, `additional_output_rules`,
or `additional_delivery_rules` where applicable.

Implementation exposes the full `procedure` for replacement, including PR delivery.
Its review policy uses `review_decision_guidance`. Triage uses
`solution_exploration_instructions`, spec uses `spec_interview_instructions`,
and review uses `review_criteria`.

Triage exposes `issue_tracking` (`when_warranted`, the default, `always`, or
`never`). Security checks expose editable `scope` and `checks` sections and
`additional_escalation_criteria`. Set `additional_security_surfaces` consistently
on implementation and security-check; a match requires the security pass.

Stage approval instructions defer to the selected approval policy and configured forge
skill. Shared issue and PR writing defaults use concise outcomes and executable
checks, scaled to the change. Local factories can retain their templates through
the existing artifact-template slots. Security escalation routing remains local;
the embedded security pass returns findings, coverage and a recommendation.

Read the [initial core release notes](../changelog/blueprints/core/1.0.0.md).

## Skill dependencies

`warp/core` expects factory-wide `pre-work-checks`, `code-quality`, `code-review`,
and `ui-verification` skills. The default blueprint seed exports these skill
files into the factory-wide skills directory. Importing a hosted blueprint or
worker does not install them transitively. A non-seeded factory must supply
these skills and its configured integration skills before using the stages.
Workers report a missing dependency before the operation that requires it.

Stage prompts retain the seed workflow and the existing customization slots.
The hosted security pass and configurable policies remain hosted extensions.
In particular, the review stage applies the skill’s missing-visual-proof rule
only when its selected `visual_verification` choice requires proof; mismatched
supplied proof still fails review. Skill methods do not override that choice.

## Versioning

Each shared object carries its own semver `version`. The `catalog.yaml` manifest
declares only the `schemaVersion`.

- A blueprint's version is the top-level `version` in `blueprints/<name>/blueprint.yaml`, next to the `blueprint` key.
- A worker's version is the `version` field in the frontmatter of `workers/<roster>/<name>/agent.md`.

On `main`, internal staging edits to an object's highest stored semantic version do not require a version bump or a new release note. The highest version is selected across all majors, including maintenance lines; older stored versions remain immutable. Changed content at the same highest version fans out to staging consumers.

On `release`, bump an artifact's own `version` in the same pull request as any change to previously published content, including its stage prompts. Production versions are immutable. A minor or patch bump is a change a dependent cannot rely on (a model change, a prompt improvement); a major bump is a change it might (a removed tool, a changed output convention, a new required capability).

Blueprints are referenced as `warp/<name>@<constraint>` and workers as `warp/<roster>/<name>@<constraint>`. A constraint is `latest`, a major range such as `^1`, or an exact version such as `1.0.0`. Hosted blueprints staff hosted workers with a range, never `latest`, so a worker major reaches users only with a blueprint release tested against it.

## Release notes

Read the [release notes](../changelog/) in GitHub. On `release`, in the same pull request as a
new artifact version, add a Markdown file at its exact path:

- Blueprint: `changelog/blueprints/<name>/<version>.md`
- Worker: `changelog/workers/<roster>/<name>/<version>.md`

Do not include the `@<major>` directory suffix in the release note path.
Prefer one short paragraph or 1–3 short bullets covering the reader-visible
change and any required action. Link to documentation for policy details;
avoid implementation inventories, repeated caveats, and unchanged behavior
unless it matters to compatibility. If there is no reader impact, briefly
explain why the version changed.
Use a regular UTF-8 file of at most 16 KiB. A title or comment alone is not
enough.

On `release`, the pull request check requires an exact release note for first releases,
prereleases, maintenance releases, and version-only bumps. Versions already
present do not need backfill. You can correct a release note without changing
the artifact version. Keep old notes when you remove an artifact version.

## Pull request checks

Each environment reports `warp/shared-factory-object-validation` for pull
requests and merge queue candidates targeting its configured branch:

| Branch | Validator | Publishing policy |
| --- | --- | --- |
| `main` (default) | Staging GitHub App and staging parser/database | Internal staging updates; newest-version edits may reuse a version |
| `release` | Production GitHub App and production parser/database | Published versions are immutable; changed content requires a new version |

Configure each App to send signed `pull_request` deliveries to its deployment's
existing `POST /github/webhook` endpoint. This process does not use merge queue events. Validation runs even when
`blueprint_catalog_enabled` and `shared_factory_objects` are false. CI may fetch
candidate source and publish checks/advisories; it does not enable ingestion or
rollouts. Production consumption stays off until the separate launch decision.

Checks reject invalid definitions and dependencies. Production checks also
reject reused versions with different content and missing or malformed release
notes. Potential compatibility breaks appear as advisory comments rather than
a separate required compatibility check. Require each environment's check from
the correct GitHub App only after observing it on a PR. The App needs repository access and the matching webhook secret.

## Staging-only test objects

`blueprints/test-core/` and `workers/test-core/` are reserved for staging tests.
The `Release excludes test shared objects` GitHub Actions check rejects PRs into
`release` if either path exists anywhere in the resulting tree, including files
that the PR did not change. It does not remove files or restrict `main`.

The release protection policy requires this check from GitHub Actions. Before
applying that policy, include this workflow in the release candidate and observe
the check on its PR. This guard does not add a production ingestion restriction;
administrators can still change or bypass GitHub policy.

To test ingestion of a new blueprint version without changing the workflow,
bump the patch version in the [test blueprint](../blueprints/test-core/blueprint.yaml)
and target `main`.

## Release workflow

Staging follows `main`. Production follows `release`. Release content is selected
manually, using cherry-picks and explicit reverts rather than rewriting objects
in an automated snapshot. Feature-flag support is deferred.

1. Dogfood and benchmark changes on `main`. Record the tested commit SHAs.
2. Create a candidate branch from the current `release`. Cherry-pick the selected
   changes, or bring over a tested main tree and explicitly revert the parts
   that should not ship. Review the complete resulting tree: combinations of
   individually tested changes can behave differently together.
3. Assign unused production versions for changed published objects. Update
   dependent constraints and exact release notes together. Retain prior notes.
   Production validation rejects changed content at an existing version.
4. Open a PR into `release` and verify the production shared-object check. The reviewer
   confirms which features ship; no script removes or bans staging features.
   Merge with squash when the release owner is ready. Each candidate starts
   from `release`, so selection does not depend on a main-to-release merge base.

Production ingestion and consumption are separate server controls after the
server ingestion-separation change deploys:

| `blueprint_catalog_ingestion_enabled` | `blueprint_catalog_enabled` | Behavior |
| --- | --- | --- |
| false | false | No ingestion, hosted resolution, or shared-object rollout |
| true | false | Ingest immutable production versions; no hosted resolution or rollout |
| either | true | Ingestion and hosted consumption, including rollout |

`shared_factory_objects` remains a separate product gate. Warp-hosted shared object ingestion defaults on in local, staging, and production. Production
consumption stays off by default. Deploying the ingestion-separation change
starts its Temporal worker; this does not enable hosted consumption. Ingestion freezes
version bytes even before customers can consume them. Git reverts do not undo
stored versions or factory updates. Keep the first 1.0.0 RC unmerged until its
content is final. No live production flag is changed by this repository.

### Initial setup and protections

1. Verify the staging and production validation Apps can read the repository and
   publish `warp/shared-factory-object-validation` on PRs to their own branches.
2. Record each validation check run's actual `app.id`. Preview each policy:
   `python3 script/protect-branches.py --branch main --validator-app-id <staging-app-id>`.
   Repeat with `--branch release` and the production validation App ID.
3. With repository administration access, add `--apply` after observing the
   checks. The script creates or updates only its named repository ruleset;
   inherited organization rules remain in force. Like warp-server, both branches
   require a PR, one approval, and App-bound shared-object validation. They do not
   require resolved threads, dismiss stale approvals, or require approval after
   the latest push. Both branches require the PR branch to be current with its target before
   merging, so checks run again after a base update. Neither uses a merge queue.
   `main` requires linear history; `release` has no linear-history rule. Both permit squash merges.
   Both block deletion and force pushes for their exact branch refs. Feature
   branches are unaffected. The shared-object rules have no bypass actors; server
   bypass membership was not readable, so this is not a claim of bypass parity.
   The script prints the policy by default.


Manual candidate PRs use the operator's existing GitHub access. No release
workflow App token or new release credential is required. The `release` bootstrap
contains an empty shared-object manifest; the first objects arrive through the separate RC PR.
Remove obsolete bootstrap release-preparation/policy files in that candidate;
they are not part of the manual release process.

The ruleset script does not install App access, credentials, webhooks, or branch
rules automatically. Keep production consumption disabled until
the separate launch decision. Version normalization and the staging consumer
cutover have already completed; do not reset staging again for this release.

## Maintenance lines

An entry directory is either `<name>` for the current line (at any version), or `<name>@<major>` for a maintenance line. This applies to both `blueprints/<name>@<major>/blueprint.yaml` and `workers/<roster>/<name>@<major>/agent.md`. The suffix must be a plain non-negative integer without leading zeros: `@0` and `@1` are valid; `@01`, `@1.4`, `@v1`, and `@latest` are invalid. A maintenance entry's version must have the directory's major.

Create a maintenance directory only when a backport is needed: copy the entry's last N.x content into `<name>@N/`, apply the fix, and bump its patch version. For production, a fix that applies to two lines requires two edits and version bumps. Delete the maintenance directory to retire that line.

The suffix is directory-only: the entry is still named `<name>`, and references such as `warp/core/task-worker@^1` stay unchanged. Two directories must not declare the same entry name and version. Versions need not increase relative to the base commit; production content changes still require a version change within each directory. The staging exception applies only to the highest stored version across the entire object, not independently to each maintenance line.

## Layout

- `blueprints/<name>/blueprint.yaml` defines the workflow. Its `stages/*.md` files are the stage prompts.
- `workers/<roster>/<name>/agent.md` defines a worker a blueprint staffs. Its frontmatter carries `version`, `agentType`, and the worker's configuration; its body is the worker's prompt.

## Blueprint shape

The `blueprint` block has a root `worker`, the foreman worker that runs the workflow, a root `start` whose `to` names the first stage, and `stages`. Each stage declares:

- `worker`: the worker that runs the stage.
- `inputs` and `outputs`: prose contracts describing what the stage receives and reports.
- `prompt`: the stage prompt, as `{ file: stages/<stage>.md }`.
- `requires`: capabilities the stage's worker must have, such as an MCP server.
- `gates`: named human checkpoints with `when`, `prompt`, and `outputs`; the stage waits for the answer before leaving.
- `start` and `stages`: entry edges and nested stages when a stage is a scope.
- `to`: the outgoing edges. Use a scalar for a single unconditional edge, or a list of `stage` / `when` entries where `when` is the condition the foreman judges.

`start` and `end` are reserved pseudo-stages and cannot be used as stage names. Stage names are unique. Every stage must be reachable from `start`, and `end` must be reachable, so the workflow can complete.

## Prompts

Prompt bodies use line-start `<slot>` declarations for optional text or text with a `<default>`, and `<choice>` declarations with `<when>` arms for selectable behavior. Put each opening and closing declaration tag on its own line, including when indented under a list item.

Submit shared object changes through pull requests.
