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

Each blueprint, worker, and hosted skill has its own semantic version.

References use `warp/<name>@<constraint>` for blueprints and
`warp/<roster>/<name>@<constraint>` for workers. A constraint can be an exact
version, a major range such as `^1`, or `latest`. A major range limits updates
to a compatible major version; `latest` does not.

1. Open staging-only PRs against `main`. Keep the current version and do not
   add a release note. Staging can update the contents of the newest stored
   version of each component in place.
2. When you promote changes to production, open a PR against `release`. Bump
   the version of each component whose content changes and add a release note
   for each new version in that PR. Do not alter a published production version.
3. As part of the same release, apply the matching version bumps to `main`.
   Keep the versions in sync for components on both branches. Preserve any
   staging changes that are not part of the release.

Release notes describe changes and any required upgrade action. Blueprint notes
are under `changelog/blueprints/<name>/<version>.md`; worker notes are under
`changelog/workers/<roster>/<name>/<version>.md`. Skill notes are under
`changelog/skills/<name>/<version>.md`.

## Maintenance lines

An entry directory is either `<name>` for the current line (at any version), or `<name>@<major>` for a maintenance line. This applies to blueprints, workers, and hosted skills. The suffix must be a plain non-negative integer without leading zeros: `@0` and `@1` are valid; `@01`, `@1.4`, `@v1`, and `@latest` are invalid. A maintenance entry's version must have the directory's major.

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

## Hosted skills

- Put the current line in `skills/<name>/SKILL.md`. Put a maintenance line in
  `skills/<name>@<major>/SKILL.md`.
- Use the [Agent Skills format](https://agentskills.io/specification). The root
  `SKILL.md` is a regular UTF-8 file. Its frontmatter `name` is the logical slug
  without the `@<major>` suffix. Its `description` is nonempty text of at most
  1024 characters. Use at most 64 characters for the name: lowercase ASCII
  letters, digits, and single hyphens between segments.
- Keep companion files inside the same directory, for example in `references/`,
  `scripts/`, or `assets/`. Do not nest a second `SKILL.md` or include symlinks
  or Git submodules.
- Use the exact directory name as each catalog key. Declare every package
  directory once, and use only `version` in each entry. Use canonical SemVer
  without `v` or build metadata. No two entries may publish the same logical
  name and version.

Example `catalog.yaml` (do not enable before the reader deploy):

```yaml
schemaVersion: v1alpha1
skills:
  code-review:
    version: '2.1.0'
  'code-review@1':
    version: '1.9.4'
```

Do not merge an active `skills:` key into `main` until the staging
`warp-server` catalog reader deploys. Wait for the production reader before
adding it to `release`. The previous strict reader rejects unknown catalog keys,
including an empty `skills: {}` map.

On `main`, follow the staging rule above: keep the version for edits to the
newest stored version and do not add a new release note. On `release`, bump a
skill's version for any package change, including companion files, and add
`changelog/skills/<name>/<version>.md`. Use the logical name even for a
maintenance release. Keep release notes for prior versions and sync production
version bumps back to `main`.

The **Validate hosted skills** workflow checks candidates for PRs targeting
`main` and `release`. To run the same preflight locally, use Python 3.9+ and run
these commands from the repository root with the candidate committed:

```sh
python3 -m pip install -r script/requirements.txt
python3 -m unittest discover -s script
python3 script/validate_skills.py --target main
python3 script/validate_skills.py --target release <candidate-ref>
```

The validator reads the committed Git tree, not the working directory. Production
validation requires a nonempty, regular UTF-8 release note at the exact path
for each declared version. This preflight does not publish packages or compare
them against stored versions. The App-owned
`warp/shared-factory-object-validation` check remains the publication gate.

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
