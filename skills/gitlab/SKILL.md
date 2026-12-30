---
name: gitlab
version: 1.0.0
description: "Mechanics for working with GitLab MRs with the glab CLI: branches and commits, creating and updating draft MRs, reading an MR and its feedback surfaces, posting a review with inline discussions, checking CI and mergeability, and resolving threads. Use for any branch, commit, or MR operation."
---

# gitlab

How to use GitLab. This skill covers the mechanics of the surface, not what to implement or how to judge a change.

## Tools

- Use the `glab` CLI, non-interactively. Pass `--repo <group>/<project>` (nested namespaces included) on every command.
- Use `git` with `--no-pager` for local operations.
- `glab` is assumed installed and authenticated in factory environments. Use `glab api <endpoint>` for anything the higher-level `glab mr`/`glab issue` commands don't cover — GitLab's REST API has no single endpoint that matches every gap, so fall back to it per section below.
- Never merge an MR.
- Never approve an MR. GitLab treats approval as a distinct, stronger signal than commenting, and this skill's agents must never issue it — stricter than the equivalent GitHub skill, which only forbids merging.

## Branches and commits

- Branch off the repository's base branch. Confirm the base branch from the repository's conventions; do not assume `main`. Capture it once into a variable (e.g. `BASE_BRANCH=develop`) when you check out, and reuse that same variable everywhere a base branch is named - including the MR's `--target-branch` - instead of typing a branch name again.
- Name factory branches `factory/<short-slug>`.
- The git identity and GitLab credentials for this run are already configured. Use them as-is; never set or override them, whether through `git config user.*`, `git -c user.*`, `--author`, or the `GIT_AUTHOR_*`/`GIT_COMMITTER_*` environment variables.
- A factory's or agent's display name belongs in labels, comments, and footers - never in a commit's author or committer field.

## Creating an MR

```bash
glab mr create --draft --repo <group>/<project> --source-branch <branch> --target-branch "$BASE_BRANCH" \
  --title "<title>" --description "$(cat /tmp/mr_body.md)"
```

- Call `report_pr` immediately after `glab mr create` returns.
- Write the body to a file first, then interpolate it with `$(cat ...)`: `glab mr create` has no `--description-file` flag. Do not inline a multi-line body directly in the command.
- Size the body to the change, not the template - a body is as permanent as a comment. The implementation agent's PR description section sets the proportionality rule; this skill only carries the mechanics.
- Verify the creation: `glab mr view <mr> --repo <group>/<project> --output json --jq '{source: .source_branch, target: .target_branch, changes: .changes_count}'`. A wrong source branch, a target branch that does not match `$BASE_BRANCH`, or 0 changes means the MR is wrong. Close it and create it again correctly.
- Promote when ready: `glab mr update <mr> --repo <group>/<project> --ready`.
- Update title or description: `glab mr update <mr> --repo <group>/<project> --title "<title>" --description "$(cat <file>)"`.

## Reporting the MR as a run output

Call the `report_pr` tool with the MR's HTTPS URL (e.g. `https://gitlab.com/<group>/<project>/-/merge_requests/<iid>`) and its source branch as soon as the MR exists in your run — whether you just created it or you adopted an existing one (e.g. picking up review of an MR opened earlier). This is what makes the MR show up as a run output in the UI; without it, nothing is recorded even though the MR itself exists. Adopting an MR is easy to treat as "nothing to report" since you did not open it — report it anyway.

## Labeling an MR or issue

Every MR and issue you open or adopt carries this factory's own label, `factory:<alias>`. Apply it as soon as you have the artifact in hand.

Resolve the alias first. It is the top-level `alias` in the factory's own `factory.yaml`, checked out beside the skills listed in `WARP_SKILL_DIRS`. Resolve it once per run and reuse it:

```bash
skills_root="${WARP_SKILL_DIRS##*,}"
factory_root="${skills_root%/skills}"
factory_alias=$(sed -n 's/^alias:[[:space:]]*//p' "$factory_root/factory.yaml" | head -1 \
  | sed -e 's/[[:space:]]*$//' -e 's/^"\(.*\)"$/\1/' -e "s/^'\(.*\)'$/\1/")
```

An empty `$factory_alias` means the label is unresolved - warn and leave the artifact unlabeled. Never apply a bare `factory:`.

