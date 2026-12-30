---
name: azuredevops
version: 1.0.0
description: "Mechanics for working with Azure Repos pull requests: branches and commits, creating and updating draft PRs, reading a PR and its comment threads, posting comments, and checking merge status. Use for any branch, commit, or PR operation on a repository hosted on dev.azure.com."
---

# azuredevops

How to use Azure DevOps (Azure Repos). This skill covers the mechanics of the surface, not what to implement or how to judge a change.

## Identity

An Azure Repos repository is addressed by organization, project, and repository:

```text
https://dev.azure.com/<organization>/<project>/_git/<repository>
```

REST endpoints follow `https://dev.azure.com/<organization>/<project>/_apis/git/repositories/<repository>/...?api-version=7.1`. Repository and project IDs are UUIDs; names also work in routes. Branch refs come back as `refs/heads/<branch>` — strip the prefix when comparing to a bare branch name.

## Tools and credentials

- Prefer the `az` CLI with the `azure-devops` extension (`az repos ...`), non-interactively. Pass `--organization https://dev.azure.com/<organization>` and `--project <project>` on every command, or set them once with `az devops configure --defaults`.
- Authenticate the CLI by exporting a token as `AZURE_DEVOPS_EXT_PAT`. For raw REST, send the same token as a bearer header (`Authorization: Bearer $TOKEN`) or PAT basic auth (`-u :$TOKEN`).
- Warp injects a `dev.azure.com` git credential for user-backed `CREATOR` runs, for runs that an Azure DevOps service hook starts, and for Factory service-account (`EXECUTOR`) runs when the Factory has a ready Warp-managed Azure DevOps identity. To use the same token for `az` or REST, read it from git: `printf 'protocol=https\nhost=dev.azure.com\n\n' | git credential fill | sed -n 's/^password=//p'`. If git has no credential for `dev.azure.com`, use a token that the environment supplies (for example an `AZURE_DEVOPS_TOKEN` secret). If neither is present, report the missing credential and stop — do not guess or reuse credentials from another forge.
- Use `git` with `--no-pager` for local operations.
- Never complete (merge) a PR, and never vote on one. Azure DevOps treats a vote — including approve — as a distinct reviewer signal this skill's agents must never issue; comment instead.

## Branches and commits

- Branch off the repository's default branch unless the task names another base. Capture it once (e.g. `BASE_BRANCH=main`) and reuse the variable everywhere, including the PR's target.
- Name factory branches `factory/<short-slug>`.
- The git identity and Azure DevOps credentials for this run are already configured. Use them as-is; never set or override them, whether through `git config user.*`, `git -c user.*`, `--author`, or the `GIT_AUTHOR_*`/`GIT_COMMITTER_*` environment variables.
- A factory's or agent's display name belongs in labels, comments, and footers - never in a commit's author or committer field.

## Creating a PR

```bash
az repos pr create --draft --organization "https://dev.azure.com/<organization>" --project "<project>" \
  --repository "<repository>" --source-branch "<branch>" --target-branch "$BASE_BRANCH" \
  --title "<title>" --description "$(cat /tmp/pr_body.md)"
```

- Call `report_pr` immediately after the PR is created.
- Verify the creation: `az repos pr show --id <id> --organization ... --query "{source:sourceRefName,target:targetRefName,draft:isDraft}"`. A wrong source or target means the PR is wrong — abandon it (`az repos pr update --id <id> --status abandoned`) and create it again correctly.
- Promote when ready: `az repos pr update --id <id> --draft false`.
- Without the `az` CLI, create via REST: `POST .../pullrequests?api-version=7.1` with `sourceRefName: "refs/heads/<branch>"`, `targetRefName: "refs/heads/$BASE_BRANCH"`, `title`, `description`, and `isDraft: true`.

## Reporting the PR as a run output

Call the `report_pr` tool with the PR's HTTPS URL (`https://dev.azure.com/<organization>/<project>/_git/<repository>/pullrequest/<id>`) and its source branch as soon as the PR exists in your run — whether you created it or adopted an existing one. Without it, nothing is recorded as a run output even though the PR exists.

## Reading a PR and its feedback

```bash
az repos pr show --id <id> --organization "https://dev.azure.com/<organization>"
git fetch origin "refs/pull/<id>/merge" 2>/dev/null || git fetch origin "<source-branch>"
```

Comments live in threads: `GET .../repositories/<repository>/pullRequests/<id>/threads?api-version=7.1`. Each thread carries its `status` (`active`, `fixed`, `closed`, ...) and its comments inline. Read every thread before revising; an empty thread list does not mean there is no feedback — check the PR description too.

## Posting comments

A PR comment is permanent — be concise. Aim for 4 lines and 300 characters.

Azure DevOps Markdown joins two lines into one paragraph unless the first line ends with two spaces. Put a blank line between lines that must stay apart.

### Footer

End every comment and reply with this line, after a blank line:

```
[Open session](<session url>) · [View in factory](<run url>)
```

Keep only these existing session and run links in run-backed replies; do not add automation or Factory identity text or a separate Factory link. Do not link back to the PR. The reader is already on it. Resolve the links once per run and reuse them. If you cannot resolve either link, remove that link (or both links) and post the comment. The footer does not apply to the PR description.

- `<session url>` needs `$OZ_CLI`, the path or command that the runtime exports for the run. Never hardcode the binary name; it changes with the channel:
  ```bash
  "$OZ_CLI" run get "$OZ_RUN_ID" --output-format json --jq '.session_link // empty'
  ```
- `<run url>`: `${WARP_FACTORY_ORIGIN}/runs/${OZ_RUN_ID}` when both environment variables are available. Opens the current run, not the Factory's activity feed.

- New thread: `POST .../pullRequests/<id>/threads?api-version=7.1` with `{"comments":[{"content":"<body>","commentType":"text"}],"status":"active"}`.
- Reply: `POST .../pullRequests/<id>/threads/<threadId>/comments?api-version=7.1` with `{"content":"<body>","parentCommentId":<n>,"commentType":"text"}`.
- Anchor an inline finding with `threadContext`: `{"filePath":"/<path>","rightFileStart":{"line":<n>,"offset":1},"rightFileEnd":{"line":<n>,"offset":1}}` (use the `leftFile*` pair for removed lines). Paths carry a leading slash.
- After a revision addresses a finding, reply in that thread with the commit SHA, then set the thread's `status` to `fixed` via `PATCH .../threads/<threadId>?api-version=7.1`. Leave threads you did not address `active`, with a reply that says why.

## Merge status

```bash
az repos pr show --id <id> --organization "https://dev.azure.com/<organization>" \
  --query "{mergeStatus:mergeStatus,status:status,isDraft:isDraft}"
```

- `mergeStatus: conflicts` means the branch conflicts with the target: fetch the target branch and merge it into the PR branch, resolve only mechanically safe conflicts, push, and check again. Do not rebase a shared branch.
- `queued` means Azure is still computing — retry a few times with short delays rather than converting an unknown result into a claim of success.
- These are point-in-time reads. Do not block on build validation policies finishing before reporting or handing off a PR.

## Media in PR bodies

Embed screenshots or video links in the PR description markdown. Never commit media files to the branch.
