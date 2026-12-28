#!/bin/sh

#
# Shared functions for the pipeline workflow commands, such as `git temp`.
#
# These commands work only in a bare clone in `<project>/.bare`, with sibling
# worktrees, and with a trunk-based branch model. Each delivery pipeline has a
# `[<pipeline>/]dev` trunk, from which `[<pipeline>/]temp/*` and
# `[<pipeline>/]epic/*` branches are cut.
#
# The caller must source `print.sh` first. Functions that look something up
# write it to stdout. The following variables are shared with the caller.
#
#   pipeline_project      The absolute path of `<project>`
#   pipeline_remote       The remote's name, or empty if it does not exist
#   pipeline_prefix       `<pipeline>/`, or empty for an unnamed pipeline
#
# Each function that can fail prints its own error message, and returns 1.
# Call it as `<function> || return 1`. That form turns off `set -e` inside the
# function, so every Git command in this file must be checked explicitly.
#
# Refs are given to Git by their full names, so that a tag with the same name
# as a branch cannot be picked instead.
#
# Usage:
#   . "$(dirname "$0")/../lib/print.sh"
#   . "$(dirname "$0")/../lib/pipeline.sh"
#   pipeline_open || return 1
#   pipeline_select "" || return 1
#

# Check that the current directory is in a worktree of a repository with the
# required layout. Set `pipeline_project` and `pipeline_remote`, and warn if
# the remote does not exist.
# Usage: pipeline_open || return 1
pipeline_open() {
  if ! git rev-parse --git-dir >/dev/null 2>&1; then
    print_error "Not inside a Git repository."
    print_hint "Change into one of the project's worktrees, then try again."
    return 1
  fi

  # This fails in a bare repository, which is how Git sees `<project>` itself.
  if ! open_top="$(git rev-parse --show-toplevel 2>/dev/null)"; then
    print_error "Not inside a Git worktree."
    print_hint "Change into one of the project's worktrees, then try again."
    return 1
  fi

  open_common="$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null || true)"
  pipeline_project="${open_common%/.bare}"
  if [ "${pipeline_project}" = "${open_common}" ] \
    || [ "${pipeline_project}" != "${open_top%/*}" ]; then
    print_error "The repository is not laid out for the pipeline workflow."
    print_hint "It must be a bare clone in a '.bare' directory, with each worktree in a directory beside it."
    return 1
  fi

  pipeline_remote="${GITEX_DEFAULT_REMOTE_NAME:-origin}"
  if ! git remote get-url "${pipeline_remote}" >/dev/null 2>&1; then
    print_warning "There is no remote '${pipeline_remote}', so only local branches are used."
    print_hint "Add it with 'git remote add ${pipeline_remote} <url>', or name another in GITEX_DEFAULT_REMOTE_NAME."
    pipeline_remote=""
  fi
  return 0
}

# Update the remote-tracking branches, if there is a remote. The refspec is
# explicit, because `git clone --bare` does not configure one, and without it
# the remote-tracking branches would silently be left stale or missing.
# Usage: pipeline_fetch || return 1
pipeline_fetch() {
  if [ -z "${pipeline_remote}" ]; then
    return 0
  fi

  if ! git fetch --quiet "${pipeline_remote}" \
    "+refs/heads/*:refs/remotes/${pipeline_remote}/*"; then
    print_error "Failed to fetch from remote '${pipeline_remote}'."
    print_hint "Check the remote's URL with 'git remote -v'."
    return 1
  fi
  return 0
}

