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

# Release staging can use an MFS mounted with noperm.
mkdir -p /mnt/memory
mount_mfs -s 16384 -o noperm swap /mnt/memory
cp /expected /mnt/memory/first
ln /mnt/memory/first /mnt/memory/linked
mv /mnt/memory/first /mnt/memory/renamed
cmp /expected /mnt/memory/renamed
cmp /expected /mnt/memory/linked
umount /mnt/memory
mount_mfs -s 16384 -o noperm swap /mnt/memory
test ! -e /mnt/memory/linked
test ! -e /mnt/memory/renamed
cp /expected /mnt/memory/fresh
cmp /expected /mnt/memory/fresh
umount /mnt/memory
printf 'MFS_OK: noperm memory filesystem writes, links, unmount and fresh instance\n'
sync
