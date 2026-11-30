#!/usr/bin/env python3
"""Build a test supervisor and stage the unmodified release shell/utilities."""
import os
from pathlib import Path
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
out = root/'build/shell-check'
out.mkdir(exist_ok=True)
subprocess.run([os.environ.get('CLANG','clang'), '--target=loongarch64-unknown-openbsd',
    '-march=loongarch64','-mabi=lp64d','-mno-relax','-fno-pic','-fno-pie',
    '-fno-emulated-tls','-ffreestanding','-fno-stack-protector','-O2','-gdwarf-4',
    '-nostdinc','-Ibuild/user-sysroot/usr/include','-c','bootstrap/user/shell-check.c',
    '-o',str(out/'main.o')],check=True)
subprocess.run([os.environ.get('LD_LLD','ld.lld'),'-m','elf64loongarch','--no-relax',
    '-T','bootstrap/user/static.ld','build/csu/crt0.o','build/csu/crtbegin.o',
    str(out/'main.o'),'build/libc/libc.a','build/compiler-rt/libcompiler_rt.a',
    'build/csu/crtend.o','-o',str(out/'init')],check=True)
stage = root/'build/shell-test-root'
if stage.exists():shutil.rmtree(stage)
shutil.copytree(root/'tools/fixtures/root',stage)
for name in ['sbin','bin','usr/bin','dev']:(stage/name).mkdir(parents=True,exist_ok=True)
shutil.copy2(out/'init',stage/'sbin/init')
for name in ['ksh','echo','cat','true','false','test','pwd','sleep','printf']:
    dest = stage/('usr/bin' if name in ('true','false','printf') else 'bin')/name
    subprocess.run(['llvm-strip','--strip-debug','-o',str(dest),
                    str(root/'build/base-programs'/name/name)],check=True)
(stage/'bin/sh').symlink_to('ksh')
shutil.copy2(root/'bootstrap/user/shell-check.sh',stage/'etc/shell-check.sh')
(stage/'dev/console').touch()
manifest = out/'devices.txt'
manifest.write_text('dev/console c 600 0 0\n')
env = dict(os.environ, OPENBSD_MAKEFS_DEVICE_MANIFEST=str(manifest))
subprocess.run(['python3','tools/build-root-image.py','--source',str(stage),
                '--output','build/shell-test.img'],check=True,env=env)
