#!/usr/bin/env python3
"""Exercise the Linux-hosted generator against real release configurations."""
from pathlib import Path
import re
import subprocess

root = Path(__file__).resolve().parent.parent
sys = root / "upstream/openbsd-8.0/sys"
binary = root / "build/host/config/config"
out = root / "build/config-check"
out.mkdir(parents=True, exist_ok=True)


def configure(source, destination, success=True):
    result = subprocess.run([str(binary), "-s", str(sys), "-b", str(destination),
                             str(source)], capture_output=True, text=True)
    if (result.returncode == 0) != success:
        raise SystemExit(result.stdout + result.stderr + "Unexpected config result")
    return result


generic = sys / "arch/riscv64/conf/GENERIC"
configure(generic, out / "generic")
assert (out / "generic/machine").resolve() == sys / "arch/riscv64/include"
assert "riscv64" in (out / "generic/Makefile").read_text()
assert "mainbus" in (out / "generic/ioconf.c").read_text()

# Explicit, large minor number exercises the target encoding (not Linux's).
custom = out / "ROOT"
text = generic.read_text().replace('"../../../conf/GENERIC"',
                                    '"' + str(sys / "conf/GENERIC") + '"')
text, count = re.subn(r"config\s+bsd\s+swap generic", "config bsd root on sd20a "
                     "swap on sd20b dumps on sd20b", text)
assert count == 1
custom.write_text(text)
configure(custom, out / "explicit-root")
swap = (out / "explicit-root/swapbsd.c").read_text()
assert "makedev(4, 320)" in swap and "makedev(4, 321)" in swap, swap

invalid = out / "INVALID"
invalid.write_text(text + "\nthis_is_not_a_valid_config_directive\n")
configure(invalid, out / "invalid", success=False)
result = subprocess.run([str(binary), "-e", "not-a-kernel"],
                        capture_output=True, text=True)
assert result.returncode != 0 and "UKC not available" in result.stderr
print("PASS: config GENERIC, target root/swap devices, invalid input, UKC rejection")
