# Shared component reference

Warp publishes reusable blueprints and workers for software factories.
The core blueprint coordinates a foreman, a task worker, and a read-only
researcher. The task worker retains context through triage, specification,
implementation, security checks, review, and revisions.

## Configuration choices

Workers and stages declare their supported parameters beside their instructions.
Set overrides through `params`. A text override replaces the parameter's default.
Use `additional_instructions` to add guidance without replacing a section.

The lifecycle stages expose `visual_verification`. Set it consistently across
triage, specification, implementation, and review. The foreman and task worker
also expose autonomy, merge, and approval policies. Keep their choices consistent.
These parameters customize instructions; they do not grant credentials or
permission to bypass human checkpoints and repository protections.

Blueprint imports can customize staffing and stage parameters. See the
[Blueprint guide](https://github.com/warpdotdev/open-factory-spec/blob/main/docs/blueprints.md)
for the configuration schema.

## Skill dependencies

`warp/core` expects factory-wide `pre-work-checks`, `code-quality`, `code-review`,
and `ui-verification` skills. Importing a hosted blueprint or
worker does not install them transitively. A non-seeded factory must supply
these skills and its configured integration skills before using the stages.
Workers report a missing dependency before the operation that requires it.

Stage prompts retain the seed workflow and the existing customization slots.
The hosted security pass and configurable policies remain hosted extensions.
In particular, the review stage applies the skill’s missing-visual-proof rule
only when its selected `visual_verification` choice requires proof; mismatched
supplied proof still fails review. Skill methods do not override that choice.

## Versions and release notes

Each blueprint, worker, and automation has its own semantic version. The
`warp-factory-component-exports.yaml` manifest declares only the schema version.

References use `warp/<name>@<constraint>` for blueprints and automations, and
`warp/<roster>/<name>@<constraint>` for workers. A constraint can be an exact
version, a major range such as `^1`, or `latest`. A major range limits updates
to a compatible major version; `latest` does not.

1. Open staging-only PRs against `main`. Keep the current version and do not
   add a release note. Staging can update the contents of the newest stored
   version of each component in place. A new component starts at `1.0.0`. Add
   its release note in the PR that adds it.
2. When you promote changes to production, open a PR against `release`. Bump
   the version of each component whose content changes and add a release note
   for each new version in that PR. Do not alter a published production version.
3. As part of the same release, apply the matching version bumps to `main`.
   Keep the versions in sync for components on both branches. Preserve any
   staging changes that are not part of the release.

Release notes describe changes and any required upgrade action. Blueprint notes
are under `changelog/blueprints/<name>/<version>.md`; worker notes are under
`changelog/workers/<roster>/<name>/<version>.md`; automation notes are under
`changelog/automations/<name>/<version>.md`.

## Maintenance lines

An entry directory is either `<name>` for the current line (at any version), or `<name>@<major>` for a maintenance line. This applies to both `blueprints/<name>@<major>/blueprint.yaml` and `workers/<roster>/<name>@<major>/agent.md`. Automations have no maintenance lines. The suffix must be a plain non-negative integer without leading zeros: `@0` and `@1` are valid; `@01`, `@1.4`, `@v1`, and `@latest` are invalid. A maintenance entry's version must have the directory's major.

Create a maintenance directory only when a backport is needed. Copy the entry's
last N.x content into `<name>@N/` and apply the fix. Bump its patch version in
the production release PR. A production fix that applies to two lines requires
two edits and version bumps. Delete the maintenance directory to retire that line.

The suffix is directory-only: the entry is still named `<name>`, and references
such as `warp/core/task-worker@^1` stay unchanged. Two directories must not
declare the same entry name and version. Versions need not increase relative to
the base commit; production content changes still require a version change
within each directory.

Staging can update the newest stored version of the component, not the newest
version on each maintenance line. If a backport would change an older stored
version, prepare the versioned backport in the PR against `release`.

## Layout

- `blueprints/<name>/blueprint.yaml` defines the workflow. Its `stages/*.md` files are the stage prompts.
- `workers/<roster>/<name>/agent.md` defines a worker a blueprint staffs. Its frontmatter carries `version`, `agentType`, and the worker's configuration; its body is the worker's prompt.
- `automations/<name>/automation.md` defines an automation. Its frontmatter carries `version` and the automation's fields; its body is the prompt.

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

## Hosted automations

The hosted automations match the default automations that Warp adds to a
Factory for its integrations. Each prompt is the default prompt, unchanged.

### Definition rules

- The name is the directory name. It starts with a lowercase letter or a digit
  and continues with lowercase letters, digits, `-`, or `_`.
- The frontmatter must declare `version` and at least one trigger.
- The frontmatter cannot set `extends`, `runner`, `environmentId`, `secrets`,
  `mcpServers`, or `harness.auth`.
- `displayName` is the name that a Factory shows for the automation.
- A definition contains no customer value. A GitHub filter names the Factory's
  label and repositories with `{{factory.label}}` and
  `{{factory.repositories}}`. Each Factory resolves them to its own values
  each time it applies its configuration. An automation whose variable has no
  value is disabled.

### Use in a Factory

Include an automation in `imports/warp.yaml`. The Factory applies it as
`@warp/<name>`:

```yaml
source: warp
automations:
  include:
    - slack-dms
    - github-pr-labeled
```

To change an included automation, add
`automations/@warp/<name>/automation.md` with `extends: warp/<name>` and the
fields to replace. A local automation with another name can also extend a
hosted one: with `extends: warp/<name>` when the Factory includes it, or with
a versioned reference such as `extends: warp/<name>@^1` when it does not.

- An override replaces a whole field. An override that sets `triggers` replaces
  every hosted trigger and filter.
- An override with an empty body keeps the hosted prompt.
- An included automation that another local automation extends is not applied
  on its own. Add an override for it to keep it.
- An `extends` without a version follows the include. A versioned `extends`
  must use the same constraint as the include; an include without a version
  selects `latest`.

### Default state

| Automation | Default | A Factory override supplies |
| --- | --- | --- |
| `slack-dms`, `slack-app-mentions`, `gitlab-bot-mentions` | Enabled | Nothing |
| `github-pr-closed-or-merged`, `github-pr-labeled`, `github-pr-labeled-review`, `github-issue-labeled`, `github-pr-review-submitted` | Enabled, scoped to the Factory's label and GitHub.com repositories | Nothing |
| `github-factory-mention-assign` | Disabled | `enabled: true` and `triggers` with the accounts to match |
| `linear-agent-sessions` | Disabled | `enabled: true` and `triggers` with the Linear teams |
| `jira-agent-sessions`, `jira-app-mentions` | Disabled | `enabled: true` and `triggers` with the Jira projects |
| `teams-app-mentions` | Disabled | `enabled: true` and one trigger per Teams team with its channels |
| `azure-devops-mentions-and-assignments` | Disabled | `enabled: true` and `triggers` with the repositories |

The disabled automations need values that a hosted definition cannot name.
`teams-app-mentions` cannot be applied without its override.

A GitHub Enterprise Server host needs one local automation per host. It
extends the hosted automation and sets `displayName` and `triggers`, with
`ghes_instance_uid` in each filter.

### Stages

Two automations send their runs to a stage of the `warp/core` blueprint:
`github-pr-labeled-review` sets `stage: review` and
`github-pr-review-submitted` sets `stage: implement`. A Factory applies them
unchanged only when its blueprint declares that stage. To run one without the
stage, add an override that sets `worker`; `worker` replaces `stage`.

`github-pr-labeled` starts on the same event as `github-pr-labeled-review` and
sets no stage: its prompt tells the foreman to enter the review stage. Include
one of the two, not both.
