# GitEx Implementation Roadmap

This checklist tracks the implementation status of the GitEx commands as
defined in the usage documentation.

## Status

Last reviewed on 2026-10-26.

A command is ticked only when it has all of:

- a working implementation in `bin/`;
- a real test suite in `test/`;
- and a usage doc in `docs/usage/`.

Every unticked command is scaffolded but not implemented. Each one has each
of the following.

- A script in `bin/` with a header comment and a rough draft body, marked
  `# TODO: DRAFT IMPLEMENTATION`. The drafts have not been reviewed and some
  do not run. Some also contain bashisms that must be removed.

- A placeholder test file in `test/`, with the test body commented out.

- A usage doc in `docs/usage/`, which may describe intended rather than
  actual behavior.

Use `.agents/skills/new-command/SKILL.md` as the checklist when finishing
each command.

## GitEx
- [x] `gitex`

## Cloning
- [x] `git cl`

## Branching
- [x] `git br`
- [x] `git orphan`
- [x] `git co`
- [x] `git sw`
- [x] `git delete`
- [x] `git fell`
- [x] `git branches`
- [x] `git tracking`
- [x] `git current`
- [x] `git default`
- [x] `git backup`

## Tagging
- [x] `git tags`
- [x] `git versions`

## Staging
- [x] `git state`
- [x] `git working`
- [x] `git staged`
- [x] `git track`
- [x] `git untrack`

## Ignoring
- [x] `git ignored`
- [x] `git ignore`
- [x] `git unignore`

## Committing
- [x] `git cm`
- [x] `git wip`
- [x] `git resume`

## Redoing commits
- [x] `git amend`
- [x] `git unamend`
- [x] `git reword`
- [x] `git fixup`

## Undoing changes
- [x] `git uncommit`
- [x] `git discard`
- [x] `git unstage`
- [x] `git undo`
- [ ] `git rewind` (Planned)

## Merging
- [x] `git ff`
- [x] `git squash`
- [x] `git pick`

## Pushing and pulling
- [x] `git down`
- [x] `git up`
- [x] `git sync`
- [x] `git push-all`
- [x] `git rebase-all`
- [x] `git upstream`
- [x] `git remotes`
- [x] `git download`

## Stashing
- [x] `git stashed`
- [ ] Other stash aliases (Planned)

## Logs
- [x] `git history`
- [x] `git recent`
- [x] `git graph`
- [x] `git last`
- [x] `git filelog`
- [x] `git changes`
- [x] `git fetched`
- [x] `git author`
- [x] `git contrib`

## Configuration
- [x] `git configure`
- [x] `git whoami`

## Pipeline workflow

These commands are scaffolded differently from the others. Each script handles
`--help` and otherwise refuses to run, with developer notes in place of a
draft body. Each test file holds live tests for the scaffold, plus the planned
test cases as skipped stubs. The usage docs describe the intended behavior
in full.

- [x] Shared `lib/pipeline.sh`, with the functions that `git temp` and
      `git epic` need, and a pytest fixture for a `.bare` project with an
      `origin` remote.
- [ ] Extend `lib/pipeline.sh` with what `git integrate`, `git bump`, and
      `git release` need, eg. fetching tags, and finding or creating a
      branch's worktree.
- [ ] `git release`
- [x] `git temp`
- [x] `git epic`
- [ ] `git integrate`
- [ ] `git bump`
- [x] State the minimum Git version in `docs/requirements.md`.

## Dev tooling

### Scratch repository for manual testing

Proposal for a throwaway repository in which to try the GitEx commands by hand,
alongside the automated tests.

- [ ] Add `run/scratch` and a matching `make scratch` target, following the
      existing `run/` and `Makefile` pattern.

- [ ] Build the scratch environment in a gitignored `.scratch/` directory
      inside the worktree, so it works identically on the host and in the
      devcontainer and its files can be opened in the editor. Add `/.scratch/`
      to `.gitignore`.

- [ ] Guard against operating on the GitEx repository itself. A nested
      repository whose `.git` is missing lets Git discover the parent repository,
      so a destructive command such as `git uncommit` would rewrite GitEx's own
      history. The launcher must set `GIT_CEILING_DIRECTORIES` to the scratch
      directory's parent, and refuse to start unless `.scratch/repo/.git`
      exists.

- [ ] Rebuild from scratch on every run, so that state consumed by destructive
      commands (amend, squash, undo) can be restored with one command.

- [ ] Seed the fixtures that the commands need:

      - a few commits on `main`, a feature branch, and a tag;

      - a bare `.scratch/origin.git` remote, for `sync`, `up`, `down`,
        `push-all`, `upstream`, and `fetched`;

      - optionally, a second clone acting as a teammate, to produce a
        diverged upstream;

      - staged and unstaged changes, for `state`, `staged`, `working`,
        and `discard`.

- [ ] Write the seeding in shell rather than reusing `test/helper.py`, so the
      launcher does not depend on Poetry.

- [ ] Isolate the developer's own Git configuration by pointing
      `GIT_CONFIG_GLOBAL` at a scratch config with a dummy identity and
      commit signing disabled. Offer a `--real-config` flag to opt back in.

- [ ] Open a subshell in `.scratch/repo` with `bin/` prepended to `PATH`.
      Exiting the subshell returns to the caller's directory.

- [ ] Support `--shell <sh|bash|zsh>`. The interactive shell does not determine
      which shell runs the scripts, because each script's shebang does. So the
      launcher must generate a shim directory, prepended to `PATH`, in which
      each `git-<name>` runs `exec <shell> /abs/path/bin/git-<name> "$@"`.

- [ ] Apply the same approach to the pytest suite, parametrizing the `bin`
      fixture over `sh`, `bash`, and `zsh`.

### Continuous integration

- [ ] Run the test suite on Alpine Linux in CI, at a later date. Alpine's
      `/bin/sh` is BusyBox ash, and it has no `/bin/env`, so it catches
      portability problems that the Debian-based dev container and the
      Ubuntu-based CI runners cannot. It is not suitable as the dev container
      base, because of its musl libc, so it belongs in CI only.

### Miscellany

- [ ] Make sure underlying Git commands are printed out, unless verbosity is
      turned off.

- [ ] Integration tests?

- [ ] GitHub Page?

- [ ] Review open issues
