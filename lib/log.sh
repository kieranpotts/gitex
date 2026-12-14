#!/bin/sh

# Shared argument handling and output settings for the log commands.
# The caller supplies its name and the optional argument type. The parsed
# value is available to the caller in log_value.
log_setup() {
  log_command="$1"
  log_operand="$2"
  shift 2
  log_value=""
  log_error=""
  log_literal=false

  for log_arg in "$@"; do
    if [ "${log_literal}" = false ]; then
      case "${log_arg}" in
        --no-color)
          disable_color
          continue
          ;;
        --)
          if [ "${log_operand}" = path ]; then
            log_literal=true
            continue
          fi
          ;;
      esac
    fi

    if [ -n "${log_error}" ]; then
      continue
    fi
    if [ "${log_operand}" = none ] || [ -n "${log_value}" ]; then
      log_error="Unexpected argument '${log_arg}'."
    elif [ "${log_literal}" = false ] && [ "${log_arg#-}" != "${log_arg}" ]; then
      log_error="Unknown option '${log_arg}'."
    elif [ -z "${log_arg}" ]; then
      log_error="The ${log_operand} cannot be empty."
    else
      log_value="${log_arg}"
    fi
  done

  if [ -n "${log_error}" ]; then
    print_error "${log_error}"
    if [ "${log_operand}" = none ]; then
      print_hint "git-${log_command} accepts no arguments other than --no-color."
    else
      print_hint "Specify at most one ${log_operand} for 'git ${log_command}'."
    fi
    return 1
  fi

  if ! git rev-parse --git-dir >/dev/null 2>&1; then
    print_error "Not inside a Git repository."
    return 1
  fi

  return 0
}

# Apply GitEx's color rules to Git's own output, even with a custom color.diff.
log_git() {
  if color_enabled 1; then
    log_color=always
  else
    log_color=never
  fi
  git -c color.ui="${log_color}" -c color.diff="${log_color}" "$@"
  return 0
}

# The first argument controls paging. The remaining arguments go to git log.
log_history() {
  log_pager="$1"
  shift
  log_format='%C(red)%h%C(reset)  %<(60,trunc)%s  %C(green)%<(14)%ar  %C(blue)%an%C(yellow)%d%C(reset)'
  log_git --literal-pathspecs "${log_pager}" log --graph --format="${log_format}" "$@"
  return 0
}

log_require_head() {
  if ! git rev-parse --verify HEAD >/dev/null 2>&1; then
    print_error "There are no commits on the current branch."
    return 1
  fi
  return 0
}
