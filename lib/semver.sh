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
