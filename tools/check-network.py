#!/usr/bin/env python3
"""Verify both sides of a guest TCP exchange through QEMU user networking."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import socket
import subprocess
import sys

root = Path(__file__).resolve().parent.parent
expected = bytes((i * 37 + i // 251) & 255 for i in range(256 * 1024))
ipv6 = '--network-ipv6' in sys.argv
with socket.socket(socket.AF_INET6 if ipv6 else socket.AF_INET) as listener:
    listener.bind(('::1' if ipv6 else '127.0.0.1', 0))
    listener.listen(1)
    listener.settimeout(60)
    port = listener.getsockname()[1]

    def serve():
        conn, _ = listener.accept()
        with conn:
            conn.settimeout(30)
            received = bytearray()
            while len(received) <= len(expected):
                chunk = conn.recv(65536)
                if not chunk:
                    break
                received += chunk
            assert received == expected, f'guest payload differs: {len(received)} bytes'
            conn.sendall(bytes(b ^ 0xa5 for b in received))
        return len(received)

    with ThreadPoolExecutor(max_workers=1) as pool:
        exchange = pool.submit(serve)
        result = subprocess.run([sys.executable, str(root/'tools/check-user.py'),
            sys.argv[1] if len(sys.argv) > 1 else 'qemu-system-loongarch64',
            str(root/('build/dhcp-test.img' if '--network-dhcp' in sys.argv else 'build/network-test.img')), '--network-port', str(port), *sys.argv[2:]])
        result.check_returncode()
        assert exchange.result() == len(expected)
print('PASS: host verified TCP payload, guest verified transformed reply')
