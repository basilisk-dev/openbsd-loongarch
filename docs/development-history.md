# Development history through 2026-12-12

This is the former README, preserved as a chronological engineering record.
Statements and commands below describe their checkpoint, not necessarily the
current port. Some referenced local build artifacts have since been removed.
Start with the [project overview](../README.md) and
[contributor guide](../CONTRIBUTING.md) for current instructions.

---

# OpenBSD 8.0 / LoongArch64 port

Physical boot follow-up (2026-12-12): IMG_0290 confirms the injected CPU-side
interrupt works, but chipset device interrupts and desktop USB input still do
not. The new **boot-only** image, `build/install80-loongarch64-pic32-test.img`,
uses the chipset's documented 32-bit register accesses, matching Linux, and
reports message-enable readback in the final diagnostic block. This is a fix
candidate, not a confirmed physical fix. See the
[hardware-test guide](../docs/physical-acpi-test.md) for validation and test steps.
Included release sets still predate the physical fixes; installation is disabled.
Laptop work remains deferred.
The original ACPI sets remain in `build/release-acpi-candidate/8.0/loongarch64/`;
the canonical release below remains the previous QEMU-qualified build.

Current release (2026-12-07): the corrected compiler self-rebuild, full native
base build, EFI loader, GENERIC.MP, RAMDISK, installer and release sets passed.
The accepted files are in `build/release/8.0/loongarch64/`: raw
`miniroot80.img`, `bsd.rd`, eight sets, kernel, EFI loader and SHA256.
All twelve artifact checksums were verified during promotion; the previous
checkpoint is preserved in `build/release-before-driver-self/8.0/loongarch64/`.

Fresh installation, upgrade, installed runtime, desktop/input, audio, twenty
SMP stress rounds, encrypted paging, debugger and the final virtual-device
matrix passed under KVM. See [current evidence and limitations](../docs/release-8.0.md)
and the chronological [release plan](../docs/release-plan.md).

The current release includes upstream's shared GENERIC facilities and DDB/boot
configuration. Integrated tests also passed VLAN/bridge traffic, WireGuard
regressions, software RAID, quotas, ext2 persistence and basic FUSE mounting.
This is an unsigned development port. Physical hardware remains unvalidated;
architecture gaps and broader workload/protocol qualification remain.
The detailed [release plan](../docs/release-plan.md) retains chronological results,
including failures subsequently fixed. Earlier pending statements below are
historical, not the current release status.

Earlier validation checkpoints (the updates below are chronological):
the installed four-CPU GENERIC.MP kernel completed
all 20 stress rounds and clean shutdown (`build/installed-mp-stress-test.log`).
The expanded Xenocara overlay passed native application, repeat application,
permission preservation and pre-write tamper rejection under that kernel
(`build/xenocara-sets-overlay-native-test.log`). Native Xenocara applications,
data, configured drivers, utilities and docs now build successfully. GLX reports
llvmpipe with LLVM 22.1.6 and the xterm child command test passed
(`build/xenocara-apps-native-test.log`), followed by clean shutdown. Release
staging is prepared; its archive inventory and real Xorg scanout remain unqualified.
The first real Xorg attempt (`build/xorg-frame-native-test.log`) failed: GLX
module loading rejected a TLS program header in installed libLLVM, and wsfb
module loading reported unresolved shadow functions. Xvfb success does not
cover these dynamically loaded Xorg paths. The failed guest was shut down
cleanly; its diagnostics remain in `/usr/obj/xorg-frame.dGj7ltZz`.

The Xorg module failures were traced to stale runtime artifacts on the Xenocara
guest. Disassembly of its loader showed unconditional eager PLT relocation;
the previously qualified native loader supports lazy binding. LLVM's native
TLS relocations were confined to CrashRecoveryContext, Parallel and TimeProfiler.
Those three objects were rebuilt with the corrected native compiler and the
library relinked with the existing clear-cache fix. The candidate has no TLS
program header and passed an explicit `dlopen(RTLD_NOW)` check. The same check
passed after installing it together with the qualified native loader and its
matching relink archive (`build/llvm-xorg-runtime-install-test.log`), followed
by clean shutdown. Rollback copies remain under
`/usr/obj/llvm-xorg-runtime.Qf8JYvgd/backup`. The first load probe omitted libm;
adding the dependency corrected the probe before any runtime was installed.
Fresh-boot real Xorg validation passed as `xorg-frame-runtime-*`: all 1280x800
pixels matched in both X11 readback and the host QEMU scanout. The guest also
passed the lower-level USB and framebuffer checks, GLX initialized DRISWRAST,
and shutdown completed cleanly. Host captures are
`build/xorg-frame-runtime-{kernel,xorg}.png`. The Xorg log still reported the
keyboard's default "standard" protocol as unknown type 0 and an unavailable
aggregate `/dev/wskbd`; the test configuration now explicitly selects the
driver's "wskbd" protocol for `/dev/wskbd0`, pending repeat validation. An
unsupported WSDISPLAY_SVIDEO operation also remains to investigate. This
rendering test does not yet qualify Xorg keyboard/mouse event delivery.
Native Xenocara release staging and strict inventory auditing are running
as `xenocara-release-native-*` on the same guest disks.
Update: after correcting the temporary-directory permissions, the resumed
`xenocara-release-audit-*` job passed inventory, archive member and checksum
checks and clean shutdown. Four validated development archives are now
exported under `build/xenocara-release-export`; installer integration remains.
The WSDISPLAY_SVIDEO warning comes from upstream viogpu's missing burn_screen
callback: wsdisplay returns EOPNOTSUPP before calling the driver ioctl. Blanking
remains unsupported; pixel rendering has been validated separately.
The optional `tools/build-xorg-frame-check.py --input` payload adds a focused
X11 client event check. Run its payload with `--x11-input --usb-input` and the
framebuffer options. Host QMP injects key/button presses and motion, waits for
the X11 client to acknowledge those events, then injects releases. The client
requires all events and times out after 20 seconds. Host Xvfb/XTest validation
of the client passed; native QEMU/Xorg event delivery remains pending the
release staging job. This test is distinct from the earlier raw wscons checks.
Update: `xorg-input-native-*` passed native Xorg key press/release, pointer
motion and button press/release, as well as the repeated full pixel scanout
check and clean shutdown. The explicit wskbd protocol removed the unknown
keyboard-type diagnostic. Xorg's separate auto-configuration probe still reports
that aggregate `/dev/wskbd` is unavailable; the configured `/dev/wskbd0` path
delivered the tested events. The next run, `xorg-glx-native-*`, also exercises
the existing GLX context/drawing/readback test against real Xorg.
That run completed successfully: Mesa 25.0.7 llvmpipe using LLVM 22.1.6 created
a direct OpenGL 4.5 context and passed all RGB pixel checks, followed by Xorg
input events, X11 readback, host scanout and clean shutdown. Evidence:
`build/xorg-glx-native-{test,validation}.log` and
`build/xorg-glx-native-{kernel,xorg}.png`. This qualifies software rendering on
the tested QEMU virtio framebuffer, not physical GPU acceleration.
These changes remain confined to the Xenocara checkpoint; full compiler/base
rebuild and release integration are still required.

Work in progress. **This is an installable development port, not a finished
release. Compiler reproducibility checks, SMP and full driver support are unfinished.** Release init runs as PID 1 and starts release ksh on the
serial console. The kernel and EFI loader have also been built inside OpenBSD
using the bootstrap compiler. The release compiler subtree now builds inside
OpenBSD and passes native C/C++ runtime checks; rebuilding it with its own
output remains unverified.

Historical milestone summary (2026-12-02):

| Area | Verified state | Remaining gate |
| --- | --- | --- |
| Boot | Native GENERIC built with the installed compiler and relinked from its archive; the relinked kernel passed KVM boot/crypto/TCP and all six storage controllers (`build/release-generic-validation.log`). Refreshed sets passed fresh installation and installed EFI boot (`build/refreshed-release-runtime-test.log`). | Broader installed-system service coverage and upgrades. |
| Storage | Persistent FFS and tested virtio, AHCI, NVMe and USB storage paths work in QEMU. | Upgrade and broader installation coverage. |
| Networking | IPv4/IPv6 and TCP tests pass; virtio and em DHCP tests include resolvd configuration (`build/dhcp-resolver-{virtio,em}-validation.log`). | DHCP renewal/rebinding and complete multiuser service validation. |
| Native Perl | Build, installation, selected runtime checks and shared-library export passed (`build/native-perl-export-test.log`). | Full upstream test suite. |
| Base system | Resumed native world build/install completed (`build/world-llvm-tools-test.log`); clean release destination and relink archive passed the file audit (`build/release-kernel-test.log`). Base/comp/game/man archives passed contents and checksum checks (`build/release-sets-test.log`). | Clean rebuild, upgrades and broader base-system regressions. |
| Compiler | Release compiler subtree built under KVM; native Clang/LLD passed C and C++ containers/exceptions (`build/compiler-llvm-config-test.log`). | Installed by the completed world build; self-rebuild and broader regressions remain. |
| Platform | Installed GENERIC.MP boots with four KVM CPUs, relinks and reboots; all 20 parallel workload rounds passed (`build/installed-mp-stress-test.log`). | Longer stability runs, release integration, remaining drivers and physical platform coverage. |

Current native artifacts are available in `build/release/8.0/loongarch64`:
`bsd`, `bsd.rd`, `miniroot80.img`, `BOOTLOONGARCH64.EFI`, `base80.tgz`,
`comp80.tgz`, `game80.tgz`, `man80.tgz` and `SHA256`. These development sets
are unsigned. All eight artifact checksums passed. The installer image is
64 MiB raw GPT media with a FAT16 ESP and an FFS1 installer partition, not an ISO.

The current native GENERIC and RAMDISK include EHCI, OHCI, UHCI and NFS
(client in both kernels, server in GENERIC). Native builds, installer assembly,
and media filesystem/payload checks passed
(`build/{generic,ramdisk}-nfs-validation.log`,
`build/installer-nfs-validation.log`, `build/installer-nfs-media-validation.log`).
The refreshed sets passed exact file manifests and checksums
(`build/release-nfs-validation.log`). The media completed a fresh GPT/FFS2
installation, including kernel relinking (`build/nfs-release-install-test.log`).
The installed disk passed EFI multiuser boot, DHCP routing, native C
compilation/execution, PF/pflogd, CARP interface creation/removal, checksummed
256 KiB allow/block/restore traffic, /dev/ksyms/nm/kvm_mkdb, and loopback
NFSv2/UDP, NFSv3/UDP and NFSv3/TCP checks
(`build/nfs-release-runtime-test.log`). CARP failover remains untested.
The matching installer aliases are `build/installer-miniroot80.img` and
`build/bsd.installer.native`. Release extraction and all eight checksums passed
(`build/nfs-release-final-extraction.log`).

The installer upgrade path has also passed a same-version 8.0 exercise on a
copy of the installed disk. The normal /upgrade script installed all four
sets and bsd, relinked the kernel and shut down successfully
(`build/release-upgrade-test.log`). The upgraded disk passed EFI multiuser
boot, native compilation, PF/CARP and allow/block/restore traffic, ksyms, and
NFSv2/UDP, NFSv3/UDP and NFSv3/TCP checks. A 1 MiB random data file, fstab,
hostname/network configuration, master.passwd, GPT and BSD disklabel matched
pre-upgrade records (`build/upgraded-release-runtime-test.log`). This tests
same-version upgrade mechanics, not an 8.1 migration or sysupgrade download
and signature verification. The development sets remain unsigned.

To repeat, copy a stopped installed guest to a separate fixture disk and run
`bootstrap/user/upgrade-prepare.sh` through the installed checker's
`--check-script`. Then use `check-release-install.py --upgrade-from <fixture>
--disk <new-output>` with the release/media arguments. It copies the input
and refuses an existing output. After completion, boot the output with
`check-installed-release.py --check-script bootstrap/user/upgrade-check.sh`
and the desired runtime gates. Keep both source and output guests stopped
while copying or upgrading their disks.

The upgraded installed system also passed three consecutive DHCP lease
reacquisitions requested through release dhcpleasectl. Each cycle captured a
DHCP REQUEST and ACK with matching transaction IDs, reached Bound state and
verified its IPv4 address, default gateway, resolver configuration and ping
connectivity (`build/dhcp-reacquire-full-runtime-test.log`). Run
`bootstrap/user/dhcp-reacquire-check.sh` through the installed checker's
`--check-script` to repeat on QEMU's default user network with vio0. Full packet
capture is required: the initial diagnostic's default snap length truncated
DHCP options. These checks cover explicit reacquisition, not timed renewal,
lease expiry, server loss/rebinding or physical NIC behavior.

The clean compiler self-rebuild is now available as an explicit validation
mode; completion is not yet established. Prepare its payload with
`python3 tools/build-compiler-updates.py --self-rebuild --output
build/compiler-self-rebuild-updates.img`, then run `tools/check-user.py` on
the retained `build/compiler-rounding-result.img` with
`--accel kvm --require-native-compiler --require-compiler-self-rebuild` and
that payload as `--source-image`. Use the current exported GENERIC as
`--kernel`, a distinct `--log-prefix`, and `--save-image` for the result.
The fixture installs and byte-compares the first-stage compiler/linker,
cleans compiler objects and archives, rebuilds with those installed tools,
and requires the rebuilt compiler's C/C++ runtime checks. This does not by
itself prove a clean world rebuild or bit-for-bit compiler reproducibility.

Upstream libc and pthread regression coverage is being established separately.
`tools/build-base-regress-updates.py` stages unmodified release test sources;
run its `build/base-regress-updates.img` payload on a disposable copy of the
completed world disk with `tools/check-user.py --require-base-regress`, KVM,
the current GENERIC kernel, and separate result/log paths. The guest runs both
suites with `REGRESS_FULL=yes`, records `/var/regress/{libc,libpthread}.log`,
and fails on build errors, unexpected failures or unexpected passes. Review
SKIP/XFAIL entries explicitly; a suite-completion marker does not mean every
test ran or passed. No complete regression pass is claimed yet.
The initial running suite (`build/base-regress-fixed-test.log`) has exposed
an `ieeefp/round` failure (`FLT_ROUNDS == 2` after setting upward rounding)
and a `locale/uselocale` condition-variable timeout. Their causes remain under
investigation; earlier focused smoke tests do not supersede these failures.
Follow-up on the installed release passed the unmodified `ieeefp/round` test
but reproduced the `locale/uselocale` timeout
(`build/release-regress-http-test.log`). Direct probes at both -O0 and -O2
show correct FCSR, libc `__flt_rounds()` and installed `FLT_ROUNDS`, while
Clang's `__builtin_flt_rounds()` always returns 1
(`build/rounding-diagnostic-test.log`). The retained world disk contains
bootstrap resource headers mapping FLT_ROUNDS to that unsupported builtin;
LLVM's LoongArch backend currently falls back to constant rounding mode 1.
A LoongArch LLVM `GET_ROUNDING` overlay now reads FCSR0 and translates its
rounding-mode field. The modified backend cross-compiled and linked into a
test native Clang; generated programs passed in the installed KVM guest at
-O0 and -O2, with both dynamic and static linking, repeated mode changes and
FCSR preservation (`build/rounding-backend-runtime-test.log`). Native compiler
validation now requires this check. The active clean compiler rebuild began
before the overlay, so follow-up native compilation and release integration
remain pending. Bootstrap header staging now follows the release header list,
and subsequent compiler/world/regression payloads replace stale resource
headers with the native make rule's selection. A KVM check planted a stale
float.h, removed it through the native installer, then passed the original
rounding regression and a C++ vector program
(`build/clang-resource-runtime-test.log`). Already-running jobs predate this
cleanup and must be interpreted accordingly. LLVM's `SET_ROUNDING` and the
Clang setter builtin are now implemented too. The test compiler passed
query/set, repeated mode changes, positive/negative rounding and preservation
of other FCSR fields at -O0/-O2 with static/dynamic linking
(`build/rounding-setter-runtime-test.log`). Native rebuild and release
integration of these compiler corrections remain pending.
Use `check-installed-release.py --check-script PATH` for focused guest checks;
scripts are fetched over local HTTP with a checksum check, avoiding serial
console quoting and large-input deadlocks. Diagnostic scripts that collect
failures must be interpreted separately from the runner completion marker.
The locale timeout was isolated to the upstream test's handoff race:
tracing shows the main thread's step-3 signal completing before the child
enters its step-2 wait. The original and traced tests each timed out three
times; keeping all locale assertions but protecting a shared handoff predicate
with the mutex passed three times (`build/locale-handoff-trace-test.log`).
Generate this comparison with `tools/build-locale-handoff-check.py`, then use
its output with the installed guest's `--check-script` option. This diagnoses
the observed missed wakeup, not comprehensive pthread correctness; the full
unmodified suite continues to report its original failures.
The baseline suite also reports that `mkstemp` cannot execute its tracing check
because the current GENERIC configuration lacks KTRACE; this is a kernel
feature gap to address, not a passed or skipped regression.
A subsequent GENERIC enables KTRACE and passed native build, installed kernel
relink/EFI boot, ksyms checks, syscall/errno/I/O/signal records and inherited
fork/exec tracing. The original mkstemp regression passed with it
(`build/generic-ktrace-validation.log`, `build/installed-ktrace-update-test.log`,
`build/ktrace-runtime-test.log`). Generate the repeatable runtime script with
`tools/build-ktrace-check.py` and pass it to the installed guest checker.
The matching kernel/archive are in `build/generic-ktrace-export`; release-set
integration is pending, so the published local release directory still has
the earlier kernel.
The completed libc portion of that baseline run reports eight unexpected
failure entries: the rounding/header issue, locale handoff race, missing
KTRACE, missing whole-disk and /dev/zero fixture nodes, and three setjmp/FPU
variants. The latter report lost exception flags after longjmp; the port's
restore macro currently replaces all of FCSR with its setjmp-time value.
The restore macro now restores rounding and exception enables while retaining
current exception status. A native libc rebuild passed all four upstream FPU
checks (fpu, _setjmp, setjmp and sigsetjmp) with both shared and static linking,
along with shared-library identity, errno/allocation, signal-mask longjmp,
SDK and stack-protection checks (`build/libc-jump-test.log`). Reproduce with
`tools/build-libc-jump-updates.py`, then `tools/check-user.py` on the retained
world disk with its payload, KVM, `--require-native-libc --require-libc-jump`,
and a separate saved result. The tested library is staged under
/tmp/native-tools in that result; release integration remains pending.
`build-base-regress-updates.py --install-native-libc` installs that retained
native build using the release make rules and compares installed libraries
against the tested copies before running the full original suites. Use only
a successfully validated libc-jump result as its input guest.
The mlock failure is marked XFAIL by upstream. Future regression fixtures create standard and
sd0/sd1 device nodes; the running baseline predates that setup correction.

Future full-suite runs now create all architecture device nodes plus sd1,
including PTYs, BPF, /dev/zero and whole-disk block nodes. In an installed KVM
guest, this setup passed the unmodified pthread cancel, pcap and poll tests
(`build/pthread-device-fixed-runtime-test.log`). Generate the focused check
with `tools/build-pthread-device-check.py`. The initial diagnostic had an
incorrect character-device assertion for sd0c/sd1c; the corrected script checks
those as block devices. The original libc mmap-block and read-fault cases also passed with these
fixtures: mmap used /dev/sd0c and retained access after close, while the
/dev/zero case verified EFAULT (`build/libc-device-runtime-test.log`). Generate
that check with `tools/build-libc-device-check.py`. The complete suite still
needs a fresh run.

The corrected full-suite rerun has completed its libc portion
(`build/base-regress-libc-fixed-test.log`): 672 SUCCESS entries, one FAIL
(locale/uselocale) and one upstream XFAIL (sys/run-t_mlock-4), with no XPASS.
SUCCESS counts include cleanup targets and are not a count of unique tests.
Compared with the original eight libc failures, seven are now resolved:
ieeefp/round, mkstemp, block-device mmap, read-fault and all three jump/FPU
variants. The run confirmed installation of the tested native libc, used the
KTRACE kernel and corrected headers/device fixtures, and kept upstream test
sources unchanged. The pthread portion also completed: 73 SUCCESS entries and three FAIL entries,
with no XFAIL/XPASS. The original cancel, pcap and poll failures are resolved;
setsockopt/1 still hits EADDRINUSE after preceding socket tests, and /2 and /3
still reject timing differences against counter-resolution tolerances. The
runner correctly fails overall, retaining the four unexpected failures across
both suites; this is not a full regression pass.

The completed pthread baseline reports six failures: cancel/pcap/poll require
missing PTY, BPF and zero-device fixtures; setsockopt/1 encountered a reused
port, while setsockopt/2 and /3 rejected timeout timing. A fresh installed KVM
guest with instrumented tests (all assertions unchanged) reached the timing
assertion in all three socket tests: requested 1.5/2.5-second timeouts returned
1.75–9.95 ms late, against tolerances of only 9 ns (18 ns for test 1).
The release kernel's socket wait uses the common sleep/timeout path, which
rounds nanoseconds to clock ticks; clock_getres instead reports timecounter
precision. These measurements are consistent with that mismatch and do not
establish a LoongArch timer defect or a complete socket-semantics pass.
The unmodified suite failures remain visible. Reproduce the diagnostic with
`tools/build-socket-timeout-check.py` and the installed checker;
`build/socket-timeout-runtime-test.log` records the measurements and individual
nonzero test statuses. Its diagnostic completion marker is not a test pass.

A separate socket-semantics check now exercises all descriptor/fork/exec
paths from those timeout tests. Generate it with
`tools/build-socket-timeout-check.py --scheduler-tolerance`. It additionally
reads back SO_RCVTIMEO before each blocking read and checks exact configured
values, while replacing the counter-resolution timing tolerance with two
kernel clock ticks (20 ms in this guest). All three scenarios passed, including
17 timed reads (`build/socket-semantics-fixed-runtime-test.log`). This is an
explicitly adapted diagnostic, not a pass of the original tests or a proof of
hard real-time deadlines. The initial diagnostic failed to compile due to
header ordering; that harness issue was corrected. Original suite failures
remain unchanged and visible.

The pristine upstream dynamic-loader suite initially reported 61 SUCCESS
entries and one FAIL in lazy/prog on the installed release. The port forced
all PLT resolution to happen eagerly, preventing a library from loading a
missing dependency later. The corrected runner confirms this failure with a
nonzero exit (`build/ldso-regress-fixed-runtime-test.log`). The first runner's
negated shell check incorrectly accepted the failure; it now uses an explicit
failure branch and checks both make status and regression log entries.

The LoongArch loader now initializes lazy GOT slots, preserves integer argument
registers in a resolver trampoline, and updates protected slots through an inline
kbind syscall with its randomized cookie. Loader code remains compiled without
FP/vector use. It retains eager resolution for requests requiring it and no
longer forces global eager binding. A cross-built candidate installed on a
separate KVM disk passed all 62 upstream loader regression entries, including
lazy binding (`build/ldso-lazy-runtime-test.log`). Release-set integration and
broader resolver ABI/concurrency testing remain pending; the three long-running
base/compiler builds predate this change.
A subsequent normal EFI boot with the candidate loader also passed multiuser
login, native compilation, PF/CARP and allow/block/restore traffic, ksyms, and
NFSv2 UDP/NFSv3 UDP/TCP checks (`build/ldso-lazy-reboot-test.log`).

Generate the check with `python3 tools/build-ldso-check.py`, then use the
installed checker with `--check-script build/ldso-check.sh --check-files
build/ldso-check-files`. The archive preserves upstream test contents and its
SHA256 is checked in the guest before compilation. To install a candidate first,
pass `--loader build/ldso/ld.so` to the generator and use a separate disposable
guest disk. This modifies that disk's `/usr/libexec/ld.so`.

For native validation, `tools/build-ldso-updates.py` prepares the current loader
overlay and pristine upstream loader regressions for a retained world disk.
Run `tools/check-user.py` with that payload, KVM, `--require-native-ldso` and a
separate `--save-image`. The job cleans and rebuilds ld.so with the native
compiler, installs and compares the loader and its relink archive, then runs
the full loader suite. It exports `/native-ldso.tgz` only after those tests
pass. The native run completed with all 62 regression entries successful and
no failures (`build/native-ldso-lazy-test.log`); the checker exited successfully
after saving `build/native-ldso-result.img`. The loader and matching relink
archive are exported in `build/native-ldso-export`, with the original packaged
archive and SHA256 checksums. The exported loader is an OpenBSD LoongArch ELF64
shared object. These artifacts have not yet replaced the current release sets.
The native loader and archive were also installed together on the separate
installed test disk (`build/native-ldso-install-test.log`). Its next normal EFI
boot passed multiuser login, native compilation, PF traffic, ksyms and all three
NFS protocol checks (`build/native-ldso-reboot-test.log`). The startup relink was
verified by checking the archive hash, confirming `ld.so.save` matched the
exported native loader, and confirming the newly installed loader differed and
retained `_dl_bind_start`. This validates the native relink path as well as the
native regression build; release integration still remains pending.

A focused resolver ABI test also passed against the native loader after startup
relinking (`build/lazy-abi-runtime-test.log`). Generate it with
`tools/build-lazy-abi-check.py` and pass the resulting shell script to the
installed checker. It builds a shared function with integer, floating-point and
stack-passed arguments, starts eight threads at a barrier, and verifies argument
values and return values over 1,000 calls per thread. Five fresh processes use
lazy binding (the executable's dynamic tags are checked for accidental NOW
flags), followed by one LD_BIND_NOW process: 48,000 calls total. This covers
threaded first calls and repeated calls on the single-CPU KVM guest; it does not
establish SMP safety or complete vector/aggregate ABI coverage.

GENERIC now enables `azalia` and `audio` for QEMU HD Audio output. The initial
native kernel attached the controller but failed codec discovery: QEMU stopped
CORB processing after its first response reached RINTCNT=1, while cold attachment
could not dispatch the interrupt that clears RINTFL. A small azalia overlay
acknowledges consumed responses in the cold polling path; the normal interrupt
path is unchanged. The original source was verified against the authenticated
sys archive and added to the overlay baseline. Controller/codec diagnostics are
retained in `build/hda-debug-test.log`.

The corrected native kernel and matching relink objects are in
`build/generic-audio-cold-export` (421 objects). Installed EFI boot discovered
the codec and `audio0`, and native sndio playback submitted 384,000 bytes of
48 kHz, signed 16-bit stereo (`build/hda-drained-playback-test.log`). The host
capture contains the full two-second test signal, 479 positive crossings in its
central one-second window (480 Hz expected), and channel correlation -1.0.
Generate the guest check with `tools/build-audio-check.py`; run the installed
checker with `--audio-wav <new-file>` and `--check-script build/audio-check.sh`.
Validate capture with `tools/check-audio-wav.py --allow-unfinalized <file>`.
This QEMU WAV backend left RIFF/data lengths zero at exit; the explicit option
validates the fixed PCM header and analyzes complete frames in memory without
altering the capture. Silence, wrong frequency and same-polarity channels are
rejected. The first playback test stopped before the hardware buffer drained;
the corrected fixture waits before stopping, matching audio(4)'s documented
direct-device behavior. Normal client playback through sndiod also passed
(`build/hda-sndiod-playback-test.log`): the host capture contains the full
two-second signal with 479 crossings and channel correlation -1.0. Generate
that check with `tools/build-audio-check.py --sndiod` and use
`build/audio-sndiod-check.sh`. Recording, physical codecs, other audio
controllers and release-set integration remain unvalidated.

The audio kernel also passed the combined installed-service check in
`build/hda-services-test.log`: EFI multiuser boot, native compilation, PF
allow/block/restore traffic, CARP interface creation, NFSv2/UDP and
NFSv3/UDP/TCP loopback I/O, kernel symbols, and sndiod playback. The host
capture independently passed the two-second stereo signal check, and the
guest synced and powered off. These checks run sequentially in one guest;
they do not establish concurrent service stress or CARP failover.

The earlier GENERIC/RAMDISK build added the release PCI EHCI and OHCI drivers
(`build/{generic,ramdisk}-usb-controllers-validation.log`). Under KVM, both
QEMU `usb-ehci` and `pci-ohci` booted the storage fixture, delivered PCH INTx
interrupts, passed fsck, wrote files/links and verified their contents after
a second boot (`build/{ehci,ohci}-storage-{audit,write,read}-validation.log`).
The xHCI/MSI-X audit also passed (`build/xhci-controllers-audit-validation.log`).
These controller additions are included in the current release artifacts above.
Tests use direct ELF boot and one CPU. The audit/write/reboot/read sequence
also passed with 8 GiB RAM on both controllers
(`build/{ehci,ohci}-highmem-{audit,write,read}-validation.log`), in addition to
the initial 512 MiB tests. These tests do not establish which physical pages
each DMA transfer used. Forced high-address/bounce-buffer transfers, physical
controllers and firmware boot from these USB controllers remain untested.
Select a controller with `tools/check-user.py --disk-device usb
--usb-controller ehci` (or `ohci`), using
`--kernel build/generic-usb-controllers-export/bsd --accel kvm` and the
existing storage audit/write/read phases. The `--usb2` option continues to
mean USB 2 devices attached through xHCI.

UHCI is also enabled in GENERIC and RAMDISK; both native builds passed
(`build/{generic,ramdisk}-uhci-validation.log`). QEMU `piix3-usb-uhci` passed
the audit/write/reboot/read sequence with 512 MiB and 8 GiB RAM, using the
PCI I/O-space register mapping and PCH INTx interrupts
(`build/uhci-{storage,highmem}-{audit,write,read}-validation.log`). Use
`--usb-controller uhci --kernel build/generic-uhci-export/bsd` with the same
storage test phases. This addition is included in the current release media;
the firmware, physical-hardware and forced high-address DMA limits above apply.

NFS client support is enabled in GENERIC and RAMDISK, with server support in
GENERIC. Both native builds passed (`build/{generic,ramdisk}-nfs-validation.log`).
The installed GENERIC passed loopback NFSv2/UDP, NFSv3/UDP and NFSv3/TCP
mounts, checksummed writes, links, renames, truncation, removal and persistence
across remounts (`build/installed-nfs-ready-test.log`). Repeat with
`tools/check-installed-release.py --disk DISPOSABLE.img --require-nfs` using
the matching installed kernel from `build/generic-nfs-export`. The fixture
temporarily configures exports and starts services; use an isolated test guest.
An initial immediate nfsd service check failed; subsequent boots passed, and
the test now bounds service-readiness retries. The cause of that initial
failure is not established. The upstream nfsstat write-cache-hit subtraction
also displayed an unsigned underflow; data checks passed, but the accounting
needs investigation. Separate-machine interoperability, sustained network I/O
and installer NFS installation remain unverified. The current release includes NFS.

The matching GENERIC kernel supports crash dumps: a 192 MiB, one-CPU KVM
guest wrote its RAM to the virtio-blk swap partition, rebooted, recovered it
with normal early-boot savecore, and read the saved kernel log with
libkvm/dmesg (`build/crash-dump-early-validation.log`). Native build and relink
passed (`build/generic-dump-fixed-validation.log` and
`build/installed-dump-recovery-update-test.log`). Set contents and checksums
passed (`build/release-dump-validation.log`); extraction now includes the
validated installer artifacts (`build/current-release-extraction.log`). Dumps
after an actual panic, other storage controllers, larger guests and SMP remain
unverified. The 2 GiB installed-system test has only 256 MiB swap, so it cannot
hold a full RAM dump; a suitable dump partition is required.

To repeat the dump test, use a disposable copy of the installed test disk,
install `build/generic-dump-export` with `check-installed-release.py
--update-kernel`, then run `sg kvm -c 'python3 tools/check-crash-dump.py --disk
build/DISPOSABLE.img'`. The test modifies the guest's savecore settings and
preserves the running kernel's symbols to avoid a mismatch with background
kernel relinking. It uses 192 MiB RAM to fit the fixture's 256 MiB swap partition.

The detailed sections below retain historical test results and intermediate
failures. A passing component test does not imply completion of the entire OS.

The target release is [OpenBSD 8.0](https://www.openbsd.org/80.html), released
October 20, 2026. The initial bring-up used QEMU `virt` with TCG; current
validation uses KVM with `-cpu host` on the LoongArch host, one guest CPU.
SMP and broader device coverage remain pending.
LoongArch is distinct from the former MIPS-based OpenBSD/loongson port.

The [release and maintenance plan](../docs/release-plan.md) records the requirements
for future upstream releases and public distribution. OS completion takes priority;
package builds and server deployment are deferred.

## Reproduce

Guest build images can be large (16 GiB for world/kernel builds and 64 GiB for
the compiler). Keep the latest completed compiler and world build images,
current kernel/EFI build trees, and release/install validation images. Remove
superseded intermediate snapshots after verifying their replacements; retain
the logs. Historical commands below can reference snapshots that have since
been removed. On 2026-12-02, removing 21 superseded compiler/world images freed
528 GiB; the completed `native-compiler-llvm-config-result.img` and
`world-llvm-tools-result.img` were retained. `check-user.py` now preserves sparse
space and requests reflinks when copying guest disks. Check actual allocation
with `du`, not only the logical sizes reported by `ls -l`.

On 2026-12-03, a further 14 superseded compiler/world/kernel disk images
were removed, reclaiming 180 GiB (host free space rose from 397 to 577 GiB).
These included the older compiler LLVM-config and world LLVM-tools checkpoints,
three DRIVERS.GPU checkpoints, the pre-idle RAMDISK NIC/clock/NFS checkpoints,
and the GENERIC interrupt/SMP-preparation/VirtIO-GPU/AP/clock/ktrace checkpoints.
The validated compiler-rounding, clean-world, idle-fixed GENERIC/GENERIC.MP and
RAMDISK checkpoints remain, along with the active compiler's private disk and
payload, kernel exports, release/install images and historical logs. Historical
commands naming the removed images require regenerating those checkpoints.
The exact deletion inventory is in the ignored local file
`build/cleanup-superseded-20261203.json`. No generated build, download or upstream
files were tracked in Git; a tracked-file binary-header audit also found no
compiled binary candidates. Only this documentation update is committed.

After the NFS release passed fresh installation and runtime checks, four older
EHCI/OHCI/UHCI kernel-build snapshots were removed, reclaiming another 32 GiB.
The current GENERIC/RAMDISK NFS build trees, exports and historical logs remain.
After the pmap-sync kernel passed native build and installed EFI/service checks,
five obsolete audio/IPI/secondary/shootdown kernel snapshots were removed,
reclaiming 40.07 GiB. The pmap-lock fallback, pmap-sync build input, all kernel
exports and logs were retained. Active process arguments and open descriptors
were checked before removal; the local manifest is
`build/superseded-kernel-cleanup-20261202.json`.

Required host tools: Python 3.11+ with `cryptography`, GNU make, tar,
Clang with LoongArch support, LLD, and qemu-system-loongarch64.
Building the host configuration generator additionally needs a host C compiler,
Bison, Flex, and libbsd development headers/library.
The development host has LLVM 22.1.8 and QEMU 11.0.1 on LoongArch Linux.

```
make source
make check-host
make check-make
make csu-objects
make libc-objects
make kernel-objects
make check-kernel-entry
make check-platform
make check-pci
make check-msi
make check-msi-vectors
make check-root
make check-user
make check-libc
make check-csu
make check-shell
make check-init
make check-utils
make check-kvm
make check-archive
make check-native-make
make check-sdk
make check-cxx
make check-tablegen
make check-toolchain
make check-storage
make check-vioscsi
make check-ahci
make check-nvme
make check-usb-storage
make check-usb2-storage
make check-hid
make check-network
make check-math
make check-login
make check-dynamic
make check-pie
make check-pthread
make check-entropy
make check-balloon
make check-rtc
make check
```

`make check-user` builds `bootstrap/user/init.S` as a static native LoongArch
ELF with the OpenBSD identification note and syscall pin table. A separate
FFS image contains this fixture at `/sbin/init`. It checks `getpid() == 1`,
opens `/etc/port-status`, reads and compares its complete contents, closes it,
and calls `reboot(RB_HALT | RB_POWERDOWN)` with normal disk synchronization.
Failures exit PID 1 with a stage number and trigger the kernel's init-died
panic. The harness requires sync completion, no panic, and QMP's guest-originated
shutdown event; merely exiting QEMU is insufficient. Logs are
`build/user-test.log` and `build/user-qmp.json`. This exercises ELF loading,
user page mappings, privilege transitions, syscall pins, filesystem read and
copyout, and shutdown. It does not exercise libc, dynamic linking, a shell,
user terminal I/O, or the complete user ABI. The no-init `check-root` fixture
remains separate.

`make check-libc` adds a C ABI fixture using the new LoongArch libc `SYS.h`
and `DEFS.h`, plus the release's unmodified `strlen.c` and `errno.c`. It sets
its test TIB through `__set_tcb`, checks the thread pointer, verifies that
`close(-1)` returns -1 and sets `errno` to `EBADF`, then reads and checks the
root file before synced poweroff. This exercises compiler-generated stack
accesses and calls as well as the libc syscall error convention. Logs are
`build/libc-test.log` and `build/libc-qmp.json`. It uses a test entry point and
explicit TIB initialization. The separate `check-csu` target below exercises
release startup and automatic static TLS initialization. Initial shared-library
execution is covered separately by `check-dynamic` below.

`tools/build-user-headers.py` stages the release's basic C/POSIX headers and
port machine headers in `build/user-sysroot/usr/include`; this is not a full
installed SDK. LoongArch uses TLS variant 1 with `TCB_OFFSET=16`, so TP points
after the two TCB words, consistent with LLD's LoongArch TLS offsets. The
syscall wrapper's errno displacement is -28, checked against the release's
`struct tib` at compile time. Assembly profiling and retguard explicitly
reject unsupported builds. The syscall macros preserve the release's weak
public symbols, thread entry points, hidden libc aliases and syscall pins.

`make csu-objects` compiles the release's `crt0`, `crtbegin`, `crtend`,
`crtbeginS`, and `crtendS` using `port/lib/csu/loongarch64/md_init.h`.
It also builds PIE variants of the executable startup objects. Executables
use the release crtbegin/crtend sources; the S variants are for shared libraries.
The entry decodes argc/argv/envp from the kernel stack, preserves the cleanup
argument, and enters the release's C startup routine. Init/fini fragments save
and restore the return address and frame pointer on a 16-byte-aligned stack.
The static startup objects are linked and run by `check-csu`; the shared variants
remain compile-checked. `build/csu/unresolved.txt` records their libc dependencies. Self-relocating
startup (`rcrt0`) explicitly rejects builds pending its bootstrap relocation integration.

`make check-make` builds the release's make(1) for Linux using its own hash-table
generator and libutil ohash implementation. Host adaptations supply libbsd
interfaces, avoid glibc's `sigset` name collision, use signal descriptions, and
map job-status requests to SIGUSR1 because Linux has no SIGINFO. The host-only
pledge shim provides no sandbox. The check evaluates the unchanged RISC-V libc
Makefile rules as a reference (771 resolved sources), then verifies parallel
dependencies and timestamp-based rebuild avoidance. This tool will drive the
LoongArch library source selection as its architecture Makefiles are added;
it does not establish that the full libc builds yet.

`make libc-objects` now drives the release libc Makefile includes with the
LoongArch source selectors, through a source overlay under `build/user-src`.
It currently compiles all 976 selected objects successfully and creates the
deterministic static archive `build/libc/libc.a`. This is not yet an installed
SDK and does not validate every routine. Exact selected
sources, objects and missing objects are recorded in `build/libc`, with compiler
output in `build/libc-build.log`. Compiler dependency files track header changes.
No missing functions are replaced with success-returning stubs.

The header staging now includes binary32/binary64/binary128 layouts, floating
limits and RPC service headers generated by the release's rpcgen. Building
host rpcgen also requires Linux libtirpc headers. The LoongArch floating-point
control routines preserve unrelated FCSR fields and implement rounding,
exception masks and sticky flags. `check-libc` verifies all four modes using
actual positive and negative `frint.d` operations, C `FLT_ROUNDS`, mask/sticky
round trips, double `fabs` and binary128 `fabsl`. Field definitions follow the
[LoongArch architecture manual](https://loongson.github.io/LoongArch-Documentation/LoongArch-Vol1-EN.html).
The runtime also has a relaxed atomic lock exchange (callers supply barriers)
and a stable-counter userspace reader; these two additions are compile-checked.

The libc integration fixture also tests real signal delivery and return: it
installs a handler using the release's public sigaction wrapper, blocks and
queues SIGUSR1, verifies pending state, enters the MD sigsuspend wrapper, and
requires the handler to run and return through the kernel signal trampoline.
It checks EINTR, restored masks, null-set mask queries, and invalid-operation
errno. Pthread cancellation around sigsuspend remains untested.

The new brk/sbrk routines are exercised by growing the heap, reading and writing
8 KiB, shrinking it, restoring the original break, rejecting an underflow, and
clamping brk below the image end. OpenBSD's sbrk argument is an int. The MD
vfork wrapper is tested by creating a child that calls `_exit(37)` and requiring
the parent to reap that exact exit status with wait4. Thread callbacks around
vfork remain untested; the fixture invokes the MD entry directly.

The libc setjmp family is now implemented and exercised in QEMU. Tests verify
signal-mask restoration (and the variants that deliberately omit it), zero and
negative longjmp results, and floating-point rounding restoration. An independent
assembly test clobbers all callee-saved integer and floating-point registers,
changes SP, and checks their restoration without using the implementation's
buffer-layout macros.

The thread-entry test creates a second userspace thread on a separate MAP_STACK
mapping with its own TIB, checks its ID, argument, errno, and floating-point state,
then waits for thread exit before releasing the stack. The entry reserves a
16-byte frame so its exit syscall keeps SP inside the stack mapping after the
callback returns. This tests the low-level entry, not the full pthread library.

The profiling entry implements Clang's LoongArch `_mcount` calling convention.
A `-pg` C function runs against the release's unmodified mcount collector in
QEMU; the test verifies the caller/callee arc, repeated-call count, argument
preservation, and disabled collection. Timer sampling, gmon.out generation,
kernel profiling, and profiling of assembly routines remain untested or unsupported.

`make compiler-rt` evaluates the release runtime source selection with LoongArch
binary128 support and builds 150 objects into `build/compiler-rt/libcompiler_rt.a`.
It uses the release's generic implementations, not Linux runtime libraries.
Unwinding and the complete runtime API have not been exercised.

`make check-csu` links the release crt0/crtbegin/crtend, the full static libc
archive, and compiler-rt into a native test program, then boots it from FFS in
QEMU. It checks argc/argv/environment delivery, constructors, initialized and
zero-filled native TLS, errno, malloc/free, integer and long-double formatting,
and runtime binary128 multiplication. A forked child changes TLS and returns
from main; the parent verifies its exit status, atexit/destructor order through
a pipe, and its own unchanged TLS before synced poweroff. Results are recorded
in `build/csu-test.log` and `build/csu-qmp.json`.

The bring-up static linker script includes PHDR, TLS, syscall pins, mutable and
random-data program headers required by the kernel and libc. Native TLS currently
requires explicit `-fno-emulated-tls` with the host Clang's OpenBSD target; target
driver defaults, production linker layout/hardening, PIE and dynamic startup
remain work in progress. This test program is not the release init or a shell.

`make check-shell` now builds and boots the unmodified release ksh (also installed
as `/bin/sh`), echo, cat, test, pwd, sleep, true, false, and printf. Ksh includes
both editor modes and links against the release curses library (168 objects,
including its generated sources). The test script exercises external execve,
pipelines, command substitution, file reads, shell arithmetic, environment
inheritance through a nested shell, signal traps, exit statuses, and timed sleep.
The supervisor checks the complete captured output and child status, writes the
success marker to `/dev/console`, and powers down. Serial and QMP evidence are
in `build/shell-test.log` and `build/shell-qmp.json`.

The Linux makefs adapter accepts an optional `OPENBSD_MAKEFS_DEVICE_MANIFEST`
with lines `relative-path c-or-b octal-mode major minor`. Empty regular
placeholders become OpenBSD device inodes in the image, without creating host
devices or requiring root. The shell fixture checks the console inode type,
device number, owner and mode, then writes through the real console driver.
Root-image creation also sets target ownership to root:wheel instead of copying
the Linux build account's UID/GID. This is image metadata only; staging files
retain their host ownership. Account-specific ownership still needs explicit
installation metadata in the eventual complete release image.
Comprehensive interactive editing/job control, terminfo data,
and the remaining base programs still need integration.

`make check-init` boots the unmodified release init daemon as PID 1 with its
normal SECURE and DEBUGSHELL build options. It accepts the single-user shell
prompt over the serial console, checks the shell's parent PID, executes the
release-shell integration script, and invokes release `halt -p`. The image
includes console, tty, and null devices plus a minimal secure-console ttys entry.
This is single-user bring-up, not a complete multi-user installation: passwd
databases, the release rc environment, getty/login, and services are not installed.
All 24 release libutil objects now compile into `build/libutil/libutil.a`.

The separate `make check-login` image adds release pwd_mkdb, encrypt, id, getty,
login, login_passwd and su. A small test rc script remounts root writable,
generates a bcrypt password with release encrypt and builds the account databases
with release pwd_mkdb. Init then enters multi-user mode, raises securelevel and
launches getty on the serial console. The harness requires rejection of an
incorrect password before logging in as root, checks the login environment,
and uses su to verify UID/GID 1000 and denied access to master.passwd/spwd.db.
It also checks root ownership of system files and normal synced poweroff.

This isolated fixture uses `root` / `loongarch-test` and a low bcrypt work factor
for repeatable testing. The extra `porttest` account has a locked password.
It uses release gettytab and the release riscv64 login.conf as an initial policy;
the complete release rc scripts, service configuration, installation metadata
and account/home-directory setup remain unfinished. This is a working
getty/login path, not a complete installed multi-user OS. Evidence is in
`build/login-test.log` and `build/login-qmp.json`.

The kernel accepts `-s` and `-a` boot flags. On QEMU's direct-ELF path it copies
the bounded command line supplied in a0/a1 before entering UVM; it also accepts
`/chosen/bootargs` when present. The register handoff follows
[QEMU's LoongArch boot implementation](https://github.com/qemu/qemu/blob/v11.0.1/hw/loongarch/boot.c).
The current test verifies the register path with `-append -s`; firmware/EFI
handoff and the alternate FDT-property path remain unverified. Init boot and
shutdown evidence are in `build/init-test.log` and `build/init-qmp.json`.

`make check-storage` builds release mount, mount_ffs, fsck_ffs and file utilities
and runs three separate QEMU boots. It first audits the untouched image with
`fsck_ffs -fn`, then remounts root writable and exercises copying, hard and
symbolic links, rename, unlink, permissions, append, truncation and sync. After
normal shutdown it saves the disk as `build/storage-written.img` and boots that
disk to compare persistent contents and run fsck again. The harness rejects
fsck inconsistency diagnostics even when fsck exits zero, and requires a
guest-originated QMP shutdown in every phase. Logs are
`build/storage-{audit,write,read}-test.log` with matching QMP JSON files.

The host makefs adapter sets the final FFS1 cylinder group's compatibility
`cg_ncyl` field to zero, matching release `sbin/newfs/mkfs.c`. Without this
adaptation, the release image writer produces a fresh image that release fsck
reports as `SUMMARY INFORMATION BAD`. The adaptation changes only the build
copy of makefs; upstream source and guest fsck remain unmodified. These tests
cover a small single-CPU FFS image, not storage stress or crash recovery.

`make check-network` enables the release virtio network driver and IPv4 stack
and boots release init with release ifconfig, route and ping. A shell script
assigns `10.0.2.15/24` to `vio0`, installs a default route, displays the route
and requires three ICMP replies. A native socket test connects through QEMU user networking
to a temporary host TCP listener. The host verifies 256 KiB of deterministic
guest data, transforms it, and sends it back; the guest checks every returned
byte and EOF before normal poweroff. This exercises ARP, TCP, transmit/receive
queues and the driver's PCH interrupt path. Evidence is in
`build/network-test.log` and `build/network-qmp.json`. DHCP, IPv6, DNS,
network services, offload coverage, multiple queues and sustained load remain
unverified.

`make libm` builds 259 selected release math objects, including the binary128
sources and a LoongArch floating-point environment implementation. `make check-math`
executes double and long-double square root, sine and logarithm checks, rounding
modes, exception flags, environment save/restore, hold/update, and exception
enable/disable. Five forked children independently raise each enabled exception;
the test requires SIGFPE with the matching si_code. This is targeted integration
coverage, not a full accuracy or standards-conformance audit. Logs are
`build/math-test.log` and `build/math-qmp.json`. The libc fabs and fabsl functions
use separate archive objects to allow linking against libm's fabsl implementation.

`make check-dynamic` builds the release loader with a LoongArch entry sequence,
syscall wrappers and RELA relocation handling, plus all 976 selected libc objects
as PIC and the release-versioned `libc.so.104.0`. A build copy of the release
symbol lookup enables its existing STT_TLS case; upstream stays pristine.
The loader build rejects startup relocations other than R_LARCH_RELATIVE.
PLT symbols currently resolve eagerly, including requests for lazy resolution,
and the loader disables kbind accordingly. Shared libc uses the release's
INITFIRST/NOW flags so its early initialization runs before RELRO protection.

The QEMU test verifies shared-symbol and relative-pointer relocations, PLT calls,
a constructor, executable TLS and initial-exec TLS in a DSO. It also loads a
second DSO with dlopen, calls through dlsym and verifies its destructor on dlclose.
Release echo, cat, pwd and printf run against shared libc from `/dynamic/bin`
in this test image. Logs are `build/dynamic-test.log` and `build/dynamic-qmp.json`.
The default dynamic fixture uses ET_EXEC. General-dynamic TLS, TLSDESC,
TLS lookup through dlsym, TLS in newly loaded modules, IFUNC, lazy binding,
complete production linker protections and conversion of the full base userland
remain unfinished or unverified. Unsupported relocation types fail explicitly.
The common libc export list contains architecture-dependent compatibility
helpers; `build/libc-pic/unprovided-exports.txt` records entries absent from this
build, while the shared link still rejects undefined symbol references.

`make check-pie` runs the same tests and four release utilities as PIEs. It
executes the test binary twice and requires distinct runtime addresses for main.
Both dynamic targets also use dl_iterate_phdr to locate the executable, libc
and test DSO RELRO regions, then require SIGSEGV from forked children that try
to write those pages. A build-time ELF check rejects writable/executable LOADs,
RELRO outside a writable LOAD, and DYNAMIC/RELRO headers preceding LOADs.
OpenBSD processes load and mutability commands in header order, making that
ordering necessary for the loader's later protection change to succeed.
Logs are `build/pie-test.log` and `build/pie-qmp.json`. These checks establish
initial PIE address randomization and RELRO enforcement, not complete hardening
or a full userland conversion.

`make pthread` builds the 16 release librthread sources selected for futex
synchronization into `libpthread.so.28.1`, linked against shared libc with the
release NODELETE flag. `make check-pthread` boots a PIE linked to that library.
Four threads perform 4,000 mutex-protected updates, synchronize with a condition
variable, and verify separate executable/DSO TLS, errno, floating-point rounding
state, join results and thread-specific destructors. The test also cancels a
thread at a read cancellation point, requires its cleanup handler and destructor,
then verifies atfork callbacks and successful creation/join of a pthread in the
forked child. Evidence is in `build/pthread-test.log` and
`build/pthread-qmp.json`. This is targeted single-CPU coverage: SMP, detached
thread stress, the remaining synchronization APIs, and the complete pthread
regression suite remain unverified.

`make source` verifies the signed checksum manifest against the OpenBSD 8.0
base signing key, authenticates both source archives, and extracts them to
`upstream/openbsd-8.0`. Treat that directory as pristine release input;
rerunning extraction overwrites files there. Port additions live in `port/`.
Archives and build products are excluded from Git.

`make check-host` builds the release's `config(8)` in its existing
`MAKE_BOOTSTRAP` mode and checks real RISC-V GENERIC generation, explicit
root/swap device numbers, invalid input rejection, and kernel-editing rejection.
The Linux compatibility header uses OpenBSD device-number encoding. Its
`pledge` shim supplies no sandbox; it is restricted to this Linux host tool.
The resulting executable is `build/host/config/config`. A working generator
does not establish a working kernel.

`make kernel-objects` generates the LoongArch `BRINGUP` configuration in
`build/kernel/BRINGUP`, compiles its selected sources, verifies that every output
is a LoongArch ELF64 relocatable object, and performs a relocatable link into
`kernel-core.o`. The current configuration produces 277 objects, including
unmodified OpenBSD startup, scheduler, UVM, filesystem, and networking sources.
This is an initial configuration, not GENERIC or a release kernel. It omits
most device attachments and options. The aggregate has 8 unresolved linker
boundary symbols. `unresolved.txt` and `objects.txt` in that
directory record the remaining link dependencies and exact compiled set;
`build/kernel-objects.log` records the build. No unresolved calls are replaced
with success-returning stubs. The source overlay lives at `build/sys` and uses
symlinks to pristine release sources plus the new architecture directory.

`make kernel` links these objects into `build/kernel/BRINGUP/bsd`, resolving
all symbols through the architecture linker script. Its physical entry is
0x200000; text, read-only data, and writable data have separate ELF load
segments at their linked high virtual addresses. Entry establishes temporary
page tables, the proc0 stack and CPU pointer, exception/refill vectors, and
then replaces the initial RWX image mapping with the permanent pmap's text
RX, read-only R, and data RW mappings. `make check-kernel-entry` verifies the
ELF layout and executes this linked kernel in QEMU with 256, 512, and 1024 MiB
of RAM. It requires correct RAM totals, CPU attachment, and the root-device
prompt without panic or allocator-boundary warnings. Logs are
`build/kernel-entry-{256,512,1024}M.log`. Firmware boot and userland remain
unfinished. The entry mapping currently limits the loaded image and table
arena to the first 32 MiB, enforced by a linker assertion.
The entry leaf tables and EFI loader segment bounds have been expanded
together to make room for an installer ramdisk. `make check-large-kernel`
and `make check-large-kernel-efi` link a kernel with 16 MiB of extra data;
the tested image ends physically at `0x14db000`, above the former 8 MiB
limit. Both direct and EFI/FFS2 boot pass crypto and clean-poweroff checks
(`build/entry-large-{direct,efi}-validation.log`); EFI additionally verifies
entropy handoff, automatic root selection, and fsck. The ordinary-sized
kernel also passes (`build/entry32-small-validation.log`). These are
cross-built test kernels and loader. An embedded installer filesystem and
the complete installer remain to be implemented and validated.

`make check-ramdisk` now builds a separate `RAMDISK` configuration with the
release `rd` driver, an 8 MiB embedded FFS root, and generated fixed-root
configuration for `rd0a`. Host kernel tools accept `--config RAMDISK` and
keep objects and version metadata separate from `BRINGUP`. The unmodified
release `rdsetroot` is built against the host libelf/libbsd with the existing
Linux compatibility header and ELF section-name definitions. Embedding is
checked by extracting and comparing the complete filesystem image.
The guest boots with no block disk attached, selects `rd0a` without root
prompts, runs release init and shell checks, remounts the ramdisk writable,
and writes and reads a file before clean poweroff. Evidence is in
`build/ramdisk-{image-validation,validation}.log`; the normal disk-backed
init regression also passes in `build/ramdisk-normal-regress-validation.log`.
This embedded userland is a small cross-built fixture, not the install/upgrade
program or release installation media. `make check-ramdisk-efi` also passes:
the loader reads `bsd.elf` (including the embedded filesystem) from a
read-only ESP, supplies entropy, and boots automatically on `rd0a`. The
same init/shell and ramdisk write/read checks pass without a separate root
disk (`build/ramdisk-efi-validation.log`). This uses the cross-built loader
and RAMDISK kernel. Native RAMDISK builds and actual installer operation
remain unverified.



RAM discovery uses QEMU virt's FDT at physical 0x100000 and the release's FDT
parser. It validates page-aligned, nonoverlapping RAM ranges and excludes low
boot memory through the kernel/table arena, the FDT reservation map, and
`/reserved-memory` ranges before calling `uvm_page_physload`. The high RAM
range is discovered from the tree, preserving the platform's MMIO hole.
This is the direct-ELF, no-initrd boot path; EFI memory-map handoff and initrd
support remain unfinished. Reservation handling needs additional fixtures;
the RAM-size tests use QEMU's generated trees.

The main bus now discovers the FDT's generic ECAM host. Its attachment maps
configuration space, checks the bus range and coherent-DMA property, builds
I/O and memory allocation extents from the FDT windows, and runs the
release's MI PCI enumeration. Both low and high memory windows are accepted;
all gaps remain reserved. Firmware-assigned 64-bit BARs above 4 GiB can now
be retained and mapped. A small, baseline-tracked `pci_map.c` adaptation
uses the architecture's `PCI_MEM64_END` limit to prefer high MMIO for new
64-bit BARs, falling back to low space when no high window is available.
32-bit BARs remain below 4 GiB. Bounds use unsigned-long arithmetic, and
requests larger than their allocation interval are rejected. The host
extent ends at the 48-bit physical aperture, avoiding unsigned wraparound
when searching a reserved tail. `make check-pci` records QMP addresses in
`build/pci-addresses.json` and checks alignment, nonoverlap, and assignment
of both devices' modern BARs. `make check-pci-high` enables QEMU's optional
high MMIO window and seeds both modern virtio BARs at `0x700000000000` and
`0x700000004000` through ECAM before CPU execution. It verifies the kernel
preserves these assignments and completes disk reads, recording separate
`build/pci-high-*` evidence. This fixture uses QEMU 11's la464 address layout;
`make check-pci-high-alloc` leaves the BARs unassigned and verifies the
kernel allocates them at the same high addresses. EFI firmware assignments
and devices behind PCI bridges remain untested. The layout follows
[QEMU 11.0.1 virt_set_highmmio](https://github.com/qemu/qemu/blob/v11.0.1/hw/loongarch/virt.c).
The pre-fix native kernel panics on this fixture because the high BAR lies
outside its memory extent; the updated kernel passes both high and low
address fixtures. High-MMIO FFS crypto boot and 256 KiB bidirectional TCP
checks also pass with MSI-X (`build/pci-high-{crypto,network}-validation.log`).
The `--require-high-bars` option to `check-user.py` enables the window,
records QMP PCI state before the fixture command, and requires mapped
64-bit BARs above 4 GiB. These results use the cross-built kernel; native
rebuild validation is separate.
The unmodified release `ppb` driver is enabled for PCI bridges. ECAM tags
explicitly carry no Open Firmware node handle, so bridge bus numbers come
from the host's bus extent. `make check-pci-bridge` puts the disk behind a
QEMU PCIe root port, verifies bus 1 enumeration, checks the BAR against the
bridge forwarding window, and requires disk reads through PCH IRQ 17.
`check-user.py --disk-bridge` also passes FFS crypto boot with MSI-X and FFS
boot with INTx while the root-bus NIC exchanges a 256 KiB TCP payload
(`build/pci-bridge-{crypto,intx}-validation.log`). The bridge's own memory
extent exposed unsigned wraparound in the common extent allocator when a
reserved region ends at `ULONG_MAX`; a baseline-tracked `subr_extent.c`
fix rejects that overflow before searching for free space. Root-bus low
allocation, high allocation, and preassigned high-BAR tests pass with this
fix. `make check-extent` also runs all 20 release extent regression cases
against the adapted allocator in OpenBSD userland (`_EXTENT_TESTING`),
comparing the complete output with upstream `extest.exp`. Additional cases
verify reserved-tail and alignment overflow return `EAGAIN` and leave free
space available for a subsequent valid allocation. The unchanged release
allocator fails the reserved-tail case as expected. All checks pass in
`build/extent-validation.log`; these are cross-built target binaries, not
a native compiler test. `make check-pci-nested` verifies a disk in slot 1 behind a PCIe-to-PCI
bridge below the root port. Both bridges allocate bus numbers and low
memory windows; QMP checks the disk BAR against both forwarding windows,
and completed disk reads require the twice-swizzled PCH IRQ 18. The
single-bridge and root-bus high-allocation tests also pass. Evidence is in
`build/pci-nested-{validation.log,addresses.json,blockstats.json}`. This
nested topology has attachment/read coverage only, not full root boot or
hotplug. Bridge high-memory forwarding also remains unverified. `make check-pci-bridge-efi` also boots a single GPT disk behind the root
port: EFI selects the firmware boot device, the loader reads `/bsd` from
FFS2 and seeds the kernel, and the kernel selects the root by disk UID.
The fsck, static/shared crypto, MSI-X, and clean poweroff checks pass in
`build/pci-bridge-efi-validation.log`. This run used the native-built EFI
loader with the cross-built kernel. `build-efi-gpt-image.py --output-dir`
allows separate fixtures without replacing existing native-build evidence.
The native kernel build currently running predates bridge enablement.

PCI INTx mapping matches the FDT interrupt map using the root-bus
address and MI-swizzled pin, then establishes shared PCH PIC handlers.
MSI/MSI-X are now supported on CPU0. `make check-pci` explicitly disables
virtio MSI-X and requires virtio block at 0:2:0
to attach through PCH IRQ 18 and expose a 16 MiB `sd0` with 512-byte sectors.
The release's virtio, vioblk, SCSI, and sd implementations are compiled without
changes. The port adopts the release's RISC-V disklabel routines for the same
MBR/GPT partition convention. QMP block statistics verify completed backing
file reads and no failed reads or writes before root selection (currently two
reads, 1,024 bytes). The network function at 0:3:0 has no matching child driver
yet. Tests use a temporary empty disk and an unconnected network frontend.
Logs are `build/pci-enumeration.log` and `build/pci-blockstats.json`. Root
mounting is tested separately below; write/readback, sustained I/O, and
networking remain untested.

`make host-makefs` builds the release's FFS image writer on Linux using a
build-directory copy and a host-only compatibility header. It does not change
upstream sources. This initial host build excludes CD9660/MSDOS and disktab
lookup, writes zero BSD file flags/generation values from Linux stat metadata,
and uses the host seeded PRNG for the deterministic seed option. Its pledge
and unveil shims provide no sandbox. This product includes software developed
for the NetBSD Project by Wasabi Systems, Inc.

`make root-image` creates a 32 MiB FFS fixture containing `/etc/port-status`
and an OpenBSD disklabel. It supplies the nonzero geometry required by `sd`
and recomputes the label checksum; the release's rdroot mode otherwise leaves
the sectors-per-track field zero. `make check-root` uses a disposable copy,
selects `sd0a`, and requires init lookup followed by exactly the expected
`panic: no init`. This proves progress through mounting and root lookup, not
a working userland or a successful complete boot. The fixture has neither
`/dev/console` nor an init executable. The serial log is `build/root-mount.log`.

The main bus also discovers and initializes QEMU's PCH PIC and EIOINTC.
The controller code supports 32 level-high inputs routed to CPU0 HWI1,
with up to four shared handlers per input. The shared CPU input is masked
at IPL_BIO; callbacks run at their requested IPL (BIO through HIGH), so
higher-priority external sources may be conservatively delayed. Per-source
IPL masking, edge-triggered PIC sources, and SMP routing remain unfinished.
EIOINTC vectors 32–255 now serve PCI MSI/MSI-X messages; these are acknowledged
before their callbacks so subsequent messages can remain pending. PCI INTx mapping is connected to this controller.
The component probe generates real UART loopback interrupts through both
controllers, checks deferred delivery at IPL_BIO, shared callback IPLs,
continued delivery after removing one sharer, and masking after removing
the last handler. The kernel initializes the controllers before PCI scanning;
the MI serial driver is also attached. Interactive release-shell tty I/O and
virtio TCP transmit/receive now run through the integrated kernel. Discovery
reads may use the driver's polling path; broader interrupt stress remains pending.
Root-mount testing exposed a stale interrupt after polling: an unclaimed
callback must not permanently disable its source. The controller now preserves
the enabled line, and the UART test covers a consumed but unclaimed event
followed by successful delivery of another event.

The architecture supplies read-only `machdep.cpucfg0` through
`machdep.cpucfg6` sysctl nodes; their MI sysctl integration is compile-checked
only. Kernel identity strings come from the release's `newvers.sh`, with
host user discovery adapted from `logname` to `id -un` for non-login build
sessions. Sysctl execution and full device enumeration remain untested.

`boot` now follows the release's shutdown sequence: filesystem sync, clock
update, interface shutdown, VM shutdown, device powerdown, and halt or reset.
Crash dumps are explicitly unimplemented. The native ABI fixture now exercises
the normal poweroff path through a userspace reboot syscall; reset remains
covered only by the platform probe. The terminal helpers use the QEMU virt GED byte
registers at fixed platform addresses, requiring mapped kernel mode. Other
machines will require firmware discovery and platform selection.
`make check-platform` executes those production helpers in separate QEMU
probes and requires QMP guest-originated `guest-reset` and `guest-shutdown`
events plus successful VM exit. Reset uses QEMU's `-no-reboot` option to
observe the reset request; it does not test a second kernel boot. Logs are
`build/platform-reset.log` and `build/platform-powerdown.log`.

The architecture now supplies `vmapbuf`/`vunmapbuf` for pinned user buffers
used by raw device I/O, adapted from the release's RISC-V implementation.
They preserve the original buffer address and offset, establish kernel page
mappings, and remove those mappings before freeing the virtual range. A failed
translation of a pinned page is fatal. Release fsck now reads the raw sd device
in the running kernel; broader raw-I/O and failure-path coverage remains pending.

`cpu_startup` now supplies the post-UVM initialization path: it validates the
bootstrap handoff, establishes proc0's saved frame, allocates a wired message
buffer, creates exec/physio submaps, and initializes the buffer cache. Bootstrap
must supply proc0's backing pages and the physical-page count before `main` runs.
This routine now executes with the live UVM allocator in QEMU. Message
buffer recovery across reboots is not implemented. The uniform user address
range needs no MMU-hole reservation; the exec teardown hook leaves PGDL active
because UVM can reuse the current pmap without reactivation.

Block/character switch tables and memory-special-file operations are adapted
from the release's RISC-V port, retaining its major-number layout. Absent drivers
retain the standard unavailable-device entries; the firmware-interface slot is
reserved. `/dev/mem` validates physical bounds and uses device attributes outside
registered RAM, while startup reserves its serialized temporary mapping window.
The BRINGUP object builder now includes the release's `swapgeneric.c` for generic
root/swap state. `diskconf` calls MI root selection with an interactive fallback
until firmware boot-device hints exist. Root selection now reaches its prompt;
storage and an FFS root fixture now work, but memory-device I/O remains untested.
Crash-dump placement is also unfinished.

BRINGUP now includes loopback, virtual Ethernet, and EtherIP, enabling the
release's Ethernet/ARP and media-interface code. The architecture selects the
portable `in_cksum` and `in4_cksum` implementations directly from the release.
QEMU compares both against an independent byte-wise reference over fragmented
mbuf chains, covering odd lengths, unaligned data, zero-length intermediate
mbufs, skipped prefixes, and IPv4 pseudo-headers. Only the probe redirects the
checksum routines' insufficient-data diagnostic to a fatal test guard. No network
interface has attached or exchanged traffic in a running OpenBSD kernel yet.

The UP CPU idle path rechecks runnable/reschedule/soft-interrupt state with
interrupts disabled, then enables interrupts and executes `IDLE`. Interrupt
dispatch recognizes the instruction boundary before `IDLE` and redirects return
past it, preventing a handled interrupt from leaving the CPU asleep with work
pending. This follows the
[architectural wait instruction](https://loongson.github.io/LoongArch-Documentation/LoongArch-Vol1-EN.html#_idle)
and addresses the enable-before-wait race also handled in
[Linux's LoongArch entry code](https://github.com/torvalds/linux/blob/master/arch/loongarch/kernel/genex.S).
QEMU tests queued-work bypass, a future one-shot timer wakeup, and a timer forced
pending before interrupt enable. SMP wakeup/IPI coordination remains unsupported.

`pmap_bootstrap` now constructs and installs a kernel root from explicit,
page-aligned physical image bounds and a caller-owned RAM arena. It maps text
RX, read-only data R, and data/BSS RW at `KERNBASE`, reserves table coverage for
the next 16 MiB of kernel virtual allocations, and returns the end of consumed
physical table memory. The caller must exclude that memory from UVM's free
pages. `pmap_virtual_space` exposes the remaining virtual range. QEMU tests this
routine with a separate three-page image, including actual execution, read/write
permissions, mapping accounting, and untouched arena space beyond the returned
boundary. Firmware RAM discovery, the real kernel entry/link layout, and UVM
physical-memory registration are not yet connected to this path.

The bus-space interface is adapted from the release's RISC-V implementation,
with LoongArch `DBAR 0` ordering. MMIO handles use the strongly ordered DMW2
window; explicitly cacheable mappings use DMW1. Machine startup must configure
both windows before using this interface. Mapping and subregion arithmetic are
bounded to the physical window, and user mmap results retain the device memory
attribute. Raw transfers accept unaligned byte buffers; raw-region counts and
overlapping copies are covered by tests. QEMU verifies 1/2/4/8-byte RAM accesses,
raw and region transfers, copy overlap, translated bus bases, invalid ranges,
and actual UART scratch-register accesses through the uncached window. This
does not attach a tty driver.

An early QEMU virt console now supplies `consinit` and `cn_tab` through OpenBSD's
`consdev` interface. It establishes the uncached MMIO window, initializes the
16550 for 115200 baud/8N1 with interrupts disabled, and provides polled transmit
and receive. QEMU verifies repeated initialization, actual transmit output,
UART loopback receive, and preservation of the CPU interrupt-enable state.
This early console has `NODEV`. The FDT-discovered `com` mainbus attachment
now replaces it through `comcnattach`, attaches the release's unmodified
16550A driver with its 16-byte FIFO, and establishes PCH interrupt handlers.
`com0` becomes the console with a real tty device number; the other three
QEMU UARTs attach as `com1` through `com3`. The QEMU-specific attachment uses
the emulator's actual 1.8432 MHz UART clock rather than its inconsistent
100 MHz FDT property. Root tests require console handoff and exercise polled
input/output through the MI console callbacks. Userland tty open/read/write
and interrupt-driven line discipline processing remain untested. Console
selection still uses QEMU virt's first UART; generic firmware selection is
unfinished.

The configured `mainbus0` and `cpu0` now have attachment implementations.
`cpu_configure` initializes software interrupts and DMA bookkeeping, requires a
root-bus attachment, then lowers IPL and enables interrupts. The root attaches
the already-running primary CPU, whose model string records its CPUCFG processor
identifier. The primary `cpu_info` starts at high IPL and points at proc0 and the
kernel pmap; entry code must still establish its current PCB and kernel `tp`.
These autoconfiguration paths compile and link into the relocatable core but
have not run. Firmware-driven enumeration, interrupt-controller/PCI attachment,
boot-device matching, and secondary-CPU startup remain unfinished.

The DMA implementation now compiles against UVM, adapted from the release's
RISC-V code for the coherent QEMU virt bus. It includes map and memory allocation,
linear/mbuf/uio/raw loading, segment limits and boundaries, and low-address bounce
buffers. Raw physical segments use the common buffer loader; bounce-copy sources
use permanent physical aliases rather than depending on the current process.
A default 32-bit physical constraint reserves reachable memory for devices that
have not advertised 64-bit DMA. Noncoherent tags are explicitly unsupported.
QEMU tests the production synchronization routine with partial ranges spanning
two fixture segments, both copy directions, mixed direct/bounced segments, and
operations that require ordering without copies. Allocation, segment construction,
device integration, and actual device DMA remain runtime-unverified. Startup
must call `bus_dma_init` after UVM has registered physical memory.

Managed mapping insertion/removal now compiles against UVM: `pmap_enter`
allocates user table paths without sleeping, tracks physical-to-virtual reverse
mappings, updates resident/wired counts, and reports allocation failure through
`PMAP_CANFAIL`. `pmap_remove` skips absent directory spans. Kernel mapping
replacement/removal also detaches reverse mappings when present. These operations
are UP-only and runtime-unverified. The freestanding probe has no UVM allocator;
its managed-removal test guards panic if reached. Reference/modify fault
fixup, clearing/querying page access state, range/page protection, and unwiring
also compile against UVM. Fault fixup checks software permissions before setting
hardware valid/dirty bits; clearing access state invalidates every tracked alias.
Protection changes only revoke permissions. A QEMU fixture now exercises the
production protection code using two manually registered PV aliases of one test
page. Eight hardware faults repair reference/modify state, and three forbidden
accesses fail after permission revocation. The test also checks alias invalidation,
idempotent clearing/unwiring, and that protection changes cannot grant access.
The fixture supplies physical-page lookup only for its registered page; it does
not test UVM allocation, insertion, or removal. Full VM integration remains
unfinished.
Software PTE fields encode allowed access and managed ownership and are stripped
before TLB CSR writes.

`pmap_proc_iflush` now performs local instruction synchronization with `DBAR 0`
and `IBAR 0`, following the
[LoongArch instruction-barrier specification](https://loongson.github.io/LoongArch-Documentation/LoongArch-Vol1-EN.html#_ibar).
Pmap insertion, fault repair, and activation already include an instruction
barrier in their TLB synchronization. The new QEMU test modifies previously
executed PLV3 code through its kernel alias, synchronizes it, and executes both
the replacement and restored code without changing mappings or address spaces.
TCG coverage does not establish physical-hardware cache behavior. SMP requires
remote synchronization and remains explicitly unsupported. `sysarch` operation
`LOONGARCH_SYNC_ICACHE` (0) accepts a user range or NULL for a full synchronization;
its copyin, range-validation, and pledge paths are compile-checked only.

The production trap dispatcher now compiles with OpenBSD's MI paths for
syscalls, page faults, signals, user return, profiling/preemption ASTs, and
scalar FP-disabled traps. Kernel copy recovery follows attempted VM resolution;
copy recovery is disabled while UVM itself handles the fault. Reschedule requests
set the CPU flag and process AST flag. The integrated kernel now runs this
dispatcher for native userspace and release init/shell. The component probe's
separate dispatcher remains confined to tests.

Signal delivery and return now compile against the release's MI interfaces.
`sendsig` builds a bounded, aligned user frame on the regular or alternate stack;
`sys_sigreturn` checks the trampoline PC and signal cookie, consumes the cookie,
restores validated scalar state, and excludes unmaskable signals from the restored
mask. A relocation-free trampoline uses the port's t0 syscall ABI. The context
helpers have QEMU coverage for integer/FP restoration, invalid-state rejection
without partial updates, and discarding FP state created by a handler when the
interrupted context had none. The native libc fixture also exercises signal
delivery, sigsuspend and sigreturn; the release shell exercises a signal trap.
Comprehensive signal and alternate-stack regression coverage remains pending.
Exception return and the fork trampoline now share a PLV3 return hook for
MI user return and AST handling. It leaves interrupts disabled after checking
pending work. The probe observes assembly routing through its own test hook;
the integrated kernel also executes the real MI user-return path.

`make check` builds a freestanding `loongarch64-unknown-openbsd` ELF using
host LLVM and runs a bounded QEMU smoke test. The serial transcript is saved
to `build/boot-probe.log`. The probe deliberately remains idle after testing,
so the harness stops QEMU after ten seconds.

Verified on the development host:

- OpenBSD ELF OSABI on compiler-produced objects and LoongArch ELF machine type.
- QEMU direct ELF loading at physical address 0x200000.
- Stack setup, BSS initialization, C execution and a RAM write/read.
- Polling output through the emulated 16550 UART at 0x1fe001e0.
- A synchronous `syscall` exception at PLV0 and return using `ertn`.
- Delivery, acknowledgement and return of a one-shot CPU timer interrupt.
- Cross-compilation and QEMU execution of the release's unmodified `strlen`,
  `strcmp`, `strlcpy` and `memcmp`, using the initial LoongArch machine headers
  and OpenBSD system headers, without Linux target headers or libraries.
- LP64 type sizes, binary128 long double, endian conversions, and the integer
  saved-context layout.
- Kernel `setjmp`/`longjmp` restoration of ra/sp/fp/s0-s8 after register clobbers
  and a stack-pointer change. This is not the libc jump-buffer ABI.
- A common exception entry/return path with a 288-byte integer trap frame,
  preservation of all general registers, and nested synchronous exceptions.
- PLV3 trap entry on a separate kernel stack, return to PLV3, rejection of a
  privileged CSR instruction, and a controlled return to PLV0. A probe-only
  observer verifies that user returns enter the shared return hook while
  kernel returns bypass it; this does not test the MI AST implementation.
- OpenBSD's common atomic API for 32-bit, 64-bit and pointer operations,
  including failed/successful CAS, exchange, wraparound addition and bit updates.
  The generated object has no unresolved atomic runtime helpers. Barriers use
  conservative `dbar 0`; concurrency and device-ordering stress remain to do.
- Process integer-register read/write and PC changes, using the release's
  actual process and user structures. Tests check rejection of misaligned and
  out-of-range PCs, the zero register, and preservation of kernel privilege state.
- `copyin`, `copyout`, `copyin32`, `copyinstr`, `copyoutstr`, and `kcopy`, including
  user-range overflow checks, zero lengths, alignment, string truncation and
  byte counts. Tests also exercise seven real ADEM exceptions in QEMU and
  verify `EFAULT` recovery and restoration of a pre-existing PCB fault handler.
  Assembly offsets and the user address limit are generated by the target
  compiler using OpenBSD's `genassym.sh`, not inferred from the Linux host ABI.

- Four-level, 4 KiB TLB refill with paired leaf entries, ASID isolation, global
  translations, local page/ASID/full invalidation, and read/write/execute
  permissions. Missing roots and intermediate directories become recoverable
  page faults. The MMU tests verify ten data faults and one execute-protection
  fault, including faults from the kernel mapping API checks.
- Software pmap lookup using the same four-level tables as TLB refill. Checks
  cover user/kernel address ranges, cached direct-map translation, page offsets,
  absent roots/directories/leaves, optional output, and physical page zero.
  Software presence is independent of hardware validity; the refill handler
  strips software bits before writing TLB entry CSRs. The public `pmap_extract`
  takes the pmap mutex, but the probe tests the internal lookup on privately
  owned tables; mutex/concurrent mutation behavior is not runtime-tested.
- The actual `pmap_kenter_pa`, `pmap_kremove`, and `pmap_update` routines on
  preallocated kernel tables: mapping after a cached miss, replacement, write
  protection, sibling preservation, repeated removal, and resident/wired counts.
  Kernel leaves retain paired global bits, including absent siblings. Updates
  conservatively flush the local TLB, including old non-global invalid entries.
  Protection/cache flags are also checked for a device mapping with no access.
  These mutation routines currently support one CPU only; SMP compilation fails
  explicitly until remote shootdowns and mutation locking are implemented.
- Kernel page-table growth with allocation failure partway through a directory
  path, reuse on retry, leaf-table boundary crossing, and mapping/refill through
  a newly allocated table. The probe uses a bounded page-pool allocator. The
  production `pmap_growkernel` wrapper is compile-checked against UVM's early
  physical-page allocator and normal nonblocking allocator; those UVM paths
  are not yet exercised at runtime. Kernel table pages remain allocated for
  the kernel lifetime. Bootstrap must install the root and cached RAM window
  before calling the growth routine.
- `pmap_activate`/`pmap_deactivate` with real OpenBSD process/vmspace structures:
  translated PLV3 code reads distinct physical pages at the same user VA across
  repeated switches. A non-running child's activation leaves PGDL unchanged.
  User access to a kernel-only mapping faults; deactivation clears PGDL and
  causes user instruction fetch to fault. PGDH remains the shared kernel root.
  The initial UP switching policy reuses ASID zero with a full local flush;
  ASID allocation/reuse optimization and SMP lifetime tracking remain unfinished.
  `cpu_switchto` now invokes `pmap_switch` when selecting a process.
- Scalar/LSX/LASX save/restore for all 32 registers, eight condition flags,
  and FCSR, with first-use zero initialization and per-CPU ownership transfer.
  Tests use distinct bit patterns, overwrite live hardware state before a
  transfer, and check debugger reads/writes and reserved-bit rejection. These
  context probes run at PLV0; the separate user-mode vector fixture checks
  first use, signals, fork, and scheduling. SMP ownership remains unimplemented.
  LBT remains disabled.
- `cpu_switchto` across two kernel stacks, including fresh stack entry,
  repeated continuations, stack-local preservation, and discarding the old
  stack. The test checks current process/PCB/CPU fields, SONPROC status, page
  root selection, and eager saving/disabling of outgoing FP state. The assembly
  switchframe holds ra/fp/s0-s8 and uses a target-generated PCB stack offset.
  This exercises the switch mechanism; the MI scheduler, fork trampoline,
  process creation/exit, and interrupt-driven scheduling are not running yet.
- `cpu_fork` constructs an aligned child trapframe/switchframe within USPACE,
  materializes live parent FP state before copying, supports optional user
  stack/TLS overrides, and clears inherited fault-recovery state. Tests verify
  parent preservation, child privilege state, callback/argument setup, and
  `cpu_exit` relinquishing live FP ownership. The real `proc_trampoline` calls
  OpenBSD's `proc_trampoline_mi`, invokes the callback, and returns through the
  exception return path. That trampoline is compile/link checked only: the
  freestanding probe cannot run the MI scheduler and has a panic-only test
  guard if the trampoline is accidentally entered. A real fork syscall and
  end-to-end child return remain unimplemented/unverified.
- Exec register setup via `setregs`: clears the old trapframe, sets the entry
  PC and aligned stack, starts in PLV3 with interrupts enabled and TLS unset,
  drops old FP ownership, and zeros the saved FP state. Tests check the entire
  resulting frame, preservation of kernel PCB pointers, and first-use FP state
  after exec. The initial startup convention places argc/argv/envp on the
  stack. Static libc startup and TLS pass `check-csu`; initial shared-library
  execution and TLS pass `check-dynamic`. Static `execve` also passes the
  release-shell integration test. Complete dynamic ABI coverage remains pending.
- Syscall result handling for success, errno, `ERESTART`, and `EJUSTRETURN`,
  checking the entire resulting trapframe in QEMU. The initial LoongArch syscall
  convention uses t0 for the syscall number/error flag, a0..a7 for arguments,
  and a0/a1 for results. The kernel dispatcher advances ERA, validates the full
  syscall number, and uses the real MI syscall and return hooks. `child_return`
  also uses the MI child-return hook. Those MI paths are compile/link checked;
  the probe tests only the shared result helper, not actual syscalls. Trap
  dispatch, syscall pinning's signal-trampoline symbols, libc stubs, and complete
  end-to-end syscall behavior remain unfinished.
- `splraise`, `spllower`, `splx`, and software-interrupt posting/delivery. QEMU
  checks CPU ECFG masks for configured interrupt priorities, non-lowering raises,
  interrupt-enable preservation, pending-request coalescing, descending software
  priority, and self-reposting without same-level recursion. The probe uses a
  recording dispatcher; actual MI queue callbacks remain untested. Local CPU
  input masks are implemented, but external interrupt-controller source masking,
  device attachment, and SMP interrupt routing are not.
- CPU interrupt dispatch using a real QEMU one-shot timer. The test leaves the
  timer pending at IPL_HIGH, lowers IPL, and verifies one callback, handler IPL,
  nested-interrupt enable state, source masking, acknowledgement, restored depth,
  and detachment. The probe routes this interrupt through the production CPU
  dispatcher with a test timer callback; the production trap/clock drivers are
  not running. Multiple simultaneous sources and higher-priority nesting have
  not yet been exercised. Registration currently supports one CPU and a single
  demultiplexing callback per CPU input.
- Stable-timer frequency discovery from CPUCFG, timer-width discovery from
  PRCFG1, bounded nanosecond-to-tick conversion, minimum/maximum deadlines,
  and `delay(100)` meeting its minimum duration. The CPU interrupt test now uses
  the production relative-deadline programming routine. `cpu_initclocks` and
  `cpu_startclock` register a timecounter and connect the timer to MI clockintr;
  those MI hooks are compile/link checked only. There is no running hardclock,
  statclock, scheduler timing test, or wall-clock/RTC support yet.
- Page-table reclamation on an inactive, empty tree: QEMU checks unique
  releases, root-last ordering, and clearing the retired root. Released test
  pages are overwritten immediately to expose traversal after release. The
  production pmap lifecycle now supplies pool initialization, create/reference/
  destroy, physical table allocation through UVM, active-root detachment, and
  TLB invalidation before freeing. Those allocator/reference-count paths are
  compile/link checked only; live mappings must be removed before destruction,
  and SMP lifetime tracking is not implemented.
- UVM's `pmap_copy_page` and `pmap_zero_page` through the coherent PLV0 RAM
  direct window, checking all 4096 bytes and preservation of the source page.

These checks do not validate OpenBSD syscall dispatch, full UVM integration,
scheduling, an OpenBSD clock driver, or full kernel exception handling.
The original PLV3 exception test runs in direct-address mode. Separate mapped
PLV3 tests check root switching and kernel page protection, but do not establish
complete process isolation or VM fault handling. `bootstrap/trap-check.c` supplies a test dispatcher, not OpenBSD
process semantics. The reusable entry code is in
`port/sys/arch/loongarch64/loongarch64/exception.S` and requires KSAVE0 to be
zero in kernel context or hold the kernel stack top in user context; KSAVE1
holds the kernel CPU thread pointer. Boot and context switching must maintain
those invariants. The refill handler additionally reserves KSAVE2/KSAVE3
and TLBRSAVE, requires at least four SAVE registers, and walks physically
resident tables containing raw physical directory pointers. Huge pages and
remote TLB shootdowns are not implemented. FP/vector ownership helpers are connected to `cpu_switchto`, `cpu_fork`,
`cpu_exit`, and the production trap dispatcher.
Kernel C compilation disables implicit floating-point/vector
instructions and automatic vectorization.
The copy-fault tests temporarily enable mapped mode with a low-address direct
window and access a noncanonical address outside it. They exercise address
fault recovery. Separate MMU tests exercise TLB refill and page permissions;
neither test implements demand paging. The production
OpenBSD trap dispatcher attempts VM fault resolution before invoking
`loongarch_copyfault`; that full fault-handling path remains untested.
The signal context, TLS interface, and virtual address layout remain provisional.
Scalar/vector register layouts are tested by context round trips and the
user-mode vector fixture; complete ABI regression coverage remains unfinished.
The VM layout uses 4 KiB pages, four page-table levels, a
47-bit user address range, a 32 GiB mapped kernel region, and separate PLV0
direct windows for cached RAM and uncached MMIO. The probe exercises a high
kernel mapping, cached RAM window, two translated user address spaces, and
uncached UART MMIO. GPROF deliberately fails compilation until its
architecture entry code is implemented.
Host LLD currently emits System V OSABI on the final executable despite the
OpenBSD input object OSABI. The smoke test accepts this for QEMU direct boot;
OpenBSD executable identification and linker integration remain unresolved.

## Work remaining

The bring-up entries elsewhere in this README are historical. The current
release evidence is maintained in [release-8.0.md](../docs/release-8.0.md).
Native world/kernel/installer builds, SMP, Xenocara software rendering and
fresh-install/same-version-upgrade acceptance have completed. Remaining work:

1. Preserve release provenance and build recovery inputs while removing
   superseded artifacts. The compiler/base refresh passed paging acceptance
   and is now promoted into the canonical local release tree.
2. Retain architecture regression gates when changing code. Kernel profiling,
   compiler and assembly return-check support and the documented debugger tests
   have passed; the compiler/base refresh is now in the promoted release.
   Broader fault, signal, FPU/vector, process-isolation, debugger and VM stress
   remain useful qualification beyond the completed acceptance suite.
3. Broaden installed-service and sustained-I/O qualification, including CARP
   failover and crash dumps on additional storage controllers. A successful
   build or focused test does not establish exhaustive behavior.
4. Extend validation beyond the defined QEMU device matrix: physical Ethernet,
   Wi-Fi, USB and graphics, platform firmware/interrupt topology, high-address
   DMA and error recovery. Preserve documented driver exclusions and distinguish
   compilation from virtual and physical validation. Accelerated physical GPUs
   have not been validated.
5. Keep source-to-release adaptations maintainable across upstream refreshes.
   Verify each release's signed sources and overlay drift, rebuild and repeat
   acceptance. The tested same-version upgrade does not establish an 8.1 upgrade.
6. Prepare signing and public upstream-style distribution after OS readiness.
   Third-party packages and pkg_add delivery remain deferred as requested;
   they need separate builds and ABI/client validation.

The release includes LLVM LoongArch sources. Port overlays now add native
backend selection, source lists, TableGen rules, and LoongArch in the cross-build
LP64 list. The native compiler subtree build and C/C++ runtime smoke tests
now pass under KVM (see the native compiler validation below).

## Device acceptance matrix

“Full driver support” must be verified against explicit QEMU devices. No
unlisted device or physical LoongArch machine is claimed supported.

| Component | Current evidence | Required acceptance |
| --- | --- | --- |
| 16550 serial | MI com0 console handoff and input/output, four UART attachments, controller loopback IRQ probe | Userland tty I/O and driver IRQ processing |
| CPU timer | Deadline programming, delayed delivery, counter frequency and delay checks | hardclock/statclock, timekeeping |
| CPU interrupt / EIOINTC / PCH PIC | Timer, shared INTx and MSI/MSI-X delivery to CPU0 | Per-source IPL, message-vector stress, SMP IPIs |
| Firmware / FDT / ACPI / fw_cfg | QEMU direct ELF entry only | Memory map, devices, UEFI boot |
| PCIe host bridge | Enumeration, low/high BAR allocation and device I/O, INTx/MSI/MSI-X | High BARs behind bridges, vector exhaustion/reuse and SMP |
| virtio block | Release utilities write FFS, persistent contents verified after second boot, clean fsck | Sustained read/write, crash recovery, wider device coverage |
| virtio SCSI | Release vioscsi driver, MSI-X, root boot, FFS writes and reboot persistence with clean fsck | Sustained load, concurrent multi-disk I/O, hotplug and error recovery |
| virtio network | DHCP address/default route/resolver configuration, IPv4/IPv6 ping and TCP, verified 256 KiB each direction | Lease renewal, DNS lookups, services, offloads, sustained traffic |
| Intel e1000 network | Release em driver, PCH INTx, DHCP address/default route/resolver configuration, IPv4/IPv6 ping and verified 256 KiB TCP each direction | Lease renewal, DNS lookups, offloads, sustained traffic and error recovery |
| Intel e1000e network | Release em driver, MSI, DHCP address/default route/resolver configuration, IPv4/IPv6 ping and verified 256 KiB TCP each direction | Lease renewal, DNS lookups, offloads, sustained traffic and error recovery |
| virtio entropy | Repeated 16-byte transfers and guest completion rearm | Longer runtime and backend failure coverage |
| virtio balloon | 512 → 256 → 384 → 512 MiB, live-data integrity and returned-page allocation | Repeated pressure cycles, OOM and migration |
| AHCI | QEMU ich9-ahci root disk, FFS writes and reboot persistence, clean fsck | Sustained load, error recovery |
| NVMe | QEMU NVMe 1.4 root disk, FFS writes and reboot persistence, clean fsck | Sustained load, error recovery |
| USB xHCI / mass storage | USB 2 and USB 3 root boot, persistent FFS writes and clean fsck | Storage hotplug and error recovery |
| USB EHCI / OHCI | Native GENERIC and RAMDISK builds; QEMU USB-root boot, PCH INTx, persistent FFS writes and clean fsck through each controller | Firmware boot from USB, high-memory DMA, hotplug and error recovery |
| USB UHCI | Native GENERIC and RAMDISK builds; QEMU USB-root boot through PCI I/O space, PCH INTx, persistent FFS writes and clean fsck at 512 MiB and 8 GiB RAM | Firmware boot from USB, forced high-address DMA, hotplug and error recovery |
| USB keyboard / mouse | wscons input before and after detach/reattach | Unplug with open descriptors, layouts, graphical-console integration |
| RTC / ACPI GED | LS7A boot time and hardware clock writes; GED poweroff after disk sync | RTC alarms, firmware/ACPI integration |
| Display | None | Console framebuffer, then graphics/Xenocara |
| HD Audio | QEMU ich9-intel-hda with hda-output, MSI, direct sndio and sndiod playback; captured two-second stereo signal verified | Recording, physical codecs/controllers, sustained concurrent I/O and release integration |
| SMP | None | Multiple CPUs, scheduler and shootdown stress |

Architecture reference:
[LoongArch Reference Manual, Volume 1](https://loongson.github.io/LoongArch-Documentation/LoongArch-Vol1-EN.html).
Register preservation and LP64 type conventions follow the
[LoongArch ELF ABI](https://loongson.github.io/LoongArch-Documentation/LoongArch-ELF-ABI-EN.html).
The initial `_types.h`, `cdefs.h`, `endian.h`, and `limits.h` are adapted from
OpenBSD 8.0 riscv64 headers with their notices preserved. The kernel label
contains 12 words for LoongArch's ra/sp/fp/s0-s8 instead of RISC-V's 14 words.
QEMU boot and board addresses were checked against its
[v11.0.1 boot code](https://github.com/qemu/qemu/blob/v11.0.1/hw/loongarch/boot.c)
and [board definitions](https://github.com/qemu/qemu/blob/v11.0.1/include/hw/loongarch/virt.h).

The release startup sources retain their original licenses and acknowledgments:
This product includes software developed by Christopher G. Demetriou for the
NetBSD Project. This product includes software developed by Paul Kranenburg.

This product includes software developed by the University of California,
Lawrence Berkeley Laboratory (the adopted IEEE layout header).

`make check-entropy` boots the release init image with QEMU's virtio RNG backed
by host `/dev/urandom`. BRINGUP configures the release viornd driver with flags
0x0100 (30-second requests, versus its default 480 seconds). The test requires
attachment, at least two 16-byte requests and pushes in the QEMU trace, and a
synced guest shutdown. The second request demonstrates that the guest processed
the first completion and rearmed the timer. This verifies transport and driver
progress, not statistical entropy quality. Evidence: `build/entropy-test.log`,
`build/entropy-trace.log`, and `build/entropy-qmp.json`.

The release `uname` utility is included in init images. `make check-init` checks
that `uname -sm` reports `OpenBSD loongarch64` from the guest.

`make check-balloon` uses the release viomb driver and QMP to reduce a 512 MiB
guest to 256 MiB, then restore it through 384 MiB to 512 MiB. Each step requires
`query-balloon` to report the requested size, which depends on guest queue
completion and configuration updates. A native test retains and verifies 64 MiB
of patterned data across the cycle, then faults and checks every page of a new
320 MiB mapping after deflation. The fixture raises its process data limit to
512 MiB for that allocation. Attachment, memory checks, and synced guest shutdown
are required. Evidence is in `build/balloon-test.log` and
`build/balloon-qmp.json`. This is single-CPU coverage, not an OOM or migration test.

`make check-rtc` verifies the QEMU LS7A time-of-year clock through OpenBSD's
time-of-day interface. The board-specific `lsrtc0` attachment maps the fixed
QEMU address because its FDT does not advertise the RTC. Reads validate calendar
fields and retry across register rollover; writes avoid an invalid intermediate
leap-day date when changing year. The test boots at 2028-02-29 12:34:56 UTC,
checks guest time, sets 2030-03-01 01:02:03 UTC, and uses QMP physical register
reads to verify that the emulated hardware received the new date. It requires
normal synced shutdown. Logs: `build/rtc-test.log` and `build/rtc-qmp.json`.
This covers QEMU's clock registers, not physical LS7A timing or RTC alarms.
Use `-rtc clock=host` (QEMU's default): QEMU 11.0.1 calculates LS7A write offsets
against host time even when another read clock is selected. Register behavior
was checked against [QEMU's LS7A model](https://github.com/qemu/qemu/blob/v11.0.1/hw/rtc/ls7a_rtc.c)
and [RTC time conversion](https://github.com/qemu/qemu/blob/v11.0.1/system/rtc.c).
A deliberately distant test date can produce OpenBSD's filesystem/RTC date
mismatch warning; successful guest time and device-register checks are required.

`make check-ahci` repeats the storage audit/write/reboot-read checks with
QEMU `ich9-ahci` and `ide-hd`, using the release AHCI and ATA-to-SCSI drivers.
The root disk attaches as `sd0` through `ahci0`, now using MSI (INTx was validated before MSI support). Each boot must
shut down cleanly; the read phase compares persisted contents and requires a
clean filesystem check. Logs use the `build/ahci-storage-` prefix, and
`build/ahci-written.img` holds the validated writable image. This does not
yet cover hotplug, error injection, or sustained concurrent I/O.

`make check-nvme` runs the same three storage phases with QEMU's NVMe controller
and the release NVMe driver. The namespace attaches as `sd0`, using the driver's
MSI-X interrupt path (INTx was validated before MSI support). Evidence uses `build/nvme-storage-` logs and
`build/nvme-written.img`. The tested namespace has 512-byte sectors; multiple
namespaces, other sector sizes, and error recovery remain unverified.

`make check-usb-storage` boots the same storage fixture through QEMU `qemu-xhci`
and `usb-storage`. The release xHCI, hub, and USB mass-storage drivers attach a
USB 3 device and expose the root as `sd0` using SCSI bulk-only transport. All
three audit/write/reboot-read phases pass, including content comparisons, clean
filesystem checks and synced guest poweroff. Logs use `build/usb-storage-`; the
persisted disk is `build/usb-written.img`. Storage hotplug and transfer-error
recovery remain separate acceptance work. Keyboard/mouse coverage is below.

`make check-hid` attaches QEMU `usb-kbd` and `usb-mouse` to xHCI and enables the
release uhidev/ukbd/ums and wscons keyboard/mouse drivers. Its native program
opens `/dev/wskbd0` and `/dev/wsmouse0`, then requires USB keycode 4 press and
release, relative X motion of 17, and left-button press and release. QMP injects
the input only after both device nodes are open. The guest validates wscons
event types/values and shuts down normally. Evidence is in `build/hid-test.log`
and `build/hid-qmp.json`. The serial console remains the interactive console;
this test does not establish framebuffer or X support or layout coverage.
After the first event round the guest closes both devices, QMP removes them,
and the test waits for guest detach messages before adding replacements. Once
both devices reattach, the guest reopens them and repeats all input checks.
Both QMP deletion events and `HID_HOTPLUG_OK` are required. Unplugging while
descriptors remain open is not yet covered.

`make check-usb2-storage` repeats all three storage phases with xHCI's
SuperSpeed ports disabled (`p3=0`). The test requires the mass-storage device
to report USB revision 2.00 and verifies persisted contents after reboot. Logs
use `build/usb2-storage-`; the saved disk is `build/usb2-written.img`.

`make check-msi` requires the selected interrupt mode in each device's attach
message, then tests AHCI with MSI, NVMe with MSI-X (including persisted writes
and reboot checks), virtio storage forced to INTx, virtio network with per-queue
MSI-X, and xHCI input/hotplug with MSI-X. The port allocates individual EIOINTC
vectors 32–255, routes them to CPU0, and uses the release PCI capability/table
helpers adapted from riscv64. Plain MSI uses one message; grouped multi-message
MSI remains unsupported. Disestablishment masks the MSI-X entry or disables MSI
before releasing its handler/vector. Message routing uses QEMU virt's fixed
PCH MSI doorbell at 0x2ff00000. Larger populations beyond the boundary test below, exhaustion/reuse, PCI
hotplug, per-source IPL masks, and SMP routing still need validation.

`make check-msi-vectors` boots a virtio root disk and 20 independent virtio
entropy devices using per-queue MSI-X. Every entropy device must complete at
least two 16-byte requests, demonstrating interrupt completion and timer rearm
for each device. QEMU's MSI trace must show EIOINTC delivery above vector 63,
exercising multiple enable/pending register banks. The tested allocation delivers
through vector 73. Logs are `build/entropy-many-test.log`,
`build/entropy-many-trace.log`, and `build/entropy-many-qmp.json`. This test does
not exercise all 224 message vectors or allocation exhaustion/reuse.

`make check-utils` stages 18 additional release commands: ls, date, sysctl,
hostname, env, find, sed, head, tail, wc, tee, cut, tr, uniq, basename, dirname,
touch, and readlink. Its guest script checks kernel identity and hostname
updates, UTC epoch/leap-day formatting, a cleared environment, multi-program
pipelines, regular-expression substitution and in-place editing, directory
traversal with exec, symlinks, timestamps, listing, and cleanup on writable FFS.
It requires `UTILS_OK` and synced shutdown. Evidence is in `build/utils-test.log`
and `build/utils-qmp.json`; the interactive fixture is `build/utils-test.img`.
Together with the libkvm consumers, archive tools, make, install, and stat below,
the selected static release program count is 71; this is not a complete base-system build.
`tools/build-base-programs.py` optionally accepts program names to rebuild a
subset; with no arguments it builds the full selected list.

`make check-kvm` builds the nine release-selected libkvm objects, including the
new LoongArch dump decoder, and runs release dmesg, ps, fstat, and vmstat.
The guest checks live process/argv and file-descriptor queries, ELF symbol
lookup, four-level dump page-table translation, cross-page reads, and cached
direct-map reads. Synthetic dump fixtures cover missing mappings, RAM holes,
truncation, and malformed headers. A software-present leaf without the hardware
valid bit is readable; a hardware-valid leaf without software presence is not.
The test requires `KVM_OK`, `KVM_UTILS_OK`, and synced powerdown. Evidence is in
`build/kvm-test.log` and `build/kvm-qmp.json`.

The dump format uses provisional port-local machine ID 162 and CPU header
version 1. This ID has not been allocated upstream. These are synthetic dump
reader tests: kernel crash-dump production and savecore integration remain
unfinished.

`make check-archive` builds unmodified release pax and installs its tar and cpio
hard-link command interfaces. Native QEMU tests round-trip all seven supported
archive formats (ustar, pax, cpio, sv4cpio, sv4crc, tar, bcpio), compare binary
and text contents, and check permissions, symlinks, and hard-link identity.
They also exercise tar/cpio invocation, pass-through copying, a streaming tar
pipeline, extraction of an independently host-generated POSIX archive, and
pax extended headers for a 120-character filename. The fixture requires
`ARCHIVE_OK` and synced powerdown; evidence is in `build/archive-test.log` and
`build/archive-qmp.json`. The program count counts pax once, since tar and cpio
are interfaces to the same executable. The fixture also stages release compress and its gzip, gunzip, gzcat, zcat,
and uncompress hard-link interfaces, linked with all 15 release libz objects.

The archive test additionally requires `COMPRESSION_OK`: it decompresses a
host-created gzip stream, validates concatenated members, rejects CRC corruption
and truncated input, round-trips gzip levels 1/6/9 and LZW, checks in-place
compression/decompression, and creates/extracts a compressed tar archive through
the native helper processes. Compress counts as one program regardless of its
command interfaces. This adds static libz and compression commands; shared libz,
compression helper scripts, and the complete release-set build remain pending.

`make check-native-make` builds the unmodified release make sources for the
OpenBSD guest and stages the release system makefiles. It reuses the portable
hash constants generated during the host make bootstrap, but compiles native
make and its list library against target libc/libutil. Its quoted-header search
must find make's own memory.h before the installed C header of the same name.
The guest test checks LoongArch MACHINE/MACHINE_ARCH/MACHINE_CPU detection,
includes and loop expansion, four-job recipes, prerequisite ordering, recursive
make, no-op rebuilds, timestamp-triggered rebuilds, query/dry-run modes, and
nonzero exit propagation from a failed recipe. Evidence is the
`NATIVE_MAKE_OK` marker and clean shutdown in `build/native-make-test.log` and
`build/native-make-qmp.json`. This is native build-recipe execution; the compiler,
linker, complete SDK, and self-hosted OS build remain unfinished.

The native make fixture also stages release xinstall as `/usr/bin/install` and
release stat. A real make install recipe creates directories and installs files
with numeric ownership, explicit modes, and fsync. Stat checks exact UID/GID,
permissions, timestamps, file size, and unchanged inode/mtime for identical
compare-and-copy installs. Further checks cover timestamp preservation, backup
suffixes, symbolic modes, automatic parent creation, empty files from /dev/null,
and rejection of invalid modes/missing sources without damaging the destination.
The harness requires `INSTALL_OK` as well as `NATIVE_MAKE_OK`. Stripping installed
binaries remains untested until a native strip tool is available.

`make check-compiler-rules` checks the compiler overlays in
`port/gnu/usr.bin/clang` and `port/Makefile.cross`. These replace/add the matching
paths in a writable OpenBSD source tree; the downloaded release stays pristine.
The check evaluates LoongArch backend selection with release make, verifies all
29 backend source entries against the release LLVM CMake definitions, and runs
all ten TableGen generators against the release target descriptions. It also
checks all 14 generated headers (including four register-info companion headers),
repairs a deliberately removed companion header, checks existing
amd64/aarch64/riscv64 selection and the narrowly scoped LP64
cross-build change. Generated tables and the command log are under
`build/compiler-rules`. Validation uses host LLVM TableGen 22.1.8, configurable
with `LLVM_TBLGEN`; it does not prove the compiler executable, C++ runtime,
OpenBSD driver defaults, hardening, or a self-hosted build. Those remain work
for subsequent compiler integration.

`make cross-sdk` assembles a workspace-local static C/C++ bootstrap toolchain at
`build/cross-sdk/bin/loongarch64-openbsd-clang`. It uses host Clang/LLD, staged
OpenBSD headers, release startup objects, and target libc, libm, libutil, libz, compiler-rt,
libc++, libc++abi, and pthread. Header symlinks refer to this workspace; this is not yet a
relocatable SDK. The explicit bootstrap configuration uses LP64D, native TLS,
scalar FP, no relaxation, and static non-PIE linking with the port's linker
script. A host-only linker adapter translates OpenBSD's `-nopie` spelling to
Linux LLD's `-no-pie`. It is not a replacement for native compiler driver,
shared-library or default PIE integration.

`make check-sdk` compiles and links a C program through that driver, without
manually listing startup objects or runtime archives. The object check requires
OpenBSD stack-protector references and native TLS relocations; the QEMU test
checks libc/libm, binary128 arithmetic, constructors, TLS, and architecture
identity, followed by clean shutdown. Logs are `build/cross-sdk/driver.log` and
`build/sdk-test.log`. The static linker script explicitly places legacy
constructor/destructor and Java registration sections before random data so
they cannot inherit its randomization segment. The SDK layout check verifies
that the randomization segment contains only `.openbsd.randomdata`.

For a supported bootstrap C program, after `make cross-sdk`:

```sh
build/cross-sdk/bin/loongarch64-openbsd-clang -O2 hello.c -o hello
```

The resulting ELF runs on the port, not on the Linux host. This setup does not
yet provide a native compiler executable or a complete installed SDK.

The SDK runtime fixture also requires `SSP_OK`. A new exec must receive a
nonzero stack guard different from the parent's. A forked child deliberately
overflows a compiler-protected stack buffer; the release stack-smash handler
must terminate it with SIGABRT even after it installs a handler and blocks that
signal. The parent checks wait status, with child core dumps disabled. This
covers the static executable's stack protection and guard initialization;
shared-library hardening and other mitigation paths still need validation.

`make check-cxx` cross-builds all 25 release-selected libc++abi/libunwind
objects and all 53 libc++ objects into static archives. It also builds the
release pthread sources as a separate 16-object static archive; the existing
shared pthread build remains available. The native C++23 fixture exercises
vector/string sorting, allocation, RTTI/dynamic_cast, caught runtime_error and
out_of_range exceptions, and destructor execution during stack unwinding.
Two std::threads perform 200 concurrent exception cycles and execute their
thread-local destructors before join returns. The harness requires both
`CXX_OK` and `CXX_THREADS_OK`, followed by synced powerdown. Evidence is in
`build/cxx-test.log` and `build/cxx-qmp.json`.

The static ELF layout now emits PT_GNU_EH_FRAME for `.eh_frame_hdr`, allowing
release libunwind to locate the unwind table through program headers. The C
SDK and startup/exit fixtures are also rerun with this layout. This is a tested
static C++ runtime foundation; shared C++ libraries, full ABI/exception edge
cases, hardening of the runtime builds, native compiler compilation, and
self-hosted builds remain unfinished. The C++ fixture uses the bootstrap C++ driver and staged runtime headers and
archives; it does not manually specify library search paths or runtime archives.

The companion `build/cross-sdk/bin/loongarch64-openbsd-clang++` selects Clang's
OpenBSD C++ driver mode. Release libc++/libc++abi/libunwind headers and the
OpenBSD configuration headers are staged under the sysroot's `usr/include/c++/v1`.
The driver selects `-lc++ -lc++abi -lpthread -lm` and the usual C runtime archives
from `usr/lib`. `check-cxx` tests both a one-command source build and separate
compilation/object-only linking, then boots the latter executable in QEMU.
`build/cross-sdk/cxx-driver.log` records the selected driver arguments.

```sh
build/cross-sdk/bin/loongarch64-openbsd-clang++ -std=c++23 -O2 hello.cpp -o hello
```

This remains a host-driven static bootstrap configuration with workspace-local
header links. It does not yet provide shared C++ libraries or a native compiler.

`make native-llvm` builds the release LLVM 22.1.6 `llvm-min-tblgen` and
`llvm-tblgen` executables
for the OpenBSD guest using the bootstrap C++ SDK. It uses OpenBSD's shipped
source lists and configuration headers: 6 demangler objects, 178 support-library
objects, 14 TableGen-library objects, 14 minimal-tool objects, and 78 full-tool
objects. A host TableGen generates the value-type header needed to bootstrap
the full tool. The release snapshot
omits CMake support infrastructure, so this build does not rely on CMake or
replace release sources with a separate LLVM checkout. Outputs and per-component
build/link logs are under `build/native-llvm`; the binaries are under
`build/native-llvm/bin`. Object reuse checks the compile command,
source, and compiler-generated header dependencies.

`make check-tablegen` runs that executable inside OpenBSD in QEMU. It generates
`GenVT.inc` from the release `ValueTypes.td`, checks the output contains integer
and floating-point types, repeats generation and compares the results, and
requires malformed input to fail. The harness requires `TABLEGEN_OK` and synced
shutdown. Evidence is in `build/tablegen-test.log` and `build/tablegen-qmp.json`.
This proves that LLVM build tools run natively. Native Clang/LLD compilation
is additionally covered by `check-toolchain` below; a self-hosted OS build
remains unfinished. These tools currently use static libraries and bootstrap
hardening settings.

The TableGen fixture also runs all ten LoongArch backend generators with the
native full tool: assembler matcher/writer, DAG instruction selection,
disassembler, instruction info, pseudo lowering, machine-code emitter, register
info, SDNode info, and subtarget info. It checks all generated outputs, including
the four register-info companion headers, and compares the full and minimal
tools' value-type output. `TABLEGEN_FULL_OK` is required in addition to the
minimal-tool marker. The fixture uses a 64 MiB FFS image and a 600-second guest
deadline for this workload; other fixtures retain their existing defaults.
The root-image builder accepts `--size-mib` and still defaults to 32 MiB.

`make native-llvm-backend` additionally cross-builds all five LoongArch backend
archives for OpenBSD: target information (1 object), machine-code descriptions
(10), assembler parser (1), disassembler (1), and code generation (16). The
builder reads the port's backend source lists while resolving source paths into
the pristine release tree. It generates the release IR and analysis headers and
the LoongArch tables with host TableGen before compiling. All 29 resulting
objects have been checked as ELF64 LoongArch relocatable objects. Archives and
build logs are under `build/native-llvm/libLLVMLoongArch*`.
This backend archive check validates compilation. Native Clang/LLD linking
and guest execution of their generated code are covered by `check-toolchain`
below.

`python3 tools/build-clang-headers.py` prepares the Clang frontend's generated
headers in `build/native-llvm/include/clang`. It reads the release's subdirectory
and output lists and runs the shipped Makefile recipes with host `clang-tblgen`
and `llvm-tblgen` (overridable with `CLANG_TBLGEN` and `LLVM_TBLGEN`). All 141
selected outputs generate successfully, alongside the release `config.h` and
`Version.inc`. Some diagnostic compatibility tables legitimately have no entries.
A missing options table was regenerated with identical contents, and another run
preserved its timestamp. This header-generation step is host bootstrap preparation; native compiler
execution is covered separately by `check-toolchain` below.

`make native-llvm-libraries` builds the release `libLLVM` component set, including
its AMDGPU support and the port's LoongArch backend. All 78 static component
archives built successfully: 1,887 ELF64 LoongArch relocatable objects, with
archive members checked against the release-selected source lists. The builder
also stages the release support/version headers, evaluates component include
flags, and generates the common frontend, target-parser, and JITLink tables.
TableGen uses `--write-if-changed` to preserve dependent object reuse. Evidence
for the completed build is in `build/native-libraries-build.log`.

`make native-toolchain` extends that build with Clang headers, Clang libraries,
`clang-tblgen`, Clang, and ELF LLD. It handles component-generated prerequisites
and the release LLVM driver entry-point template. Source/precondition checks
covered 770 source entries across 30 Clang/LLD component lists. The native
`clang-tblgen` executable has linked successfully (23 objects plus its libraries).
Clang and ELF LLD have also linked successfully as static OpenBSD/LoongArch
executables. The completed build log is `build/native-toolchain-build.log`.
The bootstrap stages the release LLD version header and an empty target-MCA
configuration because this release has no LoongArch MCA initializer.

`make check-toolchain` prepares a compiler test image and runs native C/C++
compilation checks in a 1 GiB QEMU guest. The image contains Clang, ELF LLD,
the static bootstrap SDK, and compiler resource headers. The script compiles,
links, and runs the existing C ABI/stack-protector and C++ exception/thread
fixtures, and requires malformed C input to fail. The harness requires runtime
success markers and synced shutdown, with a 1,800-second deadline. The complete
guest test passed: native C and C++ compilation/linking/execution, stack-guard
randomization and overflow rejection, constructors, binary128 arithmetic,
native TLS, RTTI, exceptions, threads, and TLS destructors. Malformed C input
produced compiler diagnostics and failed as required. Evidence is in
`build/toolchain-test.log`, `build/toolchain-validation.log`, and the
guest-originated shutdown event in `build/toolchain-qmp.json`. This uses native LLD's default section layout and does not establish a
self-hosted base-system build, a complete installed compiler toolset, or the
full release userland.

The native toolchain now also builds the release `llvm-ar` and `llvm-objcopy`
executables, exposed in the guest as `ar`/`ranlib` and `strip`. This adds the
release's two tool-driver libraries and its 26-object ObjCopy library, with
host-generated option tables. The expanded `check-toolchain` guest test passed
archive creation, indexing, linking from an archive, and execution. It then
built `echo`, `pwd`, and `uname` from their unmodified release sources and
Makefiles using native make, Clang, and LLD. Native install invoked strip;
the installed executables ran successfully, and the test checked echo's
mode and root:bin ownership. `NATIVE_ARCHIVE_OK` and `NATIVE_BASE_BUILD_OK`
are required alongside the earlier compiler/runtime markers and clean shutdown.

`port/share/mk/bsd.own.mk` adds LoongArch to the Clang and LLD architecture
lists, selecting Clang, LLD, and LLVM ar. The fixture installs these rules,
build tools, release account files, and six utility source directories.
`bootstrap/user/toolchain-mk.conf` now only disables manual-page generation
for the fixture; utility builds use release compiler and linker defaults. The guest checks now use native LLD's default section layout, with no
custom linker script. C/C++ runtime checks, archive linking, stripped utility
installation, and clean shutdown all passed with this layout. The Linux-host
cross SDK still uses its bootstrap script because host LLD lacks the release
OpenBSD-specific behavior. A complete native base-system rebuild and the full set of release build
defaults remain unverified. Native dynamic/PIE linking is covered below. The image-size calculation counts
symlink targets only once rather than charging for each tool alias.

The expanded compiler fixture also passed native shared-library and default-PIE
linking with the release driver and LLD's normal layout. It stages the existing
shared libc and release ld.so, installs PIE-capable crt0/crtbegin/crtend under
the release driver's standard names, and provides the shared-object startup
files. Native Clang builds two shared libraries and a PIE program. The harness
requires different load addresses across two runs, successful symbol/PLT/TLS
relocation and constructors, dlopen/dlsym/dlclose and destructors, and rejected
writes to RELRO in the executable, libc, and DSO. `NATIVE_DYNAMIC_OK` and the
individual runtime markers passed alongside all earlier static/compiler/build
checks and clean shutdown. Shared-library TLS currently uses the tested
initial-exec model; this does not establish general-dynamic/TLSDESC support,
shared C++ libraries. Static-PIE C++ linkage is covered by the expanded
static-library checks below. Compiler-test failures that return to the
shell now fail promptly rather than waiting for the guest deadline.

`make libc-pie` builds a separate 976-object static libc with PIE-compatible
code generation, preserving the ordinary static libc and shared-libc builds.
`tools/build-csu.py` now builds `rcrt0.o`: LoongArch entry assembly calls the
release self-relocator before libc initialization, using the port's RELATIVE
and 64-bit relocation handling. The compiler test image stages this startup
object and PIE-capable libc.

The native static-PIE test passed in QEMU. Native Clang's `-static` driver path
selected rcrt0, and the resulting executable ran without an interpreter. It
checked relocated data, argument/environment handling, constructors, native
TLS, a nonzero stack guard, and write-protected RELRO. Two runs produced
different load addresses; the harness requires both and `STATIC_PIE_OK`.
All earlier static C/C++, archive, dynamic-PIE, and release utility-build tests
also passed, followed by synced guest shutdown. This establishes static-PIE C
startup; changing all library build defaults and completing the native release
build remain separate work.

LoongArch is now in the release build rules' PIE/static-PIE architecture list.
The compiler fixture rebuilt and installed release `echo`, `pwd`, and `uname`
with the original Makefiles and no custom CFLAGS, LDFLAGS, LDSTATIC, or STATIC.
All ran correctly. A native ELF checker additionally verified that echo/pwd
are static PIEs and uname is a dynamic PIE, with OpenBSD/LoongArch ELF identity,
RELRO, no writable executable LOAD, and the expected presence or absence of
`/usr/libexec/ld.so`. All prior compiler/runtime checks and synced shutdown
passed in the same run. This validates those utilities under release defaults;
other static libraries and the complete base-system build still need work.


The kernel now manages the upper LSX/LASX register lanes together with scalar
FP state, enabling only extensions advertised by CPUCFG2. FP/vector-disabled
traps restore the process state before retrying; scheduling, fork, ptrace, and
signal contexts preserve the extended state. The provisional `fpreg` and
`sigcontext` ABIs append the upper lanes while retaining existing scalar field
offsets. LBT and SMP ownership are still unsupported.

This fixes a confirmed native-build failure: the release compiler emitted
`vldi $vr0, 0` in ksh, which the scalar-only kernel rejected with SIGILL.
`make check` passed extended register patterns, ownership transfer, ptrace,
fork, scheduling, and signal-context checks. `make check-vector` provides a
user-mode fixture that dirties LASX state in a signal handler and child, then
checks restoration and process isolation across scheduling, plus real ptrace
reads and writes of vector lanes. Its direct build
and QEMU run passed with synced guest shutdown; evidence is in
`build/vector-validation.log` and `build/vector-qmp.json`. The full native
compiler/utility suite also passed with this kernel and synced shutdown.


The static math, utility, compression, curses, kvm, pthread, and C++ runtime
archives now use PIE-compatible code generation. The compiler fixture passed
both ordinary static and static-PIE C/libm and C++/pthread execution, including
exceptions and thread-local destructors. It additionally built, stripped,
installed, and executed release ksh, ls, and pax alongside echo, pwd, and uname
using the original Makefiles and release defaults. The new shell passed the
shell fixture, pax created and extracted an archive with matching contents,
and ls listed the extracted file. Native ELF checks confirmed static PIE,
RELRO, and non-W+X LOAD segments for the new programs. Evidence is in
`build/toolchain-validation.log` and `build/toolchain-qmp.json`; this remains
selected base-program coverage, not a self-hosted full release build.

The test harness's `--save-image` option now preserves the disk on failure as
well as success, after terminating QEMU. A failed run's image may require fsck;
the option preserves diagnostic artifacts and does not certify a clean image.

`make check-build-tools` exercises native source-generator prerequisites for a
base-system rebuild. A separate compiler image stages the unmodified release
yacc, tsort, and awk source directories. The guest builds and installs yacc,
then uses that installed executable to generate awk's parser. It also compiles
and runs awk's `maketab` generator before building and installing awk itself.
All three programs use the release Makefiles and normal compiler/linker flags;
only manual-page generation is disabled in this fixture.

The QEMU test passed dependency ordering with tsort, associative-array and
numeric aggregation with awk, and a second yacc-generated parser that was
compiled and executed inside OpenBSD. Native make also reported each installed
program up to date before installation. The harness requires all runtime markers
and synced guest shutdown; evidence is in `build/build-tools-validation.log`
and `build/build-tools-qmp.json`. This covers these build prerequisites, not
lex/m4, the complete build-tool set, or a full native base-system rebuild.

`make bootstrap-generators` cross-builds initial OpenBSD m4 and lex executables
to break their source-generation dependency cycle. It first builds the release
yacc for Linux using a small host-only compatibility header. The target sources
remain pristine; generated parsers/scanners and the lex skeleton are placed in
`build/bootstrap-generators/`. The host needs flex, m4, libbsd, and the existing
cross SDK. Linux yacc is not the default because its skeleton differs from the
release generator expected by m4's parser source.

The expanded build-tools fixture stages these seed binaries, builds m4 and lex
through their original Makefiles, then removes generated sources and rebuilds
both using the native tools. It updates `/usr/bin/m4` after each m4 installation
because the release lex uses that absolute path. Final checks exercise macro
arithmetic and a generated scanner in addition to the existing yacc, tsort, and
awk checks. `make check-build-tools` retains the resulting disk at
`build/native-generators.img`; binaries installed for the test are under
`/tmp/native-tools/usr/bin`, and this is a development image, not an installer
or complete release. The expanded QEMU test passed both native builds and
clean rebuilds, macro evaluation, a generated scanner, the earlier awk/yacc
checks, and synced guest shutdown. Evidence is in
`build/build-tools-validation.log` and `build/build-tools-qmp.json`.
The retained image contains the completed native builds.

`make check-native-libraries` extends the retained `build/native-generators.img`
from `make check-build-tools`. It attaches a read-only FFS source disk as a
second virtio block device, creates the sd1a node using the release disk-unit
minor-number macro, and copies new source directories into the guest build tree.
The original native-generator image is preserved; the resulting working disk
is saved as `build/native-libraries.img`.

This test passed native builds and installation of nm/size, mktemp, sort, join,
and lorder. It checked lorder's caller-to-definition dependency on LoongArch
ELF objects, then used the unmodified release library rules to build and install
standard and profiled libl/liby archives, including symbol ordering, relocatable
linking, archive indexing, and libfl aliases. A scanner and parser generated by
the native tools linked against the newly installed standard libraries and ran
successfully. Profiled archives were built, but profiling runtime behavior was
not exercised by this fixture. Evidence is in
`build/native-libraries-validation.log` and `build/native-libraries-qmp.json`,
including synced guest shutdown. Remaining base libraries and the complete
native release build are still unfinished.

The native-library fixture also builds and installs libz and libutil with the
release library rules, including their normal and profiled archives and shared
libraries. Native clients passed compression/decompression, CRC32 and scaling
checks with both shared libraries and static PIE linking. The dynamic client
verified that the loaded libraries came from the native installation directory.
This run reused `build/native-libraries.img` and retained its successful result
as `build/native-shared-libraries.img`; evidence is in
`build/native-shared-libraries-validation.log` and
`build/native-shared-libraries-qmp.json`. The guest synced and powered itself off.
The default `make check-native-libraries` now includes these library checks.
Source copying preserves timestamps so retained native objects can be reused.

LoongArch user assembly now supports `PROF`/`GPROF` entry instrumentation.
`ENTRY_NP` remains uninstrumented. The `_mcount` wrapper preserves integer
arguments, FCSR, and the scalar/LSX/LASX argument registers selected by CPUCFG.
This removes the assembly-profiling build error encountered in native libc's
`__semctl.po`. The libc integration fixture passed both compiler-generated and
assembly-generated call-graph collection, including integer/floating argument
preservation and disabled-profiling behavior, with synced QEMU shutdown.
Evidence: `build/assembly-profile-validation.log` and `build/libc-qmp.json`.
The la464 run exercises LASX saves; scalar-only and LSX-only profiling paths
have not been separately run. Kernel profiling remains unsupported.

The native Clang driver now defaults OpenBSD/LoongArch64 to native initial-exec
TLS. The release's general OpenBSD default selected emulated TLS, which this
LLVM LoongArch backend rejects. The adaptation is generated in `build/` while
upstream sources remain unchanged, and explicit TLS-model options retain
priority. Other target triples retain their release defaults.
The native toolchain fixture passed after removing its explicit
`-fno-emulated-tls` and shared-library `-ftls-model=initial-exec` workarounds:
C/C++ execution, threads and TLS destructors, shared-library TLS, static PIE,
RELRO, selected base-program builds and clean shutdown all passed. Evidence is
in `build/native-tls-toolchain-validation.log` and
`build/native-tls-toolchain-qmp.json`; the resulting working disk is
`build/native-tls-toolchain.img`. This does not add general-dynamic TLS support.

`make check-native-csu` builds the release startup objects inside QEMU, installs
them, and replaces the fixture's startup objects before compiling its clients.
The test passed native builds of crt0, gcrt0, rcrt0, crtbegin/crtend and their
shared variants, followed by dynamic and static-PIE SDK clients and two
independently randomized static-PIE runs. Constructors, TLS, stack guards,
self-relocation and RELRO passed. The guest synced and powered itself off;
evidence is in `build/native-csu-validation.log` and
`build/native-csu-qmp.json`, and the retained disk is `build/native-csu.img`.
The profiled startup object was built but has not yet been run with a complete
profiled libc. This run used `build/native-shared-libraries.img` as its input;
the Make target uses the baseline `build/native-libraries.img`.

The native-library source builder also has a separate `--with-libc` mode, used
by `make check-native-libc`. It stages the current native compiler and machine
profiling headers, builds ctags and all release libc variants, and installs
into a development prefix. Its checks cover shared-library identity, syscall
errno, allocation, signal-preserving longjmp, and shared/static SDK clients.
The libc run is still in progress after correcting its assembly-profiling
build failure; this is not a claim that native libc has passed validation.
The default library fixture now also builds libm and exercises its shared and
static math clients, including binary128 arithmetic, rounding and exception
traps. Native libm's normal, profiled and shared builds completed successfully;
both runtime clients passed, as did the libz/libutil and generated scanner/
parser checks, followed by guest-originated synced shutdown. Evidence is in
`build/native-math-libraries-validation.log`,
`build/native-math-libraries-test.log` and
`build/native-math-libraries-qmp.json`. The retained disk is
`build/native-math-libraries.img`. Profiled math archives were built but were
not exercised at runtime. The separate native libc build remains in progress.
The separate libc/csu modes use independent log files and retained disk copies.

`make check-memory` boots an 8 GiB QEMU guest and touches the first and last
64-bit words of every page in a 5 GiB anonymous mapping. It verifies initial
zero contents, distinct per-page patterns, and parent contents after a child
modifies one page per MiB. This exercises physical memory above 4 GiB and fork
copy-on-write isolation. The run passed and completed synced, guest-originated
shutdown; evidence is in `build/memory-validation.log`, `build/memory-test.log`
and `build/memory-qmp.json`. This is a page-boundary and fork test, not an
exhaustive memory-pattern test or a swap-pressure test. The harness also accepts
`--memory-mib` to override guest RAM; this fixture requires at least 8192 MiB.

`make check-native-pthread` stages the release librthread sources and their
libc headers, builds and installs all library variants in the guest, and runs
shared and static threading clients. The shared client checks the loaded
library path before testing thread creation/join, mutexes, condition variables,
TLS, errno, FP state, destructors, cancellation and fork. The test uses the
current native compiler and requires two successful client markers plus synced
guest shutdown. Native normal, profiled and shared library builds completed,
and both shared and static clients passed. The first run completed guest
shutdown but an overly broad marker count in its running checker rejected the
result. The corrected checker passed a second run reusing the saved objects;
evidence is in `build/native-pthread-validation.log` and
`build/native-pthread-qmp.json`. The full initial compilation log is preserved
as `build/native-pthread-initial-test.log`; the revalidated disk is
`build/native-pthread-revalidated.img`. Profiled archives were built but their
runtime behavior was not tested here.

`make check-shared-cxx` cross-builds shared libc++, libc++abi/unwind and libm,
then runs a dynamically linked C++ client in QEMU. The client verifies that
both C++ shared libraries were loaded and exercises containers, RTTI,
exceptions, unwinding destructors, concurrent exceptions and thread-local
destructors. This passed with synced guest shutdown; evidence is in
`build/cxx-shared-validation.log` and `build/cxx-shared-qmp.json`.
The bootstrap dynamic/shared linker scripts now expose `PT_GNU_EH_FRAME`
for runtime unwind-table discovery. The shared runtime uses initial-exec TLS;
loading these runtimes late with dlopen and a full native C++ runtime build
remain unvalidated. This test does not replace the separate static C++ checks.

The bootstrap utility image now includes the release mtree and ldconfig.
`make check-utils` passed mtree specification creation, verification and
rejection of a changed file size, plus shared-library hints-cache creation,
listing and rescanning. Evidence is in `build/build-support-validation.log`
and `build/utils-qmp.json`, including synced guest shutdown. These utilities
are prerequisites for progressing toward the release's full base-build rules.

The native compiler image now installs shared libc++, libc++abi, pthread and
libm alongside the static archives. Its toolchain test compiles a shared-runtime
C++ client with a normal native clang++ invocation and checks loaded-library
identity and threading/exception behavior. The expanded native toolchain suite
passed, including static/static-PIE clients, dynamic loading and RELRO,
archives, selected native base-program builds and synced guest shutdown.
Evidence is in `build/native-shared-cxx-toolchain-validation.log` and
`build/native-shared-cxx-toolchain-qmp.json`; its retained disk is
`build/native-shared-cxx-toolchain.img`.

`make check-crypto` builds all 411 release-selected libcrypto objects into a
static archive and shared libcrypto.so.57.2, using the release's portable
implementations and double-width big-integer arithmetic. LoongArch architecture
headers select no assembly overrides. Source staging, generated object tables
and compilation stay under `build/`; upstream sources remain unchanged.
The cross-build preserves the release namespace/export rules and uses shared
startup objects for stack guards. Its host Clang flags match the release
compiler's disabled pointer-sign diagnostic.
Static and shared clients passed SHA-256 known-answer, multi-limb arithmetic,
AES-GCM round-trip/authentication-failure, and Ed25519 sign/verify/tampering
checks in QEMU. The shared client verifies its loaded-library path. Evidence is
in `build/crypto-validation.log` and `build/crypto-qmp.json`, including synced
guest shutdown. These are integration checks; native libcrypto builds, the full
crypto regression suite and optimized assembly are not yet validated.

`make check-tls` builds release libssl (61 objects) and libtls (12 objects) as
static and shared libraries against the ported libcrypto. Both clients passed
TLS 1.2 and TLS 1.3 handshakes over guest socket pairs, trusted-certificate
verification, rejection of an unrelated trust anchor and a wrong hostname,
and 16 KiB encrypted transfers in each direction. The shared client confirms
libtls, libssl and libcrypto are loaded from the guest library directory.
The image builder uses host OpenSSL to generate isolated test certificates and
keys under `build/`; these are not installed as system trust anchors or committed.
Evidence is in `build/tls-validation.log` and `build/tls-qmp.json`, including
synced guest shutdown. The TLS test accepts EOF or an error on the server after
client certificate rejection, since TLS 1.3 can finish the server handshake
before the client rejects the certificate. Native library builds, the full TLS
regression suite and network-daemon integration remain unfinished.

`make check-crypto-tools` runs the release openssl and nc utilities. It passed
SHA-256 known-answer, EC key generation, signing/verification, altered-message
rejection, self-signed certificate creation/verification, random-output and
bidirectional Unix-domain netcat checks. It also passed authenticated TLS
transfer through nc over guest TCP loopback. Evidence is in
`build/crypto-tools-validation.log` and `build/crypto-tools-qmp.json`, including
synced guest shutdown. The utility image now includes openssl, nc, ifconfig and
the release SSL configuration/CA bundle. Test keys and certificates are created
inside the disposable guest and removed after the test. These utility checks
do not establish full daemon or external-network TLS coverage.

`make check-world-build` stages the complete base release source tree with the
port overlays and the Clang driver adaptation used by the validated native
compiler. It uses a 16 GiB disk and an 8 GiB QEMU guest, then runs the release's
`make -j 2 obj` followed by `make build`. The bootstrap build uses root inside
the disposable guest, retains documentation/build components, and syncs and
powers off on a build-rule failure so the result disk can be examined. Only
completion of both release targets and clean shutdown counts as success.
The first attempt completed object-directory and cleanup traversal, then failed
in `make includes` because su could not access `/var/run/dev.db`. A full
base-system build has not passed. Logs use `build/world-build-`, and the final disk is saved as
`build/world-build-result.img`, including on failure. This does not include
Xenocara or establish firmware boot, installer or complete driver support.

Creating this larger disk exposed a Linux-host makefs bug: Linux's 32-bit
`daddr_t` overflowed block-to-byte calculations that assume OpenBSD's 64-bit
type. The host compatibility header now supplies the OpenBSD-width type.
The corrected writer created the 16 GiB image, which the guest booted and
mounted successfully before starting object-directory creation. Evidence is
in `build/world-image-build.log` and `build/world-build-test.log`.

`make check-bootstrap-tools` validates release grep/egrep/fgrep, ctags and
rpcgen in the native compiler environment. The test passed text matching and
C tag generation, then used native cpp/rpcgen to generate XDR source, compiled
it with the guest compiler, and round-tripped integer, string and 64-bit fields.
Evidence is in `build/bootstrap-tools-validation.log` and
`build/bootstrap-tools-qmp.json`, including synced guest shutdown. Newly built
world images include these tools and the cpp/grep aliases; the first full-tree
object traversal was already running from its earlier image when they were
added. This does not establish completion of the full base-system build.

The bootstrap-tool check also passed release arch, expr and rmdir behavior,
including architecture reporting, arithmetic/regex expressions and directory
removal. It exercised the release chmod binary through its chown/chgrp aliases
and checked the resulting numeric owner/group with stat. Future world images
include these configure-script prerequisites. The expanded run retained the
RPC generation/runtime checks and completed synced guest shutdown; evidence
remains in `build/bootstrap-tools-validation.log` and
`build/bootstrap-tools-qmp.json`.

The next world-build image now seeds m4/lex and builds/installs native yacc,
tsort, awk, m4, lex, nm, mktemp, sort, join and lorder before the full tree pass.
Manuals are omitted only for these bootstrap installs; the subsequent release
`make build` keeps its default components. The individual generator/library
workflows passed earlier. The combined world bootstrap completed all ten
generator/tool builds and installs and entered full-tree object traversal.
This does not establish that the subsequent release make build passes.
`build/world-next-image-build.log` records the prepared image and
`build/world-bootstrap-test.log` records this independent run.

The QEMU checker now appends console chunks directly to its log rather than
rewriting the accumulated transcript on each read. A complete static/shared
crypto guest check passed with this logging path and synced shutdown; evidence
is in `build/crypto-append-log-validation.log` and `build/crypto-qmp.json`.

The checker keeps temporary guest disks under `build/`, while short QMP socket
paths remain under `/tmp`. This fixes a host disk-quota failure when concurrent
16 GiB world images exceeded the RAM-backed `/tmp` capacity. `--log-prefix`
allows independent runs of the same fixture to retain separate console and QMP
logs. The updated world guest booted with this layout; a complete static/shared
crypto check also passed and powered off cleanly. Evidence is in
`build/crypto-workspace-validation.log` and `build/crypto-workspace-qmp.json`.

The world traversal also exposed missing getent and jot commands. Both now
cross-build from the release sources and are staged in new world images, along
with the previously built route utility. The bootstrap guest passed passwd and
group database lookups, rejection of an unknown account, and integer/fractional
jot sequences, followed by the existing native RPC generation/runtime checks
and synced shutdown. Evidence is in `build/bootstrap-lookups-validation.log`
and `build/bootstrap-lookups-qmp.json`. These utilities do not resolve the
remaining full-build prerequisites (including Perl).

The next world image includes release df and dev_mkdb; its startup script
creates `/var/run` and generates the device database before invoking make.
A QEMU bootstrap check passed device-database generation, `su root -c 'id -u'`,
and df block/inode reporting, followed by the existing source-generation
checks and synced shutdown (`build/bootstrap-devdb-validation.log` and
`build/bootstrap-devdb-qmp.json`). The earlier df test used an unsupported
combination of -P and -i; the corrected test checks those formats separately.
The first failed world disk is retained as `build/world-build-result.img`;
its failure is recorded in `build/world-build-test.log`.

`make check-perl` prepares a 4 GiB disk with release Perl and the native compiler,
then builds the required yacc/tsort/awk/sort/nm utilities and runs Perl Configure,
make and install.perl in an 8 GiB guest. It checks target architecture, installed
modules, arithmetic and fork/wait, then regenerates the syscall adapter with
the new interpreter and compares it with the bootstrap output. The initial
adapter uses host Perl with the target include tree; only a staged copy of the
generator's hard-coded include path is changed. That generated C file has
cross-compiled successfully (`build/perl-syscall-emulator-build.log`). The image
has been prepared and the native build launched, but Perl is not yet validated.
Logs are `build/perl-test.log`, `build/perl-validation.log` and
`build/perl-qmp.json`; `build/native-perl.img` is retained even on failure.

The first Perl guest stopped during prerequisite object-directory creation:
the inherited compiler fixture configuration selected the unprivileged build
account, which could not create directories under `/usr/obj`. The Perl image
now has its own `BUILDUSER=root`/`WOBJGROUP=wheel` configuration, matching the
disposable world bootstrap. The corrected guest created the yacc object
directory and started compilation (`build/perl-bootstrap-test.log`); the
complete Perl build remains in progress. The original failure is preserved
in `build/perl-test.log`.

`make check-kernel-config` validates the full release config(8) executable on
LoongArch. Its cross-build uses host bison/flex for the initial parser sources
and links the target libkvm without MAKE_BOOTSTRAP. The guest generated the
BRINGUP Makefile, machine-header link and device declarations from the release
kernel sources plus port overlay, then compiled ioconf.c with its native C
compiler and powered off cleanly. Evidence is in
`build/kernel-config-native-validation.log` and
`build/kernel-config-native-qmp.json`. New world images include this executable.
This verifies kernel configuration generation, not a complete native kernel
build or UKC editing. This check originally used the host GNU make bootstrap template; the native
BSD make rules are described below.

The architecture now has BSD make kernel rules for object compilation,
assembly offsets, release version generation and direct-ELF linking. The GNU
make bootstrap template lives in `tools/host/kernel/`; configure-kernel.py
selects it only for the Linux host overlay. That host path still compiled all
312 kernel objects. The BSD make path also cross-compiled and linked a kernel
using release make/config plus host Clang/LLD (`build/kernel-bsdmake-validation.log`).
This is not yet a build performed entirely inside OpenBSD. Firmware boot,
installation/relink integration and kernel randomization remain unfinished.
The QEMU checker accepts `--kernel` so independently built kernels can be
validated without replacing the main bring-up image.
The resulting BSD-make-linked kernel booted the crypto test image, mounted
its FFS root, passed static/shared crypto checks and completed synced shutdown.
Evidence is in `build/kernel-bsdmake-crypto-validation.log` and
`build/kernel-bsdmake-crypto-qmp.json`.

The Perl bootstrap completed yacc/tsort/awk/sort/nm, then Configure stopped
because comm was unavailable (its manifest check also needed split). Release
comm/split now cross-build and are included in new bootstrap/world images.
A QEMU check passed sorted-set comparison and split/recombine behavior, followed
by the existing native RPC checks and synced shutdown; evidence is in
`build/bootstrap-configure-validation.log` and
`build/bootstrap-configure-qmp.json`.

To reuse the completed Perl prerequisites, `tools/build-perl-updates.py` builds
a small read-only update disk. The checker accepts `--source-image` as an alias
for its native-build source disk and `--require-native-perl` to verify the Perl
runtime and syscall-generator markers on a retained root image. The first
resume uses:

```sh
python3 tools/build-perl-updates.py
python3 tools/check-user.py qemu-system-loongarch64 build/native-perl.img \
  --source-image build/perl-updates.img --require-native-perl --memory-mib 8192 \
  --save-image build/native-perl-resumed.img
```

The resumed guest has booted with the update disk; the complete Perl build
remains unvalidated. Logs are `build/native-perl-test.log` and
`build/native-perl-validation.log`. Preserve the original failed-build image
until the resumed output passes the checks.

`make check-native-kernel-build` stages the full kernel sources and native
compiler on a 4 GiB disk, then builds yacc/tsort/awk/nm/mktemp, runs release
config and invokes the BSD make rules inside an 8 GiB OpenBSD guest. Release
logname is included for newvers.sh. The check requires a linked kernel with
entry/main symbols and a current make target, retains it as `/bsd.native`,
and requires synced shutdown. The first guest has booted and started its
prerequisite compilation; the full native build is not yet validated. Evidence
is being recorded in `build/kernel-native-test.log` and
`build/kernel-native-validation.log`; the root image will be retained as
`build/native-kernel.img`, including on failure. A successful build check
alone does not prove that the resulting native-built kernel boots.

`make check-ffs-cat` builds and checks a read-only extractor for the bootstrap's
little-endian FFS1 images, using the release on-disk structure declarations.
It supports direct and indirect blocks and looks up regular files through
directories; it rejects symlinks and other file types. It expects the filesystem
to start at byte zero, as in these generated root disks. FFS2 and arbitrary
partition offsets are not supported. Use it on an offline, synced saved image:

```sh
build/host/ffs-cat build/native-kernel.img /bsd.native > build/bsd.native
```

Extraction checks passed for empty and small files, a nested 5 MiB file requiring
double indirection, long names, missing paths and a truncated disk. Extraction
of the 114,484,368-byte Clang executable and master.passwd from an existing
fixture matched their staging files byte-for-byte. Native-built awk was also
extracted from the saved Perl guest and identified as LoongArch ELF64. Evidence
is in `build/ffs-cat-validation.log`. This enables later testing of a native
kernel artifact; it does not establish completion or bootability of that build.

The system source traversal now lists `arch/loongarch64`, with architecture
and compile-directory makefiles adapted from the release conventions. The
architecture include and object targets execute under native make, and its
tag target uses the current BRINGUP configuration. There is no stand/boot
subdirectory yet; firmware support remains outstanding. Host validation
confirmed the system SUBDIR list and both traversal targets. The QEMU check
then passed architecture includes/obj, regenerated the kernel configuration,
compiled its device declarations and completed synced shutdown. Evidence is
in `build/arch-build-integration-validation.log` and
`build/kernel-arch-validation.log`/`build/kernel-arch-qmp.json`. This does not
establish completion of the full release includes or base-build targets.

The generator-bootstrap world run completed native yacc/tsort/awk/m4/lex/nm/
mktemp/sort/join/lorder installation and source object traversal, then stopped
at the same missing device database during `make includes`. Its input image
predated the dev_mkdb fix. The synced root is retained as
`build/world-bootstrap-result.img`; evidence is in
`build/world-bootstrap-test.log`. This is not a completed base build.

`tools/build-world-updates.py` creates read-only update media for that retained
root, supplying current port sources, bootstrap utilities, compiler-driver
adaptation and the world script that creates dev.db. It preserves the native
m4/lex installed by the previous run; use a root that completed the generator
bootstrap. Fresh and resumed images share the same support-file staging code.
To retry the complete build after the prior checker has finished saving:

```sh
python3 tools/build-world-updates.py
python3 tools/check-user.py qemu-system-loongarch64 build/world-bootstrap-result.img \
  --source-image build/world-updates.img --require-native-world \
  --save-image build/world-resumed-result.img
```

The resumed check defaults to 8 GiB RAM and a 24-hour deadline, and requires
all generator, object-traversal and complete-build markers plus synced shutdown.
It reruns the release build; it does not resume at an arbitrary make instruction.
Media creation and Python syntax checks have passed. The full resumed build
has not passed; native Perl and other base-build prerequisites remain work in
progress. Do not rebuild update media while a guest has it mounted.

Native Perl validation now also packages `/usr/bin/perl` and the installed
`/usr/libdata/perl5` tree as `/native-perl.tar`. The runtime and syscall-generator
checks run before packaging. For a retained disk whose Perl installation has
already completed, the validation-only update disk avoids recompiling it:

```sh
python3 tools/build-perl-updates.py --validate-only
python3 tools/check-user.py qemu-system-loongarch64 build/native-perl-resumed.img \
  --source-image build/perl-export.img --require-native-perl --require-perl-export \
  --memory-mib 8192 --save-image build/native-perl-exported.img
build/host/ffs-cat build/native-perl-exported.img /native-perl.tar > build/native-perl.tar
python3 tools/build-world-updates.py --perl-archive build/native-perl.tar \
  --output build/world-perl-updates.img
```

The fresh world-image builder accepts the same `--perl-archive` option. Archive
imports are restricted to the interpreter/module paths and use Python's data
extraction filter. This transfers the installed runtime, including its CORE
shared library, rather than only the interpreter executable. The currently
running Perl build predates this packaging change; it must finish successfully
before the validation-only command is useful. Shell/Python syntax and export
media contents have been checked; native Perl completion and end-to-end runtime
transfer have not yet been validated. Use separate update-media filenames while
existing guests have their disks mounted.

The BRINGUP kernel now enables INET6 alongside INET. The cross build compiled
333 kernel objects and linked successfully. `make check-network6` configures
IPv4 plus a static IPv6 address on vionet, checks three IPv4 and three IPv6
ICMP replies, and verifies 256 KiB of IPv6 TCP data in each direction against
an independent host listener. The check requires per-VQ MSI-X and synced
shutdown. The host validates every transmitted byte and the guest validates
the transformed reply and EOF. The existing IPv4 TCP test also passed with
the IPv6-enabled kernel.

Evidence is in `build/ipv6-kernel-build.log`,
`build/ipv4-network-revalidation.log`, and
`build/ipv6-network-msix-validation.log`/`build/network6-msix-qmp.json`.
The IPv6 fixture explicitly enables both QEMU user-network protocols and sets
its IPv6 prefix/host address, as described by the
[QEMU network options](https://www.qemu.org/docs/master/system/invocation.html).
It uses a /128 loopback address and waits for duplicate-address detection
before sending traffic. Earlier fixture attempts had incorrect launcher/address
settings; they do not represent passing tests. This validates static IPv6,
neighbor discovery, ICMPv6 and TCP on QEMU vionet; it does not establish SLAAC,
DHCPv6, IPv6 forwarding or comprehensive network regression coverage.
The native kernel build already running before this change still uses its
previous INET-only configuration.

The release mandoc sources now cross-link against the target libutil, zlib and
libc. Bootstrap and world images include mandoc with man/apropos/whatis and
makewhatis aliases. In QEMU, the bootstrap-tools check passed manual lint,
ASCII/HTML/Markdown rendering, makewhatis database creation, apropos lookup and
man path resolution, then completed the existing RPC/tool checks and synced
shutdown. Evidence is in `build/mandoc-build.log` and
`build/mandoc-retry-validation.log`/`build/mandoc-retry-qmp.json`. The initial
fixture failed lint because its test page omitted OpenBSD date/revision tags;
the corrected fixture passes. This validates cross-built release manual tools
running on the target; native compilation of mandoc and installation of the
complete manual set remain part of the unfinished base build.

BRINGUP now enables the release's SYSVMSG, SYSVSEM, SYSVSHM and FIFO options.
The resulting cross-built kernel compiled 338 objects and passed `check-ipc`
in QEMU. The fixture verifies zero-filled shared memory, writes on both pages
across fork, attachment counts and delayed segment removal, typed message
transfer, SEM_UNDO restoration at child exit, nonblocking error returns, and
a 4096-byte named-pipe transfer followed by EOF. It uses the existing writable
FFS root fixture with its mount utilities, fstab and device nodes.

Evidence is in `build/ipc-kernel-build.log` and
`build/ipc-writable-validation.log`/`build/ipc-writable-qmp.json`. Earlier image
attempts lacked writable-root prerequisites and did not execute the IPC tests.
The successful run completed both IPC markers and synced shutdown. This is
basic process/IPC integration coverage, not the full release IPC regression
suite. Native kernel compilation already in progress still uses the earlier
configuration captured when its image was created.

The kernel now enables MSDOSFS and CD9660. `make check-filesystems` uses
Linux-created FAT32 and Rock Ridge ISO images attached as additional virtio
block disks. It checks long filenames and a 65,553-byte patterned payload,
FAT file creation/rename/deletion and directory creation, persistence across
unmount/remount, and rejection of ISO writes. After synced guest shutdown,
Linux mcopy independently verifies the guest-written files and fsck.fat checks
the saved FAT image without modifying it. The test also verifies that the
reserved sector following FSInfo is unchanged. Device minors are derived from
the release's MAXPARTITIONSUNIT/RAW_PART constants. Host prerequisites are
mkfs.vfat/fsck.fat, mcopy and genisoimage.

The first complete filesystem run preserved file contents but failed the
host consistency check because the release driver rejected Linux's standard
FAT32 FSInfo sector, leaving its advisory free-cluster count stale. The port's
msdosfs overlay checks the three signatures within the standard FSInfo
structure and reads/writes one filesystem sector. The structure is documented
in section 5 of the [Microsoft FAT specification](https://academy.cba.mit.edu/classes/networking_communications/SD/FAT.pdf).
The kernel source staging tool now merges adapted non-architecture directories
without writing through upstream symlinks; downloaded sources remain pristine.
Repeated configuration and source-link checks passed.

The corrected kernel compiled 351 objects. Guest tests, independent host data
comparisons, adjacent-sector preservation and the read-only FAT consistency
check passed. Evidence is in `build/filesystem-fsinfo-kernel-build.log`,
`build/filesystems-fsinfo-validation.log` and `build/filesystems-fsinfo-qmp.json`.
The retained FAT disk is `build/filesystem-fat-result.img`. Earlier fixture
attempts used incorrect disk-node minors; those did not establish filesystem
support. Current coverage uses 512-byte sectors and FAT32; FAT12/16, larger
sectors, optical-device transport and broad filesystem stress remain untested.
This does not yet provide EFI boot, an installer or release media.

A complete kernel has now been compiled and linked inside the OpenBSD guest,
extracted from its saved FFS disk, and boot-tested independently. The first
native link exposed a difference from the Linux-host linker: OpenBSD's LLD
defaults to PIE, so the kernel link now explicitly uses `-nopie`, matching the
release's other kernel makefiles. The native image also needed the size utility.
The release LLVM size tool is now cross-built against the existing target LLVM
libraries and included in toolchain/kernel images, with native BSD make rules
and source traversal entries. Its manual page and full native tool build are
not yet validated.

`tools/build-kernel-link-updates.py` retried the final link on the retained
native-build disk using command-line make variables, preserving the completed
objects. Native linking, make's up-to-date check, entry/main symbol inspection,
llvm-size and synced shutdown passed. The extracted ELF64 LoongArch kernel then
passed static/shared libcrypto checks (SHA256, big integers, AES-GCM, Ed25519)
and independent bidirectional 256 KiB IPv4 TCP checks, with synced shutdown for
both boots. Its SHA256 is
`6c808efcf4c2584a57f93281b4ba0ba20155e2997e8a6a994f2f97971a990c55`.

Evidence is `build/native-kernel-relinked-validation.log`,
`build/native-kernel-boot-validation.log`, and the
`build/native-kernel-crypto-*`/`build/native-kernel-network-*` logs. The successful
saved disk is `build/native-kernel-relinked.img`; the extracted executable is
`build/bsd.native`. The failed initial link logs are preserved under
`build/kernel-native-before-nopie-*`. To repeat boot validation of this artifact:

```sh
python3 tools/check-native-kernel-boot.py qemu-system-loongarch64 \
  --image build/native-kernel-relinked.img \
  --build-log build/native-kernel-relinked-test.log
```

`make check-native-kernel-boot` builds a fresh native-kernel image first and
runs the same extraction and boot checks after the saved build completes.
The validated artifact predates the IPv6, System V IPC/FIFO and FAT/ISO options;
those features have cross-built kernel validation but still need a fresh native
build. This establishes native kernel compilation and boot, not a completed
native base system, self-built compiler, firmware loader or installer.

BRINGUP now configures 16 initial pseudo-terminals using the release PTY/PTM
implementation and the existing architecture device switch. `make check-pty`
stages /dev/ptm and 64 master/slave pairs, deriving names from the release's
TTY_LETTERS and TTY_SUFFIX rather than assuming legacy hexadecimal suffixes.
The QEMU check opened 20 pairs to exercise growth, closed/reused them, verified
window sizing and raw binary I/O in both directions, then used forkpty to
establish a controlling session and execute the release shell. Shell input,
output and exit status passed, followed by synced shutdown. Evidence is in
`build/pty-kernel-build.log` and `build/pty-validation.log`/`build/pty-qmp.json`.
This establishes basic PTY operation; SSH, terminal multiplexers, non-root
permission tests and broader job-control/signal stress are not yet validated.
The currently running native kernel build captured its source before this
PTY configuration change.

The retained full-system retry reached `make includes` successfully through
su/dev.db setup, then stopped when libcrypto's object-header generator could
not execute `/usr/bin/perl`. Evidence is in `build/world-resumed-test.log`;
the checker saves `build/world-resumed-result.img` after shutdown. The separate
native Perl build is still running. Do not retry the full build until its
validated interpreter/modules are available; the completed generator bootstrap
and saved source tree can be reused with the Perl archive workflow above.

Full-world attempts now check that the installed Perl runs with OpenBSD,
LoongArch64 and 64-bit integer configuration before rebuilding seed tools or
running the release cleanup. This detects the missing-runtime failure early;
it does not replace the native Perl validation/export or the full build.
The next world run must also report `WORLD_PREREQUISITES_OK`.

The same guest-built kernel also passed persistent FFS validation on virtio,
AHCI, NVMe, USB 3 and USB 2 disks. Each controller completed an initial fsck
audit, writes with synced shutdown, and a separate boot checking persisted
contents and fsck consistency (15 storage boots total). The tests require MSI
for AHCI and MSI-X for virtio, NVMe and xHCI. The first USB attempt had an
incorrect MSI expectation; the corrected full suite passed. Evidence is
`build/native-kernel-storage-msix-validation.log` and the per-phase
`build/native-kernel-{virtio,ahci,nvme,usb3,usb2}-*` console/QMP logs.
Add `--storage` to the native-kernel boot-check command above to repeat these
checks. `make check-native-kernel-boot` now includes them by default. This
validates the existing guest-built kernel's storage paths, not all devices,
SMP, the newer filesystem options, or a complete native OS build.

BPF is now enabled in BRINGUP. `make check-bpf` opens `/dev/bpf`, attaches
it to lo0, verifies the filter ABI and DLT_LOOP, rejects an invalid program,
and captures and checks a UDP payload using a destination-port filter. It
then flushes the capture buffer, sends traffic to a different UDP port, and
checks that BPF observed but did not capture that packet. The fixture uses
OpenBSD's zero-length return for an empty nonblocking BPF read; its initial
EAGAIN expectation was incorrect. The corrected fixture passed, including
synced shutdown, in `build/bpf-filter-validation.log` and the corresponding
console/QMP logs. The kernel compiled 354 objects. IPv4/IPv6 ICMP and IPv6 TCP
with MSI-X also passed after BPF was enabled, with host-verified TCP data in
`build/bpf-network6-validation.log`. Ethernet capture, packet injection,
libpcap/tcpdump and DHCP integration still need validation.

The release libpcap and tcpdump now cross-build for LoongArch64. The libpcap
builder uses the release's host yacc for its parser, host Flex for its scanner,
and the release library source list and feature definitions. An initial Bison
parser lacked the release's pcap_parse wrapper; using release yacc resolves
that without modifying upstream sources.

`make check-tcpdump` tests the real release program with its normal privilege
separation and `_tcpdump` account setup. In QEMU it compiled an ICMP/host filter,
captured a loopback echo request and reply into a pcap file, then decoded the
file and verified both records. Synced shutdown passed. Evidence is in
`build/tcpdump-validation.log`, `build/tcpdump-test.log` and
`build/tcpdump-qmp.json`; build logs are under `build/libpcap` and
`build/base-programs/tcpdump`. This is static cross-built tool validation;
native libpcap/tcpdump builds, Ethernet capture and broad dissector regressions
remain to be validated by subsequent OS work.

BRINGUP now configures four vnode disks, and the release vnconfig utility
cross-builds against target libutil. `make check-vnd` configures a nested FFS
image, mounts it, writes and renames files, checks that a mounted disk cannot
be detached, then unmounts, fscks, detaches and reattaches it. A fresh read-only
mount verifies persisted data and rejects writes. After final shutdown, the
host extracts the nested image and independently checks both written files
against the expected 65,553-byte pattern, plus the absence of the old name and rejected-write file.
The kernel compiled 356 objects; the complete test passed in
`build/vnd-persistence-validation.log` and corresponding console/QMP logs.
The saved root is `build/vnd-result.img`. This supplies a device needed by
release image assembly; it does not yet validate newfs/disklabel, encrypted
vnode disks, concurrent units, or a complete installer/release build.

The release disklabel and newfs utilities now cross-build. `make check-newfs`
starts with a blank 32 MiB vnode-disk backing file and uses guest disklabel
with an allocation template to create an FFS partition. Guest newfs then
creates FFS1 and FFS2 in successive runs. For each format the test mounts the
filesystem, writes a 65,553-byte pattern, unmounts, fscks, detaches, reattaches,
and reads the data back from a fresh read-only mount. All four fsck runs and
synced shutdown passed. Evidence is in `build/newfs-validation.log`,
`build/newfs-test.log` and `build/newfs-qmp.json`; the saved root is
`build/newfs-result.img`. The bootstrap disklabel embeds the release's
NOMAN-style placeholder for its interactive manual; a full native build must
supply the actual manual. GPT/EFI layout, boot installation, mount_mfs and
complete installer operation are not covered by this test.

BRINGUP now also enables MFS, and the newfs fixture stages the release's
mount_mfs alias. `make check-newfs` additionally mounts an 8 MiB memory
filesystem with the release-staging `noperm` option, writes and compares data,
creates a hard link, renames a file, and unmounts it. A second fresh mount is
checked for absence of the old files and accepts new writes. The MFS test,
FFS1/FFS2 creation regressions, all filesystem checks and synced shutdown
passed in `build/mfs-validation.log` and the matching console/QMP logs.
The kernel compiled 358 objects. This validates basic MFS lifecycle and data
operations; non-root noperm semantics and a complete release staging build
remain untested.

The release fdisk now cross-builds, using the same NOMAN bootstrap manual
payload as disklabel. `make check-gpt-newfs` starts with a blank 32 MiB file,
creates GPT with a 4 MiB EFI System Partition and an OpenBSD partition, then
reattaches it so the kernel discovers the partition layout. Guest disklabel
and newfs successfully create and check FFS1 and FFS2 inside that OpenBSD
partition; write/readback, all fsck checks, MFS regression checks and synced
shutdown passed in `build/gpt-newfs-validation.log`. The saved root is
`build/gpt-newfs-result.img`.

`tools/check-gpt-image.py` independently extracts the nested disk and checks
the protective MBR, primary and backup GPT header CRCs, both partition-table
CRCs, matching metadata, partition UUID types, bounds and non-overlap. This
check also passed. This initial test only allocated the EFI partition; the
FAT32 formatting test described below extends it. This test
uses small disposable images and does not establish large-disk/GPT recovery
coverage or a complete installer.

The GPT fixture now uses a blank 128 MiB disk with a 64 MiB EFI System
Partition. The release newfs_msdos utility is cross-built and formats that
partition as FAT32 with one sector per cluster. The guest mounts it, creates
EFI/BOOT, writes a 65,553-byte marker file (not an EFI executable), unmounts,
remounts read-only and checks its data before running the FFS/MFS tests.

An independent host check found that the release formatter could clamp its
internal cluster count to FAT capacity without reducing the BPB's advertised
data area. At this fixture size the BPB advertised two unaddressable clusters.
The port overlay now caps the filesystem sector count at the same time,
consistent with the existing FAT-type limit handling. Upstream sources remain
unchanged. The first formatter attempt also needed an explicit cluster size
to meet FAT32's minimum cluster count on this small partition.

The corrected full guest run passed in `build/esp-capacity-validation.log`;
the saved root is `build/esp-capacity-result.img`. Independent GPT verification,
read-only host fsck.fat, and mcopy extraction/comparison of the marker all passed
in `build/esp-capacity-host-validation.log`. Repeat with `make check-gpt-newfs`,
which saves `build/gpt-newfs-result.img` and runs both GPT and FAT host checks.
The host checks require fsck.fat and mcopy. Additional sector/cluster sizes,
installing an EFI loader, and firmware boot remain unfinished.

The GPT test now also covers guest-created FAT12 and FAT16 before leaving the
EFI partition formatted as FAT32. It uses 512-byte sectors with 64, 4 and 1
sectors per cluster respectively, verifies the same file through each fresh
read-only remount, and preserves FAT12/FAT16 copies in the test root. The root
fixture is now 384 MiB to retain these images; its runtime allowance is three
minutes for the additional copies. `check-gpt-image.py` extracts and runs
read-only host fsck.fat on all three formats, then independently reads and
compares each marker with mcopy. All guest and host checks passed in
`build/fat-variants-validation.log` and `build/fat-variants-host-validation.log`.
The saved root is `build/fat-variants-result.img`. This covers the formatter
capacity change across these three representative layouts, not every FAT
geometry or firmware compatibility case.

An EFI entry path is now implemented and firmware-tested. The port has
LoongArch EFI type bindings, a PE32+ header/startup assembly, a linker script,
and relative ELF relocation support adapted from the release's EFI loaders.
The build rejects unresolved symbols and relocation types the startup cannot
handle. It checks the generated executable's LoongArch machine type and EFI
application subsystem. The filename and machine type follow
[UEFI 2.11 table 3.2](https://uefi.org/specs/UEFI/2.11/03_Boot_Manager.html).
The installed LLVM cannot directly emit a LoongArch UEFI object, so this path
links ELF and extracts the PE-header-bearing loadable sections.

`make check-efi-probe` builds a **firmware ABI probe, not an OS loader**, and
boots it using QEMU's installed EDK2 firmware. The checker extracts the disk
created by the GPT/FAT test, installs the probe at
EFI/BOOT/BOOTLOONGARCH64.EFI on a temporary copy, and starts QEMU without
`-kernel`. Firmware loads the application, which checks zeroed BSS and a
relocated global pointer, prints through firmware console services and calls
firmware shutdown. This passed with the existing guest-created disk:

```sh
python3 tools/build-efi-probe.py
python3 tools/check-efi-probe.py --image build/fat-variants-result.img
```

Evidence is `build/efi-probe-build.log`, `build/efi-probe-validation.log` and
`build/efi-probe-test.log`. The checker uses private copies of writable firmware
variables and disk media; firmware code is read-only. This probe alone does
not establish OpenBSD kernel boot through EFI. The development kernel loader
described below now exercises that separate path; installation and release
media remain incomplete.

The EFI probe also exercises the loaded-image and simple-filesystem protocols
on its actual boot volume. It opens the guest-written marker, seeks to check
its size, reads and compares all 65,553 bytes in chunks, and verifies EOF.
It queries GetMemoryMap, allocates a pool buffer with descriptor headroom,
retries a growing map, validates descriptor version/stride/alignment and the
presence of conventional memory, then frees the buffer. Both checks passed
through QEMU EDK2 before firmware shutdown, with markers EFI_FILE_OK and
EFI_MEMORY_MAP_OK in `build/efi-probe-test.log`; the run summary is
`build/efi-services-validation.log`. ExitBootServices and kernel handoff have
not been attempted by this probe.

The newer full native-kernel build completed successfully and its saved disk
is `build/native-kernel-current.img` (build evidence:
`build/kernel-current-test.log` and `build/kernel-current-validation.log`).
The extracted `build/bsd.native` has SHA256
`7dca3101656aa9bae4ac63a917dd268ce905d50bd95488489169a0ce8d0c0ad1`.
This exact artifact passed 20 boot tests: static/shared crypto, IPv4 TCP,
15 persistent-storage phases across virtio/AHCI/NVMe/USB3/USB2, IPv6 ICMP/TCP
with MSI-X, System V IPC/FIFOs, and FAT/ISO mount/read/write operations.
Independent host network data verification, FAT readback and fsck.fat passed.

Run summaries are `build/native-current-boot-validation.log`,
`build/native-current-network6-validation.log`,
`build/native-current-ipc-validation.log`, and
`build/native-current-filesystems-validation.log`. Per-boot console/QMP logs
use the same native-current prefix. The native-kernel boot checker now accepts
`--log-prefix` so subsequent artifact checks can retain separate evidence.
The preceding native kernel is retained as `build/bsd.native-relinked`.

This newer native build captured sources before the PTY, BPF, vnode-disk and
MFS configuration additions. Those remain validated with cross-built kernels.
A complete native base build, native compiler rebuild and full installation
remain incomplete.

Firmware platform-table discovery exposed an important EFI limitation. The
installed QEMU EDK2 logs an internal DTB, but does not publish FDT_TABLE_GUID
in the EFI configuration table. The probe now reports EFI_FDT_UNAVAILABLE
explicitly. It finds the published ACPI 2.0 RSDP and verifies its signature,
revision, both checksums and nonzero XSDT address. It then completes the
existing boot-volume, memory-map and shutdown checks. This passed in
`build/efi-platform-validation.log`; it establishes ACPI root-table discovery,
not ACPI device support or kernel handoff.

The probe can inspect a published FDT with the release standalone parser if
one is provided, but that path has not passed on this firmware. The stricter
`--require-fdt` option was tested and fails here with the explicit missing-tree
reason (`build/efi-require-fdt-validation.log`). Earlier FDT-only attempts are
recorded in `build/efi-fdt-initial-test.log` and
`build/efi-fdt-detail-validation.log`. The QEMU-specific loader below addresses
this gap using QEMU's ROM tree, independently of the internal firmware DTB.
The probe build now discards unused parser/library sections and explicitly
retains its embedded PE header.

A further native kernel build is running from the latest configuration,
including PTYs, BPF, vnode disks and MFS. Its logs use `kernel-latest`; the
intended saved disk is `build/native-kernel-latest.img`. It is not yet a
validated replacement for the completed native-current artifact.

The development EFI loader now boots the OpenBSD kernel and runs userland
through QEMU EDK2 without `-kernel`. It opens `/bsd.elf` on its EFI system
partition, checks the ELF machine, segment bounds and executable entry,
allocates and loads the kernel, obtains the EFI memory map and exits boot
services. A versioned physical-address handoff supplies the map, platform
tree, firmware table pointers and single-user boot arguments. Kernel memory
initialization preserves loader allocations, runtime services and ACPI RAM,
then makes boot-services and conventional RAM available to UVM.

For this defined QEMU platform, the loader copies the real tree from physical
0x100000 into retained loader memory. QEMU 11.0.1 installs that ROM tree for
firmware boots too; see its
[virt-fdt-build.c](https://github.com/qemu/qemu/blob/v11.0.1/hw/loongarch/virt-fdt-build.c)
and [virt.h](https://github.com/qemu/qemu/blob/v11.0.1/include/hw/loongarch/virt.h).
The EFI map determines RAM availability; the tree supplies interrupt-controller,
UART, PCI and other device descriptions. This is QEMU-specific device discovery,
not a hardware ACPI attachment implementation.

Validation passed with 512 MiB and 8 GiB guests: firmware kernel loading,
EFI memory handoff, controller/PCI/virtio attachment, FFS root mount,
static/shared SHA256, big integers, AES-GCM and Ed25519, and synced guest
poweroff confirmed through QMP. The same kernel also passed the direct-boot
crypto regression. Evidence is `build/efi-kernel-crypto-validation.log`,
`build/efi-kernel-highmem-validation.log` and
`build/efi-direct-regression-validation.log`, with corresponding console/QMP
logs. The validated cross-built kernel is BRINGUP #58.

```sh
python3 tools/build-efi-probe.py --loader
python3 tools/build-efi-kernel-media.py --image build/fat-variants-result.img
python3 tools/check-user.py qemu-system-loongarch64 build/crypto-test.img \
    --efi-media build/efi-kernel-media.img --log-prefix efi-kernel-crypto
```

`make check-efi-kernel` builds its prerequisite GPT/FAT and crypto fixtures.
This remains a development loader: it expects a kernel at physical 2 MiB
with all loaded segments below 32 MiB, reads only `/bsd.elf` on the ESP,
passes `-s`, and uses a separate test root disk. Root selection is answered by
the test harness. FFS kernel loading, boot configuration,
installer/upgrade integration and release media remain outstanding. The
validated native kernel artifacts above do not yet include this EFI handoff.

EFI boot now seeds the kernel's `.openbsd.randomdata` using the firmware RNG
protocol, following the release's `PT_OPENBSD_RANDOMIZE` convention. The
linker emits a separate randomization program header; the loader bounds it
inside a non-executable loaded segment and calls GetRNG before entering the
kernel. The version-2 handoff sets `RB_GOODRANDOM` only after that call succeeds.
The EFI RNG binding is adapted from the release RISC-V loader. No random
bytes are printed or saved by the test harness.

`--require-efi-entropy` supplies QEMU's virtio RNG backed by host `/dev/urandom`
and requires both EFI_RANDOM_OK and the kernel's good-seed acknowledgment,
with no missing-loader-entropy warning. This is enabled by `make check-efi-kernel`.
The RNG-present boot, RNG-absent boot and direct-ELF regression all passed
static/shared crypto and synced poweroff with BRINGUP #59. Evidence:
`build/efi-rng-validation.log`, `build/efi-rng-absent-validation.log` and
`build/efi-rng-direct-validation.log`. The absent-device run explicitly reports
EFI_RANDOM_UNAVAILABLE and retains the kernel's entropy warnings; firmware
RNG failure is never represented as successful seeding. This does not yet
provide a persistent `/etc/random.seed` boot flow or kernel address randomization.

`make check-efi-devices` now runs the firmware boot path through the existing
crypto, IPv4/IPv6 network and persistent FFS storage fixtures. Its runner,
`tools/check-efi-kernel.py`, accepts `--media` and `--log-prefix`; `--storage`
adds audit/write/reboot/read phases for virtio, AHCI, NVMe, USB 3 and USB 2.
Each boot requires firmware entropy, EFI handoff, the fixture's runtime checks
and synced poweroff. Network payloads are independently verified by the host;
storage read phases use the disk retained by the preceding write boot.
The initial run is in progress in `build/efi-platform-devices-validation.log`,
with individual `efi-platform-*` console/QMP logs and retained written disks.
Its crypto, IPv4 and IPv6 phases have passed; the full firmware device matrix has
not yet completed. This does not change the earlier direct-boot results.

The development EFI loader can now read `/bsd` from FFS on a whole-disk
OpenBSD label. It connects firmware controllers before enumerating block-I/O
handles, validates the disklabel/checksum and partition-a bounds, and supplies
a read-only block adapter to the unchanged release `ufs.c`/`ufs2.c` readers.
EFI transfers use page-aligned bounce buffers. The initial supported layout
uses 512-byte sectors and a label at sector 1; GPT/MBR-contained labels,
explicit boot-device selection and persistent seed-file handling remain to be
integrated. The existing `/bsd.elf` ESP path remains a development fallback
when no FFS kernel is found.

`make check-efi-ffs` stages the crypto root with `/bsd`, and an ESP with only
the loader: the builder deletes `/bsd.elf` from that ESP. The checker requires
EFI_FFS_KERNEL, firmware entropy, userland crypto and clean poweroff. The FFS1
virtio fixture passed in `build/efi-ffs-validation.log`; FFS2 reader linkage is
present but does not yet establish successful FFS2 boot. The test uses separate
root and EFI disks, not finished installation media.

The broader firmware matrix passed crypto, IPv4/IPv6 and all persistent-storage
phases on virtio, AHCI and NVMe. USB3 revealed a harness assumption: its disk
attaches after the EFI disk and becomes sd1, while the harness selected sd0.
`build/efi-platform-usb3-audit-test.log` records the resulting wrong-root boot.
USB EFI persistence remains unverified until the harness selects the actual
root disk and repeats those phases.
The new loader also passed its ESP fallback regression in
`build/efi-ffs-fallback-validation.log`. An FFS-root-on-AHCI attempt did not find
`/bsd` (`build/efi-ffs-ahci-test.log`); firmware-side AHCI file loading is not
validated. This is separate from the completed kernel AHCI I/O checks after
loading the kernel from the virtio ESP.
The EFI USB harness now selects sd1 and uses matching block/raw device nodes
with the release's 64-minor disk-unit stride. The storage script accepts its
root disk explicitly for fsck and read-write remounts. The corrected USB3 audit
and write phases have passed, including all five fsck phases; USB3 read and the
USB2 cycle are still running in `build/efi-usb-persistence-validation.log`.
A direct-boot sd0 write/reboot/read regression also passed in
`build/storage-root-selection-validation.log` and
`build/storage-root-selection-read-validation.log`. These checks require the
actual fsck completion output, not just the script's success marker.

The corrected USB EFI persistence run completed: USB3 and USB2 both passed
FFS audit, write, reboot/read, all fsck phases, MSI-X checks and synced poweroff.
`build/efi-usb-persistence-validation.log` ends with EFI_USB_PERSISTENCE_OK.
Together with the earlier firmware runs, all five tested storage controller
configurations now have persistent-I/O evidence for the ESP-loaded kernel.

The retained native Perl build stopped while linking Compress::Raw::Zlib:
the bootstrap libz archive was compiled as PIE, which produced relocations
unsuitable for that shared extension. `tools/build-libz.py` now builds PIC
objects and checks a shared link of every archive member. The rebuilt archive
also passed a separate shared-extension link check. Update media installs this
archive before resuming Perl from `build/native-perl-resumed.img`; the new run
uses `native-perl-zlib` logs and saves to `build/native-perl-zlib.img`. Its target
runtime validation now includes a Compress::Raw::Zlib compression round trip.
The native Perl build/install/export has not yet completed, so the full world
build is still waiting for it. The source/archive remains a bootstrap dependency;
this fix does not claim a completed native base-system rebuild.

The EFI FFS adapter now locates an OpenBSD partition in a primary GPT. It
validates the header revision/size, header CRC, entry geometry and bounds,
partition-array CRC, the unique OpenBSD partition and overlap with other
partitions. It then reads the contained disklabel and checks partition a
against its GPT container. Disklabel partition offsets remain absolute disk
sectors, as required by the release format. The existing whole-disk-label
path is retained. This implementation currently uses 512-byte sectors and
requires a valid primary GPT; it does not implement backup-GPT recovery or
legacy MBR partition discovery.

`make check-efi-gpt` builds a single virtio disk containing the EFI loader in
the FAT ESP and `/bsd` plus the crypto userland on the OpenBSD FFS1 partition.
There is no kernel file on the ESP. The fixture derives its GPT/ESP from the
guest-created test disk and places a host-built FFS image at the OpenBSD
partition offset with an adjusted disklabel checksum. It is a boot fixture,
not installation/release media. `--efi-boot-root` boots that same root disk
through private EDK2 firmware variables without a separate EFI disk or QEMU
`-kernel`. Automatic FFS-root selection is supplied by the UID handoff below.
The single-disk boot passed firmware entropy, FFS kernel loading, root mount,
static/shared crypto and synced QMP-confirmed poweroff. The suite also passed
negative tests for damaged primary-header and partition-array CRCs, requiring
EFI_GPT_REJECTED and no kernel entry. These negative roots are read-only and
use a separate intact loader-only EFI disk: EDK2 otherwise repairs GPT from
its backup, or refuses to start the loader when that repair cannot be written.
Evidence is `build/efi-gpt-suite-validation.log` (EFI_GPT_OK), the `efi-gpt`
console/QMP logs, and the `efi-gpt-header-crc`/`efi-gpt-array-crc` logs.
The whole-disk-label regression also passed in
`build/efi-gpt-raw-validation.log`.

EFI FFS boot now passes the loaded filesystem's eight-byte disklabel UID in
the version-3 bootinfo. The kernel copies it to the release's `bootduid` before
MI autoconfiguration. Existing `setroot()` then finds the matching attached
disk and uses partition a; no architecture-specific disk enumeration or fixed
sd number is needed. The ESP-only development fallback and direct ELF entry
still use interactive root selection when no disk UID is available.

BRINGUP #60 passed automatic root selection with the GPT boot disk as sd0,
and again with an extra read-only virtio disk before it, making the root sd1.
Both selected the same UID, entered userland and passed crypto/synced poweroff
without root or swap selection prompts. Evidence is
`build/efi-duid-validation.log` and `build/efi-duid-reordered-validation.log`.
The direct-ELF regression passed in `build/efi-duid-direct-validation.log`.
`--require-auto-root` removes the harness's root/swap answers and rejects those
prompts; `--preceding-disk` exercises the reordered virtio fixture. The GPT
suite now includes that ordering test. The loader still enters single-user
mode; a full boot-device selector,
boot configuration and installer integration remain unfinished.

The EFI loader now prefers the whole disk matching the loaded EFI executable's
device path before scanning other FFS disks. Path comparisons follow bounded
node lengths and stop at the disk path's end. Other disks remain a fallback
for the separate-ESP development fixture. This avoids selecting another disk's
`/bsd` merely because firmware connected it first.

A regression disk containing a deliberately invalid `/bsd` is attached before
the real GPT disk, with earlier firmware boot priority. The previous loader
selected that decoy and failed its ELF-header check
(`build/efi-boot-choice-before-test.log`). The new loader selected the intended
firmware disk, found its UID as sd1, and passed crypto/synced poweroff
(`build/efi-boot-choice-validation.log`). The separate-ESP FFS fallback also
passed in `build/efi-boot-choice-fallback-validation.log`. The GPT suite now
uses that decoy disk for its reordered-disk test.

The further native kernel build completed successfully in
`build/native-kernel-latest.img` with logs `build/kernel-latest-test.log` and
`build/kernel-latest-validation.log`. Extracted `build/bsd.native` SHA256 is
`7cf8ad48e17edcc58d09071124ba910cc4a456700f8b9ad39cad58eb2a6c3fd4`.
This build includes PTY, BPF, vnode-disk and MFS support but predates the EFI
handoff changes. Its expanded boot/device validation completed in
`build/native-latest-boot-validation.log` and
`build/native-latest-features-validation.log`. All 25 boots passed: crypto,
IPv4, 15 persistent-storage phases, PTY, BPF, tcpdump, IPC, newfs/MFS, vnode
disk, FAT/ISO and IPv6, including the independent host checks.
The preceding validated kernel is retained as `build/bsd.native-current`.

`make check-efi-gpt2` now exercises EFI loading of `/bsd` and the root filesystem
from FFS2 on the combined GPT disk. The fixture builders accept `--ffs-version`
(1 remains the default), and the loader reports the reader that actually
succeeded with EFI_FFS_FORMAT. The check requires FFS2, automatic UID-based
root selection, firmware entropy, a complete guest `fsck_ffs -fn` audit,
static/shared crypto and synced poweroff.

The host makefs adaptation now uses the standard 64 KiB FFS2 superblock location
and reserves the corresponding space. It also initializes format metadata
shared by FFS1/FFS2 as release newfs does: cylinders per group, rotational-table
format, positions, sectors per fragment and inode format. Unmodified makefs's
compact FFS2 layout was unreadable by the release standalone reader; subsequent
fsck checks exposed the missing metadata. The adaptation asserts its source
matches and leaves downloaded upstream files pristine.

The corrected FFS2 boot and all five fsck phases passed in
`build/efi-ffs2-final-validation.log`. Earlier incomplete image attempts are
recorded in `efi-ffs2`, `efi-ffs2-corrected` and `efi-ffs2-audited` logs and are
not successful filesystem-audit evidence. Both raw and block device nodes are
included because release fsck needs both. FFS2 is still a development boot
fixture; installer and release integration remain incomplete.
The final FFS1 regression also passed a complete fsck audit, crypto and poweroff
in `build/efi-ffs1-final-validation.log` after the makefs changes.

The complete native libc build finished and its normal, profiled, shared and
relink archives were installed in the guest. Shared/static clients passed
allocation, errno, signal-preserving longjmp, native TLS, binary128 and stack
protector checks (`build/native-libc-validation.log`, saved
`build/native-libc.img`). The initial tag-generation pipeline lacked egrep,
so its success marker alone did not establish complete installed tags.

`tools/build-libc-tag-updates.py` installs the missing grep/egrep dependency,
regenerates and reinstalls tags in that retained build, and verifies assembly
entries for setjmp and sigsetjmp before rerunning all four libc clients.
This passed with NATIVE_LIBC_TAGS_OK and synced shutdown in
`build/native-libc-tags-validation.log`; the corrected saved image is
`build/native-libc-complete.img`. Fresh native-libc source media and its build
script now supply grep/egrep as well. This validates native libc, not the
still-incomplete full native world or self-hosted compiler build.

`tools/build-kernel-updates.py` now prepares port overlays and the native kernel
build script for a retained guest tree. The current run applies them to
`build/native-kernel-latest.img`, retaining compiled objects where dependencies
permit, and saves to `build/native-kernel-efi.img`. It is compiling in
`build/kernel-efi-native-test.log`; completion and boot validation are pending.
The GPT fixture builder accepts `--kernel` so the eventual guest-built ELF can
be tested through EFI without substituting the cross-built artifact.

The EFI loader now builds and installs through native BSD make under
`sys/arch/loongarch64/stand`, producing `/usr/mdec/BOOTLOONGARCH64.EFI`.
`make check-native-efi-build` supplies the port sources and bootstrap objcopy
and checks the link, undefined symbols, installation and synced shutdown.
`make check-native-efi-boot` extracts that installed binary, validates its PE
headers and boots it from the combined GPT/FFS2 fixture.

The native link/install passed in `build/native-efi-checked-validation.log`;
the incremental build and repeated symbol audit passed in
`build/native-efi-final-validation.log`, saving `build/native-efi-final.img`.
Both installed binaries have SHA256
`4c8ca6fc0be773de5974dff1771e9fbfb9998a9c2fb4c3f068498f611c6326e2`.
The initial `native-efi-test.log` is insufficient symbol-audit evidence: an
unset NM variable was corrected, and command failures now stop the build.

The extracted native loader passed FFS2 loading, firmware entropy, automatic
root selection, all five fsck phases, static/shared crypto and clean poweroff
in `build/native-efi-boot-validation.log`. This test used cross-built kernel
BRINGUP #60; the native kernel including EFI support is still building.
The compiler and objcopy used inside the guest are bootstrap tools; this is
not yet a complete compiler self-build or a finished OS release. Package
builds and public mirror deployment remain deferred until the OS is ready.

The native EFI validator also accepts paired `--kernel-image` and
`--kernel-build-log` options. It requires a completed, synced native build,
extracts `/bsd.native` to `build/bsd.native-efi`, validates the LoongArch ELF
header and prints its hash before testing the guest-built loader/kernel pair.
It does not overwrite the previously validated `build/bsd.native` artifact.
`--storage` additionally tests EFI IPv4/IPv6 networking and persistent FFS
on virtio, AHCI, NVMe, USB 3 and USB 2; `--log-prefix` keeps runs distinct.
For the pending native EFI kernel build, the intended command is:

```
python3 tools/check-native-efi.py \
  --image build/native-efi-final.img \
  --build-log build/native-efi-final-test.log \
  --kernel-image build/native-kernel-efi.img \
  --kernel-build-log build/kernel-efi-native-test.log \
  --gpt-image build/fat-variants-result.img \
  --log-prefix native-efi-chain --storage
```

The validator rejects incomplete kernel logs before extraction. The complete
native loader/kernel chain is not yet validated; its kernel build is pending.

`make check-futex` builds and runs the unmodified release
`regress/sys/kern/futex/futex.c` and its release helper header. It checks
invalid operations/pointers, mismatched values, timeouts, signal interruption,
thread wakeups, file-backed and anonymous shared futexes across fork, and
private-futex isolation. Assertions remain enabled. The fixture requires the
success marker and synced shutdown, and treats an assertion/command failure
as a failed run.

The cross-built static regression executable passed on the guest-built kernel
`build/bsd.native` (SHA256 `7cf8ad48e17edcc58d09071124ba910cc4a456700f8b9ad39cad58eb2a6c3fd4`)
in `build/native-futex-validation.log`. This is one upstream regression on
the current uniprocessor port, not evidence of SMP correctness or completion
of the full upstream regression suite.

The native-built EFI loader completed the expanded device run in
`build/native-efi-devices-validation.log`: combined GPT/FFS2 boot and fsck,
crypto, IPv4/IPv6 TCP, and all 15 persistent-storage phases across virtio,
AHCI, NVMe, USB 3 and USB 2. This still uses cross-built kernel BRINGUP #60;
the native EFI kernel build remains pending.

The release `usr.sbin/installboot` now selects its existing EFI implementation
for LoongArch rather than the unimplemented stub. The small source adaptation
sets `BOOTLOONGARCH64.EFI` and `bootloongarch64.efi`; the release GPT discovery,
FAT mounting, loader copying and startup.nsh handling are retained. These
files retain their upstream revision identifiers for comparison at upgrades.
Softraid and EFI NVRAM boot-manager support are not enabled by this change.

`python3 tools/build-base-programs.py installboot` cross-builds the adapted
program. `tools/build-installboot-image.py` accepts `--gpt-image` (a saved
GPT-formatting guest image containing `/nested.img`) and `--loader` (the EFI
binary), stages a disposable disk and checks installation and remounted file
contents. Run it with `tools/check-user.py ... build/installboot-test.img`.
The current run used `--gpt-image build/fat-variants-result.img` and the
previously boot-validated native EFI loader. It passed in
`build/installboot-fixed-validation.log`, saving `build/installboot-result.img`.
The initial fixture lacked `/tmp` and failed explicitly; it is corrected.
Independent host extraction from the saved GPT disk verified that both
`efi/boot/bootloongarch64.efi` and `efi/openbsd/bootloongarch64.efi` exactly
match the installed source loader. This validates EFI installation onto an
existing GPT/ESP, not the complete OS installer or release media.

The GPT boot-fixture builder now accepts `--preserve-esp`. It extracts the
saved guest `/nested.img` and adds the FFS root without installing a loader
or changing ESP files. This permits testing the loader actually written by
`installboot`, rather than replacing it with a host copy before boot.

`build/installboot-result.img` passed this path with FFS2 in
`build/installboot-boot-validation.log`: EFI loaded `/bsd`, supplied entropy,
selected the root by UID, completed all five fsck phases, ran static/shared
crypto and powered off cleanly. Independent comparison verified the complete
64 MiB ESP was byte-identical before and after adding the FFS root (SHA256
`c7f830d8c49ee5350b12a07a8f6fc09814a37d7fd5fac974ea278250a90a29c0`).
This uses the guest-built EFI loader and cross-built kernel #60. The root
filesystem is still a host-built test fixture; this is not a full fresh OS
installation test.

`make check-installboot` now automates the installation-to-boot checks.
`tools/check-installboot.py` accepts `--gpt-image`, `--loader` and `--kernel`
for retained artifacts. It runs guest installboot, extracts the saved disk,
checks both installed EFI copies independently, preserves and compares the
entire ESP, then boots the added FFS2 root with entropy, automatic root
selection, filesystem audit and crypto checks. The complete automated run
passed in `build/installboot-suite-validation.log` using the guest-built EFI
loader and cross-built kernel #60. The make target defaults to the cross-built
loader, so its success alone does not claim native toolchain self-hosting.

The installboot suite now runs `installboot -p` before installation, exercising
EFI filesystem creation through the release newfs dispatcher and disk-UID
resolution. The fixture supplies `/dev/diskmap` (character major 90, minor 0),
required by libutil opendev for UID paths. It writes a sentinel file before
preparation and requires its absence afterward, in addition to loader-content
checks, so retaining an old filesystem cannot masquerade as successful newfs.

The first preparation attempt lacked diskmap: newfs failed, while installboot's
release helper returned success and the old FAT filesystem still booted.
`build/installboot-prepare-validation.log` is therefore not formatting evidence.
The corrected run in `build/installboot-prepare-fixed-validation.log` passed
UID-based newfs, sentinel removal, loader installation, host comparison and
FFS2 boot/filesystem/crypto checks. Full installer and native world completion
remain pending.

The EFI installboot adaptation now propagates formatter failure: a nonzero
`system(newfs)` status returns failure from `create_filesystem`, and both GPT
and MBR preparation paths exit unsuccessfully when formatting fails. Previously
the release code only checked whether system itself failed to start and ignored
the formatter's exit status; its preparation caller also discarded errors.

The automated fixture temporarily hides diskmap to force the observed UID
failure and requires a nonzero preparation result, then restores diskmap and
requires successful preparation, sentinel removal, installation and boot.
This passed with INSTALLBOOT_ERROR_OK and INSTALLBOOT_BOOT_OK in
`build/installboot-errors-validation.log`. The change is limited to filesystem
creation error propagation; it does not claim a complete audit of every error
path in the upstream installer.

LoongArch now has `etc/etc.loongarch64/MAKEDEV.md`, its generated `MAKEDEV`,
and the generated architecture manual page. The description is adapted from
the release RISC-V file, matching the port's device-switch numbering while
omitting the unused firmware, APM and bktr slots. These device names do not
assert that every associated driver is enabled or implemented.

`make check-makedev` uses release OpenBSD m4 in the guest to generate the
script and manual, then creates representative standard, disk, diskmap,
serial and PTY devices. A C checker inspects their device types and major/minor
numbers, including sd1's 64-minor stride and vnode ESP partition i. The test
uses kernel sysctl for partition count and release account databases for
ownership changes. It passed with synced shutdown in
`build/makedev-final-validation.log`, saving `build/makedev-result.img`.
The committed generated files were extracted from that successful image.
Earlier fixture attempts lacked /tmp, support utilities or the password
database; those failures are not successful MAKEDEV evidence.

GNU m4 is not a substitute for the release generator: it leaves the templates'
BSD `expr` expansions unevaluated. To refresh generated files after changing
MAKEDEV.md, run the guest check and extract `/MAKEDEV` and `/MAKEDEV.8` from
the saved image using the host ffs-cat tool. Native source builds use the
release `etc/Makefile.inc` generation rules. Full machine-specific /etc
configuration and release distribution integration remain unfinished.

The native kernel including EFI support completed in
`build/kernel-efi-native-validation.log`, saved as `build/native-kernel-efi.img`.
Its first EFI boot passed root selection, filesystem and crypto checks but
correctly failed the entropy requirement: the retained object directory's
`ld.script` was older in content but newer in timestamp than the updated
source, so it omitted PT_OPENBSD_RANDOMIZE. That first validation log
`build/native-efi-chain-validation.log` is not a complete passing EFI check.

The native kernel build script now compares generated and source linker-script
contents and removes stale output before make. The retained-link updater also
copies the current script and forces a relink without recompiling objects.
That repair passed in `build/kernel-efi-relink-validation.log`, saving
`build/native-kernel-efi-relinked.img`. Extracted `build/bsd.native-efi` has
SHA256 `9c953a5b933aadcb5f13ced16b4fb80539cedc80392b14c8767004a3a5f02c42`
and contains the expected OPENBSD_RANDOMIZE program header.

The repaired guest-built kernel with the guest-built EFI loader passed FFS2
boot, firmware entropy (including the kernel's good-seed report), UID root
selection, all fsck phases, crypto and synced shutdown in
`build/native-efi-chain-fixed-test.log`. The wider networking/storage run is
still active in `build/native-efi-chain-fixed-validation.log`; completion is
not yet claimed. These are native kernel/loader builds using bootstrap compiler
tools, not a completed compiler self-build or full OS release.

The machine-specific /etc defaults are now present for distribution staging:
`login.conf`, `disktab` and the empty `sysctl.conf` retain the release RISC-V
contents; `ttys` enables the 115200 serial console and leaves display consoles
disabled for the current QEMU setup. `fbtab` retains only serial-console
ownership handling. This preserves standard login resource limits rather than
shipping the enlarged limits used by bootstrap build fixtures.

The unchanged defaults were compared byte-for-byte with the release source,
and the tty entries checked to enable only console. These files have not yet
been validated as part of a complete multi-user installation. The disktab
ramdisk/miniroot definitions are source defaults, not evidence that matching
installer media have been built. GENERIC/release integration and complete
installation/upgrade tests remain pending.

The repaired native EFI chain's expanded validation is now complete:
`build/native-efi-chain-fixed-validation.log` ended successfully with
EFI_NETWORK_OK, EFI_STORAGE_OK and NATIVE_EFI_CHAIN_OK. All 19 boots passed:
combined GPT/FFS2 boot and full filesystem audit, crypto, IPv4/IPv6 TCP with
host payload verification, and audit/write/reboot-read phases for virtio,
AHCI, NVMe, USB 3 and USB 2. Firmware entropy and synced shutdown were required.

The validated pair is `build/bsd.native-efi` (SHA256
`9c953a5b933aadcb5f13ced16b4fb80539cedc80392b14c8767004a3a5f02c42`) and
`build/BOOTLOONGARCH64.native.EFI` (SHA256
`4c8ca6fc0be773de5974dff1771e9fbfb9998a9c2fb4c3f068498f611c6326e2`).
Both were built in OpenBSD using bootstrap compiler tools. Full base-system
and compiler self-builds, SMP, remaining device support, complete multi-user
installation and release media are still unfinished.

`make check-compiler-build` now stages a separate 64 GiB native compiler-build
image from the full source/bootstrap tree. Its script runs the release
`gnu/usr.bin/clang` object traversal and build, including TableGen and the
selected target tools, then requires the resulting Clang and LLD to compile,
link and run C and C++ programs, including C++ containers and exception
unwinding. It checks the compiler's target triple and saves the
guest disk after shutdown. This is independent of the Perl prerequisite for
the top-level world build and does not replace that full build.

The first attempt is in progress: image staging is logged in
`build/compiler-image-build.log`, with the subsequent guest run directed to
`build/compiler-build-validation.log` and `build/compiler-build-test.log`.
It uses the validated `build/bsd.native-efi` kernel and an 8 GiB guest memory
limit. Script syntax and host Python checks passed; no successful compiler
self-build is claimed yet. The fixture has a 24-hour runtime deadline and
preserves its final disk as `build/native-compiler-result.img` for investigation
or continuation after a failed build. It does not install over the bootstrap
compiler before validation.

If that run stops, wait for its checker to finish saving the disk before using
`tools/build-compiler-updates.py`. This stages the current compiler overlays,
adapted Clang driver and build script without replacing `/usr/obj`. For example:

```
python3 tools/build-compiler-updates.py --output build/compiler-updates-next.img
python3 tools/check-user.py qemu-system-loongarch64 build/native-compiler-result.img \
    --kernel build/bsd.native-efi --source-image build/compiler-updates-next.img \
    --require-native-compiler --save-image build/native-compiler-next.img
```

The resumed run requires the archive-tool prerequisite marker and all four
completion/runtime markers, 8 GiB RAM and
24-hour deadline as the initial build. Choose distinct saved-image and update-media
paths when retaining older results or while media is mounted. Update-image
construction, extraction comparisons for the script and adapted driver, shell
syntax, Python compilation, and rejection of a missing source disk passed.
A resumed compiler run has not yet been exercised; the initial build is still
running. The build script now exports `MAKECONF` so child make processes receive
the bootstrap build-user configuration.

The bring-up kernel now includes the unmodified release `em` PCI network driver.
`make check-network-em` exercises QEMU's `e1000` device (8086:100e), selecting
`em0` in the same release-ifconfig/route/ping fixture used for virtio networking.
Both IPv4 and IPv6 tests passed, including host verification of the 256 KiB TCP
request and guest verification of the transformed response, with clean shutdown.
The driver attached on PCH INTx IRQ 19. The existing virtio/MSI-X network test
also passed after the fixture change. Evidence is in
`build/em-ipv4-validation.log`, `build/em-ipv6-validation.log` and
`build/em-virtio-regress-validation.log`.

These tests used the newly cross-built kernel; the previously validated native
kernel artifact predates this device addition. They do not establish support for
other Intel adapters, long-duration traffic, hardware offloads or physical
LoongArch hardware. Native Perl and compiler builds remain in progress.

`make check-dhcp` now tests automatic IPv4 configuration on both virtio and
QEMU e1000. The bootstrap tools cross-build the unmodified release libevent
and dhcpleased sources, including the release yacc-generated configuration
parser. The dedicated image supplies the release account database, BPF device,
root mount configuration and lease directory. The daemon runs its normal
privilege-separated engine/frontend processes. No static address or default
route is installed by the DHCP test script.

Both final runs passed DHCP discovery/request/acknowledgment, address assignment,
default-route lookup, three successful pings, the host/guest-verified 256 KiB TCP
exchange and clean daemon/system shutdown. The verifier requires the DHCPACK,
Bound state and expected default gateway as well as the data-transfer markers.
Logs: `build/dhcp-virtio-final-validation.log` and
`build/dhcp-em-final-validation.log`. Static IPv6/MSI-X networking also passed
in `build/dhcp-static-regress-validation.log`. Libevent's complete bootstrap
archive passed a whole-archive shared-link check, and Python/shell syntax checks
passed. Initial fixture failures due to missing mount tools and fstab were fixed
before these successful runs.

This establishes initial DHCP lease acquisition in the cross-built development
kernel, not lease renewal/rebinding, DNS resolver integration, full multi-user
startup or a native-built distribution. Native Perl and LLVM builds are still
running independently.

The Perl zlib retry stopped later in Encode, before installation or runtime
validation. Its nested Byte Makefile regenerated with `PERL=../../miniperl`
instead of the required `../../../miniperl`, then failed to run the interpreter.
The completed checker retained `build/native-perl-zlib.img`; the failure is in
`build/native-perl-zlib-test.log`. This run is not a successful Perl build.

`tools/build-perl-updates.py --resume-build` now produces `build/perl-resume.img`.
The resume script skips Configure and generator bootstrap, removes only the
retained Encode hierarchy's generated Makefiles, and continues the build while
preserving core and other extension objects. The normal configure path removes
all generated extension Makefiles after Configure so nested retries cannot reuse
stale relative interpreter arguments. The pristine release's cpan/dist/ext trees
were checked to contain no files named Makefile; source Makefile.PL files remain
untouched. Shell/Python syntax and update-image construction passed.

A resume from the saved disk is active with logs
`build/native-perl-encode-test.log` and `build/native-perl-encode-validation.log`,
and will save `build/native-perl-encode.img`. It has passed the previous Encode failure point: the Byte subdirectory now
invokes `../../../miniperl`, generates its encoding tables and compiles
`byte_t.c` and `Byte.c`. This validates the nested interpreter-path repair;
the complete Perl build, installation and runtime/export are still pending.

The DHCP fixture now starts the unmodified release `resolvd` alongside
`dhcpleased`. Both virtio and e1000 runs confirmed that the routing-socket DNS
proposal produces `nameserver 10.0.2.3` in `/etc/resolv.conf`, and then passed the
existing address/default-route, ping and host/guest TCP checks. The verifier
requires `DHCP_RESOLVER_OK` in addition to DHCPACK and Bound state. The fixture
terminates resolvd with SIGTERM after testing and accepts that expected wait
status; dhcpleased exits through its normal shutdown path.

Evidence: `build/dhcp-resolver-virtio-validation.log` and
`build/dhcp-resolver-em-validation.log`. Release resolvd cross-compilation and
Python/shell syntax checks passed. This proves automatic resolver configuration,
not an external DNS lookup, DNS failure recovery, lease renewal, or complete
multi-user service startup. Native Perl and LLVM builds remain in progress.

The Perl runtime export now includes its shared library from `/usr/lib`.
Inspection of the retained target configuration showed `useshrplib=true`,
`glibpth=/usr/lib` and `libperl=libperl.so.27.1`; the release installer places
that library outside the module tree. Omitting it would leave the imported
interpreter unusable in the world-build guest. The export script validates the
configured path, archives the library and emits `PERL_SHARED_LIBRARY_EXPORT_OK`.
The importer rejects archives without exactly one regular shared libperl file.
Synthetic archive checks passed for a complete runtime and rejected missing or
multiple runtimes and unrelated paths; shell/Python syntax checks passed.

The active Perl resume still has the earlier validation script on its mounted
update media. After it finishes successfully, use the newly staged
`build/perl-export.img` (`tools/build-perl-updates.py --validate-only`) against
its saved disk to rerun runtime checks and produce the complete export before
resuming world. The new checker requires the shared-library export marker.
No complete runtime archive has been validated yet.

Native Perl has now built and installed successfully. The first completed build
passed the zlib round trip, module/arithmetic/fork-wait checks and syscall-generator
comparison, then failed only at archive creation because the bootstrap image
lacked pax. Fresh and update Perl images now include the release pax utility.
A validation-only run from that saved disk passed every check and exported the
interpreter, modules and shared libperl, then shut down cleanly. Evidence:
`build/native-perl-export-validation.log` and `build/native-perl-export-test.log`;
saved disk: `build/native-perl-export.img`.

The extracted `build/native-perl.tar` has SHA256
`e139bcd3444130c84ec1e0c86e97f92f94d92e42dd29dc6305af0093695883b7`.
It passed the world-import archive contract. The imported interpreter's dynamic
dependencies include libperl.so.27.1, libm.so.10.1 and libc.so.104.0. The complete
upstream Perl test suite has not been run; these are targeted native build and
runtime checks using bootstrap compiler tools.

The full release world build has been resumed from
`build/world-resumed-result.img` with `build/world-perl-updates.img`, using the
validated native EFI-capable kernel. Logs are `build/world-perl-test.log` and
`build/world-perl-validation.log`; the final disk will be saved as
`build/world-perl-result.img`. This new run is in progress, not a completed
base build or installable distribution. The separate compiler self-build also
remains in progress.

The first world run with native Perl completed source generators, object setup
and the release clean stage. It reached includes, where the imported interpreter
successfully generated libcrypto's object header and rpcgen generated RPC headers.
It then stopped because the world bootstrap lacked pax for header copying.
Evidence: `build/world-perl-test.log`; completed failure save:
`build/world-perl-result.img`. The world bootstrap now supplies release pax.

`tools/build-world-updates.py --resume-after-clean BUILD_LOG` can continue this
retained stage without repeating generator builds, object traversal and the
already completed clean. It requires generator/object success markers and the
subsequent `exec make includes` in the prior log. A guarded adaptation of the
staged top-level Makefile replaces only the clean invocation; the remaining
release build/install steps are retained. Fresh updates restore the original
release Makefile. Use this only with the corresponding retained disk and a fix
that does not require cleaning objects again; a final clean build is still
required for release validation.

Shell/Python checks passed, incomplete prior logs were rejected, and the staged
Makefile was verified to differ only at that clean rule. The update image contains
pax. A continuation from the saved disk is now running with
`build/world-pax-updates.img`; logs are `build/world-pax-test.log` and
`build/world-pax-validation.log`, with final save `build/world-pax-result.img`.
The resumed header-copy stage and complete base build are not yet validated.

The first pax continuation could not mount its update disk because the harness
tried compiling a device-node helper after the interrupted include installation
had removed system headers. Native-build startup now reuses an existing
`/dev/sd1a` block node and compiles that helper only if the node is absent.
The generated shell command and Python syntax were checked.

The retry from the original cleanly saved `build/world-perl-result.img` mounted
its update disk, passed Perl preflight, reused the completed clean stage and
passed the previously failing pax header-copy command. It is now installing C++
headers. Logs: `build/world-pax-fixed-test.log` and
`build/world-pax-fixed-validation.log`; intended final save:
`build/world-pax-fixed-result.img`. The full base build remains in progress.

The compiler validation script now additionally requires
`COMPILER_CXX_PROGRAM_OK:` from the newly built Clang/LLD compiling and running
a C++17 vector/string and exception-handling client. The already running first
build retains its earlier C-only script and checker; it cannot establish this
new C++ check. A subsequent retained-disk run with current compiler update media
is required. Shell syntax and Python compilation pass; execution with the
self-built compiler remains pending completion of that build.

QEMU `e1000e` (8086:10d3) is now covered by the same unmodified release em
driver. `make check-network-em-pcie` exercises IPv4 and IPv6; the checker
requires MSI attachment, three successful pings per address family and the
host-verified 256 KiB TCP exchange in each direction. `make check-dhcp-em-pcie`
also requires dhcpleased to reach Bound with the expected default gateway and
resolvd to install the offered nameserver. All three runs passed with clean
poweroff; evidence is `build/em-pcie-ipv4-validation.log`,
`build/em-pcie-ipv6-validation.log` and `build/dhcp-em-pcie-validation.log`.
These use the current cross-built kernel containing em, not the older saved
native EFI kernel. No physical Intel hardware, offload, renewal/rebinding or
external DNS lookup validation is claimed.

The first compiler self-build stopped at the `llvm-min-tblgen` link.
`build/compiler-build-test.log` shows missing `lorder` and `tsort` during creation
of libLLVMSupport.a and libLLVMTableGen.a, followed by unresolved LLVM symbols.
The BSD library rule's command substitution allowed empty archives to be
created despite those missing tools; this was not a C++ compilation failure.
The compiler build script now first builds/installs release tsort, nm, mktemp,
sort, join and lorder, checks their availability, and discards only empty LLVM
archives before resuming. Existing object files remain intact. The verifier
requires `COMPILER_ARCHIVE_TOOLS_OK:` before accepting completion.
`build/compiler-archive-tools-updates.img` contains the fix and the new C++
runtime validation. Shell/Python checks and an extracted-image script comparison
passed. The completed `build/native-compiler-result.img` save was inspected:
both affected archives were eight bytes with zero members. The recovery run
has been launched from that disk with the new update image and current checker;
logs are `build/compiler-archive-tools-test.log` and
`build/compiler-archive-tools-validation.log`, with final save
`build/native-compiler-tools-result.img`. It is still preparing/running, so
successful archive reconstruction and the full self-build remain unverified.

The compiler recovery has now passed its failed stage. In
`build/compiler-archive-tools-test.log`, `COMPILER_ARCHIVE_TOOLS_OK:` confirms
native installation of the prerequisites; two `COMPILER_EMPTY_ARCHIVE:` lines
identify the discarded Support/TableGen archives. Both libraries were rebuilt,
`llvm-min-tblgen` linked and executed to generate LLVM headers, and compilation
advanced into the full `llvm-tblgen` tool. The retained object files avoided
repeating the initial Support/TableGen compilation. The full compiler build and
its final C/C++ runtime checks remain in progress.

## Virtio SCSI root storage (2026-12-01)

BRINGUP now enables the unmodified release `vioscsi` driver in addition to
`vioblk`. The checker accepts `--disk-device vioscsi`, creates QEMU's
`virtio-scsi-pci` controller with a `scsi-hd`, and requires the expected
vioscsi/scsibus attachment. `make check-vioscsi` runs the filesystem audit,
write, and saved-disk reboot/read checks with MSI-X required.

All three direct-boot checks passed, including five-phase fsck, file contents,
links, permissions, truncation/removal, disk synchronization and guest-requested
poweroff. Logs are `build/vioscsi-{audit,write,read}-validation.log` and their
corresponding `-test.log` consoles. A virtio-block audit with the same updated
kernel also passed (`build/vioscsi-virtio-regress-validation.log`).

The same three checks passed with the native-built EFI loader and the updated
cross-built kernel, requiring EFI entropy initialization as well as MSI-X.
Logs are `build/vioscsi-efi-{audit,write,read}-validation.log` and their console
logs. The loader/kernel were on a separate virtio-block ESP; the root filesystem
was on virtio SCSI. `make check-vioscsi-efi` provides the corresponding repeatable test
using freshly built EFI media. The saved native kernel predates this driver
configuration and must be rebuilt before claiming native-kernel coverage.
Concurrent multi-disk I/O, hotplug, sustained load and error recovery remain unverified.

A subsequent single-disk GPT/FFS2 check also passed with the native-built EFI
loader and cross-built kernel. QEMU firmware loaded the EFI program from the
virtio SCSI disk, the loader selected that firmware disk and read `/bsd` from
FFS2, and the kernel selected the disklabel root UID automatically. The checker
required EFI entropy, MSI-X, clean five-phase fsck, static/shared crypto clients
and clean poweroff. Evidence is `build/vioscsi-efi-gpt-validation.log` and its
console; `make check-vioscsi-efi-gpt` repeats this configuration.

The standard EFI and native-kernel storage suites now include virtio SCSI as
well as virtio block, AHCI, NVMe, USB 3 and USB 2. The expanded EFI suite passed
all 21 boots in `build/efi-six-storage-validation.log`: crypto, IPv4 and IPv6
TCP, and audit/write/reboot-read for each of the six storage configurations.
Each boot required EFI entropy and clean poweroff; storage checks required
MSI for AHCI and MSI-X for the other controllers. This run used the native-built
EFI loader and current cross-built kernel in `build/vioscsi-efi-media.img`.

An updated native kernel build is running from
`build/native-kernel-efi-relinked.img` with `build/kernel-updates.img`, including
both Intel em and virtio SCSI configuration changes. Its console is
`build/kernel-storage-native-test.log`; the requested completed disk save is
`build/native-kernel-storage.img`. This build and the expanded suite against
its output remain unverified until the run and subsequent tests finish.

## Root selection with two virtio SCSI disks (2026-12-01)

`make check-vioscsi-root` attaches two disks to one virtio SCSI controller:
a read-only FFS decoy with an invalid `/bsd` at target 0 and the combined
EFI/GPT/FFS2 system at target 1. The checker requires both target attachments
and automatic root selection on `sd1a`, then runs five-phase fsck and the
static/shared crypto clients before synced poweroff. This passed in
`build/vioscsi-efi-reordered-validation.log`; the console also records
`EFI_BOOT_DISK: preferred firmware device` and MSI-X per-queue interrupts.
The fixture uses the native-built loader and cross-built kernel. It establishes
two-disk enumeration and boot identity, not concurrent I/O to both disks,
hotplug or multi-LUN support.

The existing two-controller virtio-block root-selection path also passed with
the updated checker (`build/vioscsi-virtio-reordered-regress-validation.log`).

## Secondary-CPU startup probe (2026-12-01)

Current KVM follow-up (2026-12-02): the checker now requires `-accel kvm
-cpu host`, with no TCG fallback. Run it through `sg kvm -c` if the current
shell lacks KVM group access. The polling variant stalled in `idle` with
global interrupts disabled on this host; it now polls without sleeping.
The separate `--interrupts` variant retains interrupt-enabled idle and
checks exception dispatch. Both variants passed with two and four CPUs in
`build/smp-kvm-poll-validation.log`. Repetition then passed 23 boots before
the four-CPU interrupt variant reported `secondary mailbox timeout`
(`build/smp-kvm-repeat-validation.log`). Added entry-stage diagnostics
reproduced the failure before secondary C entry
(`build/smp-irq-entry-repeat.log`). The retry path now uses IOCSR ANY_SEND
to clear only the target's startup bit before sending it again. This gives
the wakeup a fresh transition without clearing later request/reply bits;
the encoding and clear/set behavior follow QEMU's
[IPI controller](https://github.com/qemu/qemu/blob/v11.0.1/hw/intc/loongson_ipi_common.c).
The corrected probe passed 50 repetitions of both modes at both CPU counts:
200 KVM boots and 25,600 interrupt request/reply rounds
(`build/smp-kvm-wakeup-repeat.log`). This supports the pending-wakeup race
diagnosis but does not establish physical-hardware behavior, EFI secondary
startup, disabled-interrupt idle correctness, or OpenBSD kernel SMP support.

`make check-smp-start` builds a standalone physical-entry probe for QEMU direct
boot with two and four CPUs. It exercises the mailbox startup protocol described
by QEMU 11.0.1's [boot ROM](https://github.com/qemu/qemu/blob/v11.0.1/hw/loongarch/boot.c)
and [IPI device](https://github.com/qemu/qemu/blob/v11.0.1/hw/intc/loongson_ipi_common.c).
The primary writes each secondary entry address to mailbox 0 and sends the
startup IPI. Each secondary gets its own stack, checks its CPU ID, acknowledges
startup in shared memory, receives another IPI and sends a response to CPU0.
The probe checks pending-bit clearing. Startup retries handle the ROM clearing
its mailbox before entering its wait loop.

Both configurations passed, including ten repeated runs each (20 boots) in
`build/smp-start-repeat-validation.log`. The checker requires one acknowledgement
per secondary CPU and a QMP guest-requested shutdown event. Individual console
and QMP logs are `build/smp-start-{2,4}.log` and
`build/smp-start-{2,4}-qmp.json`. Compilation uses the cross compiler with warnings
as errors; this is not a native kernel build.

This is hardware-protocol evidence only. The probe polls IPI status with global
interrupts disabled; it does not test kernel IPI exception handlers, the
scheduler, process migration, TLB shootdowns, concurrent page-table updates,
FPU ownership, or EFI secondary startup. OpenBSD kernel SMP remains disabled.
The next integration step is a secondary kernel entry with per-CPU state and
IPI exception handling, followed by memory-management and scheduler work.

## Per-CPU local interrupt registrations (2026-12-01)

Concurrent atomic prerequisite (2026-12-02): `sg kvm -c 'make check-smp-atomic'`
boots two and four CPUs and uses the pristine release `sys/atomic.h` with
the port's machine barriers. Each CPU performs 20,000 iterations of 32-bit
and 64-bit increments, disjoint bit updates, and a CAS-protected critical
section. The test checks counter wrap/high bits, protected count/checksum,
owner exclusion, completion from every CPU, final bit state, and nonzero
lock contention. It uses the port's barriers around lock acquisition/release
and publication; it does not replace the actual MI mutex or MP-lock tests
needed when kernel SMP is enabled. The linked ELF has no unresolved symbols;
disassembly contains native AM instructions and LL/SC for CAS.
Twenty repetitions passed at both CPU counts (40 boots and 2.4 million
iterations) in `build/smp-atomic-contention-repeat.log`. This is concurrent
primitive evidence under KVM, not scheduler, pmap, interrupt-lock nesting,
physical-hardware or full memory-model validation.

`sg kvm -c 'make check-smp-lock'` additionally links pristine release
`kern_lock.c` with `MULTIPROCESSOR` enabled. Each CPU runs 4,000 iterations
through the actual MI mutex and recursive MP-lock implementations. Checks
cover mutex ownership and protected counts, observed parking-path contention,
recursive depth/ownership, release-all and reacquire-count, and balanced
per-CPU spinning state. A preliminary uncontended try-lock also passes.
Per-CPU device units and thread pointers are initialized by the fixture.
Hardware interrupts remain disabled; fixture-only splraise/splx bookkeeping
checks the required IPL_MPFLOOR raise and restoration. This does not test the
port's interrupt masking or nested interrupt interaction with those locks.
The first fixture incorrectly assumed IPL_NONE would not raise priority;
that failed as expected and was corrected without changing upstream code.
Twenty repetitions at both CPU counts passed (40 boots, 480,000 iterations
through each lock family) in `build/smp-lock-repeat-validation.log`.
Full scheduler, interrupt and pmap integration remain required.

The IOCSR IPI receive/send path now lives in the port's kernel `ipi.c`, with
per-CPU callback state and an interface in `machine/ipi.h`. It registers the
local CPU input at IPL_IPI, clears pending reasons before dispatch, filters
firmware startup bit 0, and orders shared work before sending. Reasons
coalesce; clients must drain published work rather than count interrupts.
The interrupt probe uses this driver instead of its own acknowledgement and
send implementation. Twenty repetitions at two and four CPUs passed in
`build/smp-ipi-driver-repeat.log`: 40 boots, 10,240 ordinary request/reply
rounds, and 80 additional reason-bit-31 deliveries. Callback CPU, argument,
IPL, trap frame and interrupt-mask checks remain enabled. The upstream lock
probe also passed after the CPU layout change.
The driver is listed in kernel configuration, but normal CPU attachment does
not initialize it yet: secondary kernel startup and actual scheduler/TLB
clients remain unfinished. Native GENERIC compilation/link and synced shutdown
passed in `build/generic-ipi-native-test.log`. The matching export is
`build/generic-ipi-export` (422 relink objects), retained build disk
`build/generic-ipi-result.img`. Installation/relink passed in
`build/installed-ipi-update-test.log`. The subsequent EFI boot passed native
compilation, PF allow/block/restore and CARP interface creation, NFSv2/UDP
and NFSv3/UDP/TCP, kernel-symbol access, both IPI entry-point symbol checks,
and sndiod playback (`build/ipi-services-test.log`). Its host WAV capture
passed the full two-second stereo signal check, and shutdown synced cleanly.
This validates inclusion in the working single-CPU kernel; it does not
establish full SMP. The public-style release sets still need regeneration.

The subsequent `loongarch_ipi_boot()` addition moves the tested QEMU direct
boot mailbox protocol into the same kernel driver. It validates the target
and entry alignment, publishes high/low entry words in order, clears only
the startup bit remotely, and sends a fresh wakeup. The caller must retry
until shared state acknowledges secondary entry; this is not a complete
CPU-start API or an EFI startup claim. The interrupt probe now uses this
kernel helper for all secondary starts. Fifty repetitions at two and four
CPUs passed (100 KVM boots, 25,600 ordinary IPI rounds plus 200 high-bit
deliveries) in `build/smp-kernel-mailbox-repeat.log`. This later helper is
not yet in the native `generic-ipi-export`; its native integration remains
pending with the secondary MMU/stack/cpu_info entry work.

The next entry component is now implemented in `secondary.S`: mailbox 1
points to an immutable physical startup record, published before mailbox 0
and the wakeup by `loongarch_ipi_boot_arg()`. The trampoline initializes
PGDH/PGDL, refill/exception entries, ASID, stack, thread pointer and KSAVE
state; disables timer and FP/vector execution; enters paging through a
temporary identity window; then removes that window before calling the
provided kernel-virtual callback. Record offsets have compile-time checks.
`sg kvm -c 'make check-smp-entry'` exercises that actual trampoline with
code, stacks and cpu_info mapped at kernel virtual addresses. It verifies
the entry registers, per-CPU identity, stack bounds, and IPI trap frames.
The initial expanded test incorrectly compared the entire ASID CSR to zero;
the corrected check excludes its read-only ASID-width field.
Fifty repetitions at two and four CPUs passed: 100 KVM boots and 25,600
request/reply rounds (`build/smp-mapped-entry-fixed-repeat.log`). The fixture
uses a small RWX mapping for bring-up; this does not validate final kernel
mapping protections, EFI secondary entry or scheduler/pmap concurrency.
GENERIC includes the trampoline, but CPU attachment still does not start
secondaries. Native compilation/link and synced shutdown passed in
`build/generic-secondary-native-test.log`; matching kernel/relink export is
`build/generic-secondary-export` (423 objects), retained build disk
`build/generic-secondary-result.img`. Installation/relink passed in
`build/installed-secondary-update-test.log`. The subsequent EFI boot passed
native compilation, PF allow/block/restore and CARP interface creation,
NFSv2/UDP and NFSv3/UDP/TCP, kernel-symbol access, trampoline/mailbox-argument
symbol checks and sndiod playback (`build/secondary-services-test.log`).
The captured two-second stereo signal passed host verification, and the
guest synced and powered off. These installed-system checks use one CPU;
the mapped secondary execution evidence comes from the standalone tests.

`tlb_shootdown.c` now provides a synchronous full-TLB invalidation primitive
for a caller-retained list of online CPUs. Each CPU has request/completion
generations; completion is published only after its local flush. Senders
serialize publication and service their own pending request while waiting,
so concurrent senders with interrupts disabled can make progress. Targets
register LOONGARCH_IPI_TLB and call `loongarch_tlb_service()` from the IPI
callback. This is not yet called by pmap: mutation locking, online-CPU
lifetime, address-space lifetime and target-set policy remain to be integrated.
Other waits with interrupts disabled must not prevent targets from servicing
requests; this primitive does not make arbitrary kernel lock ordering safe.
The mapped-entry test alternates a shared VA between two physical pages,
waits for remote invalidation, then checks loads on every secondary. It also
issues simultaneous shootdowns from all CPUs, including IPI callbacks.
Fifty repetitions at both CPU counts passed (`build/smp-shootdown-repeat.log`):
100 KVM boots, 12,800 mapping updates, 25,600 remote read checks and 4,800
additional concurrent-sender requests. A separate build-only mutation that
acknowledged requests without executing the flush was rejected with
`stale remote mapping` (`build/smp-shootdown-negative.log`). Production
sources were not modified for that negative control. This addition postdates
the validated native secondary-entry build; native integration is now
complete in `build/generic-shootdown-native-test.log`, with matching export
`build/generic-shootdown-export` (424 objects). Installed integration is
covered by the subsequent pmap-lock kernel below.

Shared pmap synchronization now uses a recursive per-CPU ownership lock
around extraction, mapping/protection/PV/statistics changes, table growth,
address-space switching and the destruction transition. Waiting CPUs service
pending TLB requests with interrupts disabled, permitting the owner to wait
for remote acknowledgements. Internal walkers require this lock or exclusive
ownership of an unpublished pmap. The SMP guards remain: mapping mutations
still need remote invalidation calls, active-address-space lifetime tracking,
and full UVM/pool lock-order validation before enabling multiple kernel CPUs.
The mapped test retains simultaneous shootdown senders and adds nested pmap
locking across shootdowns, protected-count checks, and interrupt-state
restoration. Fifty repetitions at both CPU counts passed (100 KVM boots;
4,800 nested lock sequences) in `build/smp-pmap-lock-combined-repeat.log`.
The full bootstrap probe also cross-linked with the new dependencies.

Native GENERIC build and clean shutdown passed in
`build/generic-pmap-lock-native-test.log`; matching export is
`build/generic-pmap-lock-export` (425 objects), retained build disk
`build/generic-pmap-lock-result.img`. Installation/relink and subsequent EFI
boot passed (`build/installed-pmap-lock-update-test.log`,
`build/pmap-lock-services-test.log`). The latter checks native compilation,
PF allow/block/restore and CARP interface creation, NFSv2/UDP and NFSv3/UDP/TCP,
kernel symbols, pmap/shootdown entry points, verified sndiod output, and the
new native VM regression: 64 fork/COW/shared/protect/unmap cycles spanning
4,096 private pages. That regression also passed on the preceding kernel
(`build/pmap-vm-baseline-test.log`); regenerate its guest script with
`tools/build-pmap-vm-check.py`. Installed-system checks remain single-CPU.

Mapping mutations now use a shared-lock-protected invalidation helper that
broadcasts to a startup-only registry of online CPUs. Registration requires a
ready TLB IPI handler, flushes the joining CPU, and rejects duplicate CPU IDs.
Registered CPUs must remain online and able to acknowledge requests. Destruction
rejects a pmap active on a registered remote CPU and invalidates before freeing
its tables. With no registered CPUs, the helper retains local invalidation for
bootstrap and the current UP kernel. This is not full SMP integration: normal
CPU attachment does not yet register/start secondary CPUs, and UVM/pool lock
ordering and address-space lifetime integration still require validation.

The mapped-entry fixture now runs CPU0 as well as secondaries at kernel virtual
addresses, registers each CPU, and exercises the production broadcast helper.
Fifty repetitions at both two and four CPUs passed (100 KVM boots) in
`build/smp-pmap-sync-repeat.log`. Replacing broadcast with a local-only flush
in a build-only negative control failed with `stale remote mapping`
(`build/pmap-sync-negative.log`). The full bootstrap/MMU probe also passed
under KVM (`build/pmap-sync-bootstrap-validation.log`); its runner now selects
KVM and the host CPU. Native GENERIC build and synced shutdown passed in
`build/generic-pmap-sync-native-test.log`; `build/generic-pmap-sync-export`
contains the kernel and its 426 matching relink objects. The retained build disk
is `build/generic-pmap-sync-result.img`. Kernel installation and relink passed
in `build/installed-pmap-sync-update-test.log`. Subsequent EFI runtime checks
passed in `build/pmap-sync-services-test.log`: native compilation, PF traffic
filtering/CARP interface creation, NFSv2/UDP and NFSv3/UDP/TCP, kernel symbols,
64 fork/COW/shared/protect/unmap cycles across 4,096 private pages, and sndiod
playback. Host waveform analysis of `build/pmap-sync-services-playback.wav`
passed (2.000 seconds, 479 central positive crossings, stereo correlation -1).
These installed checks use one CPU; they do not establish full kernel SMP.
The upstream baseline check still passes for all 50 overlaid files.

`pmap_proc_iflush()` now uses the acknowledged registered-CPU invalidation
path under the shared pmap lock. Each receiver executes IBAR before publishing
completion; bootstrap and unregistered UP operation retain local synchronization.
The cache SMP guard remains until normal kernel CPU registration is integrated.
The mapped fixture replaces a two-instruction function 128 times without
changing its mappings, checks each CPU's acknowledgement generation, and executes
it locally and remotely after every replacement. Fifty repetitions at two and
four CPUs passed (100 KVM boots, 12,800 replacements, 25,600 remote executions)
in `build/smp-iflush-repeat.log`; the full bootstrap/MMU probe also passed
(`build/smp-iflush-validation.log`). A build-only negative control linking the
old local-only cache implementation failed with `missing instruction
synchronization acknowledgement` (`build/smp-iflush-negative.log`). This catches
omitted broadcasts even on machines where instruction coherence masks stale
code. Native GENERIC build and synced shutdown passed in
`build/generic-iflush-native-test.log`; the retained build image is
`build/generic-iflush-result.img`, with kernel and 426 matching relink objects
in `build/generic-iflush-export`. Installation/relink passed in
`build/installed-iflush-update-test.log`. The subsequent installed EFI boot
passed native compilation, PF filtering/CARP interface creation, NFSv2/UDP and
NFSv3/UDP/TCP, kernel symbols, and 64 fork/COW/shared/protect/unmap cycles over
4,096 private pages (`build/iflush-services-test.log`). Its sndiod capture passed
host waveform validation (2.000 seconds, 479 central positive crossings,
stereo correlation -1; `build/iflush-services-playback.wav`). These installed
checks remain single-CPU; the standalone tests establish remote instruction
synchronization without claiming normal kernel SMP support.

Normal boot-CPU attachment now installs the TLB IPI callback and registers the
CPU with the pmap invalidation registry. Before attachment, bootstrap still
uses local flushes; afterward mapping and instruction synchronization use the
acknowledged registry path, including self acknowledgement. The attachment
prints `TLB IPI ready` only after both registration steps complete. Secondary
attachment/startup and the remaining SMP guards are unchanged.

The cross-built BRINGUP kernel reached root selection with this registration
at 256, 512 and 1024 MiB under KVM (`build/cpu-register-entry-validation.log`).
`tools/check-kernel-entry.py` now uses KVM/host and requires the registration
message. This test proves attachment and early kernel operation, not installed
runtime or remote CPU delivery. Native GENERIC build and synced shutdown passed
in `build/generic-cpu-register-native-test.log`. The retained checkpoint is
`build/generic-cpu-register-result.img`, with kernel and 426 matching relink
objects in `build/generic-cpu-register-export`. Installation/relink passed
(`build/installed-cpu-register-update-test.log`), followed by an EFI boot that
confirmed `TLB IPI ready` and passed native compilation, PF filtering/CARP
interface creation, NFSv2/UDP and NFSv3/UDP/TCP, kernel symbols, and 64 native
fork/COW/shared/protect/unmap cycles over 4,096 pages
(`build/cpu-register-services-test.log`). The sndiod capture passed waveform
validation (2.000 seconds, 479 central positive crossings, stereo correlation
-1; `build/cpu-register-services-playback.wav`). This installed kernel still
runs one CPU; secondary startup and full SMP remain unfinished.

The IPI layer now provides `loongarch_cpu_wake()` for an initialized remote CPU.
It publishes prior scheduler work through the IPI send barrier and skips self
wakeups. The normal CPU callback accepts a WAKE reason whose interrupt return
breaks idle; it does not manufacture scheduler work. MP `cpu_kick()` and
`cpu_unidle()` wrappers call this helper, but the idle/SMP guard remains until
secondary scheduler initialization is integrated.

The mapped-entry fixture now idles through the production `cpu_idle_cycle()`
and race-aware assembly entry. It publishes simulated reschedule work, wakes
each secondary, and checks consumption after return from idle. Fifty repetitions
at two and four CPUs passed (100 KVM boots, 25,600 remote work acknowledgements)
in `build/smp-wake-repeat.log`. A build-only negative control removing the wake
IPI failed with `idle wakeup timeout` (`build/smp-wake-negative.log`). The full
bootstrap/MMU probe also passed (`build/smp-wake-validation.log`). Native GENERIC
build and synced shutdown passed in `build/generic-wake-native-test.log`;
`build/generic-wake-result.img` is the retained build image and
`build/generic-wake-export` contains the kernel and 426 matching relink objects.
Installation/relink passed (`build/installed-wake-update-test.log`). Subsequent
EFI runtime checks passed native compilation, PF filtering/CARP interface
creation, NFSv2/UDP and NFSv3/UDP/TCP, kernel/wakeup symbols, and 64 native
fork/COW/shared/protect/unmap cycles across 4,096 pages
(`build/wake-services-test.log`). The sndiod capture passed waveform validation
(2.000 seconds, 479 central positive crossings, stereo correlation -1;
`build/wake-services-playback.wav`). Installed checks remain single-CPU;
these tests do not establish multiprocessor scheduling.

Mainbus now discovers enabled CPUs from `/cpus`, parses one- or two-cell
hardware IDs with zero size cells, retains their nodes/IDs, and matches the
boot CPU independently of device-tree ordering. Disabled nodes are skipped;
malformed IDs, duplicates, IDs outside the IOCSR IPI range, excessive counts,
and a missing boot CPU are rejected. The boot CPU receives its matching node.
Boot output distinguishes the number discovered from the one currently active;
secondary CPU attachment remains guarded.

KVM kernel-entry checks passed with one, two and four described CPUs, and at
256/512/1024 MiB for one CPU (`build/cpu-topology-entry-validation.log`).
`tools/check-cpu-topology.py` additionally passed six cases: two-cell IDs,
disabled CPU, duplicate ID, out-of-range ID, missing boot CPU and short reg
(`build/cpu-topology-fixtures-validation.log`). It requires host dtc and gdb,
patches the direct-boot tree at physical 0x100000 while the guest is paused,
and verifies every injected byte before continuing. Passing `-dtb` alone did
not replace that tree in this QEMU setup; that initial test attempt was rejected.
Per-case trees, console logs and debugger logs are in `build/cpu-topology/`.
Native GENERIC build and synced shutdown passed in
`build/generic-topology-native-test.log`; the retained checkpoint is
`build/generic-topology-result.img` and `build/generic-topology-export` contains
the kernel and 426 matching relink objects. Installation/relink passed
(`build/installed-topology-update-test.log`). The installed checker now accepts
`--cpus 1|2|4` (default 1), which controls exposed QEMU CPUs, not kernel SMP.
An EFI boot with `--cpus 4` discovered four enabled CPUs while verifying
`hw.ncpu=1`. Native compilation, PF filtering/CARP interface creation,
NFSv2/UDP and NFSv3/UDP/TCP, kernel symbols, and 64 fork/COW/shared/protect/unmap
cycles over 4,096 pages passed (`build/topology-services-test.log`). The sndiod
capture passed waveform validation (2.000 seconds, 479 central positive
crossings, stereo correlation -1; `build/topology-services-playback.wav`).
Secondary activation is still unfinished.

BRINGUP now enables the explicitly gated `LOONGARCH_AP_HATCH` kernel-entry
stage. Each discovered secondary gets permanent page-rounded CPU state, a
private USPACE stack, a page-contained startup record, and the actual kernel
page-table root. After entering the real exception path it registers for TLB
and instruction synchronization, publishes readiness, and waits at IPL_HIGH
with only IPIs enabled. It performs no process, allocation, timer or scheduler
work. GENERIC and RAMDISK do not enable this option; all SMP guards remain.

Direct KVM boot reached root selection with two and four CPUs
(`build/kernel-ap-hatch-validation.log`). Both counts then passed static/shared
libcrypto userland execution from FFS and synced poweroff; ten repeated boots
(five per count) passed in `build/kernel-ap-hatch-repeat.log`, with individual
`kernel-ap-hatch-repeat-*-test.log` files retained. `tools/check-user.py` now
accepts `--cpus` and `--require-secondary-hatch` to verify every secondary's
entry marker. These are real-kernel secondary entries, not SMP scheduling.

EFI secondary startup now uses a permanent physical-record table indexed by
hardware CPU ID, reached PC-relatively before enabling the MMU. This avoids
relying on argument mailbox contents surviving firmware handoff. The initial
EFI failure reached the trampoline but loaded zero startup fields; the table
fix passed direct boot/root-selection checks and six EFI crypto boots (three
each with two and four exposed CPUs) in
`build/kernel-ap-record-efi-repeat.log`. Every secondary entered its parked
IPI loop; static/shared libcrypto and synced poweroff passed.
`tools/build-ap-hatch-efi-test.py` assembles the dedicated EFI fixture;
`check-user.py --efi-multiuser-crypto --require-secondary-hatch` validates its
normal multiuser boot and each secondary entry.

Repeated standalone mapped multicore stress testing remains intermittent:
`build/ap-record-stall-debug.log` recorded an instruction-replacement reply
timeout with matching TLB request/done generations, and
`build/ap-record-frozen-debug.log` later recorded a mapped IPI timeout.
These failures remain unresolved; passing EFI boots do not establish SMP
reliability or scheduler readiness.

The normal GENERIC rebuild (without the hatch option) completed in
`build/generic-ap-hatch-native-validation.log`, with 427 exported objects in
`build/generic-ap-hatch-export`. Its installed EFI update passed in
`build/installed-ap-hatch-update-validation.log`. This native snapshot predates
the physical-record table fix. Installed service regression testing passed in
`build/ap-hatch-services-test.log`: four exposed CPUs with one active, PF
traffic checks, NFSv2/UDP and NFSv3/UDP/TCP, native compilation, kernel symbols,
and 64 fork/COW/shared/protect/unmap cycles. Audio waveform validation passed
on `build/ap-hatch-services-playback.wav` (2.000 seconds, 479 central positive
crossings, stereo correlation -1).

The standalone mapped-entry checker now collects GDB CPU/lock/generation
state if a live guest times out. Its instruction-replacement failure message
also includes the CPU, round, reply count and TLB generations. These are
diagnostics, not a fix for the intermittent failure.
A subsequent bounded run completed 500 two-/four-CPU pairs (1,000 boots) in
`build/ap-record-all-panic-debug.log` without reproducing the failure. Its
four-CPU build-only diagnostic variant retained CPU state on panic rather than
powering down; the normal ELF was restored afterward. This passing run does
not resolve the earlier timeouts. GDB capture of all four CPUs' control
registers was separately verified in
`build/smp-gdb-register-capture-check.log`.


The longer diagnostic run reproduced a timeout at iteration 210
(`build/ap-record-all-panic-debug-long.log`). A second run with physical GDB
memory access reproduced a mapped IPI reply timeout at iteration 159
(`build/ap-record-physical-debug.log`, `build/smp-entry-4-stall.log`). All
secondaries had processed 16 mapping requests, but CPU0 recorded replies
16/15/15; all TLB generations were 16 and both synchronization locks were
free. The captured secondary CPUs were idle with interrupts enabled, and
CPU0 reported no pending interrupt. The missing replies remain unexplained;
this is evidence for further IPI/controller investigation, not a resolved bug.

The next instrumented failure captured an enabled controller reason with no
CPU interrupt: `IPI_STATUS=0x8`, `IPI_ENABLE=0x4e`, `ESTAT=0`, `ECFG=0x1000`
on CPU0 after a missing CPU3 instruction-test reply
(`build/ipi-controller-pending-without-interrupt.log` and its `-state.log`).
This is consistent with a host interrupt-controller race rather than a
secondary CPU failing to execute the request. The running host reports
`7.1.13-aosc-main-4k`. In the upstream
[Linux 7.1.13 IPI implementation](https://github.com/gregkh/linux/blob/v7.1.13/arch/loongarch/kvm/intc/ipi.c),
status changes are locked but interrupt assertion/deassertion follows unlock;
newer upstream code keeps these operations under the same lock. Exact AOSC
patch correspondence and causality remain to be established.

`tools/check-smp-start.py --kernel-irqchip off` selects QEMU's userspace
interrupt controller while retaining `-accel kvm -cpu host`. A two-/four-CPU
smoke test passed (`build/ipi-userspace-controller-validation.log`); a bounded
comparison stress run completed 2,000 two-/four-CPU pairs (4,000 boots) in
`build/ipi-userspace-controller-stress.log` with no failures. The default remains the host
controller, and no host kernel changes have been made.
The corresponding upstream change is
[ab382eae730e](https://github.com/torvalds/linux/commit/ab382eae730e231021667e26a520ef2fe58f4b33),
which explicitly moves IPI injection and acknowledgement under the lock.

The main `check-user.py` runner now defaults to KVM and fails when KVM is
unavailable; it never falls back automatically to TCG. An invocation without
`--accel` passed crypto and synced shutdown in
`build/default-kvm-crypto-validation.log`. Explicit `--accel tcg` remains
available for deliberate emulator debugging. The standalone platform, PCI and root-only probes also now use KVM with the
host CPU. Reset/poweroff, FFS root lookup (expected no-init panic), and all five
PCI modes passed in `build/kvm-{platform,root,pci}-validation.log` and
`build/kvm-pci-{high,allocate-high,bridge,nested}-validation.log`. These cover
low/high BAR assignment, preservation of high BARs, bridges and completed disk
reads. The firmware-entry probe also now uses KVM. Its new `--media` option copies
an existing GPT/FAT fixture before replacing the EFI executable, avoiding a
stale nested-image dependency while preserving the original medium. Running
`sg kvm -c 'python3 tools/check-efi-probe.py --media build/efi-kernel-media.img'`
passed firmware entry, BSS/relocation, file seek/read/EOF, memory-map and ACPI
RSDP checks (`build/kvm-efi-probe-validation.log`). Firmware did not publish
an FDT; this probe reports that fact without inferring kernel ACPI support.

The full-system checkers also accept `--kernel-irqchip off`; `check-user.py`
requires `--accel kvm` with that option. Four-CPU real-kernel EFI entry,
static/shared crypto, and synced shutdown passed in
`build/userspace-irqchip-efi4-validation.log`. The installed GENERIC kernel
(one active CPU, four exposed) passed PF traffic, NFSv2/v3, native compilation,
VM protection/COW tests and audio playback in
`build/userspace-irqchip-services-test.log`; captured audio passed waveform
validation (2.000 seconds, 479 central positive crossings, correlation -1).
The real BRINGUP kernel also passed an 8 GiB guest / 5 GiB allocation test
with four exposed CPUs and required AP entry markers
(`build/userspace-irqchip-memory4-validation.log`). It checked newly allocated
page contents, writes across the allocation, fork copy-on-write isolation,
unmapping and synced poweroff. Only CPU0 scheduled processes; secondary CPUs
serviced synchronization IPIs throughout the workload.

The native rebuild incorporating current EFI startup records and local clock
registration completed with synced shutdown in
`build/generic-percpu-clock-native-validation.log`. Its retained image is
`build/generic-percpu-clock-result.img`; `build/generic-percpu-clock-export`
contains the kernel and 427 matching relink objects, with SHA256 checksums.
Installation/relink validation passed in
`build/installed-percpu-clock-update-validation.log`. The subsequent installed
service boot passed with four exposed CPUs and one active CPU, KVM and the
userspace IRQ controller (`build/percpu-clock-services-test.log`): PF traffic,
NFSv2/v3, native compilation, kernel symbols, 64 VM/COW/protection cycles and
sndiod playback. Audio waveform validation passed (2.000 seconds, 479 central
positive crossings, stereo correlation -1). This is the current installed
GENERIC checkpoint; it still does not enable the experimental AP hatch option.

Cleanup removed six superseded native kernel result disks (pmap-lock,
pmap-sync, iflush, cpu-register, wake and topology), reclaiming 48.11 GiB.
The current generic-percpu-clock and prior generic-ap-hatch images, exports
and logs were retained. The deletion manifest is
`build/superseded-kernel-cleanup-20261202-second.json`; historical README paths
to those deleted result disks are no longer available.


The mapped secondary probe now also registers a local timer callback on every
CPU and checks four periodic interrupts per CPU, including callback identity,
IPL_CLOCK, exception nesting and mapped return PC. Timers are started only
after the existing mapping/IPI/instruction/wakeup phases so timer wakeups
cannot conceal a lost IPI in those phases. Twenty two-/four-CPU pairs passed
under KVM with the userspace controller
(`build/percpu-timer-probe-repeat.log`). This validates per-CPU timer delivery
through the kernel interrupt-dispatch primitives; it does not exercise MI
clockintr scheduling or process scheduling on APs.

Local timer interrupt registration now occurs in `cpu_startclock()`, alongside
per-CPU clockintr initialization, rather than in the boot CPU's global
`cpu_initclocks()`. This prepares the per-CPU start path without enabling AP
clock delivery or scheduling. Direct KVM root-selection checks passed across
one/two/four CPUs (`build/percpu-clock-entry-validation.log`). Four-CPU parked
AP boots passed static/shared crypto and a 32-second sleep with entropy polling
(`build/percpu-clock-{crypto4,entropy4}-validation.log`), including synced
poweroff. Native GENERIC integration and actual concurrent AP clock dispatch
remain unvalidated.

CPU interrupt callbacks now belong to each `cpu_info` instead of one global
table. Establish/disestablish selects the current CPU's table with interrupts
disabled, and dispatch uses that same CPU's table. This permits future CPUs to
register their own timer/IPI callbacks without overwriting another CPU's state.

The interrupt probe temporarily switches between two CPU contexts with
interrupts disabled, registers the same timer input in both, removes the second
registration, then verifies that timer delivery on the original context still
works. The full bootstrap probe passed in
`build/percpu-intr-probe-validation.log`, including existing IPL, timer, interrupt
nesting and idle-wakeup checks. The cross-built kernel also passed crypto,
MSI-X network/TCP, and virtio SCSI filesystem auditing in
`build/percpu-intr-{crypto,network,vioscsi}-validation.log`.

These tests establish registration isolation and preserved UP behavior, not
concurrent interrupt handling. Other SMP guards remain in place. The ongoing
native kernel build in `build/kernel-storage-native-test.log` uses the earlier
source snapshot and does not include this interrupt-table change.

The native kernel rebuild completed successfully in
`build/kernel-storage-native-validation.log` and saved
`build/native-kernel-storage.img`. It includes em and vioscsi, but predates
commit `010a00b`'s per-CPU interrupt-table change. The extracted
`build/bsd.native-efi` SHA256 is
`b923f43e6b68bb218c10403ab7e71e7728d7d8b668b7e768639bf28be2abc844`.
Validation of this kernel with the native-built EFI loader is now running in
`build/native-storage-efi-validation.log`: the combined GPT/FFS2 boot followed
by crypto, IPv4/IPv6 and the expanded six-controller storage suite. Those boot
results remain pending until the suite completes.

The compiler recovery also completed the full `llvm-tblgen` link and advanced
to LLVM header generation in `build/compiler-archive-tools-test.log`. The
complete compiler build and its final C/C++ checks remain unfinished.

The updated native kernel and native-built EFI loader passed the complete
22-boot suite in `build/native-storage-efi-validation.log`: combined GPT/FFS2
root boot with automatic disk identity and clean fsck; crypto; IPv4/IPv6 TCP;
and audit/write/reboot-read for virtio block, virtio SCSI, AHCI, NVMe, USB 3 and
USB 2. EFI entropy and synced guest poweroff were required. The six direct-boot
Intel network checks also passed in `build/native-em-validation.log`: e1000 and
e1000e each passed IPv4, IPv6, and DHCP/default-route/resolvd checks with
host-verified TCP payloads. Their consoles use `build/native-{e1000,e1000e}-*`.
These results cover the saved native driver kernel snapshot, which predates
`010a00b`; the latter's UP regressions are recorded separately above.

The world build completed libc's standard, profiled, shared and shared-relink
archives and advanced into libcbor in `build/world-pax-fixed-test.log`. This is
progress within the full build, not a completed base-system build/install.

## Concurrent IPI exception-dispatch probe (2026-12-01)

`make check-smp-irq` extends the standalone startup probe with the port's
production `exception.S`, `cpu_intr.c`, `intr.c`, and idle-return labels.
Each CPU has its own `cpu_info`, stack, KSAVE state, and IPI callback. The primary
sends requests to all secondary CPUs in each of 128 rounds; callbacks acknowledge
the request and send a distinct response bit back. Checks cover exact counts,
callback arguments, interrupt nesting depth, IPL_IPI masking, enabled interrupts
inside callbacks, saved interrupt cause, and return to the primary's original
IPL/depth. The probe's small trap shim replaces the full kernel trap dispatcher.

Repeated testing exposed a startup race: a mailbox retry can leave startup bit
0 pending while the ROM's all-bits enable mask is still installed. Replacing the
mask does not necessarily deassert that IRQ. The first test callback incorrectly
counted this stale wakeup as a request and emitted an extra response. It now
acknowledges the stale bit without counting or replying. Invalid unrelated bits
and context mismatches still fail the test; failures print count/context details
and power off so the harness rejects them promptly.

After the correction, both polling and interrupt modes passed in
`build/smp-irq-fixed-validation.log`. Fifty repetitions of the two- and four-CPU
interrupt configurations passed in `build/smp-irq-repeat-validation.log`: 100
boots and 25,600 request/reply rounds, each requiring QMP guest-requested poweroff.
Individual interrupt-mode logs are `build/smp-irq-{2,4}.log` and their QMP JSON.

This exercises the local interrupt code concurrently in a freestanding probe.
It does not enable kernel MULTIPROCESSOR, execute the scheduler, install kernel
page tables on secondary CPUs, test TLB shootdowns, or validate EFI secondary
startup. Those remain necessary before claiming OpenBSD SMP support.

The LoongArch installer hooks are now staged in
`port/distrib/loongarch64/ramdisk/install.md`. Whole-disk installation uses
GPT, with a 16 MiB EFI System Partition on the boot disk, matching the
current loader's GPT boot support. Partitioning and ESP-formatting failures
propagate to the caller; final loader installation fails explicitly.
Softraid boot is not advertised, and serial defaults select 115200 baud.
`make check-installer-md` exercises whole-disk setup on a disposable guest
vnode disk, injects a formatter failure, and verifies the installed EFI
loader byte-for-byte. It passes in `build/installer-md-validation.log`.
Manual partition editing, non-root disk setup, disklabel autolayout, and the
complete install/upgrade flow remain unverified. These hooks are not yet
included in a complete installer ramdisk.

The native kernel rebuild containing high-MMIO allocation and CPU-local
interrupt tables completed successfully (`build/kernel-high-native-test.log`),
with the saved filesystem in `build/native-kernel-high.img`. The extracted
`build/bsd.native-high` has SHA256
`68216b8fd47055bdbc565dd673cba6c1877a4e40bd52bd9c35cf038501393c89`.
High-BAR allocation/disk reads and high-MMIO TCP pass in
`build/native-high-{allocation,network}-validation.log`. This snapshot
predates bridge support, the extent overflow fix, and the enlarged entry
mapping. Its full EFI/storage revalidation passed all 22 boots in
`build/native-high-efi-validation.log`: combined GPT/FFS2 automatic-root
boot, crypto, IPv4/IPv6 TCP, and FFS audit/write/reboot-read checks for virtio
block, virtio-SCSI, AHCI, NVMe, USB3, and USB2. Each boot requires entropy
handoff and clean guest poweroff. This validates the high-MMIO/per-CPU-table
native snapshot, not the later bridge/RAMDISK source changes. The separate
high-MMIO allocation and TCP runs above verify actual addresses above 4 GiB;
the 22-boot suite uses ordinary firmware assignments.

Native kernel updates now accept `--config RAMDISK`; the corresponding
source disk is `build/ramdisk-kernel-updates.img`. The guest build uses a
separate `/usr/obj/kernel-RAMDISK` directory, checks the ramdisk symbols,
and saves `/bsd.ramdisk.native`. `check-user.py --require-native-kernel
--native-kernel-config RAMDISK` additionally requires an explicit RAMDISK
completion marker. A build with the latest bridge, extent, and entry-mapping
changes is running from the retained native kernel filesystem, with output
planned for `build/native-ramdisk-kernel.img` and log prefix
`ramdisk-kernel-native`. It has entered native compilation but has not yet
linked or passed a boot test. This builds the kernel only; embedding the
filesystem and validating it are separate steps.

The Linux-host build of release `crunchgen` now supports LoongArch ELF64
objects through a small compatibility header; upstream sources remain
unchanged. `python3 tools/build-crunchgen-image.py` generates a dispatcher,
executes its generated stub rules, hides each utility's private symbols,
and links release `echo`, `true`, and `false` into one static binary. The
fixture replaces those commands with links to the combined binary.
Validate it with:

```
python3 tools/check-user.py qemu-system-loongarch64 \
  build/crunchgen-test/init-test.img --kernel build/bsd.native-high \
  --require-crunchgen --log-prefix crunchgen
```

The guest passed shell checks, command-name and explicit dispatcher calls,
argument handling, false/unknown-command exit status checks, and clean
poweroff (`build/crunchgen-validation.log`). This is a three-utility static
link test, not the complete installer utility set or a native crunchgen
build. Existing base utility objects, the cross SDK, host make, and the
init fixture are prerequisites.

The reduced installer `distrib/special/installboot` Makefile also selects
the LoongArch EFI implementation now, instead of the unsupported-platform
stubs. Its selected sources were compiled with the installer size flags
and linked against the target SDK, then tested with the installer MD hooks
on a disposable GPT disk. Formatter failure propagation, ESP formatting,
and byte-for-byte loader installation passed
(`build/special-installboot-validation.log`). The complete special utility
build and multicall link remain pending.

`build-ramdisk-image.py --kernel FILE --output-dir DIRECTORY` can package a
previously linked RAMDISK kernel without modifying the input. The supplied
kernel is copied before embedding, and extracting its embedded filesystem
must reproduce the input filesystem exactly. A copy of the existing cross
RAMDISK kernel passed this path and the guest root read/write checks
(`build/ramdisk-copy-boot-validation.log`); this does not yet validate the
running native RAMDISK build.

The 32 MiB-capable EFI loader has now also been rebuilt inside OpenBSD with
native BSD make and the bootstrap compiler, audited for undefined symbols,
and installed successfully (`build/native-efi32-validation.log`, retained
filesystem `build/native-efi32.img`). Its extracted artifact is kept separate
as `build/BOOTLOONGARCH64.native32.EFI`, SHA256
`c6f6112e7e5b6e13ec7b716c719125bb33a113c66c2e44c4773b288d73c900b7`.
This native loader booted the deliberately enlarged cross-built kernel whose
physical load range ends above 16 MiB, with EFI entropy, the crypto userland
checks, and clean guest poweroff (`build/native-efi32-large-validation.log`).
The older native loader and its completed device-suite artifacts are retained.
This run validates the larger load limit; it is not a native RAMDISK boot or
a repeat of the full storage-controller suite.

The full reduced installer utility build is now staged separately by
`tools/build-installer-updates.py`. It selects all 61 programs from the
release riscv64 EFI installer list, copies pristine release sources with
the current port overlays, and supplies the existing cross-built TLS,
crypto, and event libraries and bootstrap lex/m4. It does not populate an
installer filesystem or copy riscv64 firmware. The guest script builds
archive helpers, native crunchgen, libstubs, and the selected special
utilities before attempting the complete multicall link and shell dispatch.

```
python3 tools/build-installer-updates.py
python3 tools/check-user.py qemu-system-loongarch64 \
  build/native-kernel-high.img --kernel build/bsd.native-high \
  --source-image build/installer-updates.img --require-native-installer \
  --save-image build/native-installer.img --log-prefix native-installer
```

The first run has booted, copied its inputs, and entered native prerequisite
compilation (`build/native-installer-test.log`). Completion is not yet
validated. The checker requires the full object-build, shell-dispatch, and
final multicall-build markers and clean shutdown. Do not regenerate its
source disk while the guest is using it. The resulting utility set still
needs filesystem assembly and end-to-end installation validation.

The first installer build completed native crunchgen, libstubs, and the
utilities through dhcpleased, then stopped generating disklabel's embedded
manual because the bootstrap image lacked gzip and hexdump. Its saved image
is `build/native-installer.img`; inspection confirmed a truncated `manual.c`.
The native script now builds and installs release compress (including gzip)
and hexdump before the special utilities, validates both pipelines, and
removes generated disklabel/fdisk manual payloads before resuming. The resumed
run uses that retained image and the rebuilt `installer-updates.img`, with
`--save-image build/native-installer-generators.img --log-prefix
native-installer-generators`. Both generator runtime checks passed in this
guest; the complete utility build and link are still running.

LoongArch now has `distrib` entry points, a ramdisk Makefile, and an installer
list preserving all 61 release utility programs. The list omits firmware
files not used by the defined QEMU machine. The native build staging tool
uses this LoongArch list on subsequent runs. BSD make parsed the new files,
the generated crunchgen configuration exactly matched the original release
utility configuration, and the upstream overlay baseline check passed.

The proposed `miniroot80.img` layout is 64 MiB with a 16 MiB FAT16 ESP and
an FFS1 partition containing `/bsd` and `/bsd.rd`. The larger image retains
room for the current kernel's debug information. The matching disktab entry
was tested by `tools/build-miniroot-media-image.py`, using the cross-built
embedded-root kernel and native 32 MiB-capable EFI loader. The guest created
the GPT, formatted both filesystems, copied the payloads, checked FFS, and
verified the payloads after reattaching the disk
(`build/miniroot-media-validation.log`). The extracted `build/miniroot64.img`
then booted via EFI from FFS1, received entropy, automatically selected rd0,
ran init/shell and embedded-root write/read checks, and powered off cleanly
(`build/miniroot64-boot-validation.log`). This validates the disk layout and
boot path with the small root fixture, not a complete installation.

The distribution Makefile's full native `mr.fs`/`bsd.rd` build remains
unvalidated while the native utility and kernel builds finish. It uses the
release runlist and crunchgen machinery and places `bsd.rd` and
`miniroot80.img` in `RELEASEDIR`; no release has been published.

The native RAMDISK build has now completed: the release config tool, native
bootstrap compiler, and BSD make linked `/bsd.ramdisk.native`, checked its
entry/root-image symbols, and shut down cleanly. The saved filesystem is
`build/native-ramdisk-kernel.img` and its build log is
`build/ramdisk-kernel-native-test.log`. The extracted unembedded kernel
`build/bsd.ramdisk.native` has SHA256
`3c1f03a76b31c426b6ebec767658a64cde77ac0b0aaf752951af2d3c5a5b3d8f`.
Embedding the existing 8 MiB init/shell root produced
`build/native-ramdisk/bsd.rd`, SHA256
`12fefa1b484ae6c143a35597c6835c2f160e2c7533b836796eec4c01668e9ef6`.
Extraction reproduced the embedded filesystem byte-for-byte, and this kernel
passed direct boot and root write/read checks
(`build/native-ramdisk-direct-validation.log`).

A guest-created 64 MiB GPT miniroot now also carries this native kernel and
`BOOTLOONGARCH64.native32.EFI`. Its partition/filesystem and payload checks
passed (`build/native-miniroot-media-validation.log`), and the extracted
`build/native-miniroot64.img` booted the native EFI loader and native kernel
from FFS1, received firmware entropy, selected rd0 automatically, and passed
init/shell and root write/read checks with clean shutdown
(`build/native-miniroot64-boot-validation.log`). The kernel includes the
bridge, extent-boundary, and expanded entry-mapping changes. Its userland is
still the small cross-built fixture; this is not the complete installer or
a self-hosted compiler validation.

A separate native installer-support build now prepares the remaining
image-assembly prerequisites without disturbing the utility build.
`tools/build-installer-support-updates.py` stages release terminal/timezone
sources, the current disktab, the unembedded native RAMDISK kernel, and a
bootstrap pax exporter. Starting from `build/native-installer.img`, the
guest builds libelf and static tic, zic, makefs, and rdsetroot, then generates
timezone data and checks terminal entries. It is also required to create an
8 MiB filesystem with native makefs and embed/extract it byte-for-byte with
native rdsetroot before exporting `/installer-support.tar`.

```
python3 tools/build-installer-support-updates.py
python3 tools/check-user.py qemu-system-loongarch64 \
  build/native-installer.img --kernel build/bsd.native-high \
  --source-image build/installer-support-updates.img --require-installer-support \
  --save-image build/native-installer-support.img --log-prefix installer-support
```

The source image and script syntax checks passed, and the guest has entered
native libelf compilation. The tool build, data checks, embedding check, and
export are pending; the checker requires all completion markers and clean
shutdown. Do not regenerate the source image while this guest uses it.

The resumed native installer run built all 61 special utilities, then
crunchgen exhausted the default 64-descriptor limit during object discovery.
The release source retained an open directory descriptor for every program.
The port overlay now closes it after restoring the working directory and
on failure paths, and marks it close-on-exec. Host crunchgen uses the same
overlay. `tools/check-crunchgen-descriptors.py` successfully discovers 96
programs under a 64-descriptor limit; the original release source fails the
same test with descriptor exhaustion. Upstream files remain pristine.

The completed utility objects were retained in
`build/native-installer-generators.img`. A new run resumes that image with
the updated source disk, saving to `build/native-installer-descriptors.img`
with log prefix `native-installer-descriptors`. The native corrected
crunchgen build and full multicall link are still pending; the host
regression alone does not establish their completion.

The native installer-support run has now passed all required checks and
clean shutdown (`build/installer-support-validation.log`). The retained
filesystem is `build/native-installer-support.img`. Its extracted archive
`build/native-installer-support.tar` has SHA256
`b6fdb1a5dcacc5914657297646f35f4f695c3d36bd3cbce0e9a09d256f5af9d7`.
All four exported tools are LoongArch ELF64 binaries without a dynamic
interpreter. Native tic produced the requested terminal entries, native zic
installed release timezone data, and native makefs/rdsetroot created,
embedded, extracted, and byte-compared the 8 MiB filesystem. The archive
contains the tools and timezone database; its pax exporter was cross-built.
Integrating these into the complete installer filesystem remains pending.

The corrected native crunchgen run has completed the full 61-program link
and architecture/shell dispatch checks, with clean shutdown
(`build/native-installer-descriptors-validation.log`). The retained image is
`build/native-installer-descriptors.img`. Its exported `build/instbin.native`
is 3,234,720 bytes, SHA256
`60929b8e17a9619abd7f247dcd47fcebfdb8950c70d052860cf91723d022aabc`.
It uses native special-utility objects and the stated bootstrap libraries;
the successful dispatch checks do not test every utility's behavior.

`tools/build-installer-assembly-updates.py` now stages the native support
archive and RAMDISK kernel, current LoongArch distribution rules, release
certificate data and signing public key, and MAKEDEV inputs. The guest
imports the static image tools, generates MAKEDEV, and invokes the native
ramdisk Makefile's `bsd.rd` target with the retained instbin objects. It then
requires device/data checks, a chroot shell and script-syntax check, and an
embedded-filesystem byte comparison before exporting `/bsd.installer.native`.

The first attempt stopped at missing mtree in the bootstrap filesystem and
saved `build/native-installer-assembly.img`. The script now builds native
mtree and provides mknod through the completed instbin. A resumed run uses
that saved image, `--source-image build/installer-assembly-updates.img
--require-installer-assembly --save-image build/native-installer-assembly-tools.img
--log-prefix installer-assembly-tools`. Assembly and booting the complete
installer remain unvalidated. Do not replace the mounted source disk while
this run is active.

Native installer filesystem assembly has now passed. The resumed attempt
first exposed missing terminal source data and a missing bootstrap tar
command; the source image now supplies the release termtypes tree, and the
guest uses the native instbin tar alias. The validation additionally checks
for a real timezone entry and makes every chroot shell assertion fatal.
The final run (`build/installer-assembly-data-validation.log`) completed
the LoongArch Makefile's `bsd.rd` target, populated nodes and release data,
passed chroot architecture and installer-script syntax checks, and verified
the extracted embedded filesystem byte-for-byte before clean shutdown.
Its retained filesystem is `build/native-installer-assembly-data.img`, with
the complete installer kernel extracted to `build/bsd.installer.native`.
This assembles the actual installer utility set and scripts; booting its
interactive installer and performing an installation are still pending.

The complete installer now boots to the release's interactive
`OpenBSD/loongarch64 8.0` installation menu. The new
`tools/check-installer-boot.py` selects its shell, verifies architecture and
release identity, checks console/ramdisk nodes and installer-script presence,
writes and reads the embedded root, and requires clean shutdown. Direct
boot passed (`build/installer-boot-validation.log`). The harness uses ksh's
`print` builtin because the reduced installer does not include printf.

A guest-created GPT image containing the complete native installer kernel
and native EFI loader is available as `build/installer-miniroot80.img`.
Its payload/filesystem checks passed, followed by the same interactive menu
and shell checks through EFI, including FFS kernel loading and firmware
entropy (`build/installer-efi-boot-validation.log`). Reproduce the boot tests:

```
python3 tools/check-installer-boot.py
python3 tools/check-installer-boot.py --efi-media build/installer-miniroot80.img \
  --log-prefix installer-efi-boot
```

These tests select the installer shell; they do not perform an installation,
download release sets, or validate an installed multiuser system. The full
base-system and compiler self-builds remain active, and no release sets or
packages have been published.

The actual booted installer now also passes a disposable target-disk test.
`check-installer-boot.py --prepare-disk` attaches a newly created 512 MiB
disk, recreates both disks' nodes (the startup upgrade probe removes its
temporary nodes), invokes the LoongArch whole-disk GPT/ESP preparation hook,
labels and formats FFS2, and invokes the loader-installation hook. It checks
FFS, remounts the target, verifies file persistence, and compares loader
hashes before clean shutdown. It copies the installer kernel from the boot
medium so the installed boot path can be checked separately.

```
python3 tools/check-installer-boot.py --efi-media build/installer-miniroot80.img \
  --prepare-disk --save-disk build/installer-prepared-target.img \
  --log-prefix installer-disk
python3 tools/check-installer-boot.py --efi-media build/installer-prepared-target.img \
  --log-prefix installer-target-boot
```

Both runs passed (`build/installer-disk-validation.log` and
`build/installer-target-boot-validation.log`). The second boot reads the
installer kernel from the newly formatted FFS2 target using the installed
EFI loader. These tests exercise the MD disk hooks from the installer shell;
they do not exercise the full install-dialog sequence, set extraction, or
an installed base system. The prepared target remains an installer boot disk.

Networking now passes in the complete EFI-booted installer as well.
`python3 tools/check-installer-network.py` starts a loopback-only HTTPS server
with a temporary certificate, boots the installer with virtio networking,
and requests DHCP through its running dhcpleased. The guest obtains
10.0.2.15 and the expected default gateway, rejects the server certificate
using its normal trust store, then downloads a deterministic 256 KiB test
payload with the explicit test CA and verifies its SHA256. The host requires
exactly one successful payload request. Clean shutdown and firmware entropy
checks also pass (`build/installer-network-validation.log`).

This tests the reduced installer's DHCP, ftp/TLS, and hashing utilities
together; it does not contact an external mirror, use DNS, or download real
release sets. The temporary certificate/key are removed after the test.

### KVM acceleration on a LoongArch Linux host

`tools/check-user.py --accel kvm` selects KVM with the host CPU. The default
remains TCG with `la464`. KVM requests fail before copying the fixture disk
if `/dev/kvm` cannot be opened or its API version is unsupported; there is
no automatic fallback to TCG. The process must have access to `/dev/kvm`.
After adding an account to the `kvm` group, a new login or `sg kvm` can apply
the membership to the test process.

The following passed on the LoongArch host with the native-built kernel:

```
sg kvm -c 'python3 tools/check-user.py qemu-system-loongarch64 build/crypto-test.img --kernel build/bsd.native-high --accel kvm --log-prefix native-kvm-crypto'
```

Evidence in `build/native-kvm-crypto-validation.log` includes static and
shared libcrypto checks (SHA256, big integers, AES-GCM, Ed25519), FFS root
disk access through virtio, and synced guest poweroff. This establishes a
basic KVM boot and userland test, not full KVM device or native-build coverage.
Already-running TCG builds cannot change accelerators in place.

### Shared native and cross dynamic-linker sources

The `libexec/ld.so` source overlays now carry the LoongArch TLS symbol lookup
and eager PLT binding used by both native and cross builds. Previously these
changes existed only in `tools/build-ldso.py`, leaving a native rebuild without
the tested behavior. Other architectures retain the release behavior; LoongArch
still has no lazy-binding trampoline. The relocation symbol owner is const to
match the release lookup API and native `-Werror` compilation.

The rebuilt overlay loader passed `build/ldso-overlay-dynamic-validation.log`
under KVM with the native kernel: shared symbols, PLT calls, constructors, TLS,
dynamic utilities and RELRO write rejection, followed by synced poweroff.
The upstream baseline check covers both newly overlaid source files. This
component check does not establish a completed native base build.

### Realtek RTL8139C+ networking

BRINGUP now includes the upstream `re(4)` and `rl(4)` PCI drivers and `rlphy(4)`.
QEMU's `rtl8139` model exposes PCI revision 0x20 (RTL8139C+), handled by `re(4)`;
`rl(4)` handles older variants and is compiled but not functionally tested here.
No upstream driver source changes were needed.

The cross-built 371-object kernel passed three QEMU KVM boots recorded in
`build/re-ipv4-validation.log`, `build/re-ipv6-validation.log`, and
`build/re-dhcp-validation.log`. Each verified the 8139C+ attachment through PCH
INTx, ping traffic, 256 KiB of TCP data in each direction with independent host
and guest checks, and synced poweroff. The PHY attached as `rlphy0`; the DHCP
run also checked release dhcpleased address/default-route assignment and resolvd
nameserver installation. This does not validate physical Realtek hardware,
gigabit variants, sustained load, suspend/resume, or a native rebuild of this
expanded kernel configuration.

Repeat with `make check-network-re` and `make check-dhcp-re` (TCG defaults), or
invoke `tools/check-network.py qemu-system-loongarch64 --nic-device rtl8139
--accel kvm` under a session with KVM access, adding `--network-ipv6` or
`--network-dhcp` as appropriate.

### Native dynamic-linker build validation

The subsequent native world retry (`build/world-ldso-clean-test.log`) rebuilt
`ld.so` with `STACK_PROTECTOR` enabled after cleaning its old objects. It passed
the release relative-relocation check and the upstream `test-ld.so ok` runtime
check using the newly linked loader and pthread library, then continued through
`libexec` into `sbin`. This validates the native loader build corrections; the
complete world build and release installation remain unfinished.

### LoongArch gprof build support

The gprof architecture header uses zero entry offset, and its call scanner
recognizes LoongArch BL instructions. `python3 tools/check-gprof-loongarch.py`
checks forward, backward and self calls against assembler-generated code,
rejects non-call instructions, and exercises scan boundaries. The architecture
source also cross-compiles against the release gprof headers with warnings as
errors. Native gprof build and profile-report validation are still pending.
The upstream ELF reader does not currently populate `textspace`, so this decoder
alone does not enable end-to-end `gprof -c`; indirect calls also require runtime
profiling arcs. Kernel GPROF remains explicitly unsupported.

### Native world configure prerequisites

The native world build passed `usr.bin` (including gprof, OpenSSH and tmux)
and reached NSD in `usr.sbin`. NSD's configure script rejected its sed probe
because that probe also invokes `diff`, absent from the bootstrap root.
The world bootstrap now builds and installs native diff before configuration,
checking identical inputs and the expected status 1 for differing inputs.
The resumed KVM build (`build/world-diff-test.log`) passed `WORLD_DIFF_OK`
and NSD accepted `/usr/bin/sed`, then continued its configure probes. Full NSD
compilation, the complete base build and release sets remain unvalidated.

NSD subsequently compiled successfully. The next missing bootstrap tool was
`pod2man`, required for pkg_add's base-system manuals. The world bootstrap now
generates that tool with the installed native Perl and the release's
`pod2man.PL`, installs it, and checks conversion of the real OpenBSD::Intro
manual. The KVM retry (`build/world-pod2man-test.log`) passed
`WORLD_POD2MAN_OK`, completed pkg_add manual generation and continued to
`usr.sbin/ractl`. This builds package-management utilities in base, not
third-party packages; the complete world build remains unfinished.

### Shared-data generator bootstrap

The native world build completed `usr.sbin`, including Unbound, and reached
`share/locale/ctype`, where the bootstrap root lacked installed `mklocale`.
The world bootstrap now installs native mklocale, tic and zic as needed before
shared-data generation. It checks generation of the release UTF-8 locale,
selected release terminal descriptions and a UTC timezone fixture. Shell
syntax validation passed. The KVM retry (`build/world-share-test.log`) passed
`WORLD_SHARE_GENERATORS_OK`, completed the `share` build traversal and advanced
into `games`. Shared-data installation and complete world/release validation
remain pending.

### Native compiler build and runtime validation

The resumed KVM run in `build/compiler-llvm-config-test.log` completed the
release compiler subtree after the LoongArch llvm-config dependency metadata
fix. `bootstrap/user/compiler-build.sh` runs `make -j 2 all` inside OpenBSD
and explicitly invokes the resulting Clang and LLD for its runtime tests.
The guest reported:

```text
COMPILER_BUILD_OBJECTS_OK: release compiler subtree built in OpenBSD
OpenBSD clang version 22.1.6
Target: loongarch64-unknown-openbsd8.0
LLD 22.1.6 (compatible with GNU linkers)
COMPILER_PROGRAM_OK: native Clang and LLD produced a runnable program
COMPILER_CXX_PROGRAM_OK: native Clang and LLD passed C++ containers and exceptions
COMPILER_BUILD_OK: native compiler subtree and linked runtime check passed
```

The C test links and executes a stdio program. The C++17 test uses vector and
string, throws and catches `std::out_of_range`, and verifies the retained
container contents. The guest then synced disks and powered down. This proves
a native build and these runtime checks, not a clean compiler bootstrap cycle,
the full compiler regression suite, or installation of a complete base system.
The separate world build remains in progress in `build/world-share-test.log`.

The LoongArch binary utilities now use release LLVM implementations for
`objcopy`, `objdump`, `readelf`, `addr2line`, `strings`, and `c++filt`, alongside
LLVM `ar`/`ranlib`/`strip` and the native BSD `nm`. LoongArch excludes the old
binutils utility subtree, which has no LoongArch BFD target. Other architectures
retain their existing selection. This does not provide a native debugger.
LLVM command options are not identical to GNU binutils; the installed manuals
describe the selected implementations.

`build/binary-tools-runtime-test.log` records a successful native KVM build,
installation, and `BINARY_TOOLS_OK` runtime check. The check preserves ELF
relocations across objcopy, links and runs the copied object, decodes LoongArch
instructions, resolves a source line, demangles a C++ symbol, extracts strings,
separates debug data, and executes the stripped program. The LLVM shared library
must be installed before replacing `strip`, which installation itself invokes.
This validates these utility operations, not the entire base build or all GNU
command-line compatibility. Reproduce on a retained compiler/world disk with:

```sh
python3 tools/build-world-updates.py --binary-tools-only \
    --output build/binary-tools-updates.img
sg kvm -c 'python3 tools/check-user.py qemu-system-loongarch64 \
    build/world-llvm-config-result.img --kernel build/bsd.native-efi \
    --source-image build/binary-tools-updates.img --require-binary-tools \
    --accel kvm --save-image build/binary-tools-result.img \
    --log-prefix binary-tools'
```


### Experimental QEMU virtio GPU attachment

BRINGUP now includes upstream viogpu and wsdisplay; GENERIC and RAMDISK do not
include them yet. The first KVM boot with `-device virtio-gpu-pci,addr=3`
panicked in DMA synchronization (`build/viogpu-initial-console.log`). The
driver reloads its command DMA map to the request/response size but its
completion handler synchronized the entire allocation page. The source overlay
`port/sys/dev/pv/viogpu.c` changes that completion range to `dm_mapsize`, keeping
the downloaded release pristine and retaining the architecture's range checks.

The rebuilt 389-object kernel then attached viogpu and configured 1280x800 at
32bpp (`build/viogpu-dma-console.log`). This is attachment evidence only:
a QMP framebuffer capture was black after wsdisplay took over the console
(`build/viogpu-dma.png`). Console selection, repaint behavior, interactive
framebuffer use and Xenocara remain unfinished. The same kernel without a GPU
passed static/shared crypto and synced shutdown in
`build/viogpu-config-serial-crypto-validation.log`. No installed/release kernel
has been replaced by this experimental configuration.

The native RAMDISK refresh started from `generic-percpu-clock-result.img` with
current port overlays before the experimental GPU change. Its guest completed
linking and synced shutdown; saving/validation is tracked in
`build/ramdisk-percpu-clock-native-validation.log`. Embedding the installer
filesystem and validating the refreshed installer remain pending.


The virtio framebuffer now works as a userland display while serial remains
the boot console. `viogpu` configuration flag `0x0100` suppresses its automatic
console takeover; BRINGUP enables that flag. This avoids waiting at an early
invisible graphics-console prompt before timeout-driven repainting is usable.
The driver remains experimental and is not enabled in GENERIC/RAMDISK.

`tools/build-gpu-image.py` builds a wsdisplay test client and its device node.
The client checks driver identity and 1280x800x32 geometry, maps the framebuffer,
writes four color bands and waits for host verification. `check-user.py`
captures QEMU's display and compares every pixel before letting the guest
unmap, restore emulation mode and shut down. Four-CPU KVM validation passed
with AP entry required and the userspace IRQ controller:
`build/viogpu-framebuffer4-validation.log` and
`build/viogpu-framebuffer4-frame.png`. The host capture check uses Pillow.
Reproduce with `sg kvm -c 'make check-gpu'` (one CPU), or pass `--cpus 4
--require-secondary-hatch --kernel-irqchip off` directly to check-user.py with
`build/gpu-test.img`. This proves basic framebuffer access and visible pixels,
not accelerated graphics, graphical boot-console polling, or Xenocara.

The refreshed native RAMDISK image and full installer assembly have completed
(`build/ramdisk-percpu-clock-native-validation.log` and
`build/installer-percpu-clock-validation.log`). The extracted installer kernel
is `build/bsd.installer.percpu-clock.native`. Its direct KVM boot passed menu,
LoongArch shell, embedded-root writes and clean shutdown in
`build/installer-percpu-clock-boot-validation.log`. EFI media refresh and
installation with this kernel remain pending; published-layout artifacts have
not yet been replaced.


The refreshed installer media is
`build/installer-miniroot80-percpu-clock.img` (64 MiB raw GPT/FAT16/FFS1).
Guest creation verified filesystem consistency and both payloads in
`build/miniroot-percpu-clock-validation.log`. EFI boot and disposable-disk
preparation passed in `build/installer-percpu-clock-efi-prepare-validation.log`,
including GPT/ESP hooks, FFS2, loader hashes, persistence and clean shutdown.
It then completed an unmodified-installer installation using the retained
unsigned development sets (`build/refreshed-installer-install-validation.log`).
The resulting `build/installed-refreshed-installer.img` passed EFI multiuser
boot, network, kernel symbols and native compilation checks in
`build/refreshed-installer-services-validation.log`. This validates the new
installer against existing sets; it does not complete the ongoing clean base
or compiler rebuilds, and the upstream-style release directory is unchanged.

GENERIC now enables viogpu/wsdisplay with `flags 0x0100`, matching the tested
BRINGUP framebuffer configuration and retaining the serial console. Native
GENERIC validation completed in `build/generic-viogpu-native-test.log`. The
matching kernel and 438 relink objects are exported in
`build/generic-viogpu-export/`. The native kernel passed the framebuffer fixture
in `build/native-viogpu-framebuffer-validation.log`, then was installed and
relinked on `build/installed-refreshed-installer.img` using
`build/installed-viogpu-update-validation.log`.

The updated disk passed EFI multiuser boot, native compilation of the GPU
client, complete host-visible framebuffer pixel verification, kernel symbol
checks, PF traffic and NFS v2/UDP, v3/UDP and v3/TCP checks in
`build/installed-viogpu-services-test.log`. Its verified capture is
`build/installed-viogpu-frame.png`. To repeat on an installed disk with the
GPU-enabled kernel, choosing a new capture filename:

```sh
sg kvm -c 'python3 tools/check-installed-release.py \
  --disk build/installed-refreshed-installer.img \
  --gpu-frame build/installed-viogpu-repeat.png \
  --require-ksyms --require-pf-traffic --require-nfs \
  --log-prefix installed-viogpu-repeat'
```

Both framebuffer harnesses share `tools/framebuffer_check.py`, which checks
all pixels and geometry before acknowledging the guest. The installed harness
waits for the guest's checks to finish before sending shutdown, so that the
GPU client cannot consume the shutdown command as its acknowledgement.
This establishes basic framebuffer operation in the installed native kernel;
Xenocara, accelerated graphics and graphical boot-console operation remain
unfinished. The release sets have not yet been refreshed.

A combined installed-system run also passed with virtio GPU, HD Audio,
virtio disk/network/RNG, PF/NFS and 64 fork/COW/shared/protect/unmap cycles
in one guest (`build/installed-viogpu-combined-test.log`). It used four
configured CPUs with `--kernel-irqchip off`; GENERIC still reported only
one active CPU. The GPU capture is
`build/installed-viogpu-combined-frame.png`. The sndiod playback capture
`build/installed-viogpu-combined.wav` passed `tools/check-audio-wav.py
--allow-unfinalized`: 2.000 seconds of signal, 479 measured crossings per
second and stereo correlation -1.000000. QEMU left RIFF/data lengths zero;
the checker validated and interpreted complete PCM frames in memory without
modifying the capture. See
`build/installed-viogpu-combined-audio-validation.log`. This combined test
checks device coexistence; it does not establish concurrent SMP execution.

The BRINGUP-only secondary hatch now checks four one-shot local timer
interrupts on each AP before parking it. This uses the real kernel exception
entry, per-CPU interrupt table and idle wakeup path, asserting CPU identity,
IPL_CLOCK, interrupt depth one and kernel context without a current process.
The AP stops and detaches the timer before publishing its parked state; it
still performs no MI clockqueue or scheduler work. Timer conversion parameters
are initialized on the boot CPU before starting an AP.

The 389-object BRINGUP kernel passed two-CPU and four-CPU direct KVM boots
(`build/ap-local-timer2-validation.log` and
`build/ap-local-timer4-validation.log`) and four-CPU EFI boot
(`build/ap-local-timer-efi4-validation.log`). Each required all AP timer and
parked-entry markers, static/shared crypto checks and guest-originated synced
poweroff. These runs used `--kernel-irqchip off` with KVM CPU acceleration.
`--require-secondary-hatch` now requires the timer markers too. GENERIC and
RAMDISK do not enable this diagnostic hatch path; full SMP remains unfinished.

Installed-system USB input validation is available with
`tools/check-installed-release.py --usb-input`. It attaches a QEMU xHCI
controller, USB keyboard and USB mouse, builds
`bootstrap/user/usb-input-check.c` with the installed native compiler, and
opens the actual wskbd/wsmouse event devices. The guest verifies USB device
identity; host QMP then injects the A key, left mouse button and +12 relative
X motion. The guest must observe those events before the host sends releases,
so a short USB polling interval cannot collapse a press and release together.
The test requires both release events and the exact motion total.

The combined GPU/input EFI KVM run passed in
`build/installed-usb-input-validation.log`, with individual wscons events in
`build/installed-usb-input-test.log` and verified framebuffer capture in
`build/installed-usb-input-frame.png`. This proves xHCI/HID event delivery to
native userland, including keyboard, mouse and framebuffer coexistence;
it does not establish Xenocara support or physical-controller compatibility.
The serial-only configuration without a GPU also passed
(`build/installed-usb-input-serial-validation.log`), validating input
independently of framebuffer attachment. Both runs completed native compiler
checks and synced shutdown.

Xenocara 8.0 sources can now be fetched separately with:

```sh
python3 tools/fetch-source.py --component xenocara
```

This verifies the archive against the Ed25519-authenticated release
`SHA256.sig` using the base key published at
https://www.openbsd.org/80.html, then extracts pristine sources into
`upstream/xenocara-8.0/`. The verified archive digest is
`755a5df31871b07681599307c48582a04b8ff12d0f33bd6713227d995d0252c4`;
`build/xenocara-source-authentication.log` records the completed check.
The default source-fetch command still selects only base sources.

The native Xenocara bootstrap and protocol headers passed on a separate
installed-system checkpoint, `build/installed-xenocara.img`. The guest script
`bootstrap/user/xenocara-bootstrap.sh` downloads and rechecks the authenticated
archive, extracts it into a new `/usr/xenocara`, runs the upstream bootstrap
and object-directory setup, and builds/installs macros and protocol headers.
It is intended for a fresh disposable installed disk, with
`--check-files downloads` supplying the archive:

```sh
sg kvm -c 'python3 tools/check-installed-release.py \
  --disk build/installed-xenocara.img \
  --check-script bootstrap/user/xenocara-bootstrap.sh \
  --check-files downloads --log-prefix xenocara-bootstrap'
```

`build/xenocara-bootstrap-test.log` contains `XENOCARA_BOOTSTRAP_OK`, and the
validation log records native compilation and synced shutdown. The script
explicitly gives `/usr/xobj` to `build:wobj` so it does not depend on that
ownership being present already. X libraries, the server, applications and
release sets are not built by this bootstrap check.

The first native Xenocara library, bundled libpng 1.6.58, built successfully
on `build/installed-xenocara.img`. `bootstrap/user/xenocara-png-check.sh`
uses the release BSD wrapper and then compiles/runs upstream `pngtest.c`
against the resulting static library and upstream PNG fixture. The test
reported `libpng passes test` and `XENOCARA_PNG_OK` in
`build/xenocara-png-test.log`; the installed-system harness completed synced
shutdown (`build/xenocara-png-validation.log`). No libpng source adaptations
were needed. This is a library checkpoint, not completion of Xenocara.

Native FreeType built and passed glyph rasterization checks on the Xenocara
checkpoint. `bootstrap/user/xenocara-freetype-check.sh` links a native client
against the installed shared library, loads the release DejaVu Sans font,
and renders A through Z at 32 pixels. All 26 glyphs had valid advances and
nonempty grayscale coverage (total 1104017). See
`build/xenocara-freetype-test.log` and
`build/xenocara-freetype-validation.log` for the successful build, runtime
checks and synced shutdown. No FreeType source adaptations were needed.

For native builds run through `check-installed-release.py`, `--timeout 0`
explicitly removes the guest run limit. The default remains 600 seconds for
ordinary installed-system checks; negative limits are rejected before QEMU
starts. This allows long build jobs to finish without the ordinary smoke-test
time limit terminating them. Guest failures and missing completion markers
still fail validation.

Native fontconfig built and installed successfully. Its initial runtime
check exposed a bootstrap-script cache issue: invoking `ldconfig` without
arguments omitted `/usr/X11R6/lib`, so `fc-query` could not locate the newly
installed library. The Xenocara checks now explicitly include that directory,
matching the normal boot script's treatment of X libraries.

Reusing the completed native build, the corrected runtime check passed font
query, cache generation, family matching and listing for the release DejaVu
Sans font. See `build/xenocara-fontconfig-test.log` for the build and initial
cache failure, and `build/xenocara-fontconfig-runtime-test.log` plus its
validation log for `XENOCARA_FONTCONFIG_OK` and clean shutdown. The repeatable
build/runtime script is `bootstrap/user/xenocara-fontconfig-check.sh`.

The installed Xenocara build now uses two disks:
`build/installed-xenocara.img` for the boot/root filesystem and
`build/xenocara-usr.img` (32 GiB) for `/usr`. Always attach the latter with
`check-installed-release.py --data-disk build/xenocara-usr.img` when booting
this checkpoint. The harness rejects a missing secondary disk or one that
names the same file as the boot disk, including hard-link aliases.

The first XCB/Xlib attempt stopped at its free-space guard with only 818 MiB
free on the original `/usr`. Its contents were copied to the new FFS2 disk,
and fstab now identifies that disk by DUID. The old `/usr` partition remains
intact. Recursive diff emitted warnings for relative symlinks but returned
success (also present in upstream diffdir.c), so that comparison was not
accepted as complete verification. A subsequent reboot and independent mtree
comparison verified SHA256 file contents, types, symlink targets, ownership,
modes and sizes for the Xenocara source, object and installed X11R6 trees
against the old filesystem. See `build/xenocara-storage-test.log` and
`build/xenocara-storage-validation.log` for all three verified-tree markers,
the larger mount, native compiler checks and synced shutdown. Boot-time
reordered base binaries were not claimed to remain byte-identical.

The XCB/Xlib build has resumed on this larger checkpoint in
`build/xenocara-xlib-large-test.log`; completion and runtime checks remain
pending.

The repeatable core X client-library stage is
`bootstrap/user/xenocara-xlib-check.sh`. It builds libxtrans, Xau, Xdmcp, the
release's XCB library list and Xlib in upstream dependency order, then links a
native client for XCB display parsing, Xlib geometry/keysyms and Xau file
round-trip checks. It can be run on the two-disk Xenocara checkpoint with:

```sh
sg kvm -c 'python3 tools/check-installed-release.py \
  --disk build/installed-xenocara.img --data-disk build/xenocara-usr.img \
  --check-script bootstrap/user/xenocara-xlib-check.sh --timeout 0 \
  --log-prefix xenocara-xlib-large'
```

The current run has built libxtrans; remaining libraries and final runtime
checks are still pending. These checks do not open a display or prove an X
server. Source inspection also found that Xorg's BSD platform selection lacks
a LoongArch case; that server adaptation remains to be implemented and built.

`tools/stage-xenocara.py` now stages an Xorg platform adaptation into
`build/xenocara-overlay/` without changing the pristine release tree. The
architecture-neutral arm64 BSD video backend is reused under the shared name
`generic64_video.c`; both aarch64 and loongarch64 select it with 64-bit GLX
alignment. The script updates configure.ac, the shipped configure script,
and the automake/generated BSD build rules together, preserving the backend's
copyright and original provenance. A manifest records upstream and staged
file hashes so the transformation is inspectable for future release updates.

`python3 tools/check-xenocara-stage.py` passed shell syntax and executable
architecture-selection checks for LoongArch, arm64 and RISC-V, plus source
preservation and backend/rule consistency checks
(`build/xenocara-stage-validation.log`). This verifies staging and selection,
not compilation or operation of Xorg. The overlay has not yet been applied
to the active guest; the native X server build and display validation remain
pending after its libraries finish.

The Xorg overlay also supplies LoongArch full and write memory barriers in
`hw/xfree86/common/compiler.h`. Previously this architecture reached the
fallback no-op macros. Both now use `dbar 0` with a compiler memory clobber.
The staging check compiles the actual adapted header with release X protocol
and pixman headers through the OpenBSD cross SDK, then disassembles the
LoongArch object to require one `dbar 0` in each barrier function. Those
code-generation checks passed along with the existing architecture-selection
checks (`build/xenocara-stage-validation.log`). This does not yet validate
Xorg execution or physical GPU ordering; native server testing remains
pending.

The follow-on library driver is
`bootstrap/user/xenocara-libraries-check.sh`. It asks the release Makefile
for the expanded SUBDIR order, continues after Xlib, and retains the enabled
DRI/GL libraries, including Mesa. It then checks a known premultiplied-alpha
pixman composite and installed package metadata. The script passed shell
syntax checks; host OpenBSD-make evaluation with the release's enabled
GL/DRI settings selected 37 remaining libraries from libXext through
libepoxy. Its pixel fixture also passed against Linux-host pixman 0.46.4.
Those are preflight checks only: the native OpenBSD library stage has not
started, and native compositing is unverified. Run it only after the core
XCB/Xlib stage finishes, using the two-disk checkpoint and `--timeout 0`.

The core native X client-library stage has completed successfully on the
two-disk checkpoint. Transport, authorization, all selected XCB libraries and
Xlib built and installed; the linked native client passed display parsing,
geometry, key-symbol and Xau authorization-file round-trip checks. Evidence:
`build/xenocara-xlib-large-test.log` contains `XLIB_RUNTIME_OK` and
`XENOCARA_XLIB_OK`, and its validation log confirms synced shutdown. The next
37-library stage is running in `build/xenocara-libraries-test.log`; it has not
yet completed. No X server/display connection was tested by the core stage.

The staged Xorg overlay now includes `apply.sh`, which validates every source
and payload hash before installing any adaptation. It accepts either pristine
or already-staged source hashes to support repeat application, and preserves
the release file modes (the release configure script is mode 644 and is run
through sh). Unknown source edits or corrupted payloads fail before writes.

`tools/build-xenocara-overlay-check.py --output NEW_DIRECTORY` packages a
native test with a checksum-pinned payload and generates `check.sh` for the
installed-system harness. The corrected test passed in
`build/xenocara-overlay-fixed-test.log`: initial application, repeat
application, mode preservation, rejection of an altered source and rejection
of an altered payload without replacing earlier files. Its validation log
confirms synced shutdown. An earlier test incorrectly required executable
configure permissions; that fixture assertion was corrected to compare with
the pristine release. These tests used temporary source copies; the real Xorg
guest source has not yet been adapted or built.

`bootstrap/user/x11-draw-check.c` provides the upcoming server drawing check.
It opens DISPLAY, requires a TrueColor visual, allocates red/green/blue/white,
checks their pixel values against the visual masks, fills the root window
with four vertical bands, and verifies every pixel through XGetImage.
`--hold` emits `X11_FRAME_READY` and waits for a newline before closing the
connection, allowing a later QMP capture while the drawing still exists.

The fixture compiled with warnings treated as errors and passed both modes
on a disposable Linux-host Xvfb display at 1280x800x24
(`build/x11-draw-preflight/validation.log`). This is host preflight only;
OpenBSD Xvfb, real Xorg, and host-visible GPU capture with this client remain
unverified until the native server build is available.

CPU identity now separates `ci_hwid` (CSR/mailbox/IPI target) from dense
`ci_cpuid` (OpenBSD software index). The permanent pmap CPU registry assigns
software indices before secondary CPUs can enter MI lock/scheduler work.
This also keeps direct MI consumers such as witness's `ci_cpuid` array
index consistent with `cpu_number()`. Device discovery, startup, wake IPIs
and TLB shootdowns continue to use hardware IDs.

Validation rebuilt all 389 BRINGUP kernel objects. The two- and four-CPU
mapped-entry probes now start secondary CPUs in reverse hardware order and
assert the resulting dense indices before exercising remote TLB invalidation,
instruction synchronization and wakeups. The MI mutex/MP-lock probes use
synthetic sparse hardware metadata IDs (17, 117, 217, 317) while indexing locks
with dense software IDs; these synthetic IDs are not used as QEMU IPI targets.
Both probes and the interrupt-dispatch probe passed with two and four CPUs.
Four-CPU direct and EFI BRINGUP boots also passed secondary hatch/timer checks,
static/shared crypto and synced poweroff. Logs are
`build/cpu-index-{mapped,lock,irq}-validation.log` and
`build/cpu-index-{kernel4,efi4}-validation.log`. All tests used KVM with
`kernel-irqchip=off`. This establishes the numbering distinction, not sparse
physical topology support or normal SMP scheduling; those remain unfinished.

The next native server stage is packaged with:

```
python3 tools/build-xenocara-server-check.py --output build/xenocara-server-payload
```

After the remaining-library run has finished and shut down, run it against
both Xenocara disks (never run two guests against these writable disks):

```
sg kvm -c 'python3 tools/check-installed-release.py --disk build/installed-xenocara.img --data-disk build/xenocara-usr.img --check-files build/xenocara-server-payload --check-script build/xenocara-server-payload/check.sh --timeout 0 --log-prefix xenocara-server'
```

The payload pins its archive SHA256, applies the verified overlay to the
guest source copy, and builds font tools, xkbcomp, xdpyinfo, keyboard data,
release fonts and the X server with the release GL/DRI settings. It then starts
native Xvfb on a local-only test display and verifies all pixels of a
1280x800 four-band drawing through Xlib. The server process is stopped on
success or failure, with its log included in the serial output. Host
preflight has checked shell syntax, archive integrity/source inclusion and
the release wrapper's LoongArch GL/DRI choices. The native server build and
runtime test are still pending. Even a successful Xvfb test will not establish
Xorg device/input support; the separate virtio framebuffer test remains needed.

The FPU-specific SMP compile guard has been removed after auditing the existing
eager-save contract: `cpu_switchto()` saves/clears its local FP owner while the
MI scheduler lock is held, before the outgoing process can migrate. Stopped
processes have saved PCB state rather than a lazy remote FP owner. Remaining
CPU attachment, scheduling, interrupt and pmap guards still prevent enabling a
full MP kernel prematurely.

`make build/smp-fpu-2.elf build/smp-fpu-4.elf` builds a new physical-entry
fixture using the actual kernel `fpu_load()`, `fpu_save()` and scalar/vector
assembly, compiled with `MULTIPROCESSOR`. Each CPU starts with unrelated live
FP state, then receives a shared synthetic process in a release/acquire
handoff. All scalar registers, supported vector lanes, condition codes and
rounding modes are checked before changing and saving them for the next CPU.
The fixture checks private-owner preservation, cleared ownership and disabled
FP after each save. It passed 512 transfers per CPU with both two and four CPUs:

```
sg kvm -c 'python3 tools/check-smp-start.py --fpu --kernel-irqchip off'
```

Evidence is in `build/smp-fpu-validation.log`. This is explicit handoff, not
scheduler-driven process migration. A rebuilt 389-object BRINGUP kernel also
passed `build/smp-fpu-vector-validation.log`: four CPUs exposed, secondary
timer/hatch checks, and the existing LASX userland signal/fork/scheduling/ptrace
fixture on the single active scheduler CPU. Real multi-CPU scheduling and
migration tests remain necessary before claiming SMP support.

The generic `intr_barrier()` now has an MP path using
`sched_barrier(&cpu_info_primary)`, matching the current policy that device
interrupts target the primary CPU. A process on another CPU must wait for that
CPU to pass through the scheduler before assuming earlier handlers completed.
The local process-context assertion and memory barrier remain. Per-handler
CPU affinity will require selecting the handler's actual CPU instead.

The MP interrupt object compiles with the scheduler-barrier reference retained;
the full UP BRINGUP kernel rebuild and two-/four-CPU mapped-entry KVM probes
passed (`build/intr-barrier-{kernel-build,probes-validation}.log`). Remote
scheduler-barrier behavior is not yet runtime-validated: the interrupt
controller still rejects full MP builds pending shared-handler synchronization
and non-MP-safe driver locking. This change does not remove that guard.

External interrupt handlers now retain `IPL_MPSAFE` separately from their
priority. The MP dispatch path takes/releases the kernel lock for unsafe
handlers below IPL_SCHED, following the release plic(4) convention. The
controller's compile guard remains because handler-table synchronization is
not yet implemented. A temporary compile-only copy with that guard omitted
compiled with `MULTIPROCESSOR` and retained `_kernel_lock`/`_kernel_unlock`
references; this is not runtime validation of concurrent driver dispatch.

The hardware bootstrap fixture now shares the UART interrupt between one
MP-safe and one ordinary handler. Full bootstrap checks passed in
`build/intc-mpsafe-final-validation.log`; the rebuilt BRINGUP kernel also
passed PCI INTx delivery and completed disk reads in
`build/intc-mpsafe-pci-validation.log`. One initial bootstrap run failed its
aggregate MMU result (`build/intc-mpsafe-probe-validation.log`), without an
interrupt-controller assertion failure. An instrumented run and two original
fixture reruns passed, so the initial failure's cause remains unresolved.
The final fixture now distinguishes mapping/content failures, fault-count
mismatches and a stale recovery handler instead of reporting only one aggregate
MMU failure. No check has been relaxed.

The intermittent aggregate MMU failure above was reproduced in
`build/mmu-repeat-validation.log` (fourth run). Temporary per-assertion
diagnostics then isolated a failure to the expectation that switching back to
ASID 1 must recover an old cached translation (original line 164;
`build/mmu-lines-validation.log`, third run). That expectation is invalid if
the entry has been evicted. Linux's LoongArch KVM `__kvm_check_vpid()` also
explicitly discards the stored VPID after migration between host CPUs:
https://github.com/torvalds/linux/blob/master/arch/loongarch/kvm/main.c
The exact host event in the failed run was not traced.

The three pre-invalidation checks now accept either the previous cached
mapping or the current page-table mapping. They still reject faults or any
other value. Every post-invalidation check continues to require exactly the
current mapping. This corrects a retention assumption rather than changing
kernel invalidation code. Six consecutive KVM bootstrap runs passed
(`build/mmu-eviction-validation.log`). A separate build of the MMU fixture
with `PROBE_TLB_EVICT` defined deliberately flushes before those three reads;
it also passed (`build/mmu-forced-eviction-validation.log`). Temporary
per-line diagnostics were removed; the committed aggregate failure categories
remain. These tests do not prove that host migration caused every earlier
failure, but they reproduce and correct the observed invalid assertion.

PCI MSI/MSI-X slot bookkeeping now uses an IPL_HIGH mutex. A cookie reserves
its vector before interrupt-controller/device programming, and duplicate-handle
checks include in-progress reservations. Failed establishment releases the
reservation before freeing its cookie; detach retains the slot until device
masking and handler teardown finish. No device configuration or allocation is
performed while the reservation mutex is held.

The two-/four-CPU lock fixture now includes the production PCI reservation
helpers and pristine MI mutex implementation, with unrelated device code
removed by section GC. It fills all 224 slots, rejects overflow, releases them,
then runs 4,000 reserve/duplicate-check/release cycles per CPU, alternating MSI
and MSI-X. An independent atomic owner array detects concurrent slot reuse;
all reservations must be empty at completion. It passed under KVM:
`build/msi-reservation-probes-validation.log`. The new serial marker is
`SMP_MSI_RESERVE_OK`.

The rebuilt BRINGUP kernel also passed four-CPU hatch checks with MSI-X block
storage and static/shared crypto (`build/msi-reservation-crypto-validation.log`),
and INTx disk reads behind nested PCI bridges
(`build/msi-reservation-pci-validation.log`). This validates allocation
bookkeeping, not concurrent device configuration/removal. The interrupt
controller's MP guard remains pending handler-table synchronization.

Native GENERIC has been rebuilt with the CPU identity, interrupt and PCI MSI
reservation changes. The retained build is `build/generic-smp-prep-result.img`;
`build/generic-smp-prep-export/` contains the matching kernel and 438 relink
objects. Native build/export and direct crypto boot passed in the
`generic-smp-prep-*` logs. `build/installed-refreshed-installer.img` was updated
and relinked (`installed-smp-prep-update-validation.log`). Its subsequent EFI
boot passed native compilation, PF/CARP and actual PF traffic filtering, NFS
v2/UDP, v3/UDP and v3/TCP, kernel symbols, virtio framebuffer pixel checks and
USB keyboard/mouse events (`installed-smp-prep-services-http-validation.log`).
The capture is `build/installed-smp-prep-frame.png`. Four CPUs were exposed,
but GENERIC still has one active scheduler CPU. A separate installed boot
passed 64 fork/COW/shared/protect/unmap cycles over 4,096 private pages
(`installed-smp-prep-vm-validation.log`). Release sets remain unchanged.

The initial combined service test stopped while pasting the large command
script into the serial shell (`installed-smp-prep-services-test.log`); the
host harness was polling and the guest accepted an interrupt and clean
shutdown command. The installed-system harness now serves the generated
command script over its loopback HTTP server and verifies SHA256 in the guest
before running it. This avoids pushing large source/script bodies through the
serial terminal input queue. The identical combined test and the additional
VM-script test passed using this transport. GPU acknowledgement and deferred
shutdown remain interactive; the artifact download is completed first.

The remaining Xenocara library run reached Mesa's `libgallium_dri.so` link,
then failed on `R_LARCH_TLS_LE_*` relocations from default-PIE static archive
objects. A native minimal reproducer confirmed that explicit PIC fixes the
link but does not suffice for runtime use: the upstream loader rejects a new
PT_TLS object during post-startup `dlopen()`. The retained libc++abi also has
native TLS and fails when first loaded this way. The failed logs are
`mesa-tls-native-test.log` and `mesa-emutls-native-test.log`; Mesa and the
remaining-library run have stopped, and the X server build has not started.

LoongArch LLVM lowering now uses `LowerToTLSEmulatedModel()` for explicitly
requested emulated TLS, following the release RISC-V backend. The bootstrap
compiler/toolchain rebuild passed (`build/llvm-emutls-build.log`). The native
fixture `bootstrap/user/mesa-tls-check.sh` accepts CC/CXX overrides, reproduces
rejection of native local-exec TLS in a shared object, then builds C and C++
emulated-TLS objects into an archive and a shared library. It creates a thread
before `dlopen()` and verifies distinct initial values and updates in both
threads. This passed on the retained Xenocara guest with the candidate compiler
(`build/mesa-emutls-isolated-validation.log`). Its C-ABI functions are linked
without libc++abi to isolate compiler TLS lowering from the retained runtime
library problem. The subsequent compiler/runtime qualification is recorded
below; these focused tests do not establish complete Mesa support.


The compiler now preserves upstream OpenBSD's emulated-TLS default. The rebuilt
candidate passed the native TLS fixture with ordinary C/C++ flags, including
Mesa-style non-PIC archive objects (`mesa-emutls-default-validation.log`). The
negative explicit-native-TLS link still fails as expected.

`tools/build-cxx-emutls-check.py` packages authenticated release sources and the
candidate compiler for a native libc++abi/libc++ rebuild in a private staging
root. Both libraries built successfully, including static, profiled and shared
variants (`cxx-emutls-resume-validation.log`). Earlier runs stopped on scratch
build-user permissions and a missing staging directory; those runner issues
are fixed. `--resume` reuses a retained work directory after verifying the
compiler digest and refreshing sources from the hash-pinned payload.

The staged runtime passed late loading of a C++ plugin from a C executable
after creating two threads, exception unwinding, independent nontrivial TLS
strings and both TLS destructors. Additional ordinary shared and fully static
C++ executables passed std::thread startup/join, exceptions and the same TLS
checks. All three tests passed again after installation on the Xenocara guest
(`cxx-emutls-install-full-validation.log`). The installed compiler and six
runtime libraries were backed up in
`/usr/obj/cxx-emutls.HcklrwHs/preinstall.F7Wi47bS/original.tar`. The retained build
and staged libraries are in `/usr/obj/cxx-emutls.HcklrwHs`. Installation payloads
use `--resume WORK --install`; they pin the current test fixture, qualify the
staged files, back up replacements and restore the backup if installation or
the installed tests fail. This guest update does not update release sets or
the other running compiler/world build roots.

The Xenocara library runner accepts `XENOCARA_LIBRARY_START=mesa` after the
prerequisite libraries have been installed. It validates the resume point and
checks Mesa prerequisite pkg-config entries. The resumed native run is
`xenocara-mesa-emutls-*` on `installed-xenocara.img` plus `xenocara-usr.img`, using
the newly installed compiler/runtime. Mesa, libGLU and libepoxy remain pending;
the X server build has not yet started.


The prepared X server check now includes `bootstrap/user/glx-draw-check.c`.
It creates a GLX pbuffer/context, rasterizes four colored quadrilaterals and
checks every RGB channel returned by `glReadPixels`, while reporting the GL
vendor, renderer, version and direct-context status. Linux Xvfb/software-Mesa
preflight passed (`build/glx-host-preflight.log`); native OpenBSD rendering is
not yet qualified. `build/xenocara-server-glx-payload` contains this check and
the existing six-file X server architecture overlay. The native runner will
require both the X11 drawing and software GLX pixel checks after the server
build. Hardware GPU acceleration remains a separate unverified requirement.


A full-word remote IOCSR helper now validates physical CPU/address inputs,
issues ANY_SEND with all byte-preserve bits clear, and orders the operation
with memory barriers. Firmware startup's remote pending-bit clear uses this
helper. The mapped-entry probe sends changing words and their complements to
both halves of a spare mailbox on every AP, verifies the values there, and
returns both words to CPU0. It performs 32 rounds per AP while hardware and
software CPU indexes differ. Two- and four-CPU KVM runs passed, together with
the existing mapped-entry/IPI/timer/TLB/cache/wakeup checks
(`build/smp-iocsr-validation.log`). The encoding was checked against
[QEMU's IOCSR ANY_SEND implementation](https://raw.githubusercontent.com/qemu/qemu/master/hw/intc/loongson_ipi_common.c).
This establishes the register-write primitive needed for CPU0 interrupt
acknowledgement from an AP; actual remote EIO pending-bit acknowledgement and
handler-table synchronization remain unqualified. The interrupt-controller SMP
guard remains in place.


Remote EIO acknowledgement now has a hardware-facing KVM probe. With the
external CPU input masked but IPIs enabled, CPU0 injects two MSI doorbells in
each of the seven message banks. Each AP first acknowledges its own local
bank (which must leave CPU0 unchanged), then remotely clears one CPU0 bit
while preserving the other, and finally clears the remaining bit. The probe
also verifies that CPU0's interrupt input stays asserted until the final
acknowledgement. Both two- and four-CPU runs passed
(`build/smp-eio-ack-validation.log`). Register behavior was checked against
[QEMU's EIO controller](https://raw.githubusercontent.com/qemu/qemu/master/hw/intc/loongarch_extioi.c)
and [MSI doorbell](https://raw.githubusercontent.com/qemu/qemu/master/hw/intc/loongarch_pch_msi.c).
The controller teardown path now explicitly acknowledges CPU0 using the tested
remote-write helper, rather than acknowledging the caller's local bank. The
bootstrap suite including shared UART establishment/dispatch/removal passed
(`build/eio-teardown-probe-validation.log`). Handler-table/enabled-mask
synchronization and teardown rundown still require implementation; the SMP
guard remains, and installed/release kernels have not yet been rebuilt with
this change.


External interrupt handlers and enable masks now share an IPL_HIGH controller
mutex on MP kernels (local interrupt exclusion on UP). Dispatch captures a
stable callback under the lock and runs it without the controller lock.
Removal marks the slot retiring, prevents further captures, updates device
masks and acknowledges CPU0, then waits at the existing CPU0 scheduler barrier
before releasing the slot. A retiring slot cannot be reused. Wired sources
remain masked during their callbacks even if another CPU changes handlers;
dispatch also rechecks pending state after taking the lock.

The production table helpers passed two- and four-CPU contention tests with
4,000 acquire/retire/release cycles per CPU, shared-handler capacity checks,
and a separate case where one CPU holds a callback snapshot while another
retires it (`intc-sync-lock-validation.log`, `SMP_INTC_TABLE_OK`). The bootstrap
shared UART suite passed (`intc-sync-probe-validation.log`). Rebuilt BRINGUP
passed four-CPU AP hatch plus static/shared crypto on FFS
(`intc-sync-crypto-validation.log`) and INTx storage reads behind nested PCI
bridges (`intc-sync-pci-validation.log`). The controller's old synchronization
compile guard is removed; other architecture MP guards still prevent enabling
full scheduling. These tests do not exercise the real MI scheduler barrier
under concurrent device detach, which remains an integration requirement.
Native GENERIC, installer and release kernels still need this update.


The first resumed Mesa run (`xenocara-mesa-emutls-*`) was terminated by the
installed-system harness's default 600-second limit while compiling
`format_utils.c`; it did not report a compiler error. QEMU is confirmed gone,
so the new run is a restart after a terminal harness failure, not a duplicate
writer. Boot-time fsck repaired allocation metadata and marked `/usr` clean.
`xenocara-mesa-incremental-*` now uses `--timeout 0`, resumes `make all` with
unchanged compiler/sources/configuration, and removes the interrupted object
before resuming. Completed Mesa objects are preserved. The library runner
supports this explicit mode with `XENOCARA_MESA_INCREMENTAL=yes` and a Mesa
resume point; ordinary builds still clean first. The installed-system harness
now defaults to unlimited time for `--check-script`, retains 600 seconds for
ordinary checks, and reports an explicit run-limit error when a supplied
limit expires. Mesa completion and filesystem/runtime qualification still
remain pending.

The native GENERIC update job `generic-intc-sync-native-*` is rebuilding the
retained `generic-smp-prep-result.img` in a private copy and will save
`generic-intc-sync-result.img`. Its payload contains the remote IOCSR/EIO and
interrupt table synchronization changes. Native export and installed-system
service/device validation remain pending this build.


The incremental Mesa recovery stopped before compilation: make found truncated
or binary dependency files including `fog.d` after the forced shutdown
(`xenocara-mesa-incremental-test.log`). Retained Mesa objects are therefore not
trusted. The new `xenocara-mesa-clean-emutls-*` run uses the ordinary clean build
from Mesa onward with `--timeout 0`; prerequisite libraries remain installed.
Incremental mode is reserved for unchanged builds after a clean guest shutdown,
not filesystem recovery. This replaces the incremental attempt above.


The native GENERIC rebuild with interrupt lifecycle synchronization completed
and shut down cleanly (`generic-intc-sync-native-validation.log`). Its retained
build root is `build/generic-intc-sync-result.img`; the matching kernel and 438
relink objects are exported in `build/generic-intc-sync-export/`. Updating and
relinking `build/installed-refreshed-installer.img` passed
(`installed-intc-sync-update-validation.log`). A separate EFI boot then passed
native compilation, PF/CARP, actual allowed/blocked/restored TCP traffic,
NFSv2/v3, kernel symbols, framebuffer geometry/mmap/all-pixel verification,
USB keyboard/mouse events, and 64 fork/COW/shared/protect/unmap cycles over
4,096 private pages (`installed-intc-sync-services-validation.log`). The host
frame capture is `build/installed-intc-sync-frame.png`. Four CPUs were exposed
under KVM with userspace interrupt controllers; GENERIC still schedules on one
CPU. This checkpoint updates the retained installed test system, not release
sets, the installer image, or the other running build roots.


The mapped secondary-entry probe checks the production idle routine before
installing any IPI or timer handler. On each AP, a nonempty run queue and a
pending software interrupt must independently prevent sleep; each return must
have interrupts enabled. The original probe also expected a reschedule flag
alone to prevent sleep. Installed-system investigation later showed that this
expectation was wrong: the MI idle loop waits on the run queue, and a stale
reschedule request caused host CPU spinning. The corrected probe publishes
runnable work before remote wake requests and passed two- and four-CPU KVM runs
(`smp-idle-resched-validation.log`). `tools/check-idle-gates.py` separately checks
that a reschedule flag alone permits waiting and rejects the previous behavior.
These probes do not establish installed-system idle CPU reduction; that
measurement is tracked in `docs/release-plan.md`.


Address-space switching now reads the user root under the same shared pmap
lock that publishes the hardware PGDL and `ci_curpm`. Its obsolete UP compile
guard is removed; the caller must retain the pmap reference while active.
The mapped-entry probe executes production `pmap_switch` on every CPU through
129 rounds across two user roots and the kernel root. Both user roots map the
same low virtual address to different data, checking local TLB invalidation,
PGDL/ASID state, concurrent switching, and the locked remote-active registry.
A final local-only activation verifies that the destruction predicate excludes
the caller. Two/four-CPU KVM checks passed (`smp-pmap-switch-validation.log`),
as did the UP bootstrap suite (`pmap-switch-probe-validation.log`) and an
explicit MULTIPROCESSOR compilation of the switching implementation. These
checks do not run MI scheduler migration or free pmaps concurrently; the
pmap-destruction and remaining SMP integration guards are retained.


Scheduler-facing CPU attachment is now implemented behind MULTIPROCESSOR.
Mainbus attaches enabled secondary CPUs; CPU attachment initializes their
clock queues, scheduler state, CPU list/array entries and permanent startup
records. Secondary entry registers TLB/wakeup IPIs and stays responsive to
shootdowns while waiting for MI startup to create idle processes. The
`cpu_boot_secondary_processors` hook publishes GO, sends wakeups, and waits
for RUNNING; APs start their local clock and enter `sched_toidle`. Firmware
entry allocation is shared with the existing parked-AP bring-up path. CPU
configuration entries now allow multiple attachments; UP matching still
attaches only the primary.

The CPU, mainbus and shared startup sources compile with MULTIPROCESSOR.
A rebuilt BRINGUP kernel passed four-CPU KVM AP hatch/local timer checks and
static/shared crypto on FFS with clean shutdown
(`secondary-scheduler-wildcard-validation.log`). This validates the shared
entry refactor, not the scheduler-facing branch: remaining pmap/cache/idle
integration guards still prevent a complete MP kernel. Full scheduler,
migration, UVM and concurrent device-detach validation remain required before
claiming SMP support. Installed GENERIC and release artifacts are unchanged.


An experimental `make smp-kernel` target now builds and links all 389 objects
with MULTIPROCESSOR into `build/kernel/SMP/bsd`. The remaining obsolete compile
guards were removed after reviewing shared pmap locking, CPU registration,
broadcast invalidations, active-pmap checking and wakeup integration. This is
an integration target, not the installed/release kernel or a qualified SMP
configuration. The UP bootstrap suite still passes
(`smp-enable-probe-validation.log`). The runtime harness accepts a local
`--gdb-socket` and optional `--gdb-wait` for startup debugging.

Initial full-SMP KVM boots exposed two integration defects. Mainbus now sets
`ncpusfound` from discovered topology before MI per-CPU allocation; previously
secondary timer counters accessed an array allocated for one CPU. A temporary
first-fault diagnostic localized this to `counters_enter`/`evcount_inc`
(`smp-fault-diag-test.log`); that instrumentation has been removed. New process
trampolines now enable CRMD interrupts before entering MI startup, preserving
the scheduler IPL mask. Unlike resumed processes, new processes have no saved
`cpu_switchto` continuation to restore interrupts; waiting for the kernel lock
with interrupts disabled prevented TLB acknowledgements.

The latest four-CPU run reaches user mode and secondary idle scheduling, but
still deadlocks before the shell (`smp-trampoline-registers.log`). CPU0 is in
TLB synchronization while a secondary waits for a mutex with CRMD interrupts
disabled. Generic lock-spin paths need a way to service synchronous TLB
requests, as the dedicated pmap lock already does. The diagnostic guest was
stopped after capture; no full SMP boot/crypto pass is claimed. Other native
builds and installed/release kernels are unaffected.


MI lock-spin loops now service pending synchronous TLB requests through the
MULTIPROCESSOR `CPU_BUSY_CYCLE` hook, without enabling interrupts or invoking
arbitrary callbacks. The lock fixture publishes a request only after CPU1 is
spinning on a real MI mutex held by CPU0, and requires acknowledgement before
releasing the mutex. Two/four-CPU KVM lock and FPU suites pass
(`smp-spin-lock-validation.log`, `smp-spin-fpu-validation.log`).

Secondary entry now installs the uncached MMIO DMW2 window used by bus-space
access, matching the primary CPU. Kernel exception return reloads tp from
KSAVE1, since a sleeping kernel trap can migrate; user exception return still
restores user TLS. The AST loop also reads the current CPU after scheduling.
The register fixture deliberately saves a different kernel tp and requires
KSAVE1 on return. Mapped-entry two/four-CPU checks and the complete UP bootstrap
suite pass (`smp-migration-entry-validation.log`,
`smp-migration-probe-validation.log`). Temporary clock diagnostics are removed.

The experimental SMP kernel reached the shell, passed static/shared crypto on
FFS, synced, and powered off on both four CPUs (`smp-migration-validation.log`)
and two CPUs (`smp-migration-two-validation.log`). A repeat four-CPU run stalled
after root mount and the harness timed out (`smp-migration-repeat-*`); its QEMU
process is gone. These are the first full scheduler smoke passes, not reliable
SMP qualification. The intermittent startup stall still needs diagnosis, and
sustained VM/scheduler/device stress and release-kernel integration remain.


The intermittent SMP root-mount stall was reproduced with live register and
CPU-state captures (`smp-stall3-registers.log`, `smp-stall3-state.log`). All CPUs
had acknowledged their current TLB requests. CPU0 held the pmap lock and was
waiting for sched_lock via wakeup, while a scheduler-held address-space switch
waited for the pmap lock. This was a lock-order inversion, not a lost IPI.

`pmap_switch` now uses local interrupt exclusion without taking the shared
pmap lock. The caller retains its pmap reference, protecting the immutable root
from destruction; root installation and the local flush complete before this
CPU can acknowledge another shootdown. Mutation invalidations still broadcast
to all CPUs, independently of the current-root hint. The remote-active check
is a final-reference destruction safeguard, not a general active-set snapshot.
This supersedes the earlier checkpoint describing switch serialization under
the shared pmap lock.

A new mapped-entry regression holds the global pmap lock on CPU0 while CPU1
must complete a production root switch; it passes with two and four KVM CPUs
(`smp-switch-lock-entry-validation.log`). The UP bootstrap suite passes
(`smp-switch-lock-probe-validation.log`). Three consecutive full four-CPU SMP
boots passed shell startup, static/shared crypto, disk sync and poweroff
(`smp-switch-lock-{1,2,3}-validation.log`). Sustained parallel CPU/VM and device
stress remain required; installed GENERIC and release sets are still UP.


`tools/build-smp-image.py` builds a dedicated native SMP userland fixture.
It requires the requested online CPU count, starts twice as many forked workers
behind a pipe barrier, and runs each for at least ten seconds. Workers verify
private inherited-page COW isolation, repeated anonymous mappings and read-only
protection transitions, and exact floating-point accumulation under preemption.
The parent verifies its original pages and requires positive user-time deltas
from `kern.cp_time2` on every CPU. This measures actual distributed execution,
not merely CPU discovery.

The experimental SMP kernel passed this fixture with four CPUs/eight workers
and two CPUs/four workers, followed by synced poweroff
(`smp-user-four-validation.log`, `smp-user-two-validation.log`). Four-CPU user
tick deltas were 671, 666, 625 and 625. This is a bounded parallel runtime check;
long-running stability, shared-memory/thread stress and full device coverage
remain outstanding.

The clean native Mesa rebuild completed, followed by libGLU and libepoxy; the
remaining-library pixel compositing check passed and the installed Xenocara
guest shut down cleanly (`xenocara-mesa-clean-emutls-*`). After verifying that
QEMU had exited, `xenocara-server-native-*` was started on the same root and
/usr disks with the current overlay payload. It builds font/keyboard tools,
fonts and the X server, then attempts Xvfb X11/GLX rendering checks. This server
job is not yet a successful X server/runtime qualification.


A native `GENERIC.MP` configuration now includes the complete GENERIC device
configuration with MULTIPROCESSOR enabled. Native update payloads, the build
runner and kernel exporter support it with distinct object directories,
`/bsd.generic.mp.native`, and `GENERIC.MP/` relink archives. Build verification
requires an exact configuration marker: GENERIC and GENERIC.MP cannot match
one another by prefix. Python/shell syntax checks and both cross-configuration
negative export checks passed.

`generic-mp-native-*` is running from a private copy of
`build/generic-intc-sync-result.img`, with the current experimental SMP kernel,
four KVM CPUs and userspace interrupt controllers. It will save
`build/generic-mp-native-result.img`; do not read that output as complete until
the build and image-save job finish. The source payload is
`build/generic-mp-kernel-updates.img`. Native completion, matching-object export,
full-device runtime validation and installation/relink qualification are still
pending. The running installed kernel's configuration must match the relink
archive; switching an installed system from GENERIC to GENERIC.MP requires
booting the new kernel before invoking its configuration-specific relink.


Installed-kernel updates now identify the sole GENERIC or GENERIC.MP
configuration in the relink archive before booting the update guest. Mixed
configurations, malformed member paths/types, duplicate members, missing relink
scripts, and archives without objects are rejected. The existing native
GENERIC export passes inspection. Host checks cover both valid configurations
and rejection of a mixed archive.

After installation, the update script invokes reorder_kernel only if
`kern.osversion` identifies the same configuration. A GENERIC-to-GENERIC.MP
transition leaves the matching archive for the next boot and emits
`INSTALLED_RELINK_DEFERRED`; it does not try to relink GENERIC using MP objects.
The shell decision was checked for both matching cases and both transition
directions. Live cross-configuration EFI boot and relink validation remain
pending the native GENERIC.MP build. That build has entered native kernel
compilation under four-CPU KVM; Xenocara is progressing through font generation.


The experimental SMP kernel additionally passed four-CPU native pthread
create/join, mutex/condition, TLS/errno, FP rounding, destructors, cancellation
and fork checks (`smp-pthread-validation.log`). LASX preservation through
signals, fork, scheduling and ptrace passed (`smp-vector-validation.log`), as
did System V shared memory/messages/semaphores and FIFO transfer
(`smp-ipc-validation.log`). Each fixture synced and powered off cleanly.

`bootstrap/user/installed-smp-check.sh` prepares the installed-kernel gate:
require GENERIC.MP and the expected online CPU count, compile/run the hash-pinned
parallel workload, wait for boot-time relinking, verify the installed kernel
checksum, run another randomized relink, and require a changed kernel checksum
plus a successful relink log. A subsequent EFI boot must still validate that
newly relinked kernel. Shell syntax passed; live execution remains pending the
native GENERIC.MP build/export. Prepared HTTP payload:
`build/installed-smp-payload`, containing `check.sh` and `smp-check.c`.
Xenocara has finished its font prerequisites and entered X server compilation;
X11/GLX runtime qualification is still pending.


The experimental SMP kernel (SHA256
`c47188a40a236f008f34344c1c8e82829e6850bdc7efd2bcb75be15b49219f71`)
passed additional four-CPU KVM device checks with `--kernel-irqchip off`:
virtio and e1000e networking transferred and verified 262144 bytes in each
direction (`smp-network-*`, `smp-e1000e-*`); USB keyboard/mouse input,
detach, reattach and reuse passed (`smp-hid-*`). Crypto fixtures booted from
NVMe, AHCI, virtio SCSI and xHCI USB storage and synced/powered down cleanly
(`smp-nvme-*`, `smp-ahci-*`, `smp-vioscsi-*`, `smp-usb-storage-*`). The virtio
GPU fixture validated wsdisplay geometry/mapping and every pixel of the
1280x800 host-visible color-bar scanout (`smp-gpu-*`). All runners exited
successfully. These are bounded QEMU device checks of the experimental kernel,
not native GENERIC.MP installation/relink qualification, sustained storage
stress, accelerated graphics, or physical-hardware coverage.


The four-CPU native GENERIC.MP build completed and synced/powered down cleanly
(`generic-mp-native-validation.log`). After the runner finished saving
`build/generic-mp-native-result.img`, the exporter produced
`build/generic-mp-native-export/{bsd,kernel.tgz,SHA256}` with 438 matching
relink objects. The EFI installed update is now being tested separately;
installation, MP boot and randomized-relink reboot are not yet qualified.

The upstream overlay audit found the existing virtio GPU overlay missing from
the baseline manifest. Review confirmed its serial-console preservation and
command DMA synchronization-range changes. The original file was compared
byte-for-byte with the sys.tar.gz archive after verifying the archive against
its recorded authenticated SHA256. Its baseline is now recorded; all 51 direct
upstream overlays pass `make check-upstream-baseline`.


The exported native GENERIC.MP kernel passed the four-CPU parallel COW,
mapping/protection and floating-point workload (`generic-mp-native-smp-*`)
and bidirectional verified TCP transfer (`generic-mp-native-network-*`). Both
guests synced and powered off successfully. The installed GENERIC-to-GENERIC.MP
update passed (`installed-mp-update-*`), including the expected
`INSTALLED_RELINK_DEFERRED` marker. A fresh EFI boot has entered GENERIC.MP
multiuser startup; its service/workload/relink gate is still running
(`installed-mp-relink-*`). A subsequent boot of the relinked kernel is still
required before installation/relink qualification can be claimed.


The first installed GENERIC.MP EFI boot passed four-CPU native compilation and
parallel workload, PF/CARP and traffic filtering, NFSv2/v3 UDP/TCP, and EFI
kernel-symbol checks (`installed-mp-relink-*`). Boot-time archive consumption
and explicit randomized relinking passed with valid before/after checksums and
a changed kernel hash. The guest shut down cleanly. The subsequent EFI boot
of that relinked kernel is running (`installed-mp-reboot-*`), adding USB input
and host-verified GPU framebuffer checks.

The native X server build and Xvfb X11 all-pixel drawing test completed, but
the following GLX test aborted with a core dump (`xenocara-server-native-*`).
The harness correctly failed; software OpenGL runtime remains unqualified.
The guest shut down cleanly. Diagnose this abort before claiming Xenocara
runtime completion or rebuilding release X sets.


The randomized native GENERIC.MP kernel passed its subsequent fresh EFI boot
(`installed-mp-reboot-*`), native compiler, PF/CARP and traffic filtering,
NFSv2/v3 UDP/TCP, EFI symbols, USB keyboard/mouse and host-verified framebuffer
checks, followed by clean shutdown. This completes the installed SMP
update/relink/reboot checkpoint; long-duration stress and refreshed release
sets remain separate gates.

A focused GLX diagnostic reproduced the abort specifically inside
`glXCreateNewContext`, before make-current or rendering. The native core and
executable remain in `/usr/obj/glx-diagnostic.lsT6bljs` on the Xenocara data disk.
The maintained GLX fixture now prints unbuffered stage markers. The server
check retains failed workspaces under /usr/obj across reboot and preserves
its failure status; success still removes temporary files. Host shell checks
validated both cleanup outcomes. The instrumented GLX fixture passed its full
pixel test under Linux Xvfb with an explicit 1280x800x24 screen; this does not
resolve or qualify the native OpenBSD GLX failure.


GLX context creation's abort is confirmed in the installed libLLVM disassembly:
its hidden `__clear_cache` calls `__compilerrt_abort_impl` with the fallback
line 212 (`glx-inspect-llvm-*`). A preload could not replace that hidden helper.
The compiler-rt overlay now enables LoongArch `ibar 0` on OpenBSD as on Linux,
with a compiler memory clobber. The host compiler-rt builder also honors source
overlays; all 150 objects rebuilt successfully and all 52 upstream overlay
baselines match authenticated release files.

`bootstrap/user/cache-sync-check.c` repeatedly rewrites an executable mapping,
synchronizes it and calls alternating native instruction sequences. A native
OpenBSD build of the patched helper passed all 100 iterations and clean shutdown
(`cache-sync-native-*`); the Linux host check also passed. The installed LLVM
library still contains the old helper. Native shared objects are being exported
from the retained completed base build for a proper relink and GLX retest;
software OpenGL is not yet qualified. Existing running clean/compiler builds
predate this fix and require consolidation before release sets are regenerated.


Native LLVM relinking used 1873 shared objects exported from the retained
completed `base-regress-libc-fixed-result.img`, with the corrected clear_cache
object linked explicitly (`llvm-cache-relink-*`). The first candidate check
still selected the installed library despite LD_LIBRARY_PATH; an explicit
candidate preload demonstrated successful GLX rendering (`llvm-cache-diagnostic-*`).

The corrected library and compiler-rt archive are now installed on the Xenocara
guest. `llvm-cache-install-*` passed 100 executable-page rewrites using the
installed compiler runtime and the complete GLX raster/pixel check with neither
LD_PRELOAD nor LD_LIBRARY_PATH. Mesa reported llvmpipe LLVM 22.1.6 and OpenGL
4.5. The runner and guest shut down successfully. Installed SHA256 values:
libLLVM.so.10.0 `890b9385aa1acb92a9839a98358a737716c0d9c11575919aca9a0f6763b22c3b`;
libcompiler_rt.a `7677357e3f3141ef59e3cdfcea94a2ea0ae995047e6e02379a540d257a95b274`.
Rollback copies remain in
`/usr/obj/llvm-cache-relink.q2NwSUZb/preinstall.n8PtIr3A`.
The installation/check procedure is `bootstrap/user/llvm-cache-install-check.sh`.
This is a Xenocara-guest checkpoint, not yet a refreshed base or compiler set.

`bootstrap/user/xenocara-apps-check.sh` builds the remaining application, data,
selected driver, utility and documentation trees, then checks glxinfo and an
xterm child under Xvfb. Shell syntax passed; its native job is running as
`xenocara-apps-native-*` on the Xenocara root and /usr disks. These remaining
builds, a real Xorg framebuffer session, X sets and release installation remain
unqualified until their corresponding checks finish.


A real Xorg display gate is prepared in `bootstrap/user/xorg-frame-check.sh`
and packaged by `tools/build-xorg-frame-check.py`. It starts Xorg using wsfb
on ttyC0 with the wscons keyboard/mouse drivers, draws four color bands and
verifies every pixel through X11. The installed runner's new `--x11-frame`
option additionally verifies the complete 1280x800 QEMU scanout before
acknowledging the client. A bounded five-second wait permits shadow framebuffer
updates; a mismatch or missing capture fails the run. It requires an extra
script, `--gpu-frame` and a distinct new output path. Python/shell syntax and
negative argument checks passed. Live Xorg validation is pending the running
Xenocara application/driver build. Prepared payload: `build/xorg-frame-native-payload`;
run it with `--usb-input`, `--gpu-frame` and `--x11-frame` on separate new PNGs.

The installed GENERIC.MP sound check (`installed-mp-sndiod-*`) is running on
four KVM CPUs, separate from the Xenocara guest. It exercises normal sndiod
playback through emulated HD Audio; its captured WAV must separately pass
`tools/check-audio-wav.py` before audio is recorded as functional under SMP.


Installed four-CPU GENERIC.MP sndiod playback passed through QEMU HD Audio
(`installed-mp-sndiod-*`), with MSI attachment, normal sndiod client operation
and clean shutdown. The captured `installed-mp-sndiod.wav` retained QEMU's
zero RIFF/data lengths. `tools/check-audio-wav.py --allow-unfinalized` validated
the complete PCM frames without changing the file: 2.000 seconds, 479 Hz,
stereo correlation -1.000000. The ordinary WAV parser rejects those unfinished
header lengths; do not describe this capture as a finalized WAV container.

`bootstrap/user/installed-smp-stress-check.sh` adds a longer installed-kernel
gate: hash-pinned native compilation followed by 20 rounds of the parallel
COW/mapping/protection/FP workload, requiring per-CPU user work each round.
It requires GENERIC.MP and the expected online CPU count. Shell syntax passed;
`installed-mp-stress-*` is running on the installed SMP test root with four KVM
CPUs. Completion and sustained-stress success are still pending. The Xenocara
application/driver build continues on its separate root and /usr images.


Xenocara staging now supplies all five `md.loongarch64` set manifests. They
retain the release's RISC-V64 common X/GL/DRI/libdrm/server/input inventory,
with explicit omissions for Radeon/Vulkan Mesa outputs and video DDX modules
not selected by the current upstream LoongArch defaults. This describes the
current wsfb/software-rendering build; it does not qualify physical GPU support
or remove the broader driver goal. Driver/Mesa selection files are included
in source-integrity checks; a new architecture selector requires list review.
Future driver enablement must update both build selections and set manifests.

The staging test runs upstream gensetlist for each LoongArch set, rejects
unsafe/duplicate entries and checks essential Xorg/wsfb/GLX files. Current
combined MI+MD path counts: xbase 881, xetc 39, xfont 1214, xserv 78 and
xshare 3403. All staging, architecture-selection and barrier-codegen checks
passed; eleven files are now staged. This is not an installed-inventory or
release-set pass: native installation/staging must still be compared against
the manifests without ignoring missing or extra files. Native overlay-integrity
payload prepared at `build/xenocara-sets-overlay-payload`; execution pending
an available test guest. The existing application build has not yet applied
these newly prepared manifest files.