Canonicalize the parsed value the way the platform derives its own label (`deriveFactoryLabel` in `logic/factory_labels.go`), or a raw value can create a second, mismatched label instead of reusing the one the platform already manages:

```bash
factory_alias=$(printf '%s' "$factory_alias" | tr -s '[:space:][:cntrl:]' ' ' | sed -e 's/^ *//' -e 's/ *$//')
if [ "$(printf '%s' "$factory_alias" | wc -m)" -gt 42 ]; then
  factory_alias="$(printf '%s' "$factory_alias" | cut -c1-41)…"
fi
```

With the alias in hand, run the line that matches the artifact:

```bash
glab mr update <mr> --repo <group>/<project> --label "factory:$factory_alias"
glab issue update <issue> --repo <group>/<project> --label "factory:$factory_alias"
```

If no label exists, create it first then try re-applying:

```bash
glab label create --name "factory:$factory_alias" --repo <group>/<project>
```

Applying it blocks nothing: on failure, warn and carry on with an unlabeled artifact rather than aborting. Re-applying is free, so apply rather than checking first.

## Reading an MR

```bash
glab mr view <mr> --repo <group>/<project> --output json --jq '{title,description,sha,target_branch,changes_count,draft}'
glab mr diff <mr> --repo <group>/<project>
glab mr checkout <mr> --repo <group>/<project>
```

## Reading all feedback surfaces

An MR has two comment surfaces — notes and discussions — simpler than GitHub's three. `glab mr view --comments` shows one rendered view of them. Read the raw surface with `--paginate` so nothing is missed:

```bash
glab api "projects/:fullpath/merge_requests/<mr>/discussions" --paginate
```

Each discussion carries its own notes plus `resolvable` and `resolved` state inline — there is no separate GraphQL query for thread resolution the way GitHub requires; the REST response already has it. An empty result does not mean there is no feedback: also check `glab mr view <mr> --comments` for system-log activity that discussions omits.

## Posting comments

A GitLab comment is permanent and stacks in the MR timeline - be concise. Aim for 4 lines and 300 characters.

### Footer

End every comment - including replies from `scripts/resolve-threads` - with:

```
[Open session](<session url>) · [View in factory](<run url>)
```

Keep only these existing session and run links in run-backed replies; do not add automation or Factory identity text or a separate Factory link. No link back to the MR - redundant on the surface the reader is already on. Resolve the links once per run and reuse them. Drop either link that cannot be resolved, even both, rather than skipping the comment. Does not apply to the MR description.

- To @-mention a person in a comment, reply, or MR description, use the GitLab username provided to you. Never type a handle inferred from a display name, an email, or a chat handle.
- `<session url>` needs `$OZ_CLI`, the path or command the runtime exports for the run. Never hardcode the binary name - it varies by channel:
  ```bash
  "$OZ_CLI" run get "$OZ_RUN_ID" --output-format json --jq '.session_link // empty'
  ```
- `<run url>`: `${WARP_FACTORY_ORIGIN}/runs/${OZ_RUN_ID}` when both environment variables are available. Opens the current run, not the Factory's activity feed.

## Posting a review

GitLab has no atomic review API: there is no single call that posts a body plus a batch of inline comments as one unit, and no `REQUEST_CHANGES` equivalent event. Compose the same effect out of two REST calls, in order:

1. Post the summary as a top-level note:
   ```bash
   glab api "projects/:fullpath/merge_requests/<mr>/notes" -f body="$(cat /tmp/review_body.md)"
   ```
