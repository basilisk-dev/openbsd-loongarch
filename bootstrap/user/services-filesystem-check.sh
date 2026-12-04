#!/bin/sh
# Run in a disposable integrated-kernel guest; use only an unused vnd0 and private files.
set -eu
case $(sysctl -n kern.osversion | cut -d'#' -f1) in
SERVICES|DEBUGGER|GENERIC.MP) ;;
*) echo 'Unsupported kernel configuration for services acceptance' >&2; exit 1 ;;
esac
(cd /dev && sh MAKEDEV vnd0 fuse)
vnconfig -l vnd0 | grep 'not in use'
work=$(mktemp -d /home/services-filesystems.XXXXXXXX)
mounted=no
attached=no
cleanup() {
    if test "$mounted" = yes; then umount "$work/mnt" || return; fi
    if test "$attached" = yes; then vnconfig -u vnd0 || return; fi
    if test "$status" -eq 0; then
        rm -rf "$work"
    else
        echo "Filesystem failure diagnostics retained at $work"
    fi
}
trap 'status=$?; cleanup; exit "$status"' EXIT
trap 'exit 1' HUP INT TERM
cd "$work"
mkdir mnt
dd if=/dev/zero of=ext2.img bs=1m count=64
vnconfig vnd0 ext2.img
attached=yes
newfs_ext2fs -I /dev/rvnd0c
mount_ext2fs /dev/vnd0c "$work/mnt"
mounted=yes
dd if=/dev/urandom of=expected bs=1024 count=256
cp expected mnt/persist
mkdir mnt/subdir
ln mnt/persist mnt/subdir/linked
mv mnt/persist mnt/renamed
sync
umount "$work/mnt"
mounted=no
fsck_ext2fs -fn /dev/rvnd0c
vnconfig -u vnd0
attached=no
vnconfig vnd0 ext2.img
attached=yes
mount_ext2fs -o ro /dev/vnd0c "$work/mnt"
mounted=yes
cmp expected mnt/renamed
cmp expected mnt/subdir/linked
umount "$work/mnt"
mounted=no
vnconfig -u vnd0
attached=no
echo SERVICES_EXT2_PERSIST_OK
# Upstream's minimal FUSE mount/unmount test, not a complete FUSE filesystem.
ftp -V -o fuse-mount.c "$CHECK_HTTP_ROOT/fuse-mount.c"
test "$(sha256 -q fuse-mount.c)" = 64d937e24833fab3626765caa598af03dcb5a3e279f072799b60b929824c745c
cc -I/usr/include/fuse fuse-mount.c -lfuse -o fuse-mount
./fuse-mount
echo SERVICES_FUSE_MOUNT_OK
