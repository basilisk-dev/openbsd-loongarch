#!/bin/sh
# ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors.
# Run only after completing the native Xenocara build on this guest.
set -eu
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/X11R6/bin
: "${CHECK_HTTP_ROOT:?}"
: "${XRELEASE_PAYLOAD_SHA256:?}"
test "$(machine -a)" = loongarch64
work=$(mktemp -d /usr/obj/xenocara-release.XXXXXXXX)
# Upstream font-cache generation runs as BUILDUSER and must traverse DESTDIR.
chmod 755 "$work"
trap 'status=$?; echo XENOCARA_RELEASE_WORK: "$work"; exit "$status"' EXIT
cd "$work"
ftp -V -o payload.tgz "$CHECK_HTTP_ROOT/payload.tgz"
test "$(sha256 -q payload.tgz)" = "$XRELEASE_PAYLOAD_SHA256"
tar -xzf payload.tgz
sh overlay/apply.sh /usr/xenocara
mkdir dest
export DESTDIR="$work/dest"
cd /usr/xenocara
# Install the existing objects into an empty tree. Do not call release-clean
# or build here: neither is needed to stage a completed native build.
make release-install
sh "$work/release-sets.sh" "$DESTDIR" "$work/sets"
printf 'XENOCARA_RELEASE_OK: %s\n' "$work/sets"
