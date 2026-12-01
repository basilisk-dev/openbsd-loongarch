#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH
trap 'status=$?; sync; if test "$status" -ne 0; then printf "FILESYSTEMS_FAILED: status %s\n" "$status"; /sbin/halt -p; fi' EXIT
mount -u -w /
mkdir -p /mnt/fat /mnt/iso
mount_msdos /dev/sd1c /mnt/fat
mount_cd9660 -o ro /dev/sd2c /mnt/iso
cmp /etc/media-pattern '/mnt/fat/A long media filename.bin'
cmp /etc/media-pattern '/mnt/iso/A long media filename.bin'
if cp /etc/media-pattern /mnt/iso/forbidden; then
    printf 'read-only ISO unexpectedly accepted a write\n'
    exit 1
fi
cp /etc/media-pattern '/mnt/fat/Guest long filename.bin'
mv '/mnt/fat/Guest long filename.bin' /mnt/fat/persist.bin
mkdir /mnt/fat/subdirectory
cp /etc/media-pattern /mnt/fat/subdirectory/check.bin
cp /etc/media-pattern /mnt/fat/deleted.bin
rm /mnt/fat/deleted.bin
umount /mnt/fat
mount_msdos /dev/sd1c /mnt/fat
cmp /etc/media-pattern /mnt/fat/persist.bin
cmp /etc/media-pattern /mnt/fat/subdirectory/check.bin
test ! -e /mnt/fat/deleted.bin
umount /mnt/fat
umount /mnt/iso
sync
printf 'FILESYSTEMS_OK: FAT long names, write/rename/remove/remount and read-only Rock Ridge ISO\n'
