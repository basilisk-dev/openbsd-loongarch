#!/usr/bin/env python3
"""Generate native sndio playback checks for QEMU HD Audio WAV capture."""
import argparse
from pathlib import Path
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--sndiod', action='store_true', help='test normal sndiod client playback')
args = parser.parse_args()
script = '''set -eu
rcctl stop sndiod
(cd /dev && sh MAKEDEV audio0)
audioctl -f /dev/audioctl0
work=$(mktemp -d /tmp/audio-check.XXXXXXXX)
trap 'rm -rf "$work"; rcctl start sndiod' EXIT
cd "$work"
cat > audio-play-check.c <<'SOURCE_END'
''' + (root/'bootstrap/user/audio-play-check.c').read_text() + '''
SOURCE_END
cc -O2 audio-play-check.c -lsndio -o audio-play-check
./audio-play-check
'''
if args.sndiod:
    script = script.replace('rcctl stop sndiod', 'rcctl check sndiod')
    script = script.replace("trap 'rm -rf \"$work\"; rcctl start sndiod' EXIT",
                            "trap 'rm -rf \"$work\"' EXIT")
    script = script.replace('./audio-play-check\n', './audio-play-check snd/0\n')
output = root/'build'/('audio-sndiod-check.sh' if args.sndiod else 'audio-check.sh')
output.write_text(script)
print(output)
