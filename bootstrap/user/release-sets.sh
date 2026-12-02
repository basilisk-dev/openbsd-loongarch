#!/bin/sh
# Package an audited release destination; installer media is built separately.
set -eu
export PATH=/bin:/sbin:/usr/bin:/usr/sbin
export DESTDIR=/release-dest RELEASEDIR=/release/8.0/loongarch64
trap 'status=$?; sync; if test "$status" -ne 0; then echo RELEASE_SETS_FAILED: status $status; /sbin/halt -p; fi' EXIT
cd /usr/src/distrib/sets
/bin/sh checkflist
# Only consume a kernel produced by the separate build/relink stage.
test -s /bsd.release
test -s "$DESTDIR/usr/share/relink/kernel.tgz"
test ! -e "$RELEASEDIR"
mkdir -p "$RELEASEDIR"
/bin/sh maketars 80
for set in base comp game man; do
    archive="$RELEASEDIR/${set}80.tgz"
    gzip -t "$archive"
    tar -tzf "$archive" > /tmp/release-archive-list
    sed 's,/$,,' /tmp/release-archive-list | sort > /tmp/release-archive-sorted
    cat "lists/$set/mi" "lists/$set/md.loongarch64" > /tmp/release-expected-list
    if test "$set" = comp; then
        cat lists/comp/clang.loongarch64 >> /tmp/release-expected-list
    fi
    sort /tmp/release-expected-list > /tmp/release-expected-sorted
    diff -u /tmp/release-expected-sorted /tmp/release-archive-sorted
    printf 'RELEASE_SET_CONTENTS_OK: %s\n' "$set"
done
install -m 644 /bsd.release "$RELEASEDIR/bsd"
install -m 644 "$DESTDIR/usr/mdec/BOOTLOONGARCH64.EFI" "$RELEASEDIR/BOOTLOONGARCH64.EFI"
cd "$RELEASEDIR"
sha256 bsd BOOTLOONGARCH64.EFI base80.tgz comp80.tgz game80.tgz man80.tgz > SHA256
sha256 -c SHA256
printf 'RELEASE_SETS_OK: audited base comp game man archives and native kernel staged\n'
sync
