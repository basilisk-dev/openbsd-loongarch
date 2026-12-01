#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH
mount -u -w /
trap 'status=$?; sync; if test "$status" -ne 0; then printf "VND_FAILED: status %s\n" "$status"; /sbin/halt -p; fi' EXIT
mkdir -p /mnt/vnd
vnconfig vnd0 /nested.img
vnconfig -l vnd0
mount -t ffs /dev/vnd0a /mnt/vnd
cmp /expected /mnt/vnd/original
cp /expected /mnt/vnd/created
mv /mnt/vnd/original /mnt/vnd/renamed
if vnconfig -u vnd0; then
    printf 'VND_FAILED: detached a mounted disk\n'
    exit 1
fi
umount /mnt/vnd
fsck_ffs -fn /dev/rvnd0a
vnconfig -u vnd0
# Reattach the file and verify persisted contents through a fresh mount.
vnconfig vnd0 /nested.img
mount -r -t ffs /dev/vnd0a /mnt/vnd
cmp /expected /mnt/vnd/created
cmp /expected /mnt/vnd/renamed
test ! -e /mnt/vnd/original
if (printf 'unexpected\n' > /mnt/vnd/readonly); then
    printf 'VND_FAILED: read-only mount accepted a write\n'
    exit 1
fi
umount /mnt/vnd
fsck_ffs -fn /dev/rvnd0a
vnconfig -u vnd0
sync
printf 'VND_OK: file-backed FFS write, detach, reattach and read-only mount\n'
