#!/usr/bin/env python3
"""Check native config timestamp preservation using changed/unchanged outputs."""
from pathlib import Path
import os
import subprocess
import tempfile

root = Path(__file__).resolve().parent.parent
source = (root/'bootstrap/user/kernel-native-check.sh').read_text()
start = source.index('config_previous=$(mktemp')
end = source.index('rm -rf "$config_previous"', start)
body = source[start:end] + 'rm -rf "$config_previous"\n'
for profile in ('', '-p'):
    with tempfile.TemporaryDirectory(prefix='kernel-config-check-') as temp:
        work = Path(temp)
        obj = work/'obj'
        obj.mkdir()
        inputs = {'Makefile': 'same makefile\n', 'same.h': 'same header\n',
                  'changed.h': 'old header\n', 'ioconf.c': 'old devices\n',
                  'obsolete.h': 'removed header\n'}
        for name, content in inputs.items():
            (obj/name).write_text(content)
            os.utime(obj/name, (1000000000, 1000000000))
        target = work/'external.h'
        target.write_text('outside\n')
        os.utime(target, (1000000000, 1000000000))
        (obj/'link.h').symlink_to(target)
        # Execute the real shell block, replacing only config's output generation.
        mock = r'''
    config() {
        if test -n "$config_profile"; then
            test "$1" = -p
            shift
        fi
        test "$1" = -s
        printf 'same makefile\n' > "$kernel_obj/Makefile"
        printf 'same header\n' > "$kernel_obj/same.h"
        printf 'new header\n' > "$kernel_obj/changed.h"
        printf 'new devices\n' > "$kernel_obj/ioconf.c"
        printf 'new file\n' > "$kernel_obj/new.h"
        rm "$kernel_obj/obsolete.h"
    }
    '''
        env = dict(os.environ, kernel_obj=str(obj), kernel_config='GENERIC.MP', config_profile=profile)
        subprocess.run(['/bin/sh', '-eu', '-c', mock+body], env=env, check=True)
        for name in ('Makefile', 'same.h'):
            assert (obj/name).stat().st_mtime == 1000000000, name
        for name in ('changed.h', 'ioconf.c', 'new.h'):
            assert (obj/name).stat().st_mtime > 1000000000, name
        assert not (obj/'obsolete.h').exists()
        assert (obj/'link.h').is_symlink()
        assert target.stat().st_mtime == 1000000000
        assert target.read_text() == 'outside\n'
print('Native config: identical timestamps retained; changed/new/removed files and symlink preserved correctly')
