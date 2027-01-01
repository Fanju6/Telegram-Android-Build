#!/usr/bin/env bash
set -euo pipefail
upstream=TelegramMessenger/Telegram-Android
channel="$CHANNEL"
[[ "$channel" == stable || "$channel" == nightly ]] || exit 1

# The upstream GitHub Releases/tags stopped tracking current versions in 2024.
# A stable candidate is the newest master commit explicitly bumping a release version.
commits=$(gh api "repos/$upstream/commits?sha=master&per_page=100")
stable=$(jq -r '[.[] | select((.commit.message | split("\n")[0]) | test("^update to [0-9]+\\.[0-9]+\\.[0-9]+ \\([0-9]+\\)$";"i"))][0].sha // empty' <<<"$commits")
head=$(jq -r '.[0].sha' <<<"$commits")
if [[ "$channel" == stable ]]; then
    sha="$stable"
    [[ -n "$sha" ]] || { echo "::error::No upstream version-update commit in the latest 100 commits"; exit 1; }
else
    sha="$head"
fi
[[ "$sha" =~ ^[a-f0-9]{40}$ ]] || { echo "::error::Invalid upstream SHA"; exit 1; }
[[ "$TARGET_SDK" == 36 || "$TARGET_SDK" == 37 ]] || exit 1
tag="$channel-${sha:0:12}-sdk$TARGET_SDK-arm64"
{
    echo "publish=$PUBLISH"
    echo "sha=$sha"
    echo "tag=$tag"
    echo "channel=$channel"
    echo "target_sdk=$TARGET_SDK"
} >> "$GITHUB_OUTPUT"
if [[ "$PUBLISH" == true ]]; then
    # A 404 means absent; other API errors must not silently create duplicate releases.
    response=$(mktemp)
    if gh api "repos/$GITHUB_REPOSITORY/releases/tags/$tag" > "$response" 2>&1; then
        if [[ "$(jq -r ' .draft ' "$response")" == false ]]; then
            echo "build=false" >> "$GITHUB_OUTPUT"
            echo "Release $tag already exists."
            exit 0
        fi
    elif ! grep -Eq 'HTTP[^ ]* 404|HTTP 404' "$response"; then
        cat "$response" >&2
        exit 1
    fi
    rm -f "$response"
    if [[ "$channel" == nightly && "$sha" == "$stable" && "$GITHUB_EVENT_NAME" == schedule ]]; then
        echo "build=false" >> "$GITHUB_OUTPUT"
        echo "Nightly is identical to stable; skipping scheduled duplicate."
        exit 0
    fi
fi
echo "build=true" >> "$GITHUB_OUTPUT"
