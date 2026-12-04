#!/bin/sh
# Forward real frames between isolated rdomains through each bridge driver.
set -eu
case $(sysctl -n kern.osversion | cut -d'#' -f1) in
SERVICES|DEBUGGER|GENERIC.MP) ;;
*) echo 'Unsupported kernel configuration for services acceptance' >&2; exit 1 ;;
esac
test "$(sysctl -n hw.ncpuonline)" = 4
created=""
cleanup() {
    for interface in $created; do
        ifconfig "$interface" destroy >/dev/null 2>&1 || true
    done
    created=""
}
trap cleanup EXIT HUP INT TERM
create() {
    ifconfig "$1" create
    created="$1 $created"
}
for kind in bridge veb; do
    create pair30
    create pair31
    create pair32
    create pair33
    ifconfig pair30 up
    ifconfig pair32 up
    ifconfig pair31 rdomain 30 192.0.2.1/24 up
    ifconfig pair33 rdomain 31 192.0.2.2/24 up
    ifconfig pair30 patch pair31
    ifconfig pair32 patch pair33
    create "${kind}30"
    ifconfig "${kind}30" add pair30 add pair32 up
    route -T 30 exec ping -n -c 3 -w 10 192.0.2.2
    route -T 31 exec ping -n -c 3 -w 10 192.0.2.1
    ifconfig "${kind}30"
    echo "SERVICES_${kind}_TRAFFIC_OK"
    cleanup
    ifconfig lo30 destroy
    ifconfig lo31 destroy
done
echo SERVICES_BRIDGES_OK