# Fetch the tags that start with `v` and do not exist locally, if there is a
# remote. Existing tags are left alone. `git fetch --tags` would fail if any of
# them had been moved on the remote, eg. a floating `v1` tag.
# Usage: pipeline_fetch_tags || return 1
pipeline_fetch_tags() {
  if [ -z "${pipeline_remote}" ]; then
    return 0
  fi

  if ! fetch_list="$(git ls-remote --tags --refs "${pipeline_remote}" "refs/tags/v*")"; then
    print_error "Failed to list the tags of remote '${pipeline_remote}'."
    print_hint "Check the remote's URL with 'git remote -v'."
    return 1
  fi

  set --
  while IFS= read -r fetch_line; do
    fetch_ref="refs/tags/${fetch_line#*refs/tags/}"
    if [ -n "${fetch_line}" ] && ! git show-ref --verify --quiet "${fetch_ref}"; then
      set -- "$@" "${fetch_ref}:${fetch_ref}"
    fi
  done <<EOF
${fetch_list}
EOF

  if [ $# -gt 0 ] && ! git fetch --quiet --no-tags "${pipeline_remote}" "$@"; then
    print_error "Failed to fetch the tags of remote '${pipeline_remote}'."
    print_hint "Fix the problem reported by Git, then try again."
    return 1
  fi
  return 0
}

# Print the name of the pipeline that a branch belongs to, which is empty for
# the unnamed pipeline. Return 1, silently, if it is not a pipeline branch.
# Usage: pipeline_of "<branch>"
pipeline_of() {
  case "$1" in
    dev|test|ready|release|temp/?*|epic/?*)
      printf '\n'
      return 0
      ;;
  esac

  # Match what follows the first component, rather than the end of the name,
  # so that `v1/temp/release` is not taken for a trunk.
  case "${1#*/}" in
    dev|test|ready|release|temp/?*|epic/?*)
      printf '%s\n' "${1%%/*}"
      return 0
      ;;
  esac
  return 1
}

# Print what kind of branch a branch of the selected pipeline is: `temp`,
# `epic`, `dev`, `test`, `ready`, or `release`. Call `pipeline_of` first, to
# check that the branch belongs to that pipeline.
# Usage: kind="$(branch_kind "<branch>")"
branch_kind() {
  kind_name="${1#"${pipeline_prefix}"}"
  printf '%s\n' "${kind_name%%/*}"
  return 0
}

