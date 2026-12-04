#!/bin/sh
# Run upstream WireGuard protocol regressions in a disposable integrated-kernel guest.
set -eu
case $(sysctl -n kern.osversion | cut -d'#' -f1) in
SERVICES|DEBUGGER|GENERIC.MP) ;;
*) echo 'Unsupported kernel configuration for services acceptance' >&2; exit 1 ;;
esac
test "$(sysctl -n hw.ncpuonline)" = 4
work=$(mktemp -d /tmp/services-wg.XXXXXXXX)
cleanup() {
    (cd "$work" && make unconfig SUDO=) || true
    rm -rf "$work"
}
trap cleanup EXIT HUP INT TERM
cd "$work"
ftp -V -o Makefile "$CHECK_HTTP_ROOT/Makefile"
test "$(sha256 -q Makefile)" = a8350304e70dfdcc0c47fd533f3ed81a928cac4955be3a361029e437ed3d18b7
# This upstream suite checks IPv4/IPv6 inner and outer combinations, captures
# encrypted UDP traffic, and requires bad-key rejection followed by recovery.
make regress SUDO= REGRESS_FAIL_EARLY=yes
echo SERVICES_WIREGUARD_REGRESS_OK
