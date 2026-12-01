#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH
mount -u -w /
trap 'status=$?; sync; if test "$status" -ne 0; then printf "NEWFS_FAILED: status %s\n" "$status"; /sbin/halt -p; fi' EXIT
mkdir -p /mnt/vnd
for format in 1 2; do
    vnconfig vnd0 /nested.img
    printf '/ *\n' | disklabel -wAT- vnd0
    disklabel vnd0
    newfs -O "$format" /dev/rvnd0a
    mount -t ffs /dev/vnd0a /mnt/vnd
    cp /expected /mnt/vnd/persist
    sync
    umount /mnt/vnd
    fsck_ffs -fn /dev/rvnd0a
    vnconfig -u vnd0
    vnconfig vnd0 /nested.img
    mount -r -t ffs /dev/vnd0a /mnt/vnd
    cmp /expected /mnt/vnd/persist
    umount /mnt/vnd
    fsck_ffs -fn /dev/rvnd0a
    vnconfig -u vnd0
    printf 'NEWFS_FFS%s_OK: native label and format, writes, reattach, fsck\n' "$format"
done
sync