# Set `pipeline_prefix` from the named pipeline or, if the name is empty, from
# the branch checked out in the current worktree. If `HEAD` is detached there,
# use the branch checked out in the `default` worktree.
# Usage: pipeline_select "<name>" || return 1
pipeline_select() {
  if [ -n "$1" ]; then
    case "$1" in
      */*)
        print_error "Invalid pipeline name '$1'."
        print_hint "Give the name alone, eg. 'v1', not a branch such as 'v1/dev'."
        return 1
        ;;
    esac
    pipeline_prefix="$1/"
    return 0
  fi

  if ! select_ref="$(git symbolic-ref --quiet HEAD 2>/dev/null)" \
    && ! select_ref="$(git -C "${pipeline_project}/default" symbolic-ref --quiet HEAD 2>/dev/null)"; then
    print_error "HEAD is detached, and the 'default' worktree has no branch checked out."
    print_hint "Name the pipeline with '--pipeline <name>'."
    return 1
  fi

  select_branch="${select_ref#refs/heads/}"
  if ! select_name="$(pipeline_of "${select_branch}")"; then
    print_error "Branch '${select_branch}' does not belong to a delivery pipeline."
    print_hint "Name the pipeline with '--pipeline <name>'."
    return 1
  fi
  pipeline_prefix="${select_name:+${select_name}/}"
  return 0
}

# Succeed if a branch exists, locally or as a remote-tracking branch.
# Usage: if branch_exists "<branch>"; then ...; fi
branch_exists() {
  if git show-ref --verify --quiet "refs/heads/$1"; then
    return 0
  fi
  if [ -n "${pipeline_remote}" ] \
    && git show-ref --verify --quiet "refs/remotes/${pipeline_remote}/$1"; then
    return 0
  fi
  return 1
}

# Print the path of the worktree that has a branch checked out. Print nothing
# if there is none.
# Usage: path="$(worktree_of "<branch>")"
worktree_of() {
  git worktree list --porcelain | awk -v ref="refs/heads/$1" '
    /^worktree / { path = substr($0, 10) }
    $0 == "branch " ref { print path; exit }'
  return 0
}

# Print the path at which a branch's new worktree is created: beside the
# others, and named after the branch, with each `/` replaced by `-`.
# Usage: path="$(new_worktree_path "<branch>")"
new_worktree_path() {
  printf '%s/%s\n' "${pipeline_project}" "$(printf '%s' "$1" | tr '/' '-')"
  return 0
}

# Print the path of the worktree that has a local branch checked out, creating
# the worktree if there is none.
# Usage: path="$(ensure_worktree "<branch>")" || return 1
ensure_worktree() {
  ensure_path="$(worktree_of "$1")"
  if [ -z "${ensure_path}" ]; then
    ensure_path="$(new_worktree_path "$1")"
    if [ -e "${ensure_path}" ]; then
      print_error "Cannot create a worktree for '$1', because '${ensure_path}' already exists."
      print_hint "Move the existing file or directory, or check out '$1' in another worktree."
      return 1
    fi
    if ! git worktree add --quiet "${ensure_path}" "$1" >&2; then
      print_error "Failed to create a worktree for '$1'."
      print_hint "Fix the problem reported by Git, then try again."
      return 1
    fi
  fi
  printf '%s\n' "${ensure_path}"
  return 0
}

# Print the name of the operation in progress in a worktree. Print nothing if
# there is none. `git status` does not report a pending squash merge, which
# only leaves a `SQUASH_MSG` file behind.
# Usage: operation="$(operation_in_progress "<path>")"
operation_in_progress() {
  operation_dir="$(git -C "$1" rev-parse --absolute-git-dir 2>/dev/null || true)"
  if [ -e "${operation_dir}/MERGE_HEAD" ]; then
    printf '%s\n' "merge"
  elif [ -e "${operation_dir}/CHERRY_PICK_HEAD" ]; then
    printf '%s\n' "cherry-pick"
  elif [ -e "${operation_dir}/REVERT_HEAD" ]; then
    printf '%s\n' "revert"
  elif [ -d "${operation_dir}/rebase-merge" ] || [ -d "${operation_dir}/rebase-apply" ]; then
    printf '%s\n' "rebase"
  elif [ -e "${operation_dir}/SQUASH_MSG" ]; then
    printf '%s\n' "squash merge"
  fi
  return 0
}

# Check that a worktree has no uncommitted changes, untracked files included,
# and no operation in progress.
# Usage: require_clean "<path>" || return 1
require_clean() {
  if ! clean_status="$(git -C "$1" status --porcelain 2>/dev/null)"; then
    print_error "Cannot read the worktree '$1'."
    print_hint "If its directory was deleted, run 'git worktree prune', then try again."
    return 1
  fi

  clean_operation="$(operation_in_progress "$1")"
  if [ -n "${clean_operation}" ]; then
    print_error "A ${clean_operation} is in progress in the worktree '$1'."
    print_hint "Finish it or abort it, then try again."
    return 1
  fi

  if [ -n "${clean_status}" ]; then
    print_error "The worktree '$1' has uncommitted changes."
    print_hint "Commit or stash them, then try again."
    return 1
  fi
  return 0
}

# Fast-forward a local branch to its remote-tracking branch, creating the
# local branch if it does not exist. Do nothing if it is already up to date, or
# only has commits that the remote does not, or if the remote has no copy of
# it. A worktree that has the branch checked out must be clean, but only if
# the branch has to move. Call `pipeline_fetch` first.
# Usage: sync_branch "<branch>" || return 1
sync_branch() {
  if [ -z "${pipeline_remote}" ]; then
    return 0
  fi

  sync_target="refs/remotes/${pipeline_remote}/$1"
  if ! git show-ref --verify --quiet "${sync_target}"; then
    return 0
  fi

  if git show-ref --verify --quiet "refs/heads/$1"; then
    if git merge-base --is-ancestor "${sync_target}" "refs/heads/$1"; then
      return 0
    fi
    if ! git merge-base --is-ancestor "refs/heads/$1" "${sync_target}"; then
      print_error "Branch '$1' has diverged from '${pipeline_remote}/$1'."
      print_hint "Reconcile the two branches, then try again."
      return 1
    fi
  fi

  sync_path="$(worktree_of "$1")"
  if [ -n "${sync_path}" ]; then
    require_clean "${sync_path}" || return 1
    if ! git -C "${sync_path}" merge --ff-only --quiet "${sync_target}" >&2; then
      print_error "Failed to fast-forward '$1' in the worktree '${sync_path}'."
      print_hint "Fix the problem reported by Git, then try again."
      return 1
    fi

  # Fetch from this same repository, rather than use `git update-ref`, because
  # `git fetch` refuses to do anything but fast-forward, and refuses to move a
  # branch that is being rebased in some worktree.
  elif ! git fetch --quiet . "${sync_target}:refs/heads/$1"; then
    print_error "Failed to fast-forward '$1'."
    print_hint "Fix the problem reported by Git, then try again."
    return 1
  fi
  return 0
}

# Check that a new branch's name is free, both locally and on the remote. The
# remote is asked directly, because a remote-tracking branch can outlive the
# branch it tracks. The full ref name is needed, because `git ls-remote`
# would match `temp/x` against `v1/temp/x` too.
# Usage: require_free_name "<branch>" || return 1
require_free_name() {
  free_place=""
  if git show-ref --verify --quiet "refs/heads/$1"; then
    free_place="locally"
  elif [ -n "${pipeline_remote}" ]; then
    free_status=0
    git ls-remote --exit-code --heads "${pipeline_remote}" "refs/heads/$1" >/dev/null \
      || free_status=$?
    case "${free_status}" in
      0)
        free_place="on '${pipeline_remote}'"
        ;;
      2)
        # No branch matches.
        ;;
      *)
        print_error "Failed to list the branches of remote '${pipeline_remote}'."
        print_hint "Check the remote's URL with 'git remote -v'."
        return 1
        ;;
    esac
  fi

  if [ -n "${free_place}" ]; then
    print_error "The branch '$1' already exists ${free_place}."
    print_hint "Choose a more specific slug."
    return 1
  fi
  return 0
}

# Cut a new branch from the tip of the pipeline's development trunk, in a new
# worktree beside the others, and report it. This is the whole of `git temp`
# and `git epic`, once they have parsed their options. Every check that does
# not depend on the trunk being up to date is made before the trunk is moved.
# Usage: start_branch "<type>" "<slug>" "<id>" "<pipeline>" || return 1
start_branch() {
  start_type="$1"
  start_slug="$2"
  start_id="$3"

  # The letters are spelled out, because in some locales the range `a-z`
  # also matches uppercase letters.
  case "${start_slug}" in
    ""|-*|*-|*[!abcdefghijklmnopqrstuvwxyz0123456789-]*)
      print_error "Invalid slug '${start_slug}'."
      print_hint "Use only lowercase letters, digits, and hyphens. Start and end with a letter or a digit."
      return 1
      ;;
  esac
  if [ "${#start_slug}" -gt 72 ]; then
    print_error "The slug is ${#start_slug} characters long."
    print_hint "Use at most 72 characters, and preferably no more than 50."
    return 1
  fi

  pipeline_open || return 1
  pipeline_select "$4" || return 1

  start_trunk="${pipeline_prefix}dev"
  start_name="${pipeline_prefix}${start_type}/${start_id:+${start_id}-}${start_slug}"
  if ! git check-ref-format --branch "${start_name}" >/dev/null 2>&1; then
    print_error "'${start_name}' is not a valid branch name."
    print_hint "Check the identifier and the pipeline's name."
    return 1
  fi

  pipeline_fetch || return 1

  if ! branch_exists "${start_trunk}"; then
    print_error "There is no development trunk '${start_trunk}'."
    print_hint "Check the pipeline's name. Run 'git branch --all' to list the branches."
    return 1
  fi

  require_free_name "${start_name}" || return 1

  start_path="$(new_worktree_path "${start_name}")"
  if [ -e "${start_path}" ]; then
    print_error "'${start_path}' already exists."
    print_hint "Choose a more specific slug, or move the existing file or directory."
    return 1
  fi

  sync_branch "${start_trunk}" || return 1

  if ! git worktree add --quiet --no-track -b "${start_name}" \
    "${start_path}" "refs/heads/${start_trunk}" >&2; then
    print_error "Failed to create the branch '${start_name}' in a new worktree."
    print_hint "Fix the problem reported by Git, then try again."
    return 1
  fi

  if [ "${#start_slug}" -gt 50 ]; then
    print_warning "The slug is ${#start_slug} characters long."
    print_hint "Prefer slugs of no more than 50 characters."
  fi

  # The first two lines are fixed, so that a script can read them.
  printf '%s\n' "${start_name}" "${start_path}"
  printf 'Cut from %s at %s.\n' "${start_trunk}" \
    "$(git rev-parse --short "refs/heads/${start_name}")"
  if [ -n "${pipeline_remote}" ]; then
    printf 'To publish: git push --set-upstream %s %s\n' "${pipeline_remote}" "${start_name}"
  fi
  return 0
}
