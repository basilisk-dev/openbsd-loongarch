#!/usr/bin/env python3
"""Exercise CPU topology parsing with QEMU device-tree variations under KVM."""
from pathlib import Path
import re
import subprocess
import tempfile
import time

root = Path(__file__).resolve().parent.parent
work = root / 'build/cpu-topology'
work.mkdir(exist_ok=True)
qemu = ['qemu-system-loongarch64', '-accel', 'kvm', '-cpu', 'host',
        '-smp', '4', '-m', '512M', '-nographic', '-monitor', 'none',
        '-nic', 'none', '-no-reboot']
subprocess.run(qemu + ['-machine', f'virt,dumpdtb={work}/original.dtb'],
               check=True, stdout=subprocess.DEVNULL)
source = subprocess.check_output(
    ['dtc', '-q', '-I', 'dtb', '-O', 'dts', str(work/'original.dtb')], text=True)

def cpu_edit(text, cpu, old, new):
    pattern = rf'(cpu@{cpu}\s*\{{)(.*?)(\n\s*\}};)'
    def replace(match):
        body = match[2]
        assert body.count(old) == 1, body
        return match[1] + body.replace(old, new) + match[3]
    result, count = re.subn(pattern, replace, text, flags=re.S)
    assert count == 1
    return result

two_cells = source.replace('cpus {\n\t\t#size-cells = <0x00>;\n\t\t#address-cells = <0x01>;',
                           'cpus {\n\t\t#size-cells = <0x00>;\n\t\t#address-cells = <0x02>;')
assert two_cells != source
for cpu in range(4):
    two_cells = cpu_edit(two_cells, cpu, f'reg = <0x{cpu:02x}>;',
                         f'reg = <0x00 0x{cpu:02x}>;')
cases = [
    ('two-cells', two_cells, 'CPU topology: 4 enabled, boot ID 0, 1 active'),
    ('disabled', cpu_edit(source, 3, 'device_type = "cpu";',
                         'device_type = "cpu"; status = "disabled";'),
     'CPU topology: 3 enabled, boot ID 0, 1 active'),
    ('duplicate', cpu_edit(source, 3, 'reg = <0x03>;', 'reg = <0x02>;'),
     'panic: mainbus: duplicate CPU ID'),
    ('out-of-range', cpu_edit(source, 3, 'reg = <0x03>;', 'reg = <0x400>;'),
     'panic: mainbus: CPU ID exceeds IPI addressing'),
    ('missing-boot', cpu_edit(source, 0, 'device_type = "cpu";',
                             'device_type = "cpu"; status = "disabled";'),
     'panic: mainbus: boot CPU missing from topology'),
    ('short-reg', cpu_edit(two_cells, 3, 'reg = <0x00 0x03>;', 'reg = <0x03>;'),
     'panic: mainbus: invalid CPU reg'),
]
for name, text, marker in cases:
    dts, dtb = work/f'{name}.dts', work/f'{name}.dtb'
    dts.write_text(text)
    subprocess.run(['dtc', '-q', '-I', 'dts', '-O', 'dtb', '-o', str(dtb), str(dts)],
                   check=True)
    # Direct boot reads the QEMU ROM tree at 0x100000. Verify injected bytes
    # before resuming; -dtb alone does not override that tree on this machine.
    # Physical memory mode: https://www.qemu.org/docs/master/system/gdb.html
    with tempfile.TemporaryDirectory(prefix='loong-topology-') as tmp:
        endpoint = Path(tmp)/'gdb'
        readback = Path(tmp)/'readback.dtb'
        proc = subprocess.Popen(qemu + ['-machine', 'virt', '-S',
            '-gdb', f'unix:{endpoint},server=on,wait=off',
            '-kernel', str(root/'build/kernel/BRINGUP/bsd')],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 10
            while not endpoint.exists():
                assert proc.poll() is None and time.monotonic() < deadline
                time.sleep(0.02)
            result = subprocess.run(['gdb', '-nx', '-batch',
                '-ex', f'target remote {endpoint}',
                '-ex', 'maintenance packet Qqemu.PhyMemMode:1',
                '-ex', f'restore {dtb} binary 0x100000',
                '-ex', f'dump binary memory {readback} 0x100000 {0x100000 + dtb.stat().st_size:#x}',
                '-ex', 'detach'], stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, timeout=15)
            (work/f'{name}-gdb.log').write_bytes(result.stdout)
            assert result.returncode == 0, result.stdout
            assert readback.read_bytes() == dtb.read_bytes(), 'DTB injection failed'
            try:
                output = proc.communicate(timeout=5)[0]
            except subprocess.TimeoutExpired:
                proc.kill()
                output = proc.communicate()[0]
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()
    (work/f'{name}.log').write_bytes(output)
    assert marker.encode() in output, (name, output[-2000:])
    if not marker.startswith('panic:'):
        assert b'root device: ' in output and b'panic:' not in output, output[-2000:]
    print(f'PASS: CPU topology {name}')
