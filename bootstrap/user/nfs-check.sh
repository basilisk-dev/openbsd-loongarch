#!/bin/sh
# Exercise the native NFS client/server on an isolated installed test guest.
set -eu
for service in portmap mountd nfsd; do
    if pgrep -x "$service" >/dev/null; then
        echo "NFS check requires an idle test guest: $service already running" >&2
        exit 1
    fi
done
export_dir=$(mktemp -d /var/nfs-check.XXXXXXXX)
mount_dir=$(mktemp -d /mnt/nfs-check.XXXXXXXX)
backup_dir=$(mktemp -d /tmp/nfs-config.XXXXXXXX)
if test -e /etc/exports; then cp -p /etc/exports "$backup_dir/exports"; fi
cleanup_nfs()
{
    umount "$mount_dir" 2>/dev/null || :
    rcctl -f stop nfsd portmap >/dev/null 2>&1 || :
    pkill -x mountd || :
    if test -f "$backup_dir/exports"; then
        cp -p "$backup_dir/exports" /etc/exports
    else
        rm -f /etc/exports
    fi
    rmdir "$mount_dir" 2>/dev/null || :
    rm -rf "$export_dir" "$backup_dir"
}
trap cleanup_nfs EXIT
printf '%s -maproot=root 127.0.0.1\n' "$export_dir" > /etc/exports
rcctl -f start portmap mountd nfsd
tries=0
until rcctl check portmap mountd nfsd; do
    tries=$((tries+1))
    if test "$tries" -ge 10; then
        ps ax
        tail -n 80 /var/log/messages
        exit 1
    fi
    sleep 1
done
cp /bin/ksh "$export_dir/source"
for protocol in v2-udp v3-udp v3-tcp; do
    case "$protocol" in
        v2-udp) flags='-2' ;;
        v3-udp) flags='-3' ;;
        v3-tcp) flags='-3 -T' ;;
    esac
    mount_nfs $flags "127.0.0.1:$export_dir" "$mount_dir"
    mount
    cmp /bin/ksh "$mount_dir/source"
    mkdir "$mount_dir/$protocol"
    dd if=/dev/urandom of="$mount_dir/$protocol/data" bs=64k count=16
    digest=$(sha256 -q "$mount_dir/$protocol/data")
    ln "$mount_dir/$protocol/data" "$mount_dir/$protocol/hard"
    mv "$mount_dir/$protocol/data" "$mount_dir/$protocol/renamed"
    ln -s renamed "$mount_dir/$protocol/symbolic"
    chmod 640 "$mount_dir/$protocol/renamed"
    test ! -x "$mount_dir/$protocol/renamed"
    cmp "$mount_dir/$protocol/hard" "$mount_dir/$protocol/symbolic"
    printf 'truncate\n' > "$mount_dir/$protocol/truncated"
    printf 'x\n' > "$mount_dir/$protocol/truncated"
    test "$(cat "$mount_dir/$protocol/truncated")" = x
    rm "$mount_dir/$protocol/truncated"
    sync
    umount "$mount_dir"
    test "$(sha256 -q "$export_dir/$protocol/renamed")" = "$digest"
    mount_nfs $flags "127.0.0.1:$export_dir" "$mount_dir"
    test "$(sha256 -q "$mount_dir/$protocol/renamed")" = "$digest"
    cmp "$mount_dir/$protocol/hard" "$mount_dir/$protocol/symbolic"
    test ! -e "$mount_dir/$protocol/data"
    test ! -e "$mount_dir/$protocol/truncated"
    rm "$mount_dir/$protocol/hard" "$mount_dir/$protocol/symbolic" "$mount_dir/$protocol/renamed"
    rmdir "$mount_dir/$protocol"
    umount "$mount_dir"
    test ! -e "$export_dir/$protocol"
    printf 'NFS_PROTOCOL_OK: %s\n' "$protocol"
done
nfsstat -c
nfsstat -s
cleanup_nfs
trap - EXIT
printf 'INSTALLED_NFS_OK\n'
