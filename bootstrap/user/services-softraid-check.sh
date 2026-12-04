#!/bin/sh
# Destructive regression, exclusively for a disposable integrated-kernel test guest.
# Upstream uses only vnd1/2/3, but its cleanup detaches all softraid volumes.
set -eu
case $(sysctl -n kern.osversion | cut -d'#' -f1) in
SERVICES|DEBUGGER|GENERIC.MP) ;;
*) echo 'Unsupported kernel configuration for services acceptance' >&2; exit 1 ;;
esac
test "$(sysctl -n hw.ncpuonline)" = 4
(cd /dev && sh MAKEDEV bio vnd1 vnd2 vnd3 sd1 sd2 sd3 sd4)
# Refuse to run on a guest with any existing softraid volume or occupied test vnd.
bioctl softraid0 > /tmp/services-softraid-before
if grep '^softraid0' /tmp/services-softraid-before; then
    echo 'Refusing to detach existing softraid volumes'
    exit 1
fi
for v in vnd1 vnd2 vnd3; do
    vnconfig -l "$v" | grep 'not in use'
done
work=$(mktemp -d /home/services-softraid.XXXXXXXX)
cleanup() {
    (cd "$work" && make unconfig) || true
    rm -rf "$work"
}
trap cleanup EXIT HUP INT TERM
cd "$work"
ftp -V -o Makefile "$CHECK_HTTP_ROOT/Makefile"
test "$(sha256 -q Makefile)" = 4dcf99c36aa5972bfa08dc7ec54391b54ff1d79337f64a3b5153714e88b39c88
# Sparse image capacity exceeds /home size; actual writes are bounded by /bin.
# Test RAID0/1/5, concatenation, crypto and RAID1+crypto using upstream targets.
make regress REGRESS_FAIL_EARLY=yes
echo SERVICES_SOFTRAID_REGRESS_OK
