#!/bin/sh
set -eu
PATH=/bin:/sbin:/usr/bin:/usr/sbin
export PATH
mount -u -w /
mkdir -p /tmp/crypto-tools
cd /tmp/crypto-tools
openssl version
printf abc > message
test "$(openssl dgst -sha256 message)" = 'SHA256(message)= ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad'
openssl ecparam -name prime256v1 -genkey -noout -out key.pem
openssl pkey -in key.pem -pubout -out public.pem
openssl dgst -sha256 -sign key.pem -out signature message
openssl dgst -sha256 -verify public.pem -signature signature message
printf altered > message
if openssl dgst -sha256 -verify public.pem -signature signature message; then
    echo 'openssl accepted an altered signed message'
    exit 1
fi
openssl req -new -x509 -key key.pem -subj /CN=loongarch-test -days 2 -out cert.pem
openssl verify -CAfile cert.pem cert.pem
random=$(openssl rand -hex 16)
test "${#random}" -eq 32
test "$random" != "$(openssl rand -hex 16)"
printf 'OPENSSL_TOOL_OK: digest, key generation, signatures, tamper rejection and certificate verification\n'
printf 'server reply\n' | nc -N -l -U /tmp/crypto-tools/socket > received &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT HUP INT TERM
attempt=0
while ! test -S /tmp/crypto-tools/socket; do
    attempt=$((attempt + 1))
    test "$attempt" -lt 6
    sleep 1
done
printf 'client request\n' | nc -N -U /tmp/crypto-tools/socket > reply
wait "$server"
trap - EXIT HUP INT TERM
test "$(cat received)" = 'client request'
test "$(cat reply)" = 'server reply'
printf 'NETCAT_TOOL_OK: release nc bidirectional Unix-domain stream transfer\n'
ifconfig lo0 inet 127.0.0.1 up
printf 'encrypted server reply\n' | nc -N -c -l -C cert.pem -K key.pem 127.0.0.1 24443 > tls-received &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT HUP INT TERM
sleep 1
printf 'encrypted client request\n' | nc -N -c -w 5 -R cert.pem -e loongarch-test 127.0.0.1 24443 > tls-reply
wait "$server"
trap - EXIT HUP INT TERM
test "$(cat tls-received)" = 'encrypted client request'
test "$(cat tls-reply)" = 'encrypted server reply'
printf 'NETCAT_TLS_OK: authenticated encrypted TCP loopback transfer\n'
cd /
rm -r /tmp/crypto-tools
sync
printf 'CRYPTO_TOOLS_OK: release openssl and nc clients\n'
