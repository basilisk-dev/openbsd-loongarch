#!/usr/bin/env python3
"""Verify the stereo 480 Hz playback fixture reached QEMU's WAV backend."""
import argparse
import array
import io
import math
from pathlib import Path
import struct
import sys
import wave

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('wav')
parser.add_argument('--repetitions', type=int, default=1,
                    help='expected two-second signals separated by at least 100 ms silence')
parser.add_argument('--allow-unfinalized', action='store_true',
                    help='analyze QEMU PCM capture with zero RIFF/data lengths without modifying it')
args = parser.parse_args()
if not 1 <= args.repetitions <= 100:
    parser.error('--repetitions must be between 1 and 100')
data = Path(args.wav).read_bytes()
if args.allow_unfinalized and data[:12] == b'RIFF\0\0\0\0WAVE':
    if (data[12:20] != b'fmt \x10\0\0\0' or data[36:44] != b'data\0\0\0\0'
            or len(data) <= 44 or (len(data) - 44) % 4):
        raise SystemExit('not a complete-frame QEMU PCM capture')
    data = data[:4] + struct.pack('<I', len(data)-8) + data[8:40] + struct.pack('<I', len(data)-44) + data[44:]
    print('QEMU capture lengths unfinalized; analyzing complete PCM frames in memory')
with wave.open(io.BytesIO(data), 'rb') as wav:
    if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (2, 2, 48000):
        raise SystemExit('unexpected WAV format; expected stereo signed 16-bit, 48 kHz')
    samples = array.array('h', wav.readframes(wav.getnframes()))
if sys.byteorder != 'little':
    samples.byteswap()
left, right = samples[0::2], samples[1::2]
active = [i for i, value in enumerate(left) if abs(value) > 500]
groups = []
for index in active:
    if not groups or index - groups[-1][-1] > 4800:
        groups.append([])
    groups[-1].append(index)
if len(groups) != args.repetitions:
    raise SystemExit(f'expected {args.repetitions} signals; found {len(groups)}')
for active in groups:
    if not 95040 <= len(active) <= 96960:
        raise SystemExit('playback duration differs from the two-second fixture by over 20 ms')
    # Ignore startup/drain transients and analyze a one-second central interval.
    start = active[len(active)//2] - 24000
    l = left[start:start+48000]
    r = right[start:start+48000]
    if len(l) != 48000 or len(r) != 48000:
        raise SystemExit('insufficient central signal interval')
    energy_l = sum(x*x for x in l)
    energy_r = sum(x*x for x in r)
    if min(energy_l, energy_r) < 48000 * 500**2:
        raise SystemExit('silent or weak audio channel')
    correlation = sum(x*y for x, y in zip(l, r)) / math.sqrt(energy_l * energy_r)
    if correlation > -0.98:
        raise SystemExit(f'stereo polarity mismatch: correlation={correlation:.6f}')
    crossings = sum(a <= 0 < b for a, b in zip(l, l[1:]))
    if not 475 <= crossings <= 485:
        raise SystemExit(f'wrong playback frequency: {crossings} Hz')
    print(f'AUDIO_WAV_OK: {len(active)/48000:.3f}s signal, {crossings} Hz, '
          f'stereo correlation {correlation:.6f}')
