#!/usr/bin/env python3
"""Stage the release pthread integration test as a PIE with shared libc."""
import os
from pathlib import Path
import re
import shutil
import subprocess
root = Path(__file__).resolve().parent.parent
os.chdir(root)
out = root/'build/pthread-check'
out.mkdir(exist_ok=True)
versions = []
for directory,name in (('libc','libc'),('librthread','libpthread')):
    text = (root/'upstream/openbsd-8.0/lib'/directory/'shlib_version').read_text()
    v = dict(re.findall(r'^(major|minor)=(\d+)',text,re.M))
    versions.append(name+'.so.'+v['major']+'.'+v['minor'])
subprocess.run([os.environ.get('CLANG','clang'),'--target=loongarch64-unknown-openbsd',
    '-march=loongarch64','-mabi=lp64d','-mno-relax','-fPIE','-fno-emulated-tls',
    '-ffreestanding','-fno-stack-protector','-O2','-gdwarf-4','-nostdinc',
    '-Ibuild/user-sysroot/usr/include','-c','bootstrap/user/pthread-check.c',
    '-o',str(out/'main.o')],check=True)
subprocess.run([os.environ.get('LD_LLD','ld.lld'),'-m','elf64loongarch','--no-relax',
    '-pie','--defsym=PIE_BASE=0','-T','bootstrap/user/dynamic.ld',
    '--dynamic-linker','/usr/libexec/ld.so','-rpath','/usr/lib',
    'build/csu/Scrt0.o','build/csu/crtbeginP.o',str(out/'main.o'),
    str(root/'build/pthread'/versions[1]),'build/pie-check/libport.so.1.0',
    str(root/'build/libc-pic'/versions[0]),'build/compiler-rt/libcompiler_rt.a',
    'build/csu/crtendP.o','-o',str(out/'pthread-check')],check=True)
subprocess.run(['python3','tools/check-elf-layout.py',str(out/'pthread-check')],check=True)
stage = root/'build/pthread-test-root'
if stage.exists(): shutil.rmtree(stage)
shutil.copytree(root/'build/pie-test-root',stage,symlinks=True)
shutil.copy2(out/'pthread-check',stage/'bin/pthread-check')
shutil.copy2(root/'build/pthread'/versions[1],stage/'usr/lib'/versions[1])
subprocess.run(['python3','tools/build-root-image.py','--source',str(stage),
    '--output','build/pthread-test.img'],check=True,
    env=dict(os.environ,OPENBSD_MAKEFS_DEVICE_MANIFEST=str(root/'build/init-devices.txt')))
