#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
pin=3ade0dcf1d27e67e5783ef807e73a1b9e0c0cce8
dir=lib/reactive-lib-omni
if [[ ! -d "$dir/.git" ]]; then
  mkdir -p lib
  git clone https://github.com/Reactive-Network/reactive-lib-omni.git "$dir"
fi
git -C "$dir" fetch origin "$pin"
git -C "$dir" checkout --detach "$pin"
test "$(git -C "$dir" rev-parse HEAD)" = "$pin"
