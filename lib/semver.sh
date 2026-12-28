#!/bin/sh

#
# Shared functions for semantic versions.
#
# A version takes the form `<major>.<minor>.<patch>`, with an optional
# `-<stage>.<n>` pre-release suffix, eg. `1.2.0` or `1.3.0-rc.0`. The stage
# holds only lowercase letters. No number may have a leading zero.
#
# Usage:
#   . "$(dirname "$0")/../lib/semver.sh"
#   if semver_valid "1.2.0"; then ...; fi
#

# Succeed if the given string is a version, with no `v` prefix.
# Usage: if semver_valid "<version>"; then ...; fi
semver_valid() {

  # `grep` matches line by line, so refuse any other character first,
  # newlines included.
  case "$1" in
    *[!abcdefghijklmnopqrstuvwxyz0123456789.-]*)
      return 1
      ;;
  esac

  semver_number='(0|[1-9][0-9]*)'
  if printf '%s\n' "$1" | LC_ALL=C grep -q -E \
    "^${semver_number}\.${semver_number}\.${semver_number}(-[a-z]+\.${semver_number})?\$"; then
    return 0
  fi
  return 1
}

# Print the version that follows a release version, ie. one with no
# pre-release suffix. Every number below the one that is raised goes to zero.
# Usage: next="$(semver_bump "<version>" "<major|minor|patch>")"
semver_bump() {
  semver_major="${1%%.*}"
  semver_rest="${1#*.}"
  semver_minor="${semver_rest%%.*}"
  semver_patch="${semver_rest#*.}"

  case "$2" in
    major) printf '%s.0.0\n' "$((semver_major + 1))" ;;
    minor) printf '%s.%s.0\n' "${semver_major}" "$((semver_minor + 1))" ;;
    patch) printf '%s.%s.%s\n' "${semver_major}" "${semver_minor}" "$((semver_patch + 1))" ;;
    *) return 1 ;;
  esac
  return 0
}

# Read tags from stdin, one per line, and print the version of the highest
# release tag, without its `v`. Pre-release tags, and tags that are not
# versions, are ignored. If a series is given, eg. `1` or `2.4`, only the
# versions in it count. Print nothing if there is no such tag.
# Usage: git tag --list | semver_latest "<series>"
semver_latest() {
  semver_number='(0|[1-9][0-9]*)'
  LC_ALL=C grep -E "^v${semver_number}\.${semver_number}\.${semver_number}\$" \
    | awk -v prefix="${1:+$1.}" '{ sub(/^v/, "") } index($0, prefix) == 1' \
    | sort -t . -k 1,1n -k 2,2n -k 3,3n \
    | tail -n 1
  return 0
}
