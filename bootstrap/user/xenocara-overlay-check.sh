#!/bin/sh
# ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors.
set -eu
: "${CHECK_HTTP_ROOT:?}"
: "${OVERLAY_CHECK_SHA256:?}"
work=$(mktemp -d /tmp/xenocara-overlay.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
cd "$work"
ftp -V -o payload.tgz "$CHECK_HTTP_ROOT/payload.tgz"
test "$(sha256 -q payload.tgz)" = "$OVERLAY_CHECK_SHA256"
tar -xzf payload.tgz
cp -Rp pristine source
sh overlay/apply.sh "$work/source"
sh overlay/apply.sh "$work/source"
test "$(stat -f %p source/xserver/configure)" = "$(stat -f %p pristine/xserver/configure)"
cmp source/xserver/hw/xfree86/common/compiler.h overlay/xserver/hw/xfree86/common/compiler.h
# A later invalid source must prevent replacement of earlier valid files.
cp pristine/xserver/configure.ac source/xserver/configure.ac
printf '\n/* altered source */\n' >> source/xserver/hw/xfree86/common/compiler.h
if sh overlay/apply.sh "$work/source" > rejected.log 2>&1; then
    echo 'overlay incorrectly accepted an altered source'; exit 1
fi
grep 'unrecognized source:' rejected.log
cmp pristine/xserver/configure.ac source/xserver/configure.ac
rm -rf source
cp -Rp pristine source
printf '\n/* altered payload */\n' >> overlay/xserver/hw/xfree86/common/compiler.h
if sh overlay/apply.sh "$work/source" > rejected.log 2>&1; then
    echo 'overlay incorrectly accepted an altered payload'; exit 1
fi
cmp pristine/xserver/configure.ac source/xserver/configure.ac
printf 'XENOCARA_OVERLAY_CHECK_OK: application, repeat, permissions and pre-write tamper rejection\n'
