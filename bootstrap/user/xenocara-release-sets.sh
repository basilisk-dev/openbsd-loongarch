#!/bin/sh
# ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors.
# Package a separately installed Xenocara DESTDIR; retain failed output for review.
set -eu
export PATH=/bin:/sbin:/usr/bin:/usr/sbin
test "$#" -eq 2 || { echo "usage: $0 DESTDIR NEW_RELEASEDIR" >&2; exit 1; }
export DESTDIR="$1" RELEASEDIR="$2" MACHINE=loongarch64
case "$DESTDIR" in /*) ;; *) exit 1 ;; esac
case "$RELEASEDIR" in /*) ;; *) exit 1 ;; esac
test "$(machine -a)" = "$MACHINE"
test -d "$DESTDIR"
test ! -e "$RELEASEDIR"
cd /usr/xenocara/distrib/sets
# The upstream top-level checkdist target ignores failure. Call this directly.
/bin/sh checkflist -u
work=$(mktemp -d /usr/obj/xenocara-release-audit.XXXXXXXX)
trap 'status=$?; echo XENOCARA_RELEASE_AUDIT: "$work"; exit "$status"' EXIT
check_archive()
{
    setname="$1"
    archive="$2"
    gzip -t "$archive"
    tar -tzf "$archive" > "$work/$setname.members"
    sed 's,/$,,' "$work/$setname.members" | sort > "$work/$setname.actual"
    /bin/sh gensetlist "$setname" > "$work/$setname.list"
    sort "$work/$setname.list" > "$work/$setname.expected"
    diff -u "$work/$setname.expected" "$work/$setname.actual"
    printf 'XENOCARA_RELEASE_CONTENTS_OK: %s\n' "$setname"
}
# OpenBSD 8.0 embeds the configuration archive in xbase, rather than shipping
# a separate xetc80.tgz. Audit its members before packaging the outer archive.
check_archive xetc "$DESTDIR/var/sysmerge/xetc.tgz"
mkdir -p "$RELEASEDIR"
/bin/sh maketars 80
for setname in xbase xfont xserv xshare; do
    check_archive "$setname" "$RELEASEDIR/${setname}80.tgz"
done
cd "$RELEASEDIR"
sha256 xbase80.tgz xfont80.tgz xserv80.tgz xshare80.tgz > SHA256
sha256 -c SHA256
printf 'XENOCARA_RELEASE_SETS_OK: audited four archives and embedded xetc\n'
sync
