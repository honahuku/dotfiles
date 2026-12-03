#!/bin/sh
set -eu

temporary_directory="$(mktemp -d /tmp/dotfiles-task.XXXXXXXX)"
trap 'rm -rf -- "$temporary_directory"' EXIT
export TMPDIR="$temporary_directory"

"$@"
