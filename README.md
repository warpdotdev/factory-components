# Factory Components

Reusable blueprints and workers for software factories, published by Warp.

## What are factory components?

A software factory brings agents, workflows, and engineering practices into one
shared configuration. Shared factory components let teams start from a published
workflow and adapt it to their own repositories and conventions.

This repository publishes blueprints and workers. It also defines the layout
and release checks for Git-backed hosted skills:

- **Blueprints** define how work moves through stages, transitions, and human
  checkpoints.
- **Workers** define the agents that carry out that work, including their
  responsibilities and instructions.
- **Skills** package reusable instructions in `SKILL.md` with any companion
  files. The optional `skills` map in `catalog.yaml` assigns versions.

These definitions build on the [Open Factory Spec](https://github.com/warpdotdev/open-factory-spec).
[Warp Factories](https://www.warp.dev/factories) runs them in the cloud.

## The core workflow

The [core blueprint](blueprints/core/blueprint.yaml), referenced as `warp/core@^1`,
provides a workflow for taking engineering requests from intake to delivery:

- A **foreman** coordinates incoming requests and communicates with the requester.
- A **researcher** answers bounded informational questions without changing code.
- A **task worker** retains context through triage, specification, implementation,
  security checks, review, and revisions.

The workflow includes checkpoints for scoping, specification approval, and
handoff of a pull request. A small, well-defined change can skip a specification;
a larger or ambiguous request can pause for decisions before implementation.

Browse the [core workers](workers/core/) and the
[core release notes](changelog/blueprints/core/1.0.0.md) for more detail.

## Use a shared blueprint

Reference a hosted blueprint from a stage in your factory's `factory.yaml`:

```yaml
blueprint:
  worker: foreman
  start:
    to: engineering
  stages:
    engineering:
      extends: warp/core@^1
      to: end
```

This example assumes your factory defines a local `foreman` worker. The imported
blueprint supplies the workflow inside the `engineering` stage and staffs its
hosted workers. Your factory supplies its repositories, integrations, credentials,
and execution environment.

See the [Blueprint guide](https://github.com/warpdotdev/open-factory-spec/blob/main/docs/blueprints.md)
and [Factory configuration guide](https://github.com/warpdotdev/open-factory-spec/blob/main/docs/factory.md)
for the surrounding configuration.

## Customize workers and stages

Shared components expose named parameters for adapting their instructions. For
example, a local worker can extend the hosted task worker and add guidance:

```yaml
# workers/task-worker/worker.md frontmatter
---
extends: warp/core/task-worker@^1
params:
  additional_instructions:
    text: Follow the project's coding style and architecture.
---
```

Set worker parameters through `params`, rather than putting them in the Markdown
body of the extension. A text override replaces a parameter's default; use
`additional_instructions` to add guidance without replacing an existing section.
Defining a local extension does not itself replace a hosted worker in an imported
blueprint; configure the blueprint's staffing when you want it to use that worker.

Available choices include visual verification, autonomy, issue tracking, merge
policy, and pull request approval policy. Read the declarations in the
[worker definitions](workers/core/) and [stage prompts](blueprints/core/stages/)
for supported parameters and defaults. Keep related choices consistent across
workers and stages, such as merge and approval policies on the foreman and task
worker.

Parameters customize instructions. They do not grant credentials, tool access,
or permission to bypass human checkpoints and repository protections.

## Choose a version

Blueprints and workers have separate semantic versions. References use these
forms:

| Object | Reference |
| --- | --- |
| Blueprint | `warp/core@^1` |
| Worker | `warp/core/task-worker@^1` |

Use a major range such as `^1` to accept compatible updates, or an exact version
such as `1.0.0` to select a specific release. `latest` is also supported, but does
not constrain updates to a major version. Hosted blueprints reference their
workers by major range so that a new worker major requires a tested blueprint
release.

Published production versions are immutable. Read the [release notes](changelog/)
when evaluating an update. Each component has its own notes, including any action
needed when upgrading.

## Explore the repository

```text
blueprints/<name>/
├── blueprint.yaml             # Workflow definition and version
└── stages/*.md                # Instructions for each stage
workers/<roster>/<name>/
└── agent.md                   # Worker configuration, version, and instructions
skills/<name>/ or skills/<name>@<major>/
├── SKILL.md                   # Standard Agent Skills instructions
└── references/, scripts/, assets/  # Optional companions
changelog/skills/<name>/<version>.md  # Production skill release note
catalog.yaml                   # Catalog schema version and optional skills map
```

Do not add an active `skills:` key until the `warp-server` catalog reader
supports it in the environment that reads the branch. Staging follows `main`;
production follows `release`. See the [maintainer guide](docs/maintaining.md#hosted-skills)
for the schema, release rules, and validation commands.

## Learn more

Read the [component reference](docs/maintaining.md) for configuration choices,
skill dependencies, and version layout.

To learn more about software factories as code, start with the
[Open Factory Spec](https://github.com/warpdotdev/open-factory-spec) and the
[Warp Factories documentation](https://docs.warp.dev/factories/).
