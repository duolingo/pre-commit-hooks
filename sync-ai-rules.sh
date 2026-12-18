#!/usr/bin/env sh
# Runs sync_ai_rules in Docker only when the commit changes an AI rule source.
#
# pre-commit doesn't pass deleted files to hooks, so a `files` filter alone misses a commit that
# only deletes rule files. This hook always runs instead: pre-commit passes it the changed rule
# files, and the script asks Git on the host for staged deletions. If there are neither, the script
# exits before it starts a container. The Docker image has no Git, so the check must run here.
#
# Usage: sync-ai-rules.sh IMAGE [FILE...]

set -eu

image="$1"
shift

if [ "$#" -eq 0 ] && ! git diff --cached --name-only --no-renames --diff-filter=D 2> /dev/null \
  | grep -qE '^(\.cursor/|\.code_review/)|(^|/)\.agents/'; then
  exit 0
fi

# Match the options that pre-commit uses for `language: docker_image` hooks
exec docker run --rm -u "$(id -u):$(id -g)" -v "${PWD}:/src:rw,Z" --workdir /src "${image}" \
  sh -c 'PYTHONPATH=/ python3 -m sync_ai_rules'