2. Post each inline finding as its own positioned discussion. `glab api` has no `--jq` flag (unlike `glab mr view`/`glab ci status`) - pipe its `--output json` to a standalone `jq` instead. A position object needs `base_sha`, `head_sha`, and `start_sha` from the MR's own `diff_refs` - fetch it once and reuse it for every discussion in the loop. `-f`/`-F` cannot build the nested `position` object (they serialize as literal top-level keys like `"position[base_sha]"`, which GitLab ignores), so build the payload as real JSON with `jq -n` and submit it via `--input -` with an explicit JSON content-type header:
   ```bash
   DIFF_REFS=$(glab api "projects/:fullpath/merge_requests/<mr>" --output json | jq '.diff_refs')
   BASE_SHA=$(echo "$DIFF_REFS" | jq -r '.base_sha')
   HEAD_SHA=$(echo "$DIFF_REFS" | jq -r '.head_sha')
   START_SHA=$(echo "$DIFF_REFS" | jq -r '.start_sha')
   jq -n --arg body "<finding>" --arg base "$BASE_SHA" --arg head "$HEAD_SHA" --arg start "$START_SHA" \
     --arg path "<path>" --argjson line <line> \
     '{body: $body, position: {position_type: "text", base_sha: $base, head_sha: $head, start_sha: $start, new_path: $path, new_line: $line}}' \
     | glab api "projects/:fullpath/merge_requests/<mr>/discussions" --method POST \
         --header "Content-Type: application/json" --input -
   ```
   Use `old_path`/`old_line` in place of the `new_*` pair to comment on a removed line. `glab mr note create <mr> --file <path> --line <line>` wraps this same call and resolves the position automatically, but it is marked experimental by `glab` itself; prefer the explicit `glab api` form above for reliability, and fall back to the convenience command only for a quick manual check.
- Every inline comment must point at a file and line in the MR's diff. GitLab silently rejects a position on an unchanged line — verify each `new_path`/`new_line` (or `old_path`/`old_line`) against the diff first.
- Never approve. There is no `event` parameter to soften: a note-only review is the entire mechanism, whether the finding is approving or blocking in substance. Say so in the summary note's wording instead of any approval action.

## CI and mergeability

```bash
glab ci status --repo <group>/<project>
glab api "projects/:fullpath/merge_requests/<mr>" --output json | jq '{detailed_merge_status,merge_status}'
```

- Read `detailed_merge_status` first (`mergeable`, `ci_still_running`, `not_approved`, `conflict`, etc. — GitLab 15.6+). On an instance older than 15.6 the field is absent; fall back to the coarser `merge_status` (`can_be_merged`, `cannot_be_merged`, `unchecked`).
- A `conflict` (or `cannot_be_merged`) status: fetch the base branch and merge it into the MR branch. Do not rebase a branch that others share. Resolve only mechanically safe conflicts, push, and check again.
- `unchecked` / `ci_still_running` / null: GitLab is still computing. Retry a few times with short delays. Do not convert an unknown result into a claim of success.
- These commands are point-in-time reads. Do not block on CI: never sleep-and-recheck until the checks finish before reporting or handing off an MR. Report the current state and move on; a CI failure that lands later arrives as its own follow-up.

## Resolving review threads

After a revision addresses a review finding:
1. Reply in that discussion with the commit that addresses it (link the commit SHA).
2. Resolve the discussion through the REST endpoint `PUT /projects/:id/merge_requests/:merge_request_iid/discussions/:discussion_id`, with `resolved` set to the real boolean `true` - there is no GraphQL mutation to reach for here, unlike GitHub. `glab api ... -F resolved=true` sends that correctly; `-f` (`--raw-field`) would send the string `"true"` instead, since GitLab declares `resolved` as a Boolean parameter.

Use the bundled script for both steps in one call, with `--footer` from Posting comments above:

```bash
scripts/resolve-threads --repo <group>/<project> --mr <iid> \
  --discussion-ids <discussion_id1,discussion_id2> --revision <N> --commit-sha <sha> \
  --footer "$FOOTER"
```

The script replies with a link to the commit, then resolves each listed discussion. It derives the commit link from the project's own `web_url` rather than assuming `gitlab.com`, so it works against a self-managed instance too. Do not resolve a discussion without a reply that shows where it was addressed. Leave a discussion that you did not address open, with a reply that says why.

Do not also post a summary comment - the per-discussion replies are already the complete record.

## Reviewers

```bash
glab mr update <mr> --repo <group>/<project> --reviewer <username>
```

Resolve the reviewer's GitLab username from the task context you already have — the requester or assignee named in the originating issue, ticket, or conversation. There is no bundled resolution script for GitLab: unlike a public email search on GitHub, there is no reliable public directory to cross-check a GitLab username against, so a guessed username is more likely to land on an unrelated account. If the task context does not name a reviewer unambiguously, ask rather than guess.

## Media in MR bodies

Embed screenshots or video links in the MR body markdown. Never commit media files to the branch.
