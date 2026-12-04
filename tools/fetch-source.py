#!/usr/bin/env python3
"""Fetch and authenticate the pinned OpenBSD 8.0 source release."""
import argparse
import base64
import hashlib
from pathlib import Path
import re
import subprocess
import urllib.request

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://cdn.openbsd.org/pub/OpenBSD/8.0/"
# Published at https://www.openbsd.org/80.html (base signing key).
KEY = base64.b64decode("RWSMSt0erHTctUxq2JDAgQRo64ztikp8JvQeiSPte3NZ0Geou0TkTEiE")
DEST = ROOT / "downloads"
DEST.mkdir(exist_ok=True)
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--component', choices=('base', 'xenocara', 'all'), default='base',
                    help='authenticated release source component to fetch and extract')
parser.add_argument('--verify-only', action='store_true',
                    help='authenticate cached archives without downloading or extracting')
args = parser.parse_args()
archives = {'base': ('src.tar.gz', 'sys.tar.gz'),
            'xenocara': ('xenocara.tar.gz',),
            'all': ('src.tar.gz', 'sys.tar.gz', 'xenocara.tar.gz')}[args.component]


def fetch(name):
    path = DEST / name
    if not path.exists():
        if args.verify_only:
            raise SystemExit(f"Missing cached source: {path}")
        temporary = path.with_suffix(path.suffix + ".part")
        urllib.request.urlretrieve(BASE + name, temporary)
        temporary.replace(path)
    return path


signed = fetch("SHA256.sig").read_bytes().split(b"\n", 2)
signature = base64.b64decode(signed[1], validate=True)
assert KEY[:2] == signature[:2] == b"Ed", "unsupported signature algorithm"
assert KEY[2:10] == signature[2:10], "wrong signing key"
Ed25519PublicKey.from_public_bytes(KEY[10:]).verify(signature[10:], signed[2])
hashes = dict(re.findall(rb"SHA256 \(([^)]+)\) = ([0-9a-f]{64})", signed[2]))
for name in archives:
    archive = fetch(name)
    with archive.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest().encode()
    if actual != hashes[name.encode()]:
        raise SystemExit(f"Checksum failure: {archive}; remove it and retry")
    print(f"Authenticated {name}: {actual.decode()}", flush=True)
if args.verify_only:
    print("Source verification complete; no archives downloaded or extracted")
    raise SystemExit(0)
for name in archives:
    component = "xenocara-8.0" if name == "xenocara.tar.gz" else "openbsd-8.0"
    destination = ROOT / "upstream" / component
    destination.mkdir(parents=True, exist_ok=True)
    subprocess.run(["tar", "xzf", str(DEST / name), "--no-same-owner",
                    "-C", str(destination)], check=True)
    print(f"Extracted authenticated {name} into {destination}")
