#!/bin/sh
# Run only in a disposable installed guest with an integrated services kernel.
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
}
trap cleanup EXIT HUP INT TERM
create() {
    ifconfig "$1" create
    created="$1 $created"
}
# Probe every newly enabled clone independently; this is attachment coverage,
# not protocol or cryptographic qualification. pppx uses its device API,
# not ifconfig cloning, and needs a separate npppd test.
for kind in bridge veb gif sec gre mpe mpw mpip bpe rport pair ppp pppoe trunk aggr tpmr tun vxlan vlan wg; do
    create "${kind}20"
    ifconfig "${kind}20"
done
cleanup
created=""
echo SERVICES_CLONES_OK

# Force traffic over paired interfaces: distinct rdomains prevent local routing
# from satisfying the ping without traversing the interface data path.
create pair20
create pair21
ifconfig pair20 rdomain 20 192.0.2.1/24 up
ifconfig pair21 rdomain 21 192.0.2.2/24 up
ifconfig pair20 patch pair21
route -T 20 exec ping -n -c 3 -w 10 192.0.2.2
route -T 21 exec ping -n -c 3 -w 10 192.0.2.1
echo SERVICES_PAIR_TRAFFIC_OK

create vlan20
create vlan21
ifconfig vlan20 rdomain 20 vnetid 99 parent pair20 198.51.100.1/24 up
ifconfig vlan21 rdomain 21 vnetid 99 parent pair21 198.51.100.2/24 up
route -T 20 exec ping -n -c 3 -w 10 198.51.100.2
route -T 21 exec ping -n -c 3 -w 10 198.51.100.1
echo SERVICES_VLAN_TRAFFIC_OK
sysctl net.inet.ip.forwarding net.inet6.ip6.forwarding
ipsecctl -s all
echo SERVICES_BASIC_OK
