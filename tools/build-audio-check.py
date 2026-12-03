#!/usr/bin/env python3
"""Generate native sndio playback checks for QEMU HD Audio WAV capture."""
import argparse
from pathlib import Path
root = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--sndiod', action='store_true', help='test normal sndiod client playback')
parser.add_argument('--repetitions', type=int, default=1,
                    help='number of playback cycles (1 to 100)')
parser.add_argument('--restart-sndiod', action='store_true',
                    help='restart sndiod before every playback cycle')
parser.add_argument('--output', type=Path, help='override generated script path')
args = parser.parse_args()
if not 1 <= args.repetitions <= 100:
    parser.error('--repetitions must be between 1 and 100')
if args.restart_sndiod and not args.sndiod:
    parser.error('--restart-sndiod requires --sndiod')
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
if args.repetitions != 1 or args.restart_sndiod:
    playback = './audio-play-check' + (' snd/0' if args.sndiod else '') + '\n'
    cycle = ('    rcctl restart sndiod\n    rcctl check sndiod\n'
             if args.restart_sndiod else '') + '    ' + playback
    script = script.replace(playback, f'''i=0
while test "$i" -lt {args.repetitions}; do
{cycle}    i=$((i+1))
    echo AUDIO_CYCLE_OK: "$i"
    sleep 1
done
echo AUDIO_CYCLES_OK: {args.repetitions} playback cycles
''')
output = args.output or root/'build'/('audio-sndiod-check.sh' if args.sndiod else 'audio-check.sh')
output.write_text(script)
print(output)
