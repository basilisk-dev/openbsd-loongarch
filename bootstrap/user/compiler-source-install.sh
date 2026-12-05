#!/bin/sh
# Copy regular-file compiler updates, preserving unchanged dependency timestamps.
set -eu
test "$#" -eq 2
source_root=${1%/}
target_root=${2%/}
test -n "$source_root"
test -d "$source_root"
# Reject unsupported payload entries before installing any file.
test -z "$(find "$source_root" ! -type d ! -type f -print)"
find "$source_root" -type f | while IFS= read -r source; do
    target=$target_root/${source#"$source_root"/}
    same_mode=yes
    if test -x "$source"; then
        test -x "$target" || same_mode=no
    else
        test ! -x "$target" || same_mode=no
    fi
    if test "$same_mode" = yes && cmp -s "$source" "$target"; then
        continue
    fi
    mkdir -p "$(dirname "$target")"
    cp -p "$source" "$target"
    # Payload mtimes can predate retained objects. Changed files must be newer.
    touch "$target"
done
