#!/usr/bin/env python3
"""Generate native sndio playback checks for QEMU HD Audio WAV capture."""
from pathlib import Path
root = Path(__file__).resolve().parent.parent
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
output = root/'build/audio-check.sh'
output.write_text(script)
print(output)
