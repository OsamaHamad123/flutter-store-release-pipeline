#!/usr/bin/env bash
# Bump the version in pubspec.yaml before a release.
#
#   scripts/bump_version.sh patch     1.4.2+17 -> 1.4.3+18
#   scripts/bump_version.sh minor     1.4.2+17 -> 1.5.0+18
#   scripts/bump_version.sh major     1.4.2+17 -> 2.0.0+18
#   scripts/bump_version.sh build     1.4.2+17 -> 1.4.2+18
#   scripts/bump_version.sh set 2.1.0 1.4.2+17 -> 2.1.0+18
#
# The build number here is only a floor: the release workflows take
# max(pubspec build, highest build in the store + 1), so a stale number in
# pubspec can never cause a rejected upload.
set -euo pipefail

PUBSPEC="${PUBSPEC:-pubspec.yaml}"
part="${1:-}"

current=$(grep -E '^version:' "$PUBSPEC" | head -1 | sed 's/version: *//')
if [[ ! "$current" =~ ^([0-9]+)\.([0-9]+)\.([0-9]+)(\+([0-9]+))?$ ]]; then
  echo "ERROR: '$current' in $PUBSPEC is not MAJOR.MINOR.PATCH+BUILD" >&2
  exit 1
fi
major=${BASH_REMATCH[1]} minor=${BASH_REMATCH[2]} patch=${BASH_REMATCH[3]} build=${BASH_REMATCH[5]:-0}

case "$part" in
  major) major=$((major + 1)); minor=0; patch=0 ;;
  minor) minor=$((minor + 1)); patch=0 ;;
  patch) patch=$((patch + 1)) ;;
  build) ;;
  set)
    new="${2:-}"
    if [[ ! "$new" =~ ^([0-9]+)\.([0-9]+)\.([0-9]+)$ ]]; then
      echo "ERROR: 'set' needs a version like 2.1.0" >&2
      exit 1
    fi
    major=${BASH_REMATCH[1]} minor=${BASH_REMATCH[2]} patch=${BASH_REMATCH[3]}
    ;;
  *)
    echo "usage: $0 {major|minor|patch|build|set X.Y.Z}" >&2
    exit 1
    ;;
esac

next="$major.$minor.$patch+$((build + 1))"
# Portable in-place edit (GNU and BSD sed differ on -i).
tmp=$(mktemp)
sed "s/^version: .*/version: $next/" "$PUBSPEC" > "$tmp" && mv "$tmp" "$PUBSPEC"
echo "$current -> $next"
