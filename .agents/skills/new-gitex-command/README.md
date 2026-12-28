# New GitEx command

Implement a new GitEx command from scratch, including tests and documentation.

## Interactivity

This skill is interactive, and isn't suited to unattended use. The agent asks
about anything it's unsure of, such as the command's name or interface. It also
asks if your description conflicts with the draft usage doc or the placeholder
script.

## How to invoke

> Implement `git <command-name>`.

## Outcomes

You get a working `bin/git-<name>` script, passing tests, and a usage doc. The
command is also listed in `bin/gitex`, `docs/usage/README.md`, and the main
`README.md`.

The agent runs `./run/check` until it passes, and compares the command's
behavior under Dash and Bash. It leaves the changes uncommitted for you to
review.

## Recommended models

Use a frontier model, with effort or thinking levels dialled up.
