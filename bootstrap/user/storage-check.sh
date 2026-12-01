#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin
export PATH
disk=${2:-sd0}
case "$disk" in sd0|sd1) ;; *) exit 2 ;; esac
case "$1" in
audit)
    fsck_ffs -fn /dev/r${disk}a
    printf 'STORAGE_AUDIT_OK\n'
    ;;
write)
    mount -u -w /dev/${disk}a /
    mkdir /persist
    cp /bin/ksh /persist/original
    ln /persist/original /persist/hard
    mv /persist/original /persist/renamed
    ln -s renamed /persist/symbolic
    cmp /bin/ksh /persist/hard
    cmp /bin/ksh /persist/symbolic
    rm /persist/hard
    chmod 640 /persist/renamed
    test ! -x /persist/renamed
    dd if=/bin/ksh of=/persist/prefix bs=4096 count=32 2>/dev/null
    printf 'persistent LoongArch data\n' > /persist/message
    printf 'append verified\n' >> /persist/message
    cp /bin/ksh /persist/removed
    printf 'truncated\n' > /persist/removed
    test "$(cat /persist/removed)" = truncated
    rm /persist/removed
    sync
    printf 'STORAGE_WRITE_OK\n'
    ;;
read)
    fsck_ffs -fn /dev/r${disk}a
    cmp /bin/ksh /persist/renamed
    cmp /bin/ksh /persist/symbolic
    dd if=/bin/ksh bs=4096 count=32 2>/dev/null | cmp - /persist/prefix
    test "$(cat /persist/message)" = 'persistent LoongArch data
append verified'
    test ! -e /persist/original
    test ! -e /persist/hard
    test ! -e /persist/removed
    test ! -x /persist/renamed
    printf 'STORAGE_READ_OK\n'
    ;;
*) exit 2 ;;
esac
