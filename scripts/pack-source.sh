#!/usr/bin/env bash
# Run before injecting any credentials. Retain complete upstream tracked sources,
# including recursively checked-out submodules, plus the exact public build recipe.
set -euo pipefail
builder="$1"
upstream="$2"
out="$3"
mkdir -p "$out"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
git -C "$builder" archive HEAD > "$tmp/build-recipe.tar"
git -C "$upstream" submodule status --recursive > "$out/submodules.txt"
if grep -Eq '^[-+U]' "$out/submodules.txt"; then
    echo "Submodules are not at their recorded revisions" >&2
    exit 1
fi
# Split into <2 GiB pieces to respect GitHub's per-release-asset limit.
git -C "$upstream" ls-files --recurse-submodules -z |
    tar -C "$upstream" --null --no-recursion -T - -cf - |
    gzip -1 | split -b 900M -d - "$out/upstream-source.tar.gz.part-"
gzip -1 < "$tmp/build-recipe.tar" > "$out/build-recipe.tar.gz"
