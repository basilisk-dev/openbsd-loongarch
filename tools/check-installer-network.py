#!/usr/bin/env python3
"""Verify installer DHCP and authenticated HTTPS against a local test server."""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import ssl
import subprocess
import sys
import tempfile
import threading

root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('qemu', nargs='?', default='qemu-system-loongarch64')
parser.add_argument('--efi-media', type=Path, default=root / 'build/installer-miniroot80.img')
parser.add_argument('--log-prefix', default='installer-network')
args = parser.parse_args()
payload = bytes((i * 37 + i // 251) & 255 for i in range(256 * 1024))
requests = []

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != '/8.0/loongarch64/port-check':
            self.send_error(404)
            return
        requests.append(self.path)
        self.send_response(200)
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *_args):
        pass

with tempfile.TemporaryDirectory(prefix='installer-tls-') as temp:
    cert, key = Path(temp) / 'cert.pem', Path(temp) / 'key.pem'
    subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes',
                    '-days', '1', '-subj', '/CN=10.0.2.2', '-addext',
                    'subjectAltName=IP:10.0.2.2', '-keyout', str(key),
                    '-out', str(cert)], check=True, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert, key)
    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        server.socket = context.wrap_socket(server.socket, server_side=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            subprocess.run([sys.executable, str(root / 'tools/check-installer-boot.py'),
                            args.qemu, '--efi-media', str(args.efi_media),
                            '--https-port', str(server.server_port), '--tls-ca', str(cert),
                            '--payload-sha256', hashlib.sha256(payload).hexdigest(),
                            '--log-prefix', args.log_prefix], check=True)
        finally:
            server.shutdown()
            thread.join(timeout=5)
    assert requests == ['/8.0/loongarch64/port-check'], requests
print('INSTALLER_NETWORK_OK: DHCP, rejected unknown certificate, trusted HTTPS and 256 KiB payload digest')
