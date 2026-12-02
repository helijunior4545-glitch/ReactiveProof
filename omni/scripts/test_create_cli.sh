#!/usr/bin/env bash
set -euo pipefail
# Validate the CLI surface actually used by the deployment helper.
help=$(forge create --help)
for flag in --from --account --broadcast --json --value --constructor-args; do
  grep -Fq -- "$flag" <<< "$help"
done
if grep -nE 'forge create .*--sender([[:space:]]|$)' scripts/deploy-smart-alert.sh; then
  echo "Unsupported forge create sender flag" >&2
  exit 1
fi
echo "Forge create CLI flags verified"
