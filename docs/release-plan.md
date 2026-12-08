# Release and maintenance requirements

This is a development plan, not a claim of release readiness.

## Current priority

Complete the OpenBSD 8.0 LoongArch64 OS: native kernel and base-system
builds, compiler and libraries, bootloader and installer, supported QEMU
devices, SMP, regression coverage, and complete installation/upgrade tests.
Package builds and public server deployment are deferred until the OS is built,
as requested by the user. Do not divert OS work into a ports bulk build.

The clean native world, release staging, expanded GENERIC.MP kernel, sets and
installer have passed. Fresh installation, same-version upgrade, installed EFI
boot/services, graphics/input, runtime/SMP/audio and the released-kernel device
matrix also passed. The consolidated development release is now
`build/release/8.0/loongarch64/`. See [the current evidence summary](release-8.0.md)
for test scope, artifacts and unresolved architecture limitations.

The subsequent compiler/base refresh also completed acceptance and was promoted
on 2026-12-07. The canonical release now contains that refresh. All required
local QEMU build, installation, upgrade and device/runtime gates passed; see
the current evidence summary for exact test scope. Public signing/distribution
and packages remain deferred. Physical hardware is unvalidated. Entries below
retain chronological failures and pending states; later results supersede them
where explicitly recorded.

For a clean build from an already completed native world, stage updates with
`tools/build-world-updates.py --native-tools --output <new-image>`. This keeps
installed native utilities instead of copying bootstrap binaries over them;
it still installs current port overlays, configuration and build scripts.
Omit `--resume-after-clean` for the clean-build gate. The generated source
Makefile retains the upstream cleandir step. This mode requires a complete
native world with the prerequisite utilities installed; bootstrap roots still
use the default seeding behavior. Payload validation alone does not prove a
successful native world rebuild.

## Compiler runtime recovery (2026-12-03)

The `compiler-current-native` clean self-rebuild completed the compiler
subtree, C/C++ executable checks and rounding checks, then failed while
rebuilding compiler-rt: `gcc_personality_v0.c` could not find `unwind.h`.
The guest synced and powered down; the runner exited nonzero and preserved
`build/compiler-current-native-result.img`. This is a failed checkpoint,
not a qualified compiler export.

The runtime wrapper explicitly selects installed release resource headers for
object-tree Clang and checks that `unwind.h` can be compiled. The first recovery
passed this check, rebuilt compiler-rt and both C++ libraries, then failed in
`libexec/ld.so`: its `-Werror` correctly rejected the wrapper's unused
`--ld-path` option on compile-only commands. It synced and shut down; the
runner exited nonzero and saved `build/compiler-resource-recovery-result.img`.
Evidence remains in `build/compiler-resource-recovery-{test,validation}.log`.

Commit `616fc75` fixes the wrapper to select the rebuilt linker only for link
commands, retaining the loader's warnings-as-errors policy. Host wrapper tests
covered C and C++, `-c`, `-S`, `-E`, `-fsyntax-only`, argument preservation and
linker selection. Native validation of this second fix remains pending.

The second recovery rebuilt the compiler subtree and runtimes, including
successful compilation and linking of the loader with its warnings-as-errors
policy intact. Installation failed because the private staging tree lacked
`usr/share/man/man1`. The guest synced and shut down, the runner exited
nonzero, and `build/compiler-runtime-link-recovery-result.img` was saved.
Logs remain in `build/compiler-runtime-link-recovery-{test,validation}.log`.
The runtime wrapper now creates the install destinations for loader manuals,
`ldd` and `ldconfig`, including `usr/bin`, `sbin` and both manual sections.

The active third recovery uses that saved image and a payload containing only
the corrected runtime script, four KVM CPUs, 16 GiB RAM and the idle-corrected
GENERIC.MP kernel. It reruns the compiler build/check script without the
self-rebuild clean step, then rebuilds and tests the runtimes. Logs are
`build/compiler-runtime-stage-recovery-{test,validation}.log`; its output will
be `build/compiler-runtime-stage-recovery-result.img`. All failed logs must
remain intact. Export qualification must account explicitly for the original
clean build and the successful recovery; do not remove failure markers or
claim that a failed run passed. Runtime installation and validation remain
pending.

## Completed clean native world checkpoint

`world-clean-native` completed release `make build` without a resume/skip-clean
marker, passed the native binary-tool checks, synced and powered down. The host
runner exited zero and saved `build/world-clean-native-result.img` (16 GiB
logical). Evidence is `build/world-clean-native-{test,validation}.log`.
The saved `/bin/ksh`, `/sbin/init`, `/usr/bin/make` and `/usr/bin/clang` were
extracted and verified as LoongArch ELF; their hashes are retained locally in
`build/world-clean-native-artifacts.json`.

This proves that clean native world build path for its staged source revision,
not the final current release. Read-only payload audits found older
`LoongArchISelLowering.cpp`, missing `compiler-rt/lib/builtins/clear_cache.c`,
and older loader `loader.c`, `ldasm.S`, and `rtld_machine.c`. Their current fixes
must be included in the consistent compiler/runtime/world rebuild. The current
native compiler build remains running separately; do not substitute this older
world's compiler for its validated result.

`build/world-current-native-updates.img` was prepared with `--native-tools`,
retaining installed native utilities and restoring the full upstream clean
build recipe. Read-only FFS payload audits match all 24 GNU/toolchain, 8 loader,
and 161 kernel overlay files (`build/world-current-native-*-audit.json`).
This verifies the payload only. Apply it after the corrected compiler/runtime
is available; complete the consistent rebuild before release staging, set
creation and final installation/upgrade tests. The expanded native GENERIC.MP
kernel has since passed installed EFI boot/relink and QEMU storage, networking,
graphics/input and corrected audio playback checks; see `driver-coverage.md`.
The current prepared source payload is `world-expanded-idle-updates.img`,
including the corrected idle path; all 284 regular overlay files matched its
read-only audit. Its audit and digest are recorded below. The earlier
`world-expanded-current-updates.img` predates that correction and is historical.

The next full-world update may request `--jobs 4` with four KVM CPUs and
sufficient guest memory (16 GiB for the compiler build workload). The script
passes this to native make while retaining the original serial `make build`
invocation by default. Job forwarding and invalid-input rejection were checked;
a complete parallel world rebuild is still pending. The separately prepared
`build/world-current-native-j4-updates.img` contains `WORLD_JOBS=4` and passed
the same GNU, loader and kernel overlay audits. It must wait for the corrected
compiler/runtime; the earlier serial payload remains a separate checkpoint.

## Driver compatibility scope

The requested port includes as broad a range of upstream OpenBSD drivers as
practical on LoongArch: GPUs, Ethernet adapters, Wi-Fi adapters, USB host
controllers and peripherals, and storage controllers. QEMU virt validation
is the initial platform milestone, not the final limit of driver coverage.

Audit shared driver dependencies on bus_space, bus_dma, interrupt routing,
MSI/MSI-X, cache coherency, memory ordering, firmware loading, and platform
discovery. Enable compatible machine-independent drivers and fix architecture
integration issues rather than maintaining a permanently minimal device list.
GPU support also requires the relevant DRM, console, and Xenocara integration;
Wi-Fi requires firmware and functional association/data-path testing where
applicable. Existing upstream device limitations still apply.

Maintain a device support matrix separating compilation, attachment, functional
I/O, and sustained/reboot testing. Record exact models and test environments.
Use QEMU for devices it emulates and physical hardware for capabilities it
cannot establish. Never report untested hardware as working based only on a
successful build or a related emulated device. Physical hardware validation
will require access to representative devices; emulation alone cannot prove
broad GPU, Ethernet, Wi-Fi, and USB hardware compatibility.

## Maintainability and 8.1

The port must be maintainable across upstream releases, including 8.1.
Keep authenticated upstream sources pristine and commit adaptations separately.
Before rebasing, record source versions, signing keys, archive hashes, toolchain
versions, port commit, and the QEMU configuration used for validation.

Replace scattered release constants with shared release metadata as build tooling
is consolidated. Record the upstream baseline for each adapted existing file;
compare old upstream, new upstream, and the port during upgrades so overlays
cannot silently discard upstream fixes. Make adaptation scripts fail on unexpected
source content. Keep architecture changes small enough to review independently
and prepare suitable changes for upstream review.

For each new release, authenticate and retain its sources separately; rebase
adaptations; rebuild kernel, base, toolchain and installation media; run device,
ABI and regression tests; test fresh installation and upgrade from the previous
supported release. Retain the old release artifacts and a reproducible build
recipe. Track upstream security fixes between releases. A version-number change
alone is never an accepted port upgrade.

## Future public distribution

Use the familiar upstream directory structure on a project-controlled HTTPS
server. Example layout (planned artifacts, not currently available):

```
/pub/OpenBSD/
    8.0/
        loongarch64/              # kernels, installer, sets, SHA256, SHA256.sig
        packages/loongarch64/     # future signed native packages
        packages-stable/loongarch64/
    8.1/
        loongarch64/
        packages/loongarch64/
    snapshots/
        loongarch64/
        packages/loongarch64/
```

Configure `/etc/installurl` with the mirror root, for example
`https://mirror.example.org/pub/OpenBSD`. The release pkg_add implementation
constructs the release/architecture package path from that root. Preserve normal
pkg_add behavior and test it end to end once the OS and package build environment
are ready. Directory layout alone does not supply compatible packages.

Use project-owned release and package signing keys, with public keys installed
through a verified trust path; never disable signature verification to make the
mirror work. Identify the distribution as an unofficial port. Keep private keys
out of the repository and build artifacts. Publish complete validated releases
atomically, retain build provenance and source adaptations, and test client
verification and upgrades before publishing. Do not advertise packages, syspatch,
sysupgrade, or hardware support until each has been implemented and tested.

References checked against upstream documentation and the 8.0 pkg_add source:

- https://man.openbsd.org/release
- https://man.openbsd.org/installurl
- https://man.openbsd.org/pkg_sign
- https://www.openbsd.org/faq/faq15.html
- https://cdn.openbsd.org/pub/OpenBSD/8.0/

## Overlay baseline checks

`docs/upstream-baseline.json` records the original SHA256 of every existing
8.0 upstream file replaced by a file in `port/`, plus the authenticated source
archive hashes. The initial 11 file hashes were checked directly against the
archives after verifying their signed checksum manifest. No downloaded sources
were changed.

Run `make check-upstream-baseline` against the extracted current release.
For an upgrade, run `python3 tools/check-upstream-baseline.py --upstream PATH`
against the separately authenticated candidate source tree. Changed or removed
baseline files and new upstream paths overlapping port files require review.
Compare old upstream, new upstream and the overlay; incorporate upstream fixes
before intentionally updating the recorded baseline. Do not simply regenerate
hashes to silence a failure.

This check covers direct file overlays. It does not prove compatibility of new
architecture files, validate source-rewriting scripts, authenticate a candidate
release by itself, or replace full build/boot/regression testing.

## Xenocara archive gate

After the full native Xenocara build and installation into a fresh DESTDIR,
run `bootstrap/user/xenocara-release-sets.sh DESTDIR NEW_RELEASEDIR` inside
the guest. Both arguments must be absolute paths. The script runs upstream
`checkflist` directly, requires success, and packages the four upstream 8.0
archives: xbase, xfont, xserv and xshare. The xetc configuration archive lives
inside xbase at `var/sysmerge/xetc.tgz`; it is not a fifth public release set.
Every archive, including embedded xetc, must pass gzip integrity and exact
member-list checks. Checksums are generated only after these gates pass.
Failed output and audit lists are retained for diagnosis; retry with a new
output directory. Do not merge its SHA256 over the base release checksum file;
generate one combined manifest when integrating the validated artifacts.

This packaging script has passed shell syntax validation but has not yet run
on the complete native Xenocara destination. Full native inventory, real Xorg
scanout, archive export and installer integration remain required.

`tools/build-xenocara-release-check.py --output NEW_PAYLOAD_DIR` packages the
current reviewed overlay and the staging/audit scripts for the installed guest
runner. Use its printed `--check-files` and `--check-script` arguments with the
Xenocara root and /usr disks, after their build process has exited. The guest
verifies the payload hash, applies the overlay, and runs upstream
`make release-install` with a fresh DESTDIR under `/usr/obj`. It retains the
destination, archives and diagnostics and prints their paths. A successful
payload build is not evidence that native installation or packaging passed.

The host `ffs-cat` reader now supports both FFS1 and FFS2 filesystem images.
Its optional third argument specifies the filesystem's decimal byte offset
within the disk image; the default remains zero. Generated fixtures verify byte-for-byte extraction of
empty, direct and double-indirect files in both formats, including nested paths
and rejection of symlinks, directories, missing files and truncated images.
This provides the reader needed for the Xenocara /usr disk; extraction from
that completed guest disk still needs validation. Read only stopped guest disks
or immutable copies. Partition discovery is not implemented by this tool:
derive the offset from the actual disklabel, not an assumed partition layout.
Tests also cover both formats behind a nonzero partition prefix and reject
invalid, overflowing, out-of-image and misaligned offsets.

After successful native packaging and guest shutdown, use
`tools/extract-xenocara-sets.py --image DATA_DISK --byte-offset OFFSET
--build-log LOG --output NEW_DIRECTORY`. It obtains the set directory from
the native success marker, requires packaging and shutdown evidence, verifies
the exact four-file checksum manifest and each archive's gzip integrity, and
publishes the final manifest only after all files pass. Synthetic FFS2 fixtures
passed export, checksum-corruption rejection and incomplete-log rejection.
These fixture checks do not replace validation of the real Xenocara sets.

The first native staging run installed the components but stopped during
font-cache generation: `mktemp -d` made the parent directory mode 0700, so
upstream's unprivileged BUILDUSER could not traverse DESTDIR. The staging
runner now makes that parent mode 0755; the build user still gains write access
only where the upstream install rules grant it. The retained destination is
being resumed through font cache and the top-level afterinstall dependencies
in `xenocara-release-audit-*`. Strict file-list and archive validation remain
pending; the permission failure was not treated as a packaging success.

The resumed `xenocara-release-audit-*` run subsequently passed strict inventory,
all four archive member checks, embedded xetc validation, checksums and clean
shutdown. The stopped guest's sets were extracted at byte offset 32768 into
`build/xenocara-release-export`; all four exported archives matched the guest
SHA256 manifest and passed host gzip integrity checks. The export contains
`xbase80.tgz`, `xfont80.tgz`, `xserv80.tgz` and `xshare80.tgz` (about 63 MiB total).
They are development artifacts pending integration with the refreshed base,
installer and end-to-end installation/upgrade tests, not a public release.

`tools/check-release-install.py --with-xenocara` now requires all four X sets
alongside base artifacts and selects them in the upstream installer response
file. The option also applies to `--upgrade-from`. Syntax checks passed;
integrated fresh installation and upgrade runs remain pending a consolidated
base/runtime release. Exported X sets alone do not include the corrected base
loader or LLVM runtime required by the tested Xorg configuration.

`build/qualified-runtime-export` now retains 11 runtime artifacts for the next
integration test: the emulated-TLS compiler, shared LLVM with emulated TLS and
clear-cache correction, compiler-rt archive, six native C++ library variants,
and the qualified native loader with its matching relink archive. The compiler,
LLVM and compiler-rt hashes match their qualified installation records; all
six C++ libraries match the native staging tree byte for byte. The loader is
the previously qualified native export, rather than a boot-randomized copy.
`SHA256` covers every exported file; `provenance.json` records source image,
filesystem offset, evidence-log hashes, required compiler hard-link aliases
and limitations. The export occupies about 281 MiB. It is an integration input,
not a completed clean world build or a published release.

An isolated copy of the installed four-CPU SMP checkpoint,
`build/installed-integrated-runtime.img`, now contains that runtime and all four
Xenocara sets. Hashes were checked before and after runtime installation; the
compiler aliases were recreated as hard links. Native tests passed late-loaded
C++ exceptions/TLS/destructors, shared and static std::thread programs, and
100 executable-page rewrite/cache synchronization calls. The X configuration
archive was extracted using the same fresh-install semantics as upstream.
`integrated-runtime-install-*` completed with clean shutdown; `/usr` retained
about 1 GiB free, including the retained staging workspace. A separate fresh
boot, `integrated-xorg-*`, is testing graphics/input and PF/NFS/kernel-symbol
services together. This is an integration checkpoint, not yet an installer
test of refreshed release archives. Original qualified disks remain intact.

The separate `integrated-xorg-*` boot completed successfully on four KVM CPUs:
native compilation, PF/CARP setup and filtered TCP traffic, NFSv2/UDP,
NFSv3/UDP, NFSv3/TCP, kernel-symbol tools, software GLX pixel rendering, Xorg
keyboard/mouse events, X11 readback and host framebuffer verification all
passed. Disk synchronization and QEMU exit were clean. Captures are
`build/integrated-xorg-{kernel,xorg}.png`. This demonstrates the corrected
runtime and installed X sets working together with the SMP kernel, but does
not complete the pending clean builds or refreshed installer/upgrade checks.

The stopped Xenocara data disk's MBR OpenBSD partition starts at sector 64;
its disklabel partition a also starts at sector 64 (512-byte sectors), so this
specific disk's filesystem byte offset is 32768. After the applications build
and clean shutdown, `ffs-cat` extracted `/xenocara/Makefile` and
`/xenocara/driver/Makefile` at that offset and both matched the pristine upstream
files byte for byte. This validates extraction from the actual native FFS2
filesystem; subsequent release archive extraction also passed as recorded above.

### Source drift before final base consolidation

The read-only update media for the three ongoing native builds were audited
against the current regular files under `port` using
`tools/audit-update-overlay.py --image build/NAME-updates.img` (add
`--scope gnu` for the compiler media). The command emits JSON and returns 1
for differences or unreadable files. It compares update payloads, not inherited
guest sources, generated sources, removed overlays, or installed binaries;
missing payload entries alone do not establish missing guest files.

| Update media | Scope | Matching | Changed | Unreadable/absent |
| --- | --- | ---: | ---: | ---: |
| world-clean-native | port | 227 | 33 | 14 |
| compiler-self-rebuild-digest | port/gnu | 21 | 0 | 3 |
| compiler-rounding | port/gnu | 22 | 1 | 1 |

Separate comparison of generated `Clang.cpp` found that all three media still
disable OpenBSD's default emulated TLS on LoongArch. The world and rounding
payloads also contain the backend's old fatal rejection of emulated TLS;
that backend file is absent from the self-rebuild update payload. The new
compiler-rt clear-cache overlay is absent from all three. The world payload
has the old eager-only loader in all three changed loader source files.
Its remaining changes and absent overlays concern kernel/SMP/device work.
Current libc overlay files match the world payload byte for byte.

Consequently, completion of these jobs cannot qualify a current release on
its own. Preserve their output, then apply the current compiler driver/backend
and compiler-rt sources, rebuild and validate the native compiler, and rebuild
TLS-sensitive libraries with that compiler. Apply and rebuild the lazy-binding
loader; refresh architecture headers and build the current kernel with matching
relink objects. Final release staging must use the consolidated tree and pass
strict inventory, fresh-install, upgrade, and integrated runtime/device checks.
The already qualified runtime export is an integration reference, not proof
that every compiler archive or utility has been rebuilt consistently.

Validation of the audit utility used all three real update images, reproduced
the counts above, returned success for the matching libc scope, and rejected
a scope outside `port`. Reports remain under `build/*-overlay-audit.json`.

Release staging now defaults to `GENERIC.MP`, matching the tested four-CPU
installation. `tools/build-world-updates.py --release-stage` can explicitly
select the UP variant with `--release-kernel-config GENERIC`; that option is
rejected outside release staging. The native staging script uses the selected
configuration consistently for its build directory, config invocation, relink
archive entries, extracted relink directory, and success record. This matters
because upstream `reorder_kernel` selects the archive directory using the
running kernel's configuration name.

Prepared `build/release-stage-smp-updates.img` with `--native-tools
--release-stage`. Read-only extraction verified all 274 current overlay files,
the generated compiler driver, and the staging script, and confirmed that the
runner selects `GENERIC.MP`. Shell/Python syntax and invalid configuration
checks passed. This media is for the consolidated native build destination;
it has not been applied to any running build, and a full native distribution
and packaging run with this revised staging script remains pending.

Compiler build qualification now calls `compiler-runtime-check.sh` with the
newly built Clang and LLD paths before reporting `COMPILER_BUILD_OK`. Private
driver wrappers select those exact executables for the existing Mesa-style
TLS, C++ late-dlopen/shared/static, and executable-memory cache synchronization
regressions. The checks deliberately use the installed runtime libraries:
success requires a compiler/runtime combination that supports the applications,
not just a compiler that can link a trivial program. Both initial compiler
image creation and compiler update media include all four fixtures.

`compiler-runtime-integration-test.log` records the combined helper passing on
the integrated four-CPU KVM installation with `/usr/bin/clang` and
`/usr/bin/ld.lld`: `MESA_TLS_OK`, `CXX_DLOPEN_OK`, two `CXX_LINKED_OK` results,
`CACHE_SYNC_OK`, `COMPILER_RUNTIME_OK`, and clean shutdown. The expected linker
rejection of explicit native local-exec TLS in a shared object also passed.
This validates the helper against the qualified installed runtime; it does
not qualify the three still-running compiler/world outputs. Their already
mounted scripts are unchanged and do not contain this new gate.

Prepared `build/compiler-runtime-gated-updates.img` for subsequent consolidation;
read-only extraction confirmed exact copies of the updated compiler script,
helper, and fixtures. Shell/Python syntax and diff whitespace checks passed.

### Installer selection of all Xenocara sets

The `--with-xenocara` installer path passed a fresh installation and a
same-version upgrade in separate KVM runs. Logs are
`build/installer-xenocara-validation-test.log` and
`build/upgrade-xenocara-validation-test.log`. Both record completed extraction
of all nine selected entries (kernel, four base sets, four X sets), kernel
relinking, the installer success marker, synchronized disks, and clean poweroff.
The fresh run also exercised automatic GPT/disklabel partitioning and newfs.
The test runner now requires an individual 100% extraction record for every
requested entry, in addition to overall installer success. The new checks were
validated against both logs and rejected removal of each completion record.

These tests used `installer-miniroot80-percpu-clock.img` and a private release
tree, `build/installer-xenocara-validation-release`, combining the existing
base release with the audited `xenocara-release-export` sets. Every copied
artifact matched its source SHA256 manifest before the run. The public-style
development release tree was not changed. These unsigned development sets
use the installer's explicit unverified-set option; host hash checks are not
release signature verification.

The saved disks are `build/installed-xenocara-installer-validation.img` and
`build/upgraded-xenocara-installer-validation.img`. This qualifies set selection
and extraction, not the runtime of these older base sets or a version-to-version
upgrade. Final consolidated-base installation, upgrade, and post-boot runtime
checks remain required. The three ongoing native builds were left running.

### Native compiler rounding build completed

`build/compiler-rounding-native-test.log` now records a complete native
compiler subtree build: Clang and LLD 22.1.6, the
`loongarch64-unknown-openbsd8.0` target, runnable C and C++ containers/exception
checks, and four successful rounding checks (O0/O2, dynamic/static). The
`COMPILER_BUILD_OK` marker was followed by synchronized disks and clean guest
poweroff; the host harness exited successfully and saved
`build/compiler-rounding-result.img` (64 GiB logical size). Its QEMU process
has exited. The clean compiler self-rebuild and clean world build remain active.

This run used the older mounted update media described in the source-drift
audit above. It does not contain the newer compiler runtime gate, default
emulated-TLS correction, or clear-cache overlay. Preserve this completed
native build as an input to current-source consolidation; its success does
not qualify the final compiler/runtime or release.

Current-source consolidation is running from a private copy of that completed
disk, using `compiler-current-native-updates.img`, four KVM CPUs, userspace
interrupt-controller emulation, and 16 GiB RAM. The native compiler update
builder now accepts `--jobs 4 --self-rebuild --rebuild-runtime`. The guest
installs the completed native compiler/linker, cleans compiler objects, and
rebuilds the current sources with that native first stage. Update files are
touched after copying to prevent preserved source timestamps from causing
incremental runs to reuse newer objects from older source content.

The optional runtime rebuild uses the newly built compiler and linker with
fresh private object directories to rebuild compiler-rt, all C++ runtime
variants, and the loader. It retains the previous runtime in a backup archive
before installation. The existing TLS, C++ late-dlopen/shared/static, and
instruction-cache checks follow installation; the host's
`--require-compiler-runtime` option requires their success markers as well as
the native runtime-build marker. This mode has passed syntax, invalid-option,
and update-image extraction checks; its native build and runtime results are
still pending. The update image matches all 24 current GNU overlay files,
all eight loader overlay files, the generated Clang driver, and the exact
build/check scripts.

The run's log is `build/compiler-current-native-test.log`; its eventual saved
disk is `build/compiler-current-native-result.img`. The first-stage compiler
predates default emulated TLS, so libraries compiled by that first stage are
not proof of a fully emulated-TLS compiler subtree. A subsequent consistent
build with the corrected compiler remains necessary for final release
qualification, alongside the complete world and installation checks.

### Earlier native compiler self-rebuild completed

`build/compiler-self-rebuild-digest-test.log` records completion of the full
compiler subtree, native Clang and LLD 22.1.6 targeting
`loongarch64-unknown-openbsd8.0`, runnable C and C++ containers/exception
checks, and `COMPILER_SELF_REBUILD_OK` after the clean rebuild with the
first-stage native compiler. The guest synchronized its disks and powered
down; the host harness exited zero and saved
`build/compiler-self-rebuild-fixed-result.img` (64 GiB logical size).
Its QEMU and supervisor have exited.

This establishes native self-hosting for the older update media audited
above. It does not qualify the newer default emulated-TLS, instruction-cache,
or runtime-build changes. The four-CPU current-source compiler/runtime
rebuild and the clean world build remain in progress; consistent final
compiler libraries, release staging, and final install/runtime validation
remain required.

### Expanded-kernel clean world payload

`build/world-expanded-current-updates.img` replaces the earlier prepared world
payload for the next clean build. It includes the expanded GENERIC/GENERIC.MP
selection, installer RTL8139 support and matching larger EFI file/symbol bounds. It retains installed
native tools, requests four make jobs and retains upstream's full clean-build
recipe without a resume bypass. Extraction from the actual FFS payload matched
200 current GNU, loader and kernel overlay files and build prerequisites
byte-for-byte; details are in `build/world-expanded-current-payload-audit.json`.
Its SHA256 is `ba2d8d6bf6aabe9a5f084025383817a8adc01a9938be0abc6725384a84d0c65d`.
The upstream baseline check also passed for all 56 adapted upstream files.

This is prepared input, not completed world-build evidence. The corrected
compiler/runtime build must finish and pass its gates before this payload is
used for the consistent native world rebuild. Existing release archives still
need to be regenerated and validated through fresh installation and upgrade.

### Kernel export integrity during set refresh

`build-release-sets-updates.py --kernel-export` now requires the exporter's
SHA256 manifest covering exactly `bsd` and `kernel.tgz`, without duplicates or
malformed entries. Both file digests must match before staging is modified.
This catches stale or changed artifacts; it does not replace the native build
and matching-object checks performed by the kernel exporter.

Validation rejected missing/incomplete/duplicate/malformed manifests, a changed
kernel and a changed relink archive while preserving the existing staging
directory. A valid expanded export produced a dynamically sized FFS update
image whose kernel, relink archive and native EFI loader matched their source
bytes after extraction. The disposable test image was removed. These are
packaging checks, not a new completed release-set build.

### Input choice for the consistent world rebuild

A read-only audit of `compiler-rounding-result.img`, the current compiler job's
input, found native m4/lex but no `/usr/bin/perl`, Perl Config module or
`/usr/bin/makeinfo`. Do not apply the `--native-tools` world payload blindly to
that compiler-only checkpoint. Its eventual output must still be audited after
the compiler/runtime gates complete. The intended next input is the completed
`world-clean-native-result.img`, with the corrected compiler/linker and matching
runtime imported and checked before the full clean build. Preserve its existing
native prerequisite utilities. The prepared world payload changes source and
build scripts; it does not itself import a newly completed compiler binary.

The prepared clean-world payload was refreshed after the azalia polled-response
change and again matches all 200 audited files. Native four-CPU KVM playback
and host waveform analysis passed in `generic-audio-response-playback`; the
consistent world and final release-media gates remain pending.

### Qualified compiler transfer preparation

`tools/export-native-compiler.py` prepares the compiler/runtime handoff without
changing the completed world checkpoint. It requires the self-host installation,
clean self-rebuild, rounding, runtime rebuild, TLS/C++/cache checks and synced
shutdown markers; it rejects recorded build failures. It compares the saved GNU
and loader overlays and generated Clang driver against current sources before
exporting the second-stage compiler/linker and nine matching installed runtime
artifacts. The new output directory contains a tar archive, archive checksum and
per-file/source manifest. It deliberately does not export the older first-stage
`/usr/bin/cc` from the compiler checkpoint.

Validation exercised missing/failed log stages, wrong ELF architecture, empty
archives and a synthetic complete export. The current live compiler log is
correctly rejected before any output is created. This is export-tool validation,
not evidence that the current compiler build or actual transfer has completed.
After that build passes, the intended command is:

```
python3 tools/export-native-compiler.py \
  --image build/compiler-current-native-result.img \
  --build-log build/compiler-current-native-test.log \
  --output build/compiler-current-native-export
```

The import step is implemented by `tools/build-compiler-import.py` and
`bootstrap/user/compiler-import.sh`; native execution remains pending the
completed compiler export. The builder verifies the archive checksum, exact
member inventory and member digests, rejecting links, duplicates and unexpected
paths before staging any file. The guest rechecks the payload, backs up the
replaced canonical files, installs normal compiler/linker aliases, refreshes
release-selected resource headers and reruns TLS, C++, cache synchronization and
static/dynamic rounding checks. Perl, m4, lex and documentation-tool hashes must
remain unchanged, and the native Perl Config module must remain usable.

`tools/check-compiler-transfer.py` covers incomplete/failed build logs, invalid
ELF architecture, empty archives and malformed/altered transfer inputs. A
synthetic FFS-media integration check also verified all eleven artifacts and
seven fixtures byte-for-byte after extraction; its disposable image was removed.
These are host packaging tests, not a completed native import.

Once the actual compiler export is available, run:

```
python3 tools/build-compiler-import.py \
  --export build/compiler-current-native-export \
  --output build/compiler-current-import-updates.img
sg kvm -c 'python3 tools/check-user.py qemu-system-loongarch64 \
  build/world-clean-native-result.img \
  --kernel build/generic-mp-idle-native-export/bsd \
  --cpus 4 --kernel-irqchip off --memory-mib 8192 \
  --source-image build/compiler-current-import-updates.img \
  --require-compiler-import \
  --save-image build/world-current-compiler-result.img \
  --log-prefix world-current-compiler'
```

The runner creates a private copy of the world checkpoint and requires the
import/runtime/resource-header markers and synced poweroff before accepting the
result. Only after those checks should the prepared clean-world source payload
start the full rebuild on `world-current-compiler-result.img`.


### Idle CPU investigation (2026-12-03)

An installed four-CPU, 8 GiB KVM guest reports 99–100% idle after its
background kernel relink finishes, but a ten-second host thread sample consumes
300.26% CPU. Evidence is in `build/generic-idle-host-cpu.json` and the
`generic-idle` logs. This is an unresolved efficiency defect, not a passing
idle qualification.

The installed runner now accepts `--debug-qmp`, printing a temporary local QMP
socket path for register and memory inspection. The diagnostic run
`generic-idle-qmp` completed the normal installed-release checks and shutdown.
Five register snapshots per CPU and disassembly are saved in
`build/generic-idle-qmp-{registers,disassembly,pending}.json`. CPU 0 had an empty
run queue, no pending software interrupt, and `ci_want_resched == 1`; sampled
execution on CPUs 0, 1 and 3 repeatedly occupied the early-return path of
`cpu_idle_cycle`. CPU 2 was mostly at the return following IDLE. AP memory
inspection failed through QMP, so their flag values have not been established.

The upstream 8.0 `sched_idle` loop tests `spc_whichqs`, whereas the port also
rejects sleep for `ci_want_resched`. Upstream `mi_switch` clears the reschedule
flag after returning from a switch; the idle loop does not clear it on every
iteration. The evidence points to the extra idle gate as the cause of spinning.
No fix is claimed yet: revise the gate only with the scheduler contract and
interrupt race handling preserved, update the mapped-entry probe (which
currently expects that gate), and validate both remote wakeups and actual
installed-guest idle CPU consumption. Current running native builds still
contain the old idle implementation and will need a subsequent rebuild if it
changes.


The candidate idle correction now removes only the `ci_want_resched` gate;
run-queue and pending-software-interrupt checks remain under interrupt masking.
It neither clears nor consumes the reschedule flag. `tools/check-idle-gates.py`
checks the actual production C routine with simulated masking/wait, including
work arriving during masking and stale reschedule flags; the previous gate
fails the same test. The mapped-entry probe now publishes runnable work before
remote wake requests, as the MI scheduler does, and retains the run-queue and
software-interrupt early-return checks. Two- and four-CPU KVM probes passed
(`build/smp-idle-resched-validation.log`). These tests do not establish idle
host CPU reduction.

An incremental native GENERIC.MP rebuild is running from the audio-corrected
checkpoint with `build/generic-mp-idle-updates.img`, saving to
`build/generic-mp-idle-native-result.img` if validation succeeds. Export,
installed relink/boot and repeated host CPU measurements remain pending. The
prepared clean-world payload also needs refreshing to include this correction.


The refreshed clean-world payload is `build/world-expanded-idle-updates.img`
(SHA256 `d22db7ab605636eb2a21862126c133b73f5750e2cee0548e680b76d637a6c122`).
`tools/audit-update-overlay.py` verified all 284 current regular overlay files,
with no changed or unreadable files, in
`build/world-expanded-idle-payload-audit.json`. This supersedes the earlier
world payload for the next clean build; it is not a completed world build.

Idle measurements can now be repeated with the tracked
`bootstrap/user/installed-idle-check.sh` guest fixture and
`tools/measure-guest-idle.py --pid PID --log LOG --output NEW_JSON` on the host.
The guest waits for kernel relinking, records process/interrupt statistics and
marks a thirty-second idle window. The host samples ten seconds of per-thread
CPU time within that window, checks process identity, reports thread turnover,
and refuses to overwrite prior evidence. It reports a measurement rather than
applying a hardware-independent pass threshold. Python/shell syntax checks and
rejection of a non-QEMU PID passed; a repeat baseline run on the old kernel is
in progress (`generic-idle-baseline-repeat`). Corrected-kernel measurement
remains pending export and installation.


The native corrected GENERIC.MP build has now passed, including synced guest
poweroff and a completed saved checkpoint
`build/generic-mp-idle-native-result.img`. Its saved `idle.c` matches the current
port byte-for-byte. The input media audit verified 163 source/script files
(`build/generic-mp-idle-payload-audit.json`). The export
`build/generic-mp-idle-native-export` contains 1,526 matching relink objects:

- `bsd`: SHA256 `af60d795a40e1cc5e56e4d1e3abfe392ee7361a88f5271af2d1c292d5394b516`
- `kernel.tgz`: SHA256 `c4302cfe3f8259a6efdb9ddc7987e9020b3d4ae6ca76edd281a725517bbf2f64`

The tracked sampler completed its old-kernel repeat baseline: 274.44% host CPU
over 10.002 seconds while guest interval samples reported 100% idle. All four
KVM CPU threads survived the measurement; some worker threads exited and are
listed explicitly in the JSON. The total is the sum for surviving threads,
not CPU accounting for exited workers. Evidence:
`build/generic-idle-baseline-repeat-host-cpu.json` and matching guest logs.
The installed runner passed and shut down cleanly. This independently
reproduces the original excessive idle CPU observation.

The corrected kernel update/relink is now running on
`build/installed-generic-expanded.img` (`generic-idle-update` logs). A separate
boot and idle measurement are still required; neither successful native linking
nor the old-kernel baseline proves the correction effective in the installed
system.


The corrected GENERIC.MP installation/relink completed successfully and the
update guest shut down cleanly (`generic-idle-update` logs). A separate
four-CPU, 8 GiB EFI boot is running with PF traffic, NFS and kernel-symbol
checks, followed by the idle fixture. Its extra script requires the exact
`GENERIC.MP#3` version before measuring (`generic-idle-corrected` logs); the
host sampler is running alongside it. Results remain pending.

A separate GENERIC update payload is ready for the single-CPU native build
once its existing job finishes: `build/generic-idle-updates.img`, SHA256
`2f09107972a87b2729f194456f63f595ad0dce96956063d66e1805c2d715b6a3`.
All 163 source/script files matched in
`build/generic-idle-payload-audit.json`. The running original GENERIC build
still predates the idle correction; this payload has not yet been applied to
its saved result.


The corrected installed kernel passed its fresh four-CPU, 8 GiB EFI boot,
PF allow/block/restore traffic, NFS and kernel-symbol checks, followed by the
idle fixture and clean synced shutdown (`generic-idle-corrected` logs).
The exact running version was `GENERIC.MP#3`. During the ten-second idle
sample, surviving host threads consumed **0.90% CPU total**, versus **274.44%**
in the repeated old-kernel baseline. The four KVM CPU threads contributed
0.30%, 0.20%, 0.20%, and 0.20%; all survived the sample. Guest interval samples
reported 100% idle. The JSON records worker-thread turnover explicitly; this
is a short measured comparison on this host, not a universal performance
claim or long-duration stability qualification.

Evidence is in `build/generic-idle-corrected-host-cpu.json` and the matching
installed logs. A separate twenty-round four-CPU SMP stress run is now active
(`generic-idle-smp-stress` logs), requiring the same kernel version and checking
the source fixture digest before native compilation. Its result remains
pending. The original native GENERIC build also finished successfully and
shut down cleanly; saving its checkpoint is still in progress before applying
the prepared idle correction.


The corrected GENERIC.MP kernel passed all **twenty** SMP stress rounds and
clean shutdown (`generic-idle-smp-stress` logs). Each round ran eight workers
on four online CPUs and checked private/COW contents, mapping/protection/unmap
behavior, floating-point state and per-CPU user activity. This strengthens the
wake/scheduling regression evidence beyond the idle CPU measurement, without
claiming physical-hardware or long-duration qualification. A ten-cycle sndiod
restart/playback run is now active (`generic-idle-audio`); its waveform and
shutdown results remain pending.

The corrected native GENERIC build also passed and its checkpoint finished
saving to `build/generic-idle-native-result.img`. Exporting its kernel and
matching relink objects to `build/generic-idle-native-export` is in progress.
A private copy of the integrated installed template is ready at
`build/installed-generic-idle-up.img`; its GENERIC update and single-CPU boot,
relink, service and audio checks remain pending. The original integrated
template is unchanged.


The corrected GENERIC export completed with 1,526 matching relink objects at
`build/generic-idle-native-export`:

- `bsd`: SHA256 `09e4c063228cde819114a97dd81ec9cb568eb5805b48910b43d1abb500d80d1e`
- `kernel.tgz`: SHA256 `66a4d90904f31a095553499dc99f6f0e04babed55851f5148f834289f78c8ab7`

The saved source matches the current production `idle.c` byte-for-byte.
Installation is running on the separate `installed-generic-idle-up.img`
(`generic-idle-up-update` logs), with post-update boot/relink/audio validation
still pending. The GENERIC.MP ten-cycle audio run also remains active.

After confirming both corrected checkpoints and exports were present and no
active QEMU/copy/build command referenced the old inputs, the superseded
`generic-audio-response-native-result.img` and
`generic-mp-audio-response-native-result.img` were removed. They are historical
paths in earlier notes. This reclaimed approximately 20.3 GiB allocated and
left 407 GiB free. Corrected checkpoints, earlier kernel exports and all
validation logs remain available; the integrated template and compiler/world
checkpoints were retained.


The corrected GENERIC.MP ten-cycle audio test passed guest execution, clean
shutdown, and host waveform analysis. All ten signals were 2.000 seconds at
479 Hz with stereo correlation -1.000000 (`generic-idle-audio` and
`generic-idle-audio-wave-validation` logs). The historical intermittent waveform
failure remains unresolved; this is an additional successful regression run.

The separate GENERIC update passed but its first reboot (`generic-idle-up`)
failed in EFI before the kernel. The copied integrated template still contained
the older loader with the smaller kernel-file and symbol caps, confirmed by its
SHA256 matching `BOOTLOONGARCH64.symbols.native.EFI`. The ESP now contains the
previously validated `BOOTLOONGARCH64.large-symbol.native.EFI`, reread and
verified byte-for-byte; the original loader is retained in
`build/generic-idle-up-old-loader.EFI`. The retry
`generic-idle-up-current-loader` is active and will also refresh the installed
`/usr/mdec` copy. Require its completed checks before claiming GENERIC boot,
relink, service or audio validation. Final installation media must contain the
current loader alongside expanded kernels; refreshing only the kernel on an
old template is insufficient.


The retry `generic-idle-up-current-loader` completed successfully with native
**GENERIC#25 and one online CPU**, using the validated larger-limit EFI loader.
PF allow/block/restore traffic, NFS, kernel symbols, explicit randomized
relinking (changed kernel hash with valid checksum), sndiod playback and synced
shutdown passed. Host analysis verified one 2.000-second, 479 Hz signal with
stereo correlation -1.000000
(`generic-idle-up-current-loader-wave-validation.log`). The installed
`/usr/mdec` loader copy was also refreshed after its download checksum check.
A follow-up boot of the relinked kernel is running as `generic-idle-up-reboot`;
that reboot result remains pending. The first failed old-loader attempt is
retained separately and is not counted as a pass. Physical audio/network
hardware remains unvalidated.


`generic-idle-up-reboot` subsequently booted the relinked native GENERIC#25
through EFI, required one online CPU, passed native compiler/network and
kernel-symbol checks, verified the installed loader digest and kernel checksum,
and shut down cleanly after background relinking. This completes the separate
native GENERIC boot/relink/reboot check for the current checkpoint. Its tested
HD Audio attachment is recorded separately from untested USB audio attachments
in the coverage CSV. Final consistent world/release/media rebuilds and their
fresh-install/upgrade tests remain outstanding.


The native RAMDISK refresh with the idle correction completed successfully,
including embedded-root symbol checks, synced shutdown and saved checkpoint
`build/ramdisk-idle-native-result.img`. All 163 input source/script files matched
(`ramdisk-idle-payload-audit.json`), and saved `idle.c` matches the port.
Extracted kernel SHA256:
`7df9ef496bf1120623f7578c4ebc88da7cb993c87ea419b07b0d6e4c02ed42a7`.
The retained 8 MiB installer filesystem was embedded and extracted again
byte-for-byte; `build/bsd.installer-idle.native` SHA256 is
`f163217dfce9832237c472bc5682e6fadb83bf6d605f571a1eb48c7d16694718`.

`installer-idle-virtio-network` passed KVM boot/menu/shell, embedded-root writes,
DHCP, untrusted certificate rejection, trusted HTTPS and the 256 KiB payload
digest, then clean shutdown. EFI miniroot assembly is running as
`installer-idle-media` with the validated larger-limit native loader. Its
EFI boot and disk-preparation results remain pending. This refresh retains
the earlier installer userland and is not final release-media qualification.


The refreshed development EFI installer media is
`build/installer-miniroot80-idle-native.img` (64 MiB), SHA256
`ddbe8ab07638b8bbcbe01bfc89da2d1b9326dd0bc8f5f85439b6678bdfa28059`.
Native media assembly verified GPT, FAT16 loader and FFS1 kernel content, then
synced and shut down (`installer-idle-media`). Its EFI boot passed VirtIO DHCP,
untrusted-certificate rejection, trusted HTTPS and the 256 KiB payload digest
(`installer-idle-efi-network`). A separate EFI boot passed installer GPT/ESP
hooks, FFS2 creation, loader hash verification, fsck and clean shutdown on a
disposable target (`installer-idle-disk`).

This carries the current idle-corrected native RAMDISK kernel and the validated
large-limit native EFI loader. It deliberately retains the earlier native
installer userland; it is development media, not the final consistent release
or proof of final-set installation/upgrade. The compiler/runtime/world rebuild
and subsequent refreshed userland, sets and media acceptance remain pending.

Compiler export recovery qualification: `tools/export-native-compiler.py` now
accepts an explicit `--clean-image` / `--clean-build-log` pair alongside the
successful recovery image/log. This retains the original failed log, checks
ordered clean compiler completion before its runtime failure and shutdown,
requires every runtime/program gate in the successful recovery, compares the
compiler and linker byte-for-byte between checkpoints, and audits current port
sources in both. It preserves both logs and their hashes in the export. It does
not relabel the original run as successful or accept a failed recovery. Host
validation covers missing/reordered/duplicate stages and failed recovery logs;
native export remains pending completion of the staging recovery.

The staging recovery completed all runtime compilation and staged installation,
but exited 1 before canonical installation: the bootstrap root lacks
`libc++_p.a`, `libc++abi_p.a`, and `usr/share/relink/usr/libexec/ld.so.a`.
Read-only extraction confirmed all nine newly staged artifacts exist. The old
script incorrectly required every replacement to exist already.
`compiler-runtime-install.sh` now validates all staged files, backs up existing
files, records absent destinations, creates destination directories, installs,
and compares each result. Compiler image/update builders include the helper.
Shell/Python syntax and diff checks pass; native validation is pending.

The KVM installation recovery uses `compiler-runtime-stage-recovery-result.img`
and the completed `/usr/obj/compiler-runtime.K2N9P2tL` staging tree, then reruns
compiler and runtime checks without rebuilding the runtime. Its output/log
prefix is `compiler-runtime-install-recovery`. The previous failed run and log
remain intact. The clean-world payload was also re-audited: all 284 port files,
four build fixtures, and the upstream clean-build Makefile match current inputs
(`world-expanded-idle-payload-reaudit.json`).

The installation-only retry stopped before replacement because this reduced
compiler root has neither tar nor pax. The backup now uses installed `cp -p`
plus byte comparison into a directory, retaining the absent-file record.
`compiler-runtime-copy-recovery` retries from the unchanged staging checkpoint;
its KVM run must still pass runtime validation. The failed installation-only
checkpoint and log are preserved. No runtime compilation is repeated.

The copy-based recovery installed and compared all nine runtime artifacts,
rebuilt/relinked the compiler tools, and passed native C/C++ and all four
rounding checks. The TLS fixture then stopped because the reduced compiler
root lacks `machine`. The compiler bootstrap prerequisite loop now builds
upstream `usr.bin/arch`, whose install creates the `machine` hard link, and
checks that command before proceeding. Shell syntax and diff checks pass.
`compiler-runtime-machine-recovery` will retry from the unchanged staging
checkpoint with this prerequisite fix; runtime test success is still pending.
The prior failed log is preserved. The destination world-image preflight also
confirmed all eleven import destinations and native prerequisite programs are
present (`compiler-world-import-preflight.json`).

Relinking after runtime installation changed Clang/LLD binary hashes relative
to the clean compiler checkpoint (`compiler-runtime-copy-binary-lineage.json`).
The export's exact-binary gate therefore cannot qualify those relinked outputs
using that checkpoint. An explicit retained-validation mode now skips compiler
rebuilding, runs the existing program/rounding/runtime tests, and emits distinct
retained-validation markers. The QEMU runner requires those markers only with
`--require-retained-compiler`; it rejects combining this with self-rebuild.
Export accepts retained validation only with the explicit clean checkpoint pair
and still requires exact binary and source equality. Host rejection tests pass.

`compiler-runtime-exact-recovery-updates.img` contains Clang/LLD extracted from
`compiler-current-native-result.img`, the runtime installer, and this validation
script. It will install the completed runtime staging tree, validate those exact
clean-built executables without relinking them, and retain the failed original
clean-build log as partial-build provenance. The running machine-utility retry
remains useful runtime evidence but is not itself qualified for export.

The machine-utility retry passed native compiler/C++/rounding and emulated C/C++
TLS checks, then failed late C++ loading because retained `libm.so.10.1` has a
native TLS program header. This is a runtime dependency mismatch, not a reason
to relax loader or test checks. The runtime build/install/export/import set now
includes libm's static, profiling and shared libraries (14 transfer artifacts
including Clang and LLD). Host compiler-transfer checks and shell syntax pass.

The active `compiler-runtime-libm-recovery` KVM run builds libm into the existing
completed runtime staging tree, installs all twelve runtime artifacts, and
validates the exact clean-built Clang/LLD with the retained-validation mode.
It uses the unchanged `compiler-runtime-stage-recovery-result.img` as input.
The exact-only payload described above was prepared but not run; this libm
payload supersedes it. Full validation and export remain pending.


### Qualified compiler export and world import

`compiler-runtime-libm-recovery` passed native C/C++, four static/dynamic
rounding checks, emulated TLS, late C++ loading, linked dynamic/static C++
thread/destructor tests, and 100 executable-page cache rewrites. The guest
synced and halted, the runner exited 0, and
`build/compiler-runtime-libm-recovery-result.img` was saved.

Export to `build/compiler-current-qualified-export` succeeded with all fourteen
artifacts. It verified exact Clang/LLD equality with the original completed clean
compiler checkpoint and current port-source equality in both images. Both
unaltered logs are retained; the original clean run remains a failed run whose
compiler stage completed. The archive SHA256 is
`85ffea950edd6050a4ca7e535fae25420068c596f856f7929eefd257936d1920`.

`world-current-compiler` is importing that archive into a private copy of
`world-clean-native-result.img`, using four KVM CPUs and 8 GiB RAM. It must pass
runtime and rounding checks while preserving native Perl/Config and prerequisite
utilities before saving `world-current-compiler-result.img`. Import success and
the subsequent clean world build remain pending.


The world compiler import passed every runtime test, all four rounding checks,
Perl/Config checks, and prerequisite checksum comparisons. The guest synced and
halted, the runner exited 0, and `world-current-compiler-result.img` was saved.
Evidence is in `world-current-compiler-{test,validation}.log`.

The full clean world build is now running as `world-expanded-idle-native`,
using that imported checkpoint, the audited `world-expanded-idle-updates.img`
payload, the idle-corrected GENERIC.MP kernel, four KVM CPUs, and 16 GiB RAM.
The payload SHA256 was rechecked before launch and remains
`d22db7ab605636eb2a21862126c133b73f5750e2cee0548e680b76d637a6c122`.
This run retains upstream's clean-build step and does not use resume-after-clean.
Its pending output is `world-expanded-idle-native-result.img`. A successful
world build, refreshed sets/media/Xenocara, and final acceptance remain required.

After qualified export and successful world import, six superseded failed
recovery images were removed: compiler-resource-recovery and
compiler-runtime-{link,stage,install,copy,machine}-recovery result images.
This reclaimed 43.83 GiB; their test/validation logs remain. The original clean
compiler checkpoint, successful libm/runtime checkpoint, qualified export,
completed world checkpoint, and imported world checkpoint are retained.
The ignored cleanup manifest is `cleanup-compiler-recoveries-20261203.json`.
The new world build has booted and passed its native prerequisite checks.


### Additional historical artifact cleanup

Removed nineteen superseded kernel/EFI disk checkpoints and obsolete compiler
recovery payload images, reclaiming 55.96 GiB of allocated space. The deletion
manifest is `build/cleanup-historical-checkpoints-20261203.json` (ignored).
Historical commands referring to those images require recreating them; their
logs and exported binaries remain available. Images still used as tool/Makefile
defaults were retained.

The active KVM world build, its private disk and inputs, current validated
UP/MP/RAMDISK checkpoints, latest EFI loader, compiler provenance checkpoints,
qualified compiler export, installation fixtures and release layouts were
preserved. Candidate paths were checked against visible process file descriptors
and tracked code references before deletion. The build continues compiling libc.

An audit of all 646 tracked files found no build/download/upstream artifacts,
ELF binaries, ar archives or qcow2 images. The existing ignore rules protect all
three artifact directories. Only this cleanup record is committed; the manifest
and generated files remain untracked. Free space after cleanup is about 607 GiB.

### Clean world completion and release staging (2026-12-04)

The full clean `world-expanded-idle-native` build and installation passed.
`world-expanded-idle-native-test.log` records `BINARY_TOOLS_OK` for native ELF
relocations, disassembly, debug lookup, strings, demangling and stripped
execution, followed by `WORLD_BUILD_OK` and synced poweroff. The host runner
exited 0 with PASS and saved `build/world-expanded-idle-native-result.img`.
This supersedes the pending-world status above; it does not establish final
release acceptance.

Release staging is now running as `release-expanded-idle-stage`, on a private
copy of that completed image with four KVM CPUs, 16 GiB RAM, irqchip off and
the validated idle-corrected GENERIC.MP kernel. Its native-tools payload was
built with `tools/build-world-updates.py --release-stage`, targeting
GENERIC.MP. It must populate a separate `/release-dest`, build and exercise the
kernel relink archive, and pass the release file-list audit before packaging.
The pending output is `build/release-expanded-idle-stage-result.img`.
Matching release sets, Xenocara integration, installer media, fresh installation,
upgrade and final device/regression acceptance remain outstanding.


## Expanded release manifest correction (2026-12-04)

`release-expanded-idle-stage` passed distribution installation and the native
GENERIC.MP build/relink check, then failed the strict release file audit. Its
only inventory differences were four installed architecture headers missing
from `comp/md.loongarch64`: `ipi.h`, `pmap_lock.h`, `rbus_machdep.h`, and
`secondary.h`. The guest synced and powered down; the runner exited 1 and
saved `build/release-expanded-idle-stage-result.img`. This is a failed staging
checkpoint, not a release-set input.

The compiler-set manifest now includes those four headers. A host inventory
check confirms every header in the port's architecture include directory is
listed. Full staging is running again from the clean world image as
`release-expanded-manifest-stage`, using four KVM CPUs, 16 GiB RAM and
`kernel-irqchip=off`. Native file-audit success and release sets remain pending.


## Expanded release staging passed (2026-12-04)

The corrected `release-expanded-manifest-stage` run completed successfully.
Its test log records `RELEASE_KERNEL_RELINK_OK` and `RELEASE_STAGE_OK`, followed
by synced poweroff. The runner exited 0 with PASS and finished saving
`build/release-expanded-manifest-stage-result.img`. The four-header manifest
correction resolves the earlier audit failure without relaxing the audit.

Release-set generation is now running from this successful checkpoint as
`release-expanded-native-sets`, using four KVM CPUs, 16 GiB RAM and irqchip off.
The payload was generated by `tools/build-release-sets-updates.py` with the
successful staging log; no kernel or loader replacement was requested.
Archive inventories and checksums must pass before extraction and integration.
Xenocara integration, matching installer media and exact-artifact installation,
upgrade and device acceptance remain outstanding; physical hardware is untested.

### Installer refresh from the completed native world

`tools/build-installer-updates.py --native-tools --output IMAGE` now omits
bootstrap libraries, headers and generators from its payload. The guest helper
checks the installed prerequisites and uses the completed world's make
configuration. Default bootstrap behavior remains available for earlier stages.
Python and shell syntax checks passed; payload generation succeeded for all 61
selected utilities, and a host inspection confirmed no bootstrap library,
include or generator directories were staged.

`installer-expanded-native` is running from a private copy of
`world-expanded-idle-native-result.img`, with four KVM CPUs, 8 GiB RAM and irqchip
off. Native compilation and multicall dispatcher validation remain pending.
This prepares refreshed installer userland; root assembly, media generation and
installer acceptance must follow. Release-set packaging remains a separate job.


### Expanded native release sets exported (2026-12-04)

`release-expanded-native-sets` passed all four archive-content comparisons,
all six artifact checksums and `RELEASE_SETS_OK`, followed by synced poweroff.
The runner exited 0 and saved `release-expanded-native-sets-result.img`.
`tools/extract-release-sets.py` then completed successfully, independently
checking each exported file against the guest manifest. The new development
release directory is `build/release-expanded-native/8.0/loongarch64/`; it contains
`bsd`, `BOOTLOONGARCH64.EFI`, `base80.tgz`, `comp80.tgz`, `game80.tgz`, `man80.tgz`
and `SHA256`. Extraction evidence is `release-expanded-native-extract.log`.
The EFI loader matches the already tested expanded-kernel loader hash
`fd62550a9299432f834e1e70c0242d8854c9e9b3e014a3883880d2f469c94db0`.

These are unsigned development artifacts, not an accepted public release.
Matching installer media, Xenocara integration, fresh installation, upgrade and
post-installation runtime/device checks remain necessary. The previous release
directories have not been replaced.

The assembly helper also accepts `--native-tools --output IMAGE`. In this mode
it uses installed native-world `pax`, device/archive tools, `mtree`, `tic`,
`makefs`, `rdsetroot` and timezone data instead of importing the older bootstrap
support archive. The original bootstrap path remains available. Python/shell
syntax and payload generation passed. The prepared
`installer-expanded-assembly-updates.img` excludes the old support archive and
bootstrap pax; its RAMDISK kernel matches `bsd.ramdisk-idle.native` byte for byte.
Guest assembly is pending the current native utility build's successful result.

### Expanded base/Xenocara integration candidate

`build/release-expanded-integrated/8.0/loongarch64/` now combines the six new
base/kernel/EFI artifacts with all four previously audited Xenocara archives.
All ten files matched their respective source manifests before and after
copying; all eight compressed archives passed `gzip -t`. The combined SHA256
manifest and `build/release-expanded-integrated/provenance.json` retain the
artifact identities. This is an unsigned integration candidate awaiting the
refreshed installer and exact-artifact runtime checks, including Xorg/GLX.

The superseded failed `release-expanded-idle-stage-result.img` was removed after
checking for open descriptors and confirming its successful replacement.
Failure logs remain; `build/cleanup-failed-release-stage.json` records the
removal and 10,534,694,912 allocated bytes reclaimed. The successful staging,
release-set and clean-world checkpoints remain available.


### Refreshed native installer utility build passed (2026-12-04)

`installer-expanded-native` completed all 61 selected release special utilities
using the completed native world's libraries, headers and generators. Its log
records `NATIVE_INSTALLER_NATIVE_LIBS`, `NATIVE_INSTALLER_OBJECTS_OK`, the combined
executable link, `loongarch64` architecture dispatch, `NATIVE_INSTALLER_SHELL_OK`
and `NATIVE_INSTALLER_BUILD_OK`, then synced poweroff. The host runner exited 0
with PASS and saved `build/installer-expanded-native-result.img`.

Root assembly is running from that successful checkpoint as
`installer-expanded-assembly` with four KVM CPUs, 8 GiB RAM and irqchip off.
It uses the prepared native-world assembly payload and qualified idle-corrected
RAMDISK kernel. Release runlist/device/data/chroot checks and embedded filesystem
round-trip validation remain pending, followed by media and installation tests.

### Installer assembly setup correction

The first `installer-expanded-assembly` run failed its second instbin link with
missing libc symbols and exited 1 after synced shutdown. The completed world
already supplied an `obj` symlink pointing at the standard ramdisk object tree,
so the helper did not use `/usr/obj/installer` as intended. Separately, the new
DESTDIR lacked static libraries: the trace link fell back to `/usr/lib`, while
crunchgen selected members only from DESTDIR paths, producing empty `.olist`
files and empty reduced archives. The saved failed checkpoint confirms the
unexpected map location and empty libc object list.

The helper now selects `/usr/obj/installer` explicitly and copies the eight
matching native static libraries into DESTDIR before invoking the release rules.
Shell syntax and payload generation passed. The corrected run is active as
`installer-expanded-assembly-fixed`, starting from the successful utility-build
checkpoint with four KVM CPUs and 8 GiB RAM. Full assembly validation remains
pending; the failed checkpoint is not valid installer media.


### Refreshed installer root assembly passed (2026-12-04)

`installer-expanded-assembly-fixed` passed release runlist/device/data checks,
chroot shell and architecture checks, and extraction/comparison of its embedded
8 MiB filesystem. Both `INSTALLER_ASSEMBLY_ROOT_OK` and
`INSTALLER_ASSEMBLY_BUILD_OK` preceded synced poweroff; the runner exited 0 and
saved `installer-expanded-assembly-fixed-result.img`.

Extracted `build/bsd.installer-expanded.native` is 22,288,608 bytes with SHA256
`c002e2570d181c6eba75e781649c80ec480e33d18919dd0237963f0647e0d09c`.
The filesystem is `build/installer-expanded-root.fs`, SHA256
`3360bea94dbf4c567b99d96de53dc52ad58d8d1504f486c086b07d8aada4f5d9`.
Source paths and sizes are recorded in `build/installer-expanded-artifacts.json`.

KVM direct-boot/menu/DHCP/TLS checks are running as
`installer-expanded-direct-network`. GPT/FAT16/FFS media assembly is running as
`installer-expanded-media`, using this installer kernel and the loader from the
new base release. EFI boot, fresh installation, upgrade and post-installation
acceptance remain pending.

The direct-boot checks passed menu/shell, embedded-root writes, DHCP, rejection
of an unknown TLS certificate, trusted HTTPS and the 256 KiB payload digest,
then clean shutdown. The runner exited 0. `installer-expanded-media` also exited
0 after GPT/FAT16/FFS checks, filesystem checking, loader/kernel readback and
synced shutdown. Extracted media is
`build/installer-miniroot80-expanded-native.img` (67,108,864 bytes), SHA256
`238974f14ae4fb2230e600333549b45da3baf5f7b479152fe85bf3cf6c5dc189`.
Firmware boot/network checks are running as `installer-expanded-efi-network`.
Fresh installation and upgrade of the combined release remain pending.

### Fresh installation exposed installer relink configuration mismatch

`installed-expanded-release` extracted all nine requested kernel/base/X entries
and completed automatic disk setup, but reported `Relinking to create unique
kernel... failed.` before its overall success message. The old test harness
accepted that message; this run does not qualify final installation.
`check-release-install.py` now requires the explicit successful relink line and
rejects a failed line. Its check rejects the actual failed log and missing-result
fixtures, and accepts a successful relink line.

The release archive supplies GENERIC.MP, while the installer had left MDKERNEL
at its GENERIC default. The LoongArch installer now declares GENERIC.MP at
initialization, matching the release-stage default and the SMP-capable kernel
shipped as bsd on both single- and multi-CPU machines. Host ksh syntax passed.
An initial diagnostic assembly payload selected configuration inside the
bootloader hook, but inspection showed finish_up captures MDKERNEL before that
hook. That diagnostic run (`installer-expanded-relink-assembly`) is superseded
and must not be used for final media. The corrected payload is
`installer-expanded-mp-assembly-updates.img`; full installation validation is
still required. No base set or driver changes are involved.

The corrected `installer-expanded-mp-assembly` run passed both assembly markers,
chroot/script checks, embedded-filesystem round trip and synced shutdown. The
runner exited 0 and saved `installer-expanded-mp-assembly-result.img`.
Extracted `bsd.installer-expanded-mp.native` has SHA256
`31698b21981f5160bb506b905e4dd3ef32c08b2213301befdba1681345307278`;
`installer-expanded-mp-root.fs` has SHA256
`2264eda5f47970cfeec28c72218561e5d2f960ea03528020ee6778362b3894ca`.
Host extraction of `/install.md` from that filesystem confirms the
`MDKERNEL=GENERIC.MP` setting. Media regeneration is running as
`installer-expanded-mp-media`; installation relink success remains pending.

The superseded diagnostic result disk was removed after its runner exited and
open-descriptor checks passed, reclaiming 8,350,687,232 allocated bytes. Its logs
and `cleanup-superseded-installer-diagnostic.json` remain in build/.


### Fresh expanded release installation passed (2026-12-04)

Corrected media generation passed as `installer-expanded-mp-media`. The 64 MiB
`build/installer-miniroot80-expanded-mp.img` has SHA256
`dbb534fbdb7534af070de941c396dd685549c7774eeb96891361fe24045cccb6`.
Using that media, `installed-expanded-mp-release` completed automatic partitioning
and filesystem creation, all nine requested kernel/base/X set extractions,
configuration/device creation and `Relinking to create unique kernel... done.`.
The strict harness passed after synced shutdown and exited 0. The installed disk
is `build/installed-expanded-mp-release.img`.

Four-CPU KVM EFI post-installation checks are running as
`installed-expanded-mp-boot`, with 8 GiB RAM and irqchip off, requiring native
userland, PF traffic, NFS and kernel-symbol checks. This fresh installation
success does not establish upgrade or graphical/runtime acceptance.


### Installed expanded release boot and services passed (2026-12-04)

`installed-expanded-mp-boot` exited 0 after four-CPU EFI boot, multiuser login,
native compilation, PF/CARP and filtered TCP traffic, NFSv2/UDP, NFSv3/UDP,
NFSv3/TCP, kernel-symbol tools, completed background relinking and clean shutdown.
The required `INSTALLED_COMPILER_OK`, `INSTALLED_PF_CARP_OK`,
`INSTALLED_PF_TRAFFIC_OK`, `INSTALLED_NFS_OK`, `INSTALLED_KSYMS_OK` and
`INSTALLED_RELEASE_OK` markers are present. This tests the freshly installed
expanded base/X release without replacing its runtime or kernel artifacts.

A same-version upgrade is running as `upgraded-expanded-mp-release`, using a
private copy of the successful installed disk and the same corrected media and
combined release. It must pass all selected set extractions, successful kernel
relinking and synced shutdown. Version-to-version upgrades are not claimed.
Graphics/input and additional final device/runtime acceptance remain pending.

### Same-version expanded release upgrade passed (2026-12-04)

`upgraded-expanded-mp-release` passed the strict installer harness with all nine
kernel/base/X set extractions, successful kernel relinking and synced shutdown;
the runner exited 0. The upgraded disk is
`build/upgraded-expanded-mp-release.img`. Four-CPU EFI native-userland/PF/NFS/ksyms
checks are now running as `upgraded-expanded-mp-boot`.

The original installation is independently undergoing graphics/input validation
as `expanded-release-xorg`, with four KVM CPUs, 8 GiB RAM, virtio GPU and xHCI
keyboard/mouse. The test uses the previously qualified source hashes for X11
readback, software GLX pixels and injected Xorg input, with fresh output images.
Neither test replaces installed runtime or kernel files. Both post-upgrade boot
and graphical acceptance remain pending.

`expanded-release-xorg` subsequently exited 0 after clean shutdown. Software GLX
reported llvmpipe (LLVM 22.1.6, Mesa 25.0.7) and verified all rendered color-band
pixels. Xorg key press/release, pointer motion and button press/release passed;
X11 framebuffer readback matched the host scanout. Output captures are
`build/expanded-release-kernel.png` and `build/expanded-release-xorg.png`.
This validates the integrated release's QEMU framebuffer/software-rendering and
USB/Xorg input path; it does not validate physical AMD GPU acceleration.


### Post-upgrade boot passed; remaining runtime/device tests active

`upgraded-expanded-mp-boot` exited 0 after four-CPU EFI boot, native compiler,
PF/CARP/traffic, NFSv2/UDP and NFSv3/UDP/TCP, kernel-symbol checks, background
relink completion and clean shutdown. This qualifies the same-version upgrade's
installed runtime, without claiming a version-to-version upgrade.

`expanded-release-runtime` is running on the original installation with the
installed compiler/runtime, 20 SMP stress rounds and ten sndiod restart/playback
cycles. Its QEMU WAV capture still requires host signal validation after exit.
The helper sources are served with pinned hashes; the old kernel build-number
assertion was changed to require GENERIC.MP with four CPUs.

`expanded-release-device-matrix` is running sequential write/reboot/read checks
for virtio, vioscsi, AHCI, NVMe, xHCI, EHCI, OHCI and UHCI, followed by bidirectional
IPv4/IPv6 payload checks for virtio, e1000e and rtl8139. Every run uses four KVM
CPUs, 8 GiB RAM and the exact released bsd SHA256
`582ad5c05751bf715c6d9dc0fef6f68cb3b1cff61a1c22bd8a47ab5775384ca1`.
These device tests use dedicated fixture userland; installed release userland
is covered separately above. The matrix JSON records individual exit codes;
full completion remains pending.

The integration candidate at `build/release-expanded-integrated/8.0/loongarch64/`
now also includes the tested `bsd.rd` and `miniroot80.img`. Both source artifacts
matched their recorded assembly/media hashes before and after copying; all ten
existing artifacts were rechecked. Its combined SHA256 covers twelve artifacts,
and provenance.json records the installer source paths and successful fresh
installation log hash. It remains an unsigned development candidate pending the
active runtime/stress/audio and released-kernel device matrix checks.


### Final runtime, stress, audio and device checks passed (2026-12-04)

`expanded-release-runtime` exited 0 after installed TLS, late-loaded C++ runtime,
exceptions/destructors and executable-cache synchronization checks, all 20
four-CPU/eight-worker SMP stress rounds, ten sndiod restart/playback cycles and
clean shutdown. Markers include `COMPILER_RUNTIME_OK`,
`INSTALLED_SMP_STRESS_OK`, `AUDIO_CYCLES_OK` and `EXPANDED_RELEASE_RUNTIME_OK`.
QEMU left RIFF/data length fields unset; the existing `--allow-unfinalized`
validator analyzed complete PCM frames in memory without changing the capture.
All ten signals passed: exactly 2.000 seconds, 479 measured Hz and stereo
correlation -1.000000. Evidence is `expanded-release-audio-validation.log`.

`expanded-release-device-matrix` exited 0 with 22 successful runs: write/reboot/
read for virtio block, virtio SCSI, AHCI, NVMe, xHCI, EHCI, OHCI and UHCI, plus
bidirectional 256 KiB IPv4 and IPv6 exchanges for virtio, e1000e and rtl8139.
The matrix log and JSON retain each exit code and exact released-kernel hash.
These runs validate QEMU virtual hardware only. Physical NIC/Wi-Fi/GPU support
is still untested. Release inventory/documentation review remains outstanding.


### Machine-independent kernel facilities audit (2026-12-04)

Comparison with upstream sys/conf/GENERIC found that the release configuration
still contains an early hand-selected option/pseudo-device list. Expanded PCI/USB
driver coverage did not close this separate OS-facility gap. Added SERVICES as a
candidate inheriting GENERIC.MP and selecting the missing upstream MI facilities,
including CRYPTO/IPSEC/WireGuard, routing interfaces, encrypted swap, quotas,
accounting, additional filesystems, softraid and vscsi. Config generation passed;
the host cross-object build is running with output in
`build/services-kernel-objects.log`. It is not release-qualified. DDB and
BOOT_CONFIG require an MD debugger backend, absent from the current port, and
remain explicit outstanding work. Existing canonical release artifacts remain
unchanged while this candidate is investigated.

The SERVICES cross-build subsequently compiled and verified 1,640 LoongArch
objects. The eight intermediate unresolved symbols were linker-script boundary
symbols; the final executable linked successfully. `services-crypto` then passed
four-CPU/8 GiB KVM boot, static/shared SHA256, big-integer, AES-GCM and Ed25519
checks and synced poweroff (runner exit 0). This direct-kernel fixture does not
validate EFI entropy/symbol handoff or the newly selected service data paths.
`bootstrap/user/services-check.sh` prepares clone attachment checks and paired
interface/VLAN traffic across separate routing domains; shell syntax passes,
but guest execution remains pending. PPPX requires its device API rather than
ifconfig cloning and still needs separate npppd coverage. Full service tests,
DDB/BOOT_CONFIG, native rebuild and release integration remain outstanding.

### SERVICES installed-system preparation (2026-12-04)

Prepared `build/services-export` from the verified cross-built SERVICES objects
and kernel, with a config-generated native Makefile, upstream makegap.sh,
architecture linker script and compiled gapdummy.o for randomized relinking.
The native config generation uses a separate symlink overlay at
`build/services-native-sys`; it does not replace the host build template or
modify upstream. This is a cross-built candidate export, not a native kernel
build qualification. The installed harness now accepts SERVICES as an explicit
relink archive configuration while retaining its archive member validation.

`services-install` is installing the export into the separate
`build/services-installed.img`, copied from the validated installed release.
The candidate must subsequently pass EFI boot, native relinking and service
checks. The service script now requires SERVICES and four online CPUs to avoid
accidentally attributing results from the older release kernel to this candidate.
Canonical release artifacts and original installed disks remain unchanged.

The cross-candidate export procedure is now reproducible with
`python3 tools/export-cross-kernel.py --config SERVICES --output NEW_DIRECTORY`.
It requires the completed object inventory and kernel, uses a private native
config overlay, and refuses to overwrite an existing output. A fresh export
matched the original candidate kernel and every object/relink support file;
the generated Makefile differs only in its source/working paths. Guest relink
validation remains required. This tool does not claim native compilation.

`services-install` subsequently exited 0 after EFI boot of the original kernel,
native compilation, candidate kernel/archive transfer, deferred SERVICES relink
and synced shutdown. `services-functional` is now booting that installed
candidate with four CPUs/8 GiB KVM, the service interface/traffic script, PF
traffic checks and kernel-symbol validation. This second run must establish
candidate EFI boot and native relinking; its results remain pending.

The first `services-functional` run reached EFI multiuser boot and passed native
compilation, PF/CARP/allowed-blocked-restored traffic, kernel-symbol checks and
all selected interface clone creations. Its pair traffic setup failed with
`ifconfig: inet: bad value`: the test placed the address-family argument after
configuration commands. Corrected it to use the documented implicit IPv4 form.
This is a test setup failure, not evidence of working or broken pair/VLAN data
paths. The runner is still waiting for background relinking before shutdown;
rerun only after it terminates.

Prepared `services-wg-check.sh` to run the authenticated upstream WireGuard
regression Makefile (SHA256 pinned), including IPv4/IPv6 inner/outer combinations,
encrypted packet capture, bad-key rejection and recovery. It requires a disposable
four-CPU SERVICES guest and serves the upstream regress/sys/net/wg directory via
`--check-files`. Shell syntax passes; protocol execution remains pending.

### SERVICES pair/VLAN and WireGuard acceptance passed (2026-12-04)

`services-functional-fixed` exited 0 after EFI multiuser boot, native compilation,
PF/CARP and allowed-blocked-restored TCP traffic, kernel-symbol checks, all
selected clone creations, bidirectional pair/VLAN traffic in isolated rdomains,
and the full pinned upstream WireGuard regression suite. WireGuard covered
IPv4/IPv6 outer and inner address combinations in both directions, encrypted
UDP packet captures, wrong-key rejection and restored-key recovery. Required
markers include SERVICES_PAIR_TRAFFIC_OK, SERVICES_VLAN_TRAFFIC_OK,
SERVICES_WIREGUARD_REGRESS_OK, INSTALLED_EXTRA_CHECK_OK and INSTALLED_RELEASE_OK.
The runner waited for background relinking and observed synced poweroff with
no reorder_kernel failure. This is candidate-kernel acceptance, not qualification
of rebuilt release artifacts or the remaining filesystems/IPsec/RAID facilities.

`services-bridges` is now running the new `services-bridge-check.sh` against the
same installed candidate. It uses four pair interfaces and isolated endpoint
rdomains to force bidirectional traffic across bridge and veb independently.
Shell syntax passes; forwarding results remain pending.

### SERVICES bridge forwarding passed (2026-12-04)

`services-bridges` exited 0 after four-CPU EFI boot, native compilation and
bidirectional traffic through both bridge and veb. Each direction received all
three packets. The endpoints were in distinct rdomains, connected through two
pair links and the bridge under test. SERVICES_bridge_TRAFFIC_OK,
SERVICES_veb_TRAFFIC_OK and SERVICES_BRIDGES_OK were observed, followed by
background relink completion and synced shutdown.

`services-softraid` is now running the pinned upstream softraid regression suite
through `services-softraid-check.sh`. The wrapper requires a disposable SERVICES
guest, rejects pre-existing softraid volumes and occupied vnd1/2/3, and uses
sparse backing files under /home. Upstream covers RAID0/1/5, concatenation, crypto
and RAID1+crypto, including detach/reattach and /bin content comparison. Shell
syntax passes; storage results remain pending. This test does not exercise boot
from encrypted RAID or degraded-array recovery.

### SERVICES softraid regression passed (2026-12-04)

`services-softraid` exited 0 after all upstream RAID0/1/5, concatenation, CRYPTO
and RAID1+CRYPTO mount and fill/compare targets. The tests formatted and mounted
volumes, copied /bin, detached and reattached backing devices, and compared the
stored data. SERVICES_SOFTRAID_REGRESS_OK and installed success markers were
followed by synced shutdown. These are vnd-backed functional results, not
physical-array failure recovery or encrypted-root boot qualification.

`services-filesystems` is now running the new filesystem script: native ext2
formatting, writes/hard links/rename, unmount/fsck, detach/reattach and read-only
content verification, followed by the pinned upstream minimal FUSE mount/unmount
program. It uses a private 64 MiB image under /home and rejects occupied vnd0.
Syntax validation passed; guest results remain pending. The FUSE test alone does
not validate arbitrary userspace filesystems.

### ext2 fsck bounds fix and filesystem acceptance (2026-12-04)

`services-filesystems` failed: native ext2 formatting and writes succeeded, but
fsck_ext2fs crashed in phase 5. In upstream pass5.c the last block group's loop
calls testbmap(d) before checking d against the filesystem block count. On this
64 MiB/1 KiB-block filesystem, the final group's range extends one block beyond
the allocated 8 KiB bitmap. Reordered the short-circuit condition to test the
bound first, leaving bitmap accounting unchanged. Added a direct source overlay;
the original file was compared byte-for-byte with authenticated src.tar.gz and
recorded in the upstream baseline (now 57 files). Upstream remains untouched.

`services-ext2-fix` rebuilt fsck_ext2fs natively from authenticated upstream
sources plus this one-line change, saved the original binary, and installed the
candidate in the disposable guest. The same format/write/fsck/reattach/read-only
comparison passed, as did the pinned upstream FUSE mount/unmount program.
SERVICES_EXT2_PERSIST_OK, SERVICES_FUSE_MOUNT_OK and SERVICES_EXT2_FIX_OK were
followed by installed success, completed relinking and synced shutdown; exit 0.
This fixes the observed crash but still requires inclusion in the native world
and refreshed release sets. FUSE acceptance is mount/unmount only. Filesystem
checks now preserve their private image and diagnostics on failure.

### Quota enforcement test preparation (2026-12-04)

Added a native quota helper and disposable FFS-image wrapper. The helper enables
user quotas, imposes a hard block limit on uid 65534, drops privileges in a
child, requires successful initial writes followed by EDQUOT, checks accounting,
then disables quotas and requires a larger write to succeed. This tests actual
enforcement rather than merely the presence of the quotactl syscall.

The initial `services-quota` run stopped before exercising quotas because the
helper's snprintf length comparison failed -Werror,-Wsign-compare. Corrected
it to handle negative returns and compare a checked size_t value. Cross-target
syntax checking with -Wall -Wextra -Werror and shell syntax now pass. The failed
guest completed shutdown, and `services-quota-fixed` is running the corrected
helper on the same disposable SERVICES guest. Functional results remain pending.

### Quota acceptance and native SERVICES build (2026-12-04)

`services-quota-fixed` passed quota enforcement, accounting and successful writes
after quota removal. SERVICES_QUOTA_ENFORCEMENT_OK, SERVICES_QUOTA_OK and
INSTALLED_RELEASE_OK were followed by completed relinking and synced shutdown.
The disposable filesystem also passed fsck.

The native kernel update builder, guest build script and result checker now
accept SERVICES. Python compilation, shell syntax and diff checks pass; the
32 MiB source update image was generated successfully. Started `services-native`
from the retained completed-world disk with four CPUs, 8 GiB RAM and KVM, saving
its result separately. Native compilation and link acceptance remain pending.
The expanded kernel and ext2 fix still need integration into refreshed release
artifacts; the canonical release does not yet contain them.

### Native build running; world update and DDB integration audit (2026-12-04)

`services-native` finished its host disk copy, booted the SERVICES kernel with
four KVM CPUs and reached native kernel object compilation. Its log is
`build/services-native-test.log`; final link and shutdown remain pending.

Prepared `build/world-services-updates.img` with native tools retained and four
build jobs, including the ext2 pass5 fix. `audit-update-overlay.py` matched all
286 regular overlay files with no changed, unreadable or symlink entries. This
proves the update media contents, not a rebuilt world. The image is ready for a
subsequent clean world build after kernel integration settles.

Reviewed DDB dependencies against the actual port and upstream MI debugger:

- `trap.c` currently panics on unhandled kernel exceptions, including BRK.
  Debugger entry must distinguish an explicit entry instruction from a planted
  breakpoint and preserve the correct resume PC. The PC is tf_era; tf_ra is a
  return address and must not be substituted for it.
- `cpu.c` registers only TLB and WAKE IPI reasons on boot and secondary CPUs.
  ci_ddb_paused fields alone provide no stop/resume protocol. Add a debugger IPI
  with acknowledgement and account for simultaneous entry and CPUs holding locks.
- `cache.c` uses the pmap lock and acknowledged remote invalidation for ordinary
  instruction synchronization. Calling that path while debugger CPUs are stopped
  could deadlock. Debugger text writes need their own synchronization protocol,
  with instruction barriers on the stopped CPUs before execution resumes.
- MI software stepping requires actual LoongArch branch targets, including
  indirect jumps and sign-extended split immediates. The riscv64 reference has
  placeholder branch decoding and writes, so it cannot simply be copied.
- The native kernel flags do not explicitly retain frame pointers. Stack
  tracing needs a verified compiler/frame strategy, bounded reads and handling
  of trap/switch frames. Read/write helpers must handle invalid addresses and
  page boundaries without recursing into an unrecoverable debugger fault.

Keep DDB/BOOT_CONFIG disabled until the backend is built and tested. Acceptance
must include early boot configuration, explicit entry/continue, register and
memory inspection, stack traces, breakpoint insertion/removal, branch stepping,
invalid-address recovery and repeated four-CPU stop/resume followed by normal
guest work and synced shutdown. None of these debugger tests has passed yet.

### DDB instruction decoder groundwork (2026-12-04)

Added `db_instruction.c` and its machine header as groundwork for the DDB backend.
They classify base-ISA conditional branches, direct branches/calls, JIRL and the
conventional return, and calculate the possible taken target. MI stepping places
breakpoints on both possible successors, so conditional evaluation is unnecessary.
The decoder handles all three signed word-offset formats, split immediate fields,
r0 and address wraparound. Reserved FP-branch encodings are rejected.

`tools/check-debugger-instructions.py` assembled 1,138 instruction cases with LLVM,
extracted their actual instruction bytes and tested the real C decoder against
targets derived from the assembly operands. Cases include immediate extremes,
random offsets, every JIRL source register, multiple link registers, calls/returns,
ordinary instructions and reserved encodings. All passed. The decoder also
cross-compiled with the OpenBSD kernel headers and -Wall -Wextra -Werror.
It is not yet wired into a kernel DDB backend; breakpoint writes, entry/resume,
SMP coordination and guest acceptance remain outstanding. Update media produced
before this addition must be regenerated before building that backend.

### DDB machine interface and control-transfer disassembly (2026-12-04)

Added the machine DDB header: tf_era is the program counter, software breakpoints
use the assembled `break 0` encoding, ERTN is recognized, and MI software stepping
uses the tested LoongArch decoder. Added control-transfer disassembly with symbolic
PC-relative targets and register-relative JIRL operands. Other instructions remain
raw words, except NOP, BREAK, SYSCALL and ERTN; this is not full ISA disassembly.

The first MI compilation exposed a real interface mismatch: OpenBSD register_t
is long while uint64_t is unsigned long long in these headers. Changed the
decoder's register-array parameter to register_t rather than casting pointers.
The 1,138 assembler-backed decoding cases still pass. New repeatable
`tools/check-debugger-interface.py` passes cross-compilation of six MI consumers
(access, breakpoints, stepping, trap handling, variables and examination), plus
the decoder and disassembler, with -Wall -Werror. This checks C interfaces only;
there is no complete DDB kernel link or runtime acceptance yet. The release and
running native SERVICES build remain unchanged, with DDB disabled.

### DDB page-table translation groundwork (2026-12-04)

Added `db_translate.c`: a bounded four-level walker for the port's page-table
format, with no allocation or VM locks. Its physical-entry reader is supplied by
the caller and must validate RAM before dereferencing tables. The walker rejects
zero/malformed directory pointers and invalid VA ranges, uses software PRESENT
rather than hardware V for resident mappings, and handles the cached direct map
only for kernel translations. It leaves the output untouched on failure. Final
leaf RAM validation and stopping other CPUs are explicit caller requirements;
the routine is not yet connected to DDB memory reads/writes.

`check-debugger-memory.py` passed 527 translation fixtures plus injected failures,
using the real walker with synthetic tables. Coverage includes all table indices,
user/kernel/direct-map limits, byte offsets at both ends of pages, physical page
zero, high physical addresses, missing leaves, malformed directories and failed
reads at each level. `check-debugger-interface.py` also cross-compiles the walker,
bringing the checked set to nine objects. These checks do not prove live SMP
memory access. The immutable RAM inventory in dump.c includes kernel/loader
allocations and is a candidate source for physical-address validation; ordinary
pmap extraction takes locks that a stopped CPU could hold.

### DDB RAM validation and access routines (2026-12-04)

Added an overflow-safe containment query over the immutable dump RAM inventory,
and debugger read/write routines using the bounded walker and cached RAM aliases.
Each table entry and final data range must lie in known RAM; MMIO and holes are
rejected. User addresses use the current process's pmap. Full-range preflight
occurs before writes; reads initialize the output on validation failure. Access
requires the backend to confirm acknowledged CPU quiescence, and writes call a
backend instruction-synchronization hook. Those two hooks are declared contracts,
not implemented yet; this remains unlinked groundwork with DDB disabled.

`check-debugger-access.py` passed against the actual access and translation code
and extracted RAM query, with synthetic RAM and mocked stop/sync hooks. It covers
cross-page reads/writes to noncontiguous pages, cached direct-map reads, process
selection, zero-length operations, RAM holes, missing directory entries, address
overflow and refusal while CPUs run. A failure on a write's second page leaves
all simulated RAM unchanged. The 527 walker fixtures and eleven-object interface
cross-compilation check also pass. Hardware instruction synchronization, trap
recovery, live page-table stability and SMP coordination still need runtime tests.

### DDB CPU coordination implementation and host stress (2026-12-04)

Added `db_mp.c` with atomic debugger ownership, per-CPU stop/resume handshakes,
simultaneous-entry handling, IPI and polling entry points, and the memory-access
quiescence predicate. Wait loops continue servicing local TLB requests without
normal kernel locks. Each CPU executes DBAR/IBAR before acknowledging resume;
debugger writes use the local barrier path instead of pmap_proc_iflush. Every
initialized target must have the new DDB IPI reason registered. The module is
not yet wired into CPU registration, busy loops or kernel traps, and DDB remains
disabled in all existing configurations.

`check-debugger-mp.py` ran the real coordination code for 500 four-thread sessions:
250 simultaneous-entry rounds and 250 owner-driven rounds split between IPI and
polling entry, with late IPIs after resume. It checks exclusive ownership,
quiescence gating and resume barriers. CPU identity, interrupt delivery, TLB
servicing and instruction barriers are mocked, so this is protocol evidence only.
`check-debugger-interface.py` now explicitly compiles both UP and MULTIPROCESSOR
variants: all twelve objects pass in both modes. Hardware ordering, actual trap
frames and integration with interrupted VM operations still require KVM tests.

### DDB trap, register and CPU entry integration (2026-12-04)

Added the debugger register table, explicit assembly entry and kdb_trap wrapper.
The wrapper preserves the original frame during command recovery, coordinates
CPU stopping, brackets MI DDB with console polling, and restores the edited frame
before resume. r0 and exception metadata are read-only; numeric GPRs and pc/ra/sp/fp
are exposed. Explicit entry advances over its own instruction even on a CPU that
joins another CPU's session. MI's PC_ADVANCE handles unregistered BREAK instructions
without advancing planted or temporary breakpoints.

Under DDB, kernel BREAK and debugger faults enter this path before VM fault
handling. CPU registration includes the debugger IPI, and busy loops poll for
requests while retaining TLB servicing. Normal configurations still omit DDB;
file-list wiring, initialization, stack tracing and a candidate configuration
remain to be added before a full kernel link and KVM acceptance.

All sixteen interface objects cross-compile in UP and MP modes with DIAGNOSTIC
and the kernel's existing unused-but-set/pointer-sign warning settings. CPU and
trap sources also compile with DDB disabled in both modes. The 500-session
coordination stress, 1,138 instruction cases and RAM-access tests still pass.
These results do not yet establish real trap recovery or breakpoint operation.

### DEBUGGER candidate build and frame tracing (2026-12-04)

Added the separate DEBUGGER configuration over SERVICES with DDB/BOOT_CONFIG,
conditional source-file wiring, early ddb_init and -d entry, and -c boot
configuration. Both native and cross kernel rules retain frame pointers,
including leaf frames, only when DDB is selected. The explicit assembly debugger
entry now creates the same 16-byte frame record observed from LLVM output.

Added a bounded current-stack trace walker with symbol printing, frame alignment
and monotonicity checks, explicit frame-address support, kernel/user boundary
handling and recognition of the trapframe above loongarch_trap's entry SP. Thread
selection is explicitly unsupported for now, and frames without the expected
record (including other assembly paths) remain a runtime-validation limitation.
The walker caps traversal at 256 frames and uses the checked DDB memory routines.

`check-debugger-trace.py` passes synthetic normal/trap frame chains, cycles,
unaligned pointers, count limits, explicit frame addresses and kernel/user
boundaries. All nineteen interface objects compile in both UP and MP modes.
Configured DEBUGGER successfully and started its separate cross object build
with four jobs (`build/debugger-kernel-objects.log`); final link and KVM debugger
acceptance are pending. The existing native SERVICES build continues independently
with its original update disk. Neither candidate has been promoted to release.

### DEBUGGER cross link and first KVM acceptance run (2026-12-04)

The cross build completed all 1,669 objects. Its nine intermediate unresolved
symbols were linker-script boundaries, and the final link succeeded as
`build/kernel/DEBUGGER/bsd`.

Added `check-debugger.py`, which copies an installed disk and boots the exact
candidate with four KVM CPUs, 2 GiB RAM and kernel-irqchip=off. It uses addresses
from that kernel's ELF for a breakpoint at main because direct boot does not
supply loader symbols. Planned checks are early -d entry, registers, trace,
invalid-memory recovery, exact PC changes through the entry epilogue and its
indirect return, breakpoint/step-over, then three late sysctl-triggered sessions
with all four CPUs online. Native C compilation/execution and synced poweroff
must succeed afterward. EFI symbol loading and the full branch instruction set
remain separate tests. Syntax/CLI checks pass; `debugger-first` has started from
a copy of services-installed.img. Runtime acceptance is pending.

The first boot reached DDB successfully. The harness expected the UP `ddb>`
prompt instead of MP `ddb{0}>`; stopped that test and corrected the matcher.
The next run executed trace and invalid-memory recovery and printed registers,
then failed its register-output assertion because early console lines use LF/CR.
Normalized CR in command responses; replaying the captured output now verifies
the register and recovery matches. Both failures were harness parsing errors,
not kernel acceptance passes. `debugger-console-fixed` is running the corrected
harness; stepping, breakpoint, late SMP sessions and shutdown remain pending.

### First complete DDB KVM acceptance (2026-12-04)

`debugger-console-fixed` passed early instruction/indirect-return stepping and
the main breakpoint/step-over, then reached the single-user shell. The harness
had attempted to create its script before remounting root writable. Corrected
mount setup, disabled shell echo for transfer and restricted the failure marker
match to a complete output line rather than echoed command text.

`debugger-mounted` then passed the entire test and exited 0: early entry, register
and trace output, invalid-memory recovery, exact sequential/return PCs, main
breakpoint and step-over, four online CPUs, and three later triggered sessions
with the same recovery/stepping checks. DDB_RESUMED_1/2/3, DDB_NATIVE_OK and
DDB_GUEST_OK were followed by synced disks and guest powerdown. This establishes
working debugger entry, basic stepping and repeated SMP resume on QEMU/KVM,
not full ISA stepping, arbitrary interrupted VM workloads or physical hardware.

Added `--boot-config` to exercise -c: find the RTC, disable/re-enable it before
attachment, enter DDB from UKC, step through the entry return and resume UKC.
The rest of the acceptance sequence must still pass afterward. Syntax passes;
`debugger-bootconfig` is running on another disposable copy. EFI symbols and
thread-selected stack traces remain outstanding.

### Boot configuration and DDB reentry passed (2026-12-04)

`debugger-bootconfig` exited 0. UKC found lsrtc0, acknowledged disable and enable,
entered DDB, completed the entry/return stepping checks and returned to UKC.
After quit, the RTC attached normally, all four CPUs came online, and all three
later debugger sessions resumed successfully. Native compilation/execution,
DDB_GUEST_OK and synced powerdown followed. This validates -c and basic device
configuration editing in the DEBUGGER candidate on QEMU/KVM. It does not promote
the candidate or substitute for EFI symbol and broader workload testing.

### EFI debugger boot path (2026-12-04)

The real EFI loader now accepts -d and -c in its existing bounded LoadOptions
parser. Ordinary firmware boot still supplies no flags. The extracted-parser
check passes combined/separate flags, malformed metadata and capacity cases;
the actual DEBUGGER ELF also passes the symbol bounds check (20,910,048 bytes
retained). The loader and a test-only child-image launcher build successfully.

`check-debugger.py --efi` copies an installed disk, patches only that copy's ESP
with the launcher and real loader, and boots through EDK2/KVM. It requires the
FFS loader and retained-symbol markers, a named kdb_trap stack frame and a
symbolic main breakpoint, followed by the existing stepping, SMP resumes,
native compilation and clean shutdown checks. The launcher supplies -sd; EFI
-c testing remains separate. DEBUGGER export/update support installs a matching
kernel and relink archive without relinking against the previously running
SERVICES configuration. `debugger-install` reported INSTALLED_UPDATE_OK and
synced powerdown. `debugger-efi` has started; runtime acceptance is pending.

The first EFI run failed before requested entry: a page fault in memcmp at
ffff80000063e580 while reading ffff80000130a000. The loader had retained the
symbols and passed -sd. Inspection found MI ddb_init selects `end` as the symbol
start for architectures outside its explicit `ssym` list. LoongArch's loader
provides a separate buffer, so it must use ssym, as amd64 and mips already do.
Added only __loongarch__ to both matching conditions in a db_sym.c overlay and
recorded the pristine upstream hash; the 58-file baseline audit passes. The
DEBUGGER cross rebuild is running; corrected EFI runtime acceptance is pending.

`check-debugger-symbol-start.py` executes the actual overlaid ddb_init with a
separate loader buffer and a mocked ELF consumer. It checks the exact start,
end and size passed to the consumer, plus absent/empty symbols. All cases pass;
the test explicitly selects LoongArch even on hosts with another architecture.

The corrected DEBUGGER cross build completed all 1,669 objects and the final
executable link; llvm-nm reports no undefined symbols in bsd. Exported matching
kernel/relink artifacts to debugger-symbol-export. Replaced the disposable
failed-test disk with the known SERVICES installed image, then started
`debugger-symbol-install` to install the corrected candidate under KVM. Its
completion and the subsequent EFI debugger run remain pending.

### Native DEBUGGER build preparation (2026-12-04)

Added DEBUGGER to the native update builder, guest kernel-build driver and
check-user acceptance configuration. The guest additionally requires ddb_init,
kdb_trap, db_mp_enter, db_stack_trace_print and loongarch_ddb_entry in the linked
kernel, then packages its native relink objects just like SERVICES. Python and
shell syntax checks pass; debugger-native-updates.img was generated successfully
from the current overlays, including the db_sym correction. No native DEBUGGER
build has been claimed; the existing SERVICES build is still running.
The native kernel exporter now accepts SERVICES and DEBUGGER too, retaining its
existing completed-build-log, LoongArch ELF and matching-object checks. Syntax
validation passes; exports still require completed native builds.

`debugger-symbol-install` passed. The corrected EFI boot printed `[ using
20910048 bytes of bsd ELF symbol table ]` and reached the named
loongarch_ddb_entry+0x4 stop without the former page fault. The harness then
incorrectly required kdb_trap in the saved entry-context trace (that context is
before kdb_trap). Corrected the expected named frame to loongarch_ddb_entry;
`debugger-efi-entry-fixed` is replaying the complete sequence. This proves symbol
initialization and named entry only so far, not the remaining runtime checks.

The next EFI run passed the symbolic main breakpoint, exact stepping and four-
CPU boot, then exposed the remaining late-trace assertion that still expected
raw hexadecimal addresses. Updated it to require the named entry frame in EFI
mode as well. The follow-up `debugger-efi-symbolic-traces` reached all three
resumes, DDB_NATIVE_OK, DDB_GUEST_OK and synced powerdown. Some caller frames
resolve to compiler-local `.L0` labels; readable caller naming remains follow-up
work, not a claim of complete stack trace support.

`debugger-efi-symbolic-traces` exited 0 with the full acceptance PASS. SERVICES
also reported NATIVE_KERNEL_CONFIG_OK and NATIVE_KERNEL_BUILD_OK, followed by
synced powerdown. Its check-user harness is still copying the retained result
image on the host. An export attempted before that copy completed failed with
an invalid fragment address; this is not evidence of guest filesystem damage.
Wait for the live copy/harness to finish before retrying extraction or starting
a new build from that result image.

### Native export and temporary symbol cleanup (2026-12-04)

The SERVICES harness finished with PASS and its complete retained disk exported
successfully: services-native-export contains the native kernel and 1,642
matching relink objects. No guest filesystem error was found; the earlier
export failure was a read of the still-in-progress host copy.

LLVM emits temporary `.L0 ` labels that obscure DDB caller names. Added the
standard linker -X option (also used by upstream riscv64) to the native kernel
link and maintained cross-link entry points. Relinking DEBUGGER verified exact
equality of every PT_LOAD byte, address, size and flags, no undefined symbols,
retention of required debugger entry points, and removal of those labels. The
ELF shrank from 160,774,464 to 141,784,032 bytes. Runtime caller-name acceptance
remains pending. Refreshed debugger-native-updates.img with this change and
started the native DEBUGGER build on a copy of services-native-result.img using
four KVM CPUs and 8 GiB; this is not yet a completed native DEBUGGER build.

`debugger-names-install` is installing the -X candidate on a refreshed disposable
SERVICES disk. Tightened EFI acceptance to require initloongarch in the early
trace and ddb_sysctl in triggered traces, rejecting .L0 labels in both. These
new runtime assertions are pending; Python syntax validation passes.

Audited the mounted native DEBUGGER update image against all 176 current sys
regular overlays: every file matches, with no unreadable files or symlinks. The
read-only update auditor now accepts a guest source prefix so kernel update
media can be checked as well as world media. Removed superseded debugger-export
and debugger-symbol-export trees plus the stale world/services update images;
kept logs, native exports, current candidates and active media. No build,
download or upstream artifacts are tracked in Git.

### Readable EFI debugger traces passed (2026-12-04)

`debugger-names-install` passed. `debugger-efi-readable-traces` then exited 0:
its early trace named loongarch_ddb_entry and initloongarch; triggered traces
named ddb_sysctl, sys_sysctl and loongarch_syscall before the user exception
boundary. The three DDB_RESUMED markers, DDB_NATIVE_OK, DDB_GUEST_OK, synced
disks and powerdown all passed. This validates -X caller naming along with the
existing EFI symbolic breakpoint, exact stepping and SMP resume acceptance.
The early trace stops at the firmware-origin frame with its bounded walker
check; arbitrary assembly-frame and thread-selected traces remain limitations.
Only the native DEBUGGER build QEMU remains running; about 521 GiB is free.

### Integrate upstream common release configuration (2026-12-04)

GENERIC now includes upstream sys/conf/GENERIC instead of duplicating a subset
of its options and pseudo-devices. The MD INET option, hardware inventory and
maxusers remain local. SERVICES and DEBUGGER are retained as compatibility
configuration names that include GENERIC.MP; historical built images preserve
their original configuration and acceptance records. The already-running native
DEBUGGER build uses its immutable earlier payload, with equivalent facilities.

Generated GENERIC and GENERIC.MP successfully. The generated MP option set,
object set and pseudo-device counts exactly match the previously tested
DEBUGGER configuration. This is source integration, not qualification of a new
release artifact: the integrated MP cross build is running, and release kernel,
installer/sets and acceptance still need regeneration. The 58-file upstream
overlay baseline audit passes; upstream sources remain pristine.

Prepared world-integrated-updates.img with native tools and four build jobs.
All 299 regular overlay files match the current repository. Started a fresh
native make build under four-CPU/8-GiB KVM from a copy of the completed SERVICES
native result, saving to world-integrated-result.img. It includes the ext2
checker fix and current loader/configuration overlays. Its success and later
release staging are pending; canonical release images remain unchanged.

The integrated GENERIC UP cross build is now running alongside MP. Extended
check-debugger.py with --cpus 1 or 4 (default 4); the guest asserts the selected
online-CPU count and runs the same stepping, breakpoint, repeated-resume and
native-work checks. Syntax and CLI validation pass; UP runtime acceptance is
pending its kernel build. The fresh native world guest has booted successfully
and is compiling generator prerequisites; no build completion is implied.

The integrated GENERIC.MP cross build completed all 1,669 objects and its final
executable link; llvm-nm reports no undefined symbols. Exporting matching native
relink rules/objects to generic-mp-integrated-export and running the existing
--boot-config debugger acceptance as generic-mp-integrated-ddb on a disposable
installed disk under KVM. Runtime acceptance and the separate UP link are still
pending. This does not replace the canonical release kernel or sets.

`generic-mp-integrated-ddb` exited 0: boot-configuration edits and reentry,
stepping, breakpoint, four-CPU resumes, native work and clean powerdown passed
on the integrated GENERIC.MP kernel. Its cross export completed. Renamed the
retained disposable debugger-installed.img to integrated-installed.img and
started integrated-mp-install to update it to GENERIC.MP for EFI validation.
The active native DEBUGGER and world builds use separate copied disks.

The services acceptance scripts now accept integrated GENERIC.MP and DEBUGGER
as well as the historical SERVICES configuration. Existing four-CPU checks,
unused-device checks, fixture hashes and functional assertions are unchanged.
All six scripts pass shell syntax validation. This enables reuse of the same
functional checks on release candidates; it does not claim they have already
passed against the new installed integrated kernel.

### UP acceptance and guest relink-space correction (2026-12-04)

The integrated GENERIC UP cross build completed all 1,669 objects and final
link with no undefined symbols. generic-up-integrated-ddb exited 0 with the
one-CPU boot-configuration, debugger stepping/breakpoint, repeated-resume,
native-work and clean-shutdown checks.

integrated-mp-install failed in the disposable guest: /usr filled with relink
objects from successive SERVICES/DEBUGGER configurations, and installing the
new archive reported No space left on device. Host free space remained about
511 GiB. The guest shut down cleanly. Restoring the disposable disk from the
known SERVICES image before retrying, rather than reusing its partial update.
Added an explicit --prune-old-kernel-configs update option: after verifying both
new downloads and waiting for rc's relinker, remove only other known kernel
configuration directories, preserving the incoming configuration and unrelated
paths. Symlinked configuration directories are rejected. Syntax passes; runtime
retry remains pending. This is test-guest maintenance, not a change to upstream
reorder_kernel or installed system defaults.

Prepared build-services-acceptance.py to bundle the six existing service checks
for one disposable installed-guest run. Each component runs in its own shell
so cleanup traps remain isolated; downloaded scripts are hash-verified, and
component fixture hashes remain enforced. The bundle supplies separate fixture
paths for the two upstream Makefiles, FUSE source and quota helper. Generated
integrated-services-acceptance and validated every component/wrapper shell's
syntax. Runtime execution awaits the integrated candidate installation and EFI
check; bundle creation alone is not service acceptance.

### Integrated MP EFI debugger passed (2026-12-04)

integrated-mp-install-pruned exited 0. Its log confirms removal of the obsolete
SERVICES relink directory and INSTALLED_UPDATE_OK; the archive matches the new
GENERIC.MP kernel. generic-mp-integrated-efi-ddb then exited 0, including readable
ELF-symbol traces, symbolic main breakpoint, exact stepping, three four-CPU
resumes, native compilation and synced shutdown. The guest-space correction and
integrated release EFI debugger path are now runtime validated.

Started integrated-services on the installed integrated kernel with the bundled
six service checks, PF traffic and ksyms checks. The initial invocation used a
nonexistent --require-carp-traffic flag and exited before launching QEMU; retried
with the supported flags (CARP coverage remains in the existing PF checks).
The service-bundle and installed randomized-relink outcomes remain pending.

Started native-efi-integrated from a copied completed native root with refreshed
EFI sources, rebuilding/installing the current loader under BSD make. This
covers the boot-option changes after the prior native loader qualification.
Added --efi-loader to the debugger harness so its exact symbolic/stepping/resume
acceptance can validate that native-built artifact on the installed disk rather
than only the cross-built loader. Syntax passes; native loader runtime is pending.

The integrated-services run has passed basic clone attachment, pair/VLAN,
bridge/veb traffic, PF traffic and ksyms checks and has reached upstream WireGuard
regressions. Remaining component outcomes and final shutdown are pending.

### Current native EFI loader built and extracted (2026-12-04)

native-efi-integrated completed with PASS after BSD-make build/install,
no-undefined-symbol checks and synced guest powerdown; its result-disk copy also
finished. Added --extract-only and --output-loader to check-native-efi.py, keeping
its completed-build and PE/LoongArch architecture validation while allowing
installed-disk testing instead of the older small combined-media fixture.
Extracted BOOTLOONGARCH64.integrated-native.EFI, SHA256
`efa4602a0ae5d4ad8648996134761d619db98b707d453c579c766baf6339f39d`.
Native loader runtime on the integrated disk is still pending service completion.

The integrated service bundle passed upstream WireGuard regressions and entered
the software-RAID phase. Earlier ignored cleanup commands are not terminal test
failures; the phase success marker was observed. Final bundle acceptance is
still pending the remaining phases and clean shutdown.

### Integrated service bundle and native loader boot passed (2026-12-04)

integrated-services exited 0 after all six service groups: clone/pair/VLAN,
bridge/veb, upstream WireGuard and software RAID, ext2 persistence/basic FUSE
mounting, and quota enforcement/accounting. PF traffic, CARP interface creation,
ksyms, native compilation, installed relink and synced shutdown also passed.
This remains targeted coverage, not all protocol or physical-device validation.

Extracted /bsd from the now-inactive installed disk using its validated GPT
OpenBSD partition and checksummed disklabel root offset (16,809,984 bytes).
The relinked kernel hash is
`0d36b7e6390ad7a7e9bf1279fc6d26c89f234e549ad5476b76e743713f6664c7`, distinct
from the cross-link input. integrated-native-efi-ddb exited 0 using this exact
symbol map and the native-built EFI loader: readable traces, symbolic main
breakpoint, exact stepping, three four-CPU resumes, native work and clean
powerdown all passed.

Started integrated-smp-stress with the existing hash-pinned 20-round workload
against the installed integrated kernel. Native DEBUGGER and world builds
continue separately. Release artifact regeneration remains outstanding.

### Bounded swap-pressure acceptance prepared (2026-12-04)

Added swap-pressure-check.c/.sh for a disposable 3-GiB installed guest. The
script requires swap encryption enabled, waits for the boot relinker, verifies
space, creates a fully allocated private 1-GiB swap file and removes it after
use. The native program bounds allocation against physical/free-swap capacity,
touches more than physical RAM, verifies eight distributed words per page in
reverse and forward passes, and requires at least 32 MiB additional measured
swap use. Failure paths preserve an active swap file if swapoff cannot complete.
This tests data persistence through paging, not merely a successful mmap.

LoongArch/OpenBSD-header C syntax with -Wall/-Wextra/-Werror and shell syntax
pass. Prepared a hash-pinned integrated-swap fixture; runtime is pending the
current 20-round SMP workload, which has reached round eight without failure.

integrated-smp-stress exited 0 after all 20 four-CPU workload rounds, native
compilation, installed relink and synced shutdown. Started integrated-swap-pressure
on the now-inactive installed disk with four KVM CPUs and 3 GiB RAM. Its bounded
paging/data-integrity outcome remains pending; native kernel/world builds are
unaffected and continue on their separate copies.

Prepared the test-only EFI launcher to supply -sdc as well as -sd, with separate
build outputs. check-debugger.py now permits --efi --boot-config and selects
the corresponding launcher, retaining the existing UKC find/disable/enable/DDB
reentry assertions. Both launcher builds and Python syntax validation pass.
EFI -c runtime acceptance remains pending the active paging test; normal loader
boot defaults and firmware variables are unchanged.

The active integrated-swap-pressure run completed its first full data-verification
pass with 1,341,583,360 bytes of swap in use after a zero-use baseline. It allocated
3,623,878,656 bytes against 3,221,225,472 physical bytes, so this is actual paging
coverage, not just virtual reservation. The second pass, swapoff/cleanup and
synced shutdown are still pending. Host QEMU I/O counters continued increasing
through the slow paging phase; no restart was performed.

Added extract-installed-kernel.py to make the earlier manual relinked-kernel
extraction reproducible. It requires an inactive installed disk, validates the
primary GPT header/entry checksums and bounds, the OpenBSD disklabel checksum
and root FFS bounds, then extracts /bsd and checks its LoongArch ELF header.
It refuses an existing output and prints the exact file hash for later debugger
symbol-map use. Validation on the inactive SERVICES disk succeeded; corrupt GPT
signature/header/entry and disklabel fixtures were rejected. An initial disklabel
version-offset error was corrected before validation (the version is at byte
114). No active guest filesystem was read for extraction.

### Integrated EFI device matrix started (2026-12-04)

Prepared a device-test copy of integrated GENERIC.MP with DWARF sections removed
(18,841,712 bytes), verifying exact equality of PT_LOAD contents/addresses and
retention of DDB symbols. The actual release/cross kernel remains unchanged.
The old gpt-newfs-result nested fixture had an unusable 4-MiB ESP; the initial
media command failed before QEMU. Added --media-template to copy the existing
validated GPT/FAT medium with its 64-MiB ESP instead. Its FFS partition contains
no /bsd, so the updated ESP /bsd.elf is the loader's kernel source.

Added CPU-count and KVM irqchip forwarding to check-efi-kernel.py while preserving
its defaults. Syntax checks and media creation pass. Started integrated-devices
with four CPUs, irqchip off and the native EFI loader: crypto, IPv4/IPv6 TCP,
and six controllers' FFS audit/write/reboot-read checks. It uses independent
small fixture disks and does not access the active installed paging disk.
Runtime device acceptance remains pending.

### Paging data integrity passed (2026-12-04)

integrated-swap-pressure exited 0. Both full verification passes preserved the
page patterns with a measured swap peak of 1,341,583,360 bytes from a zero-use
baseline. vm.swapencrypt.enable remained 1; swapoff of the temporary file,
cleanup, installed relink and synced shutdown succeeded. The run used four
KVM CPUs, 3 GiB RAM and a 3,623,878,656-byte allocation. It took several minutes
under heavy paging and was not restarted or weakened. This is bounded paging
coverage, not exhaustive VM stress qualification.

Extracted the updated installed kernel after shutdown (SHA256
bc0f9224c3c4a22d98bff837dbd264726d58ed17d421ba8989913302a519374c) and started
integrated-native-efi-bootconfig with the native loader and -sdc test launcher.

### Native EFI boot configuration passed; device fixture corrected (2026-12-04)

integrated-native-efi-bootconfig exited 0 with native loader -sdc options, named
symbols, UKC find/disable/enable, DDB reentry, four-CPU resumes, native compilation
and clean powerdown. This closes the EFI -c test gap.

The initial integrated-devices crypto guest completed both crypto programs and
synced shutdown, but check-user correctly rejected its missing bootargs: -s.
The real loader's normal multiuser default is correct; these small root fixtures
lack /etc/rc and explicitly require single-user boot. Added a test-only -s
launcher variant and --single-user media assembly, preserving normal loader
behavior. Launcher build, Python syntax and media assembly pass; restarted the
matrix as integrated-devices-single using separate logs/media.

Started integrated-xorg on the installed integrated kernel with the existing
hash-pinned Xorg/GLX/input checks, raw framebuffer verification, QMP-injected
USB keyboard/mouse and host scanout capture. Runtime outcomes remain pending.

The native DEBUGGER harness and result-disk copy completed with PASS. Exported
its native kernel with 1,671 matching relink objects to debugger-native-export;
native-debugger-acceptance is booting that exact native link under KVM for the
existing -c/DDB/stepping/resume/native-work checks. Runtime is still pending.

Started the normal native GENERIC.MP build from a copy of the completed DEBUGGER
root using current integrated source updates. All 176 kernel overlay files on
integrated-native-kernel-updates.img match the repository. This produces the
normal release configuration name; native DEBUGGER remains separate evidence.

The integrated EFI matrix passed crypto and IPv4/IPv6 TCP and is checking
storage. Added selectable NIC/controller lists and --skip-crypto so follow-up
coverage can include e1000e/rtl8139 and OHCI/UHCI without repeating the existing
matrix. Syntax/CLI checks pass; those additional runtime checks are pending.

### Integrated desktop acceptance passed (2026-12-04)

integrated-xorg exited 0 with raw framebuffer/USB checks, GLX_DRAW_OK,
X11_INPUT_OK, X11_DRAW_OK and XORG_FRAME_OK. All server pixels and host scanout
were checked, including four rendered color bands at 1280x800; QMP-injected
key press/release, pointer motion and button press/release reached X11. Native
compilation, installed relink and synced shutdown passed. This remains QEMU
framebuffer/software-rendered graphics coverage, not physical GPU acceleration.

Started integrated-extra-devices with e1000e/rtl8139 IPv4/IPv6 payload checks
and OHCI/UHCI audit/write/reboot-read checks. It uses separate fixture disks,
log prefixes and output paths from the still-active base device matrix.

### Integrated storage matrix passed; next release payload prepared (2026-12-04)

integrated-devices-single exited 0 after crypto, virtio IPv4/IPv6 and all six
controllers' FFS audit/write/reboot-read tests. The native-debugger-acceptance
console records DDB_RESUMED_1 through DDB_RESUMED_3, DDB_NATIVE_OK, DDB_GUEST_OK
and synced powerdown; its process handle is no longer available.

Prepared release-integrated-stage-updates.img with build-world-updates.py
--native-tools --release-stage --jobs 4. The read-only overlay audit matched
299 current files. This payload is ready for the completed world result; no
staging guest has been launched and the running world disk was not accessed.
The stage retains its native compiler kernel build, independent randomized
archive relink and strict distribution-file audit. Normal native GENERIC.MP
and clean world builds remain active under KVM.

integrated-extra-devices subsequently exited 0: both e1000e and rtl8139 passed
IPv4/IPv6 payload checks, and OHCI/UHCI passed audit/write/reboot-read with
synced shutdown. Together with integrated-devices-single, all eight virtual
storage controllers and all three virtual Ethernet models passed on the
integrated candidate. These are virtual hardware results only.

### Compiler-set debugger headers and installer preparation (2026-12-04)

Preflight found db_instruction.h, db_machdep.h and db_memory.h missing from
comp/md.loongarch64. Upstream include/Makefile installs all architecture *.h
files, so the strict release inventory would reject these unlisted headers.
Added the three entries; all 56 architecture headers now match the manifest.
The release-stage payload builder now rejects missing header entries before
creating staging files. A separate temporary-tree negative check confirmed
that rejection without mutating repository sources; Python syntax passed.

Regenerated release-integrated-stage-updates.img; all 299 overlay files match.
Prepared installer-integrated-updates.img with native tools and 61 distinct
release utilities. Read-only extraction confirmed its native-world marker and
current compiler-set manifest. Neither payload is mounted by an active guest.
The running world input retains the earlier manifest only; the corrected
manifest is applied by release staging before its strict file-list audit.
No compiled source changed and neither active native build was restarted.

### Integrated compiler runtime and audio acceptance started (2026-12-04)

Started integrated-runtime-audio on the inactive integrated-installed.img,
with four KVM CPUs, 8 GiB RAM, irqchip off and QEMU HD Audio. The payload pins
current compiler-runtime/TLS/C++/cache-sync fixtures and runs ten normal sndiod
restart/playback cycles. Completion and the host WAV check remain pending.
The separate world and normal native kernel builds continue on private disks.

Added tools/build-runtime-acceptance.py to reproduce this bundle for refreshed
release artifacts. It refuses an existing output directory, validates playback
count, pins each fetched file and checks generated shell syntax. A temporary
regeneration matched all bytes of the active guest payload; Python syntax also
passed. Run it with --output DIRECTORY, then pass DIRECTORY/check.sh and
DIRECTORY to check-installed-release.py --check-script/--check-files with
--audio-wav NEW.wav --cpus 4. After successful guest exit, run
check-audio-wav.py NEW.wav --repetitions 10 --allow-unfinalized; guest markers
alone do not qualify host audio output. No build artifacts are committed.

### Integrated runtime and audio passed; installer kernel refresh queued (2026-12-04)

integrated-runtime-audio exited 0 with MESA_TLS_OK, CXX_DLOPEN_OK, both linked
C++ paths, CACHE_SYNC_OK (100 rewrites), COMPILER_RUNTIME_OK and all ten sndiod
restart/playback cycles. Synced shutdown and installed native compiler/relink
checks passed. Host check-audio-wav.py --repetitions 10 --allow-unfinalized
exited 0: every signal was 2.000 seconds, 479 Hz, stereo correlation -1.000000.
Evidence: integrated-runtime-audio-test.log and
integrated-runtime-audio-validation.log. Unset QEMU WAV length fields were
handled in memory; the capture file was not modified.

Prepared ramdisk-integrated-updates.img; all 176 sys overlays matched the
repository. Started its native RAMDISK refresh from a private copy of the
completed debugger-native-result.img, with the integrated GENERIC.MP runtime
kernel, four KVM CPUs and 8 GiB RAM. Host input copying is still underway.
The first launch mistakenly supplied the disk in the QEMU-executable positional
argument and failed before starting a guest; the corrected command explicitly
supplies qemu-system-loongarch64 followed by the input image. No running guest
was restarted. The pending result is ramdisk-integrated-result.img.

### Superseded installer work disks removed (2026-12-04)

Removed installer-expanded-assembly-result.img (failed assembly) and
installer-expanded-assembly-fixed-result.img (superseded before the corrected
GENERIC.MP installer selection). lsof under the KVM group found no open handles.
The successful installer-expanded-mp-assembly checkpoint remains, and canonical
bsd.rd/miniroot80.img hashes matched release-promotion.json before deletion.
The two removals reclaimed 16,708,771,840 allocated bytes; failure/success logs
remain and cleanup-old-installer-assembly.json records the exact files/sizes.
Host free space increased to approximately 505 GiB. The three KVM build guests
continue on their separate disks; no active build input was removed.

### Native installer kernel refresh passed (2026-12-04)

ramdisk-integrated completed its native link, make-q freshness check, entry/main
and embedded-ramdisk symbol checks, then synced shutdown. The runner exited 0
after the host result-disk copy completed. Exported bsd.ramdisk-integrated.native
is a 19,791,928-byte LoongArch ELF executable, SHA256
42c90c177582f64e405d083da6c02e738f1c00edbc9aed059ae22ca4933cba95.
ramdisk-integrated-export.json records source disk/path and log hash.

Prepared installer-integrated-assembly-updates.img using this native kernel and
current installer scripts. Started installer-integrated-kernel-test on a private
copy of installer-expanded-native-result.img with four KVM CPUs and 8 GiB RAM.
This checks the new kernel with previously qualified installer utilities; it
does not replace the final installer utility rebuild from the new native world.
The assembly must pass before boot/network checks. Base and normal kernel
builds remain active on their existing disks.

### Refreshed installer kernel assembly and boot checks passed (2026-12-04)

installer-integrated-kernel-test exited 0 after native root assembly, device/data
and chroot checks, embedded filesystem extraction/comparison and synced shutdown;
its result-disk copy completed before extraction. Exported kernel
bsd.installer-integrated-kernel-test is 19,791,928 bytes, SHA256
601c536a3a51051161721f16bf1181c08bb748bdc5ab9e574a40a475425ec8a0.
The 8-MiB root filesystem and kernel provenance are recorded in
installer-integrated-kernel-test-export.json; /install.md selects GENERIC.MP.

installer-integrated-kernel-network passed direct boot, menu/shell, writable
embedded root, DHCP and the authenticated 256-KiB download, then clean shutdown.
An initial EFI run completed those guest checks but failed the harness's required
EFI_FFS_KERNEL marker: the convenience test medium loaded from FAT. The harness
was not relaxed. Built the standard 64-MiB GPT/FAT16/FFS1 miniroot using native
guest tools; installer-integrated-miniroot passed fsck, loader/kernel readback
and synced shutdown, exiting 0. Extracted installer-integrated-kernel-miniroot.img
has SHA256 4b1920f286929174d79645b04c02db4669d1c4fd5633e42e8808da946b25a625.

installer-integrated-ffs-network then exited 0, including EFI FFS kernel loading,
firmware entropy handoff, installer menu/shell/root writes, DHCP, download digest
and clean shutdown. Both boot paths use KVM. This is the refreshed native kernel
with previously qualified installer utilities, not the final rebuilt release
installer. The running native world and normal GENERIC.MP builds remain pending.

### Refreshed installer disk setup and prepared-disk boot passed (2026-12-04)

installer-integrated-disk-setup exited 0 after the current installer MD hooks
partitioned a disposable 512-MiB target, created FFS2, installed the EFI loader
and verified its hash, remounted persistent data and passed filesystem checks.
The guest synced and powered down before saving installer-integrated-prepared-disk.img.
installer-integrated-prepared-boot then booted that target through EFI, loaded
the installer kernel from its new FFS filesystem, passed menu/shell/ramdisk-write
and DHCP/download checks, and exited 0 after synced shutdown.

This validates disk preparation and bootloader installation with the refreshed
installer kernel. It is not a full base-set installation: the target holds the
installer kernel and a persistence fixture, and the installer utilities still
come from the previously qualified native build. Final refreshed sets, full
installation and upgrade tests remain pending the active native world build.

### Integrated installed NFS passed (2026-12-04)

The earlier integrated-services run did not request NFS checks, so started
integrated-nfs on the inactive installed candidate with four KVM CPUs, 8 GiB
RAM and irqchip off. It exited 0 after NFS_PROTOCOL_OK for v2-udp, v3-udp and
v3-tcp, INSTALLED_NFS_OK, filtered TCP traffic and kernel-symbol checks, native
compilation, background randomized relink completion and synced shutdown.
This covers the existing loopback server/client fixtures on the integrated
kernel; it is not multi-host interoperability or performance qualification.
The base and normal native kernel build guests remain active and untouched.

### Integrated native GENERIC.MP build and export passed (2026-12-04)

integrated-native-kernel exited 0 after the native compiler and BSD make linked
the standard GENERIC.MP configuration, verified the up-to-date build and entry
symbols, and completed synced shutdown. The host result image copy completed
before extraction. extract-generic-kernel.py exited 0 and exported the native
kernel plus 1,671 matching relink objects to integrated-native-kernel-export.
The kernel SHA256 is
b74009242f1a7fc70b7afd8ca18b3a496c263d96515f41b091543be253160af9;
kernel.tgz SHA256 is
8fd151c3908c2236f7b273ca46a0a942d75746fe95f31a5a6cf0d7f862c2fdf4.

Started integrated-native-kernel-acceptance on a private copy of the installed
candidate, using the exact exported kernel, four KVM CPUs and boot-configuration
checks. Runtime acceptance is pending. The clean native world build continues;
this independent kernel build does not replace release staging with the newly
rebuilt world compiler or final installation and upgrade acceptance.

integrated-native-kernel-acceptance subsequently exited 0. The exact native
kernel passed early debugger entry, unreadable-memory recovery, instruction
stepping and breakpoint checks, reversible RTC boot configuration, three
four-CPU debugger resume cycles, native compilation/execution and synced
shutdown. Started integrated-native-kernel-install to update the inactive
disposable installed candidate with this kernel and matching relink archive.
That update run boots the previous kernel; a subsequent EFI boot is required
to qualify the installed native kernel.

integrated-native-kernel-install exited 0 after hash-verified kernel/archive
transfer, INSTALLED_UPDATE_OK and synced shutdown. Started the subsequent
integrated-native-kernel-efi run on that updated disk with four KVM CPUs, 8 GiB
RAM and irqchip off, requesting kernel-symbol, filtered-traffic and loopback
NFS checks. That new boot remains pending; the installation run itself used
the previous running kernel.

### Installed native GENERIC.MP EFI acceptance passed (2026-12-04)

integrated-native-kernel-efi exited 0 after EFI multiuser boot of the updated
native kernel, native compilation, PF/CARP and filtered-traffic checks, NFSv2/UDP,
NFSv3/UDP and NFSv3/TCP loopback checks, EFI kernel symbols and kvm_mkdb,
background relink completion and synced shutdown. After the guest exited,
extract-installed-kernel.py exported the newly randomized /bsd as
bsd.integrated-native-efi-ddb, SHA256
6f103dbc5455703d811614a48316cb1ab97df31eb7892cdb26fdbc17ab0741d1.

Started integrated-native-kernel-efi-ddb on a private installed-disk copy using
that exact ELF and BOOTLOONGARCH64.integrated-native.EFI, four KVM CPUs and
boot-configuration checks. Its symbolic debugger acceptance remains pending.
The world rebuild and final release staging/sets/installer work remain open.

integrated-native-kernel-efi-ddb subsequently exited 0. The native EFI loader
loaded the installed native kernel and its symbols; the exact-ELF checks passed
symbolic traces, memory-access recovery, sequential/return stepping, breakpoint
handling, reversible boot configuration, three four-CPU debugger resumes and
native compilation/execution. The guest synced and powered down. The native
world build is still live; release staging must wait for its completed result.

### Native world configure loopback follow-up (2026-12-04)

The live integrated world log reports "checking if nonblocking sockets work...
no" for both nsd and unbound. Their upstream ACX_CHECK_NONBLOCKING_BROKEN
probe binds and sends UDP to 127.0.0.1. The single-user world-build driver did
not initialize lo0. Added explicit loopback setup before the build for future
runs; shell syntax and diff checks pass. This does not change the running
build's payload. The missing setup is a suspected cause, not yet confirmed
from the guest config.log.

Before staging this world result, inspect both saved config.log files and
config.h values, verify loopback and the upstream probe in the guest, and
reconfigure/rebuild/install affected DNS tools if necessary. Do not accept a
spurious NONBLOCKING_IS_BROKEN fallback as final release configuration.

Read-only extraction from the inactive services-native-result.img (the current
world build's input) confirms that both previous configure probes compiled
successfully but exited at bind with "Can't assign requested address". Both
/usr/obj/usr.sbin/{nsd,unbound}/config.h files define NONBLOCKING_IS_BROKEN 1.
This establishes an address-setup failure in the retained input, rather than
a demonstrated nonblocking socket defect. The running rebuild's own saved logs
still need inspection, and a successful probe with loopback configured plus
rebuilding the affected programs remains required before release staging.

### Integrated world completion and DNS rebuild (2026-12-05)

The world-integrated check exited 0 with WORLD_BUILD_OK, BINARY_TOOLS_OK,
synced poweroff, and the completed saved build/world-integrated-result.img.
The native base rebuild is complete. Read-only inspection of this saved image
confirms both nsd and unbound configure probes failed at bind with "Can't
assign requested address" and defined NONBLOCKING_IS_BROKEN 1.

Added bootstrap/user/dns-rebuild.sh and check-user.py --require-dns-rebuild.
The script configures loopback, reruns each upstream Makefile.bsd-wrapper
configure target, requires the fallback macro to be undefined, cleans and
rebuilds both tools with the installed native compiler, installs them and
checks their installed configurations. Shell/Python syntax and diff checks
pass. Runtime validation is pending in dns-integrated on a private copy of
the completed world image; its intended saved output is
build/world-integrated-dns-result.img. Do not stage that output until the
check exits successfully with synced shutdown and the image copy completes.

The live dns-integrated run reports NSD's nonblocking socket probe as "yes"
and DNS_CONFIGURE_OK: nsd. Its wrapper clean target subsequently removed
config.status and caused an unnecessary second configure pass. Reordered the
repository script to clean before configuration and recheck config.h after
compilation. Shell syntax and diff checks pass; this does not modify the
running read-only payload. Inspect both final saved config.h files before
release staging, including for this initial run.

The dns-integrated run rebuilt and installed both NSD and Unbound, with four
successful upstream nonblocking probes (the initial and post-clean configure
passes). It then failed its final configuration check because the build root
has no /var/nsd/etc/nsd.conf. The harness exited 1 after synced poweroff and
saved build/world-integrated-dns-result.img. Read-only extraction confirms
both final config.h files contain /* #undef NONBLOCKING_IS_BROKEN */.

The follow-up script now uses explicit local test configurations rather than
assuming distribution configuration files were installed by make build. An
--install-existing mode rechecks retained configuration headers and reinstalls
previously built programs without repeating compilation. Shell syntax and
diff checks pass. dns-integrated-verify is running on the retained result,
with intended output build/world-integrated-dns-verified-result.img. This
remains pending; the initial failed run is not a successful final DNS gate.

### Integrated DNS validation passed; release staging started (2026-12-05)

The dns-integrated-verify harness exited 0 with both DNS_CONFIGURE_OK and
DNS_INSTALL_OK markers, successful explicit NSD/Unbound configuration checks,
DNS_REBUILD_OK, and synced shutdown. The completed saved image is
build/world-integrated-dns-verified-result.img. Read-only extraction from this
image confirms NONBLOCKING_IS_BROKEN remains undefined in both object-tree
config.h files. Together with the preceding native compilation log, this
completes the DNS configure correction before staging.

Started release-integrated-stage from that verified image using the prepared
release-integrated-stage-updates.img payload, GENERIC.MP, four KVM CPUs and
8192 MiB RAM. Expected result: build/release-integrated-stage-result.img;
log: build/release-integrated-stage-test.log. Distribution installation,
native release kernel build, independent relinking and file-manifest checks
are pending. This does not yet update the canonical release directory.

### Integrated release staging passed; installer build started (2026-12-05)

The release-integrated-stage harness exited 0 after native GENERIC.MP linking,
source-independent randomized relinking, strict release file-manifest checks,
and synced shutdown. The completed saved image is
build/release-integrated-stage-result.img; evidence is retained in
build/release-integrated-stage-test.log. RELEASE_DISTRIBUTION_OK,
RELEASE_KERNEL_RELINK_OK and RELEASE_STAGE_OK all passed. This validates
staging; it does not yet replace the canonical release artifacts or prove
installation of the refreshed sets.

Started installer-integrated-native from that completed staging image with
the prepared installer-integrated-updates.img payload, four KVM CPUs,
8192 MiB RAM and irqchip off. Expected output:
build/installer-integrated-native-result.img; log:
build/installer-integrated-native-test.log. Native utility compilation,
multicall linking and dispatcher validation remain pending. Release-set
creation, refreshed media assembly and exact-artifact install/upgrade testing
remain subsequent work.

Prepared build/release-integrated-sets-updates.img from the successful staging
log for the subsequent archive-generation run. Read-only extraction confirms
its release-sets.sh matches the repository script. Also prepared
build/installer-integrated-native-assembly-updates.img with native-world tools
and build/bsd.ramdisk-integrated.native. Extracted kernel SHA256 is
42c90c177582f64e405d083da6c02e738f1c00edbc9aed059ae22ca4933cba95;
the embedded assembly script also matches the repository. These payloads
are prepared inputs, not completed archive or installer-assembly results.
The running installer build has passed its generator checks and is compiling
its compact library using native-world prerequisites.

### Integrated native installer utilities passed (2026-12-05)

installer-integrated-native exited 0 with native-world prerequisites,
generator checks, all selected release utility objects, multicall linking,
LoongArch64 architecture identification and shell dispatch checks. Synced
shutdown and the retained-image copy completed. Evidence:
build/installer-integrated-native-test.log; result:
build/installer-integrated-native-result.img.

Started installer-integrated-native-assembly from that completed image using
the prepared native assembly payload, four KVM CPUs, 8192 MiB RAM and irqchip
off. Expected result: build/installer-integrated-native-assembly-result.img;
log: build/installer-integrated-native-assembly-test.log. Root filesystem
assembly, chroot checks and embedded-root round-trip validation are pending.
This is not yet a fresh-install or refreshed release-set acceptance result.

### Integrated native installer assembly passed (2026-12-05)

installer-integrated-native-assembly exited 0 after root runlist/device/data
checks, chroot shell checks, embedded-root extraction/comparison and synced
shutdown. The saved-image copy completed before exporting artifacts from
build/installer-integrated-native-assembly-result.img. Export provenance is
build/installer-integrated-native-export.json. The 19,791,928-byte kernel
build/bsd.installer-integrated-native has SHA256
3de078ba663d95f56543807243eeeacda9940e01aa6cd23c58fa2963062ed4cc.
The 8-MiB build/installer-integrated-native-root.fs has SHA256
3127fdface0a531a99ce587f0e7b0d266ce44ed6c62b285e8a3fae73809b63f5.
Boot/network/media and fresh-install acceptance of these exact new artifacts
remain pending.

Started release-integrated-sets from the completed assembly image with the
prepared release-integrated-sets-updates.img payload, four KVM CPUs and 8 GiB
RAM, irqchip off. Expected result: build/release-integrated-sets-result.img;
log: build/release-integrated-sets-test.log. Archive creation, inventory checks
and checksums are pending; the canonical release directory is unchanged.

### Integrated native installer direct and EFI boot passed (2026-12-05)

installer-integrated-native-network exited 0 with the new installer kernel:
menu, LoongArch shell, embedded-root writes, DHCP, authenticated local download
and 256-KiB payload checksum all passed, followed by clean shutdown.

Built the standard 64-MiB GPT/FAT16/FFS1 medium with native guest tools.
installer-integrated-native-miniroot exited 0 after filesystem checks and
loader/kernel readback. Extracted build/installer-integrated-native-miniroot.img
has SHA256 bc141d345965999a616b024ae86bad19b4384dbbf5d9072c329a4a855ff83020.
installer-integrated-native-efi-network then exited 0 with EFI FFS loading,
menu/shell/root writes, DHCP, download checksum and clean shutdown. Both boot
paths used KVM. These validate installer boot and networking, not installation
of the refreshed sets. release-integrated-sets is now generating the base
archive; archive inventory and checksum completion remain pending.

### Integrated release sets passed; fresh installation started (2026-12-05)

release-integrated-sets exited 0 with exact archive content checks for base,
comp, game and man, all checksums verified, synced shutdown and completed
saved-image copy. Exported all six artifacts from
build/release-integrated-sets-result.img into
build/release-integrated-candidate/8.0/loongarch64; host extraction verified
each against the guest SHA256 manifest. The release bsd has SHA256
928d219cf892829602fac9ca3f37383f8cec76a9e090814fc975d4c8afca008c.
The EFI loader matches the previously validated native loader.

Copied all four previously audited Xenocara sets from
build/xenocara-release-export after checking their retained manifest and
verifying copied bytes. Their hashes also match the existing canonical X
sets. Started release-integrated-fresh-install with --with-xenocara, the new
candidate release tree and installer-integrated-native-miniroot.img, targeting
build/release-integrated-fresh-installed.img. This is a KVM fresh-install
acceptance run; partitioning, extraction, relinking and installed-system
validation remain pending. The canonical release directory is unchanged.

### Integrated full fresh installation passed (2026-12-05)

release-integrated-fresh-install exited 0 using the refreshed installer and
candidate release tree, including all four retained Xenocara sets. The normal
installer completed partitioning, set extraction and randomized kernel
relinking, reported RELEASE_INSTALL_OK, and synced/powered down. Evidence:
build/release-integrated-fresh-install-test.log. Installed target:
build/release-integrated-fresh-installed.img.

Started release-integrated-fresh-runtime on that installed disk through EFI,
with four KVM CPUs, 8192 MiB RAM, irqchip off, and required NFS, kernel-symbol
and filtered-traffic checks in addition to the native-userland checks.
Runtime acceptance and upgrade testing remain pending. This does not yet
replace the canonical release directory or validate physical hardware.

### Integrated fresh runtime and upgrade passed (2026-12-05)

release-integrated-fresh-runtime exited 0 after four-CPU EFI multiuser boot,
native compiler execution, PF/CARP and filtered-traffic checks, NFSv2/UDP,
NFSv3/UDP and NFSv3/TCP loopback checks, kernel-symbol access and clean
shutdown. The log records INSTALLED_COMPILER_OK, INSTALLED_PF_TRAFFIC_OK,
INSTALLED_NFS_OK, INSTALLED_KSYMS_OK and INSTALLED_RELEASE_OK.

release-integrated-upgrade separately exited 0 using a private copy of the
previously validated build/integrated-installed.img. The normal upgrade path
installed the refreshed base and all four retained Xenocara sets, completed
kernel relinking, reported RELEASE_UPGRADE_OK and synced/powered down.
Result: build/release-integrated-upgraded.img. Started
release-integrated-upgraded-runtime on that result with the same four-CPU
KVM runtime checks. Upgraded-system runtime validation remains pending, as
do remaining exact-artifact desktop/device checks and canonical publication.

### Integrated upgraded runtime and desktop passed (2026-12-05)

release-integrated-upgraded-runtime exited 0 after four-CPU EFI multiuser
boot, native compiler, PF/CARP/traffic, all three NFS protocol checks,
kernel-symbol checks and synced shutdown on the upgraded disk.

release-integrated-xorg separately exited 0 on the fresh installation with
USB_INPUT_OK, GLX_DRAW_OK, X11_INPUT_OK, X11_DRAW_OK and XORG_FRAME_OK.
The checks verified all server pixels and host scanout at 1280x800, plus
keyboard press/release, pointer movement and button press/release. Captures:
build/release-integrated-xorg-kernel.png and
build/release-integrated-xorg-display.png. This is QEMU framebuffer and
software GLX coverage, not physical accelerated graphics validation.

Prepared the current hash-pinned runtime bundle and started
release-integrated-runtime-audio on the fresh installation with four KVM CPUs,
8 GiB RAM and HD Audio capture. Native compiler/TLS/C++/cache-sync checks,
ten sndiod restart/playback cycles, and host WAV validation remain pending.

### Final release device matrix started (2026-12-05)

Prepared build/bsd.release-integrated-device-test from the exported final
release bsd using llvm-objcopy --strip-debug. Verified identical ELF machine,
entry point, flags and every PT_LOAD address, size, alignment, flag and byte.
The compact test copy is 18,915,904 bytes, SHA256
bcd7eec0d1db64328c20e4130c5e48181a93099ca115353dfbc15dc5d54cd6b0;
build/release-integrated-device-kernel.json records source/output hashes.
Created build/release-integrated-device-media.img with the validated native
loader and the test-only single-user launcher for the small root fixtures.

Started release-integrated-devices with four KVM CPUs and irqchip off:
virtio/e1000e/rtl8139 IPv4/IPv6 checks and virtio/vioscsi/AHCI/NVMe/xHCI/EHCI/
OHCI/UHCI storage audit, write and reboot/read checks. Results remain pending.
The separate release-integrated-runtime-audio run continues on the fresh
installation. These are virtual-device checks, not physical driver results.

### Final installation compiler runtime and audio passed (2026-12-05)

release-integrated-runtime-audio exited 0 after C/C++ emulated TLS,
post-thread-creation dynamic loading, shared/static C++ exceptions and TLS
isolation, 100 executable-page rewrites and native calls, plus ten normal
sndiod restart/playback cycles. INTEGRATED_RUNTIME_AUDIO_OK, installed kernel
relink and synced shutdown passed. Host check-audio-wav.py --repetitions 10
--allow-unfinalized validated every captured two-second signal at 479 Hz,
with stereo correlation -1.000000; it analyzed the unfinalized QEMU header
without modifying the WAV. Evidence:
build/release-integrated-runtime-audio-test.log and
build/release-integrated-runtime-audio-validation.log.
The final-kernel device matrix is still running; its completion is pending.

Started release-integrated-smp-stress on the final fresh installation with
four KVM CPUs, 8 GiB RAM and the current hash-pinned 20-round SMP workload.
Its outcome is pending. The final device matrix has completed IPv4/IPv6
transfers on virtio, e1000e and rtl8139, and storage audit/write/reboot-read
on virtio and virtio-SCSI; AHCI and subsequent controllers remain in progress.

Started release-integrated-swap-pressure on the separately validated upgraded
installation with four KVM CPUs and 3 GiB RAM. The current hash-pinned bounded
paging check verifies data through swap use, then removes its private swap
file. The fresh installation remains dedicated to the SMP workload; neither
test shares an active guest disk. Host available RAM was 50 GiB before launch.
The device matrix has also passed AHCI audit/write/reboot-read; remaining
controller results and paging/SMP outcomes are pending.

### Final installation SMP stress passed (2026-12-05)

release-integrated-smp-stress exited 0 after all 20 four-CPU workload rounds,
native compilation, installed relinking and synced shutdown. Extracted the
now-inactive installed /bsd for exact-symbol EFI debugger acceptance:
build/bsd.release-integrated-efi-ddb, SHA256
0416e98f45057044228c8367335cd0e9292ea7abbd9678c935a550541986d73d.
Started release-integrated-efi-ddb on a private copy of the fresh installed
disk, with four KVM CPUs, native EFI loader and boot-configuration checks.
Debugger results remain pending. The separate paging test has allocated
3,623,878,656 bytes against 3 GiB guest RAM; data-verification completion is
still pending. USB storage checks continue in the final device matrix.

### Final device matrix and EFI debugger acceptance passed (2026-12-05)

release-integrated-devices exited 0: IPv4/IPv6 payload checks passed on virtio,
e1000e and rtl8139, and filesystem audit/write/reboot-read passed on all eight
storage configurations (virtio, virtio-SCSI, AHCI, NVMe, xHCI, EHCI, OHCI, UHCI).
These use the final release kernel's identical loadable bytes under KVM.

release-integrated-efi-ddb exited 0 with exact installed-kernel symbols,
boot-configuration checks, DDB entry, memory-fault recovery, stepping,
breakpoints, three four-CPU resumes, native work and synced shutdown.

Added the accepted bsd.rd and miniroot80.img to the candidate release tree and
its SHA256 manifest; independently verified all 12 artifacts. The canonical
release tree is still unchanged. Final paging acceptance remains active on
the upgraded disk; no completion is claimed for that check yet.

### Final candidate documentation and source recheck (2026-12-05)

Updated release-8.0.md to replace obsolete rebuild-pending statements with
final candidate acceptance evidence. Canonical promotion remains pending;
the final paging workload is still live under KVM, with data verification
not yet reported. No passing result is inferred from the allocation marker.
Reverified the 8.0 signing-key-authenticated src, sys and xenocara archives
with fetch-source.py --component all --verify-only; no source tree was changed.
The upstream baseline recheck also passed for all 58 overlaid files.

### Obsolete release staging disks removed (2026-12-05)

Reverified all 12 artifacts in both release-expanded-integrated and the new
release-integrated-candidate trees. Removed the superseded
release-expanded-manifest-stage-result.img and
release-expanded-native-sets-result.img after checking active QEMU/Python
references and confirming current replacement result disks and completed logs.
Retained both exported release trees, test logs and current build recovery disks.
The cleanup reclaimed 21,606,817,792 allocated bytes (about 20.1 GiB); host
free space increased to 445 GiB. Local inventory:
build/cleanup-obsolete-release-stages.json. No generated artifacts were committed.

The final paging workload has completed its first data-verification pass with
1,341,583,360 bytes of measured swap use. Its second pass and cleanup are
still pending; the existing KVM process remains active.

### Repeatable local release promotion (2026-12-05)

Added tools/promote-release.py for already accepted candidates. It requires
exactly the twelve expected artifact checksums for the requested version,
verifies source and old destination, copies and verifies the candidate before
renaming, preserves the previous directory, and records both manifests.
Existing backup/record paths and overlapping paths are rejected. Renames are
restricted to one filesystem. This checks integrity, not runtime acceptance;
callers must finish candidate qualification before using it.

Disposable fixture validation rejected a corrupt candidate without touching
the destination, promoted a valid candidate while retaining the old release,
and rejected a repeated invocation that would overwrite its backup/record.
The real release has not yet been promoted: final paging remains active after
its first successful data-verification pass.

### Final paging acceptance and canonical promotion passed (2026-12-05)

release-integrated-swap-pressure exited zero after both data-verification
passes over 3,623,878,656 allocated bytes with 3 GiB guest RAM. Measured swap
use peaked at 1,341,587,456 bytes. Encrypted swap remained enabled, the private
swap file was removed, installed relinking passed and disks synced before
powerdown. No QEMU process remains from the acceptance jobs.

Promoted release-integrated-candidate/8.0/loongarch64 to the canonical
build/release/8.0/loongarch64 directory using tools/promote-release.py. All
twelve candidate and old-release artifact checksums were verified; the staged
copy was reverified before promotion. The previous canonical directory is
preserved at build/release-before-integrated/8.0/loongarch64. Provenance:
build/release-integrated-promotion.json. This is an unsigned development
release; architecture gaps and physical qualification remain as documented.

### Kernel profiling entry and isolated build (2026-12-05)

Implemented an integer-only kernel _mcount entry, preserving a0-a7 and ra,
passing caller/function PCs to upstream's per-CPU collector, and masking and
restoring CRMD.IE around updates. The userland scalar/vector profiling entry
is unchanged. Kernel assembly ENTRY can now use the existing argument-preserving
profiling prologue. Both native and host kernel templates apply PROF flags
and compile mcount.o without instrumentation to avoid recursion.

configure-kernel.py, build-kernel-objects.py and build-version.py now accept
--profile and isolate config -p output under <configuration>.PROF. Built all
1,670 GENERIC.MP.PROF objects and linked its kernel. Compiler assembly confirms
the a0 caller-PC convention. Object inspection confirmed interrupt masking,
no floating/vector instructions in the collector, no recursive _mcount
relocation, and -pg on normal C objects but not mcount.o. Existing gprof
call-decoding checks also passed.

kernel-profile-boot-ddb exited zero under four-CPU KVM after boot configuration,
DDB stepping/breakpoints, memory-fault recovery, three SMP resumes, native C
execution and synced shutdown. The test used a private installed-disk copy.
Profiling collection was not enabled in that run. Next gates are enabling
collection, verifying nonzero call arcs and timer samples, resetting/stopping
per-CPU data, and native profiling-build validation. The promoted release
artifacts remain unchanged; full kernel profiling support is not yet qualified.

### Kernel profiling collection validated; native build started (2026-12-05)

Added kernel-profile-check.c and build-kernel-profile-check.py. The guest
workload verifies profiling is stopped and reset on every CPU, enables it,
runs four concurrent syscall workloads, stops it, checks valid call-arc PCs
and nonzero per-CPU call counts/timer samples, dumps with kgmon, then resets
and verifies zero counters again. check-debugger.py --check-script runs extra
shell checks after its debugger/native checks on the same private disk copy.

Both kernel-profile-collection and the reproducible kernel-profile-collection-repro
exited zero with synced shutdown. The latter recorded approximately 183-185
million calls and 9,377-9,406 timer samples per CPU; every CPU returned to zero
after reset. This proves collection/control on the cross-built profiled kernel,
not native-build parity, long-duration profiling or gprof report validation.

Native update, kernel-build and export tools now support separate profiling
configurations. A source-verified kernel-profile-native-updates.img requests
GENERIC.MP --profile. Started kernel-profile-native with the current native
release-stage disk, four KVM CPUs and 8 GiB RAM; its output is
build/kernel-profile-native-result.img. Compilation and runtime qualification
of that eventual native output remain pending. The canonical release is unchanged.

The config timestamp regression initially lacked the new config_profile test
environment variable. Updated the fixture to cover both ordinary and -p
invocations; unchanged/changed/generated-file and symlink cases pass in both.

### Matching-kernel gprof report validation passed (2026-12-05)

build-kernel-profile-check.py now accepts --kernel and --disk-output to package
the exact profiling kernel in a read-only FFS image. The generated guest
script checks its SHA256 before running gprof against all per-CPU kgmon dumps,
and requires the exercised sys_read and sys_getppid symbols in the report.
check-debugger.py --check-disk attaches this image read-only as a separate
virtio disk; the installed root remains a private test copy.

kernel-profile-report exited zero with KERNEL_PROFILE_COLLECTION_OK,
KERNEL_PROFILE_REPORT_OK, a final all-CPU reset-to-zero check and synced
shutdown. It used build/kernel/GENERIC.MP.PROF/bsd and
build/kernel-profile-report-input.img. This extends the cross-built kernel's
qualification through the installed native gprof reader and symbol lookup.
The native profiling build remains live in kernel-profile-native; its final
link, export and equivalent runtime validation are still pending.

### Assembly return-check support validated (2026-12-05)

Implemented the existing RETGUARD setup/check/load/symbol and push/pop hooks
in the LoongArch assembly header. They use a hidden, weak, aligned per-function
cookie, PC-relative loads, the incoming return address, an integer temporary,
and a break on mismatch. The cookie register must differ from t0; CHECK uses
t0 as scratch. Non-leaf callers preserve the cookie and incoming return address.
Disabled macros remain empty. The kernel linker script now includes randomdata
subsections in PT_OPENBSD_RANDOMIZE; a linked fixture verified all four cookie
words occupy that segment. Upstream sources remain pristine.

Added asm-return-check.c/.S and build-asm-return-check.py. The native guest
workload verifies loader initialization of a cookie, all eight integer arguments,
a result across a nested call and signal, saved-cookie restoration, and expected
SIGTRAP for modified-cookie and modified-return-address cases. The initial run
passed dynamic PIE but stopped because OpenBSD's compiler rejects -static-pie;
the corrected fixture uses -static -pie. asm-return-runtime-corrected exited
zero for dynamic PIE, static PIE and static non-PIE, with debugger/native checks
and synced shutdown. No mismatch test escaped its child process.

This qualifies the opt-in assembly primitives, not compiler-generated return
checks or broad adoption throughout hand-written assembly. LLVM LoongArch target
lowering and its compiler/runtime matrix remain outstanding. The canonical
release artifacts are unchanged. The separate native profiling build continues
with its already captured source payload.

### Compiler return-check backend implementation in progress (2026-12-05)

Added initial LoongArch64 ReturnProtectorLowering, frame-lowering integration,
a size-accounted branch/trap pseudo and assembly-printer expansion. Cookie
loads use local PC-relative relocations; the selected cookie register excludes
argument/result, reserved and callee-saved registers, including PreserveMost's
additional saved temporaries. The common LLVM pass manages cookie spills.
LoongArch32 does not select this lowering. Driver defaults are unchanged;
explicit frontend instrumentation and executable/runtime validation are pending.

Added a merged LLVM source view so adapted headers, TableGen files and C++
sources are consistently visible to host checks and cross builds without
editing upstream trees. Verified every current LLVM adaptation is selected.
The five new upstream overlays are baseline-pinned; all 63 checks pass.
Native source-list selection and all 14 generated table checks pass, retaining
other architecture selections. C++ syntax compilation passed for the changed
lowering/frame/printer sources after correcting an iterator type mismatch.

Started build-native-llvm.py --backend --jobs 6, with output in
build/compiler-return-backend-build.log. Its OpenBSD-targeted backend libraries
and a relinked candidate compiler still need completion and runtime tests.
The native profiling build remains live independently; it has reached over
500 compile commands without a reported error. Neither workstream changes
the promoted release or qualifies compiler-generated return checks yet.

### Compiler backend rebuilt and initial generated-code execution passed (2026-12-05)

The first backend build failed because existing native TableGen outputs did
not depend on included instruction-definition files. Added TableGen depfiles,
loaded them with OpenBSD make, tracked the generator rules, and kept the input
.td explicit instead of passing every dependency as an input file. The build
now regenerates stale tables automatically. The regression uses a private
included .td copy, changes a definition without touching LoongArch.td, and
verifies the resulting instruction enum changes. All 14 table checks pass.

The resumed backend build exited zero, including all 17 CodeGen objects.
Linked a separate compiler using the rebuilt target libraries and retained
frontend/common objects: build/compiler-return-candidate/clang, SHA256
804f9259ba0dfcb93b03ea76341c297bbfcffd62c7a0cf4df0a8a4db3654782a.
This is a cross-built candidate, not a completed native compiler self-rebuild.

compiler-return-initial exited zero under four-CPU KVM after explicit
-Xclang -ret-protector compilation and execution of leaf, stack-array and
non-leaf functions at O0/O2 in dynamic PIE, static PIE and static non-PIE modes.
Generated assembly contains cookie accesses and branch/trap checks. Debugger
checks, native work and synced shutdown also passed. Added the source fixture
and build-compiler-return-check.py; verified its packaged compiler/workload
against their source bytes and checked the generated shell syntax.

Remaining compiler gates include broader ABI/register-pressure/unwind and
mismatch tests, driver integration/default selection, native build/self-rebuild,
and release integration. The native profiling kernel build is still live;
the promoted release remains unchanged.

### Broader compiler ABI execution passed (2026-12-05)

Expanded compiler-return-check.c to exercise twelve integer arguments, ten
floating-point arguments, aggregate argument/return handling, variadic calls,
dynamic stack allocation, recursion, signals, and setjmp/longjmp. The candidate
compiler workload now runs O0/O2 with frame pointers enabled/disabled in dynamic
PIE, static PIE and static non-PIE modes (twelve combinations). Generated
assembly is checked for cookie references and trap instructions.

The first compiler-return-abi run stopped at compilation because the fixture
included alloca.h; corrected it to OpenBSD's stdlib.h declaration. The corrected
compiler-return-abi-corrected run passed all twelve runtime cases, debugger
checks and shutdown with terminal status zero under four-CPU KVM. The candidate
compiler hash is unchanged from the initial execution test. These cases extend
ABI evidence, but do not yet test mismatch traps in compiler-generated code,
C++ exception unwinding, or qualify a native compiler self-rebuild. Driver
integration and release refresh remain pending. The independent native
profiling kernel build remains active.

### Candidate compiler C++ unwinding execution passed (2026-12-05)

Added compiler-return-check.cc to the isolated candidate compiler payload. It
checks destructor cleanup through thirteen recursive frames, catching through
a polymorphic secondary base class, exception_ptr rethrowing, and repeating
the workload in a worker thread with independent thread-local counters. The
candidate compiles the C++ workload with explicit return checks and pthread
support; generated assembly must contain cookie references and trap code.

compiler-return-cxx completed all twelve C and twelve C++ runtime cases at
O0/O2, with frame pointers enabled/disabled, and dynamic PIE/static PIE/static
non-PIE linkage. The four-CPU KVM checker exited zero after debugger checks
and synced shutdown. This validates the tested exception paths against the
installed C++ runtime; it does not replace building that runtime with the
candidate compiler. Compiler-generated mismatch tests, default driver selection,
native self-rebuild and release integration remain pending. The separate
native profiling kernel build remains active.

### Compiler-generated mismatch path passed (2026-12-05)

Added compiler-return-mismatch.c/.S and included them in the candidate compiler
check builder. The C function has compiler-generated entry/exit checks; a tiny
assembly helper verifies the saved return address against the compiler builtin,
then optionally changes that saved address. The unchanged control call must
return normally, and the changed case runs only in a child that must terminate
with SIGTRAP. The helper itself contains no trap or return-check instructions.
The fixture requires frame pointers and documents the saved-ra location used.

compiler-return-mismatch passed all six combinations of O0/O2 and dynamic PIE,
static PIE, and static non-PIE under four-CPU KVM. The checker exited zero after
normal debugger checks and synced shutdown. The default compiler check script
now includes both ABI/C++ and mismatch workloads; --mismatch-only permits the
focused run used here without repeating unchanged ABI cases. This covers a
saved-return-address mismatch, not every possible cookie/register layout.
Driver integration/default selection, native compiler self-rebuild, and release
refresh remain outstanding. The native profiling build is still active.

### Tracked compiler driver defaults qualified (2026-12-05)

Moved the existing LoongArch TLS-model adjustment into a tracked Clang.cpp
source overlay and added OpenBSD LoongArch64 to the driver's return-check
selection. Existing -fno-ret-protector, -fno-stack-protector and -pg behavior is
preserved. Other target selection is unchanged. The overlay's upstream file is
baseline-pinned (64 upstream files now checked). Native compiler/world payloads
and compiler export verification use this overlay directly instead of taking
source from a potentially stale host-build artifact. The cross builder copies
the same overlay into its compilation directory without reapplying adaptations.

Compiled the driver and linked a separate candidate at
build/compiler-driver-default/clang, SHA256
540a101b3b0494712a284ccb92ea8cd403c7cef5f2404c0f6994e84fdd4e3d4e.
The compiler-driver-default KVM run verified driver command selection including
the three disabling options and Linux LoongArch exclusion. All twelve C ABI,
twelve C++ unwinding, and six mismatch executions then passed using driver
defaults, with no explicit internal return-check option. The checker exited
zero after synced shutdown. The promoted release remains unchanged; native
compiler/runtime self-rebuilding and subsequent release validation are pending.
The independent native profiling kernel build remains active.

### Native compiler integration build launched (2026-12-05)

Compiler update media now also carries current LoongArch machine headers and,
when rebuilding runtimes, the current libm overlay. Its guest setup installs
source-tree includes and compares installed asm.h with its source before the
compiler build. This prevents retained compiler disks from using pre-update
assembly macros with the new compiler. Payload contents and shell syntax were
verified before launch.

compiler-driver-native is preparing a private copy of
compiler-runtime-libm-recovery-result.img with compiler-driver-native-updates.img,
four KVM CPUs and 12 GiB RAM, requiring native compiler and runtime checks.
Expected output is compiler-driver-native-result.img. This is the first native
integration stage; clean self-rebuild with its resulting compiler is a separate
remaining gate. The native profiling build has emitted its success marker and
shut down; its runner is still saving the result disk, so export and runtime
qualification must wait for terminal success.

### Native profiling qualification and compiler prerequisites (2026-12-05)

kernel-profile-native exited zero after successful GENERIC.MP.PROF compilation,
linking and synced shutdown. Exported build/kernel-profile-native-export/bsd
(SHA256 d918e71f482de87ffbc73799d7107e620d10d98ae38f3d1e5eff4d037aad7513)
and its matching archive of 1672 relink objects
(61f7c488c0dbad72fb084d6fbfc81aa9665df7251963b341f39ababed29631a2).
The kernel-profile-native-report KVM run passed debugger/resume checks,
profiling collection on all four CPUs (about 191 million calls and 9740-9770
samples each), matching-symbol gprof reports, zeroed counters after reset,
and synced shutdown with terminal status zero.

The first compiler integration attempt failed before compilation because the
retained root lacked pax, required by include/copies. The first prerequisite
retry then exposed missing MAKECONF setup before pax's object-directory step.
The update launcher now exports the retained world build configuration before
any make invocation and builds/installs pax before header replacement.
compiler-driver-native-prereq has successfully built pax and is installing
headers from the current source tree; the complete compiler/runtime result is
still pending. Its immutable input is compiler-runtime-libm-recovery-result.img,
its media compiler-driver-native-prereq-updates.img, and its expected saved
output compiler-driver-native-prereq-result.img. Clean self-rebuild remains a
subsequent gate.

Both failed compiler checkpoint disks were deleted only after terminal failure
and a no-open-user check, reclaiming 16,337,186,816 allocated bytes in total.
Failure logs and the unchanged input remain. Cleanup records are in
build/cleanup-failed-compiler-native.json and
build/cleanup-failed-compiler-native-pax.json. Release notes now distinguish the
promoted artifact snapshot from subsequent source and test progress.

### Retained-root header layout handled explicitly (2026-12-05)

The full include target proved unsuitable for a retained compiler root: after
pax succeeded it entered unrelated library header generation that required
Perl. Replaced that broad step with direct installation of the current
LoongArch machine headers. A byte comparison then caught that this bootstrap
root has a separate /usr/include/machine directory rather than an alias to
/usr/include/loongarch64. Both locations are now refreshed; neither location
is assumed to be a symlink. No source change was omitted to bypass a compiler
failure: these attempts stopped during header setup, before LLVM compilation.

compiler-driver-native-machine has passed COMPILER_MACHINE_HEADERS_OK and is
building native archive-tool prerequisites. It uses the unchanged
compiler-runtime-libm-recovery-result.img input and
compiler-driver-native-machine-updates.img media, with four KVM CPUs and 12 GiB
RAM. Output compiler-driver-native-machine-result.img remains pending, as do
compiler/runtime qualification and the later clean self-rebuild.

Native compiler export now validates libm overlays, machine-header source and
both installed header locations in addition to compiler and loader overlays.
Removed the redundant separate driver comparison, since the driver is now a
tracked overlay covered by the common source check. Host transfer regressions
pass and explicitly reject modified libm, driver and either installed asm.h;
this does not itself qualify a native compiler binary. Shell syntax and upstream
baseline checks also pass. The last two failed checkpoints were deleted after
terminal failure and no-open-user checks; logs and cleanup records remain.

### Preserve unchanged compiler dependencies during updates (2026-12-05)

The compiler update launcher previously copied and touched every staged source,
invalidating retained objects even when their inputs were unchanged. Added
compiler-source-install.sh: it compares file contents and executable status,
leaves identical files untouched, copies changed/new files and refreshes their
mtimes, and rejects unsupported payload entries before installation. Machine
header installation also skips byte-identical installed files. Explicit clean
self-rebuild still removes all compiler objects as before.

check-compiler-source-install.py passes host regressions for unchanged mtimes,
changed/new/nested files, executable-mode changes, repeat application, and
rejection before writes. compiler-source-install-native passed the timestamp,
content, repeat and rejection cases under four-CPU KVM, followed by synced
shutdown and checker exit zero. The active compiler-driver-native-machine run
was not altered or restarted and is still compiling libLLVM without reported
errors.

Prepared build/compiler-driver-self-incremental-updates.img for the subsequent
clean self-rebuild/runtime stage and verified its helper bytes against the
native-tested source. This supersedes the earlier prepared self-update media
for the next launch; it must still wait for successful first-stage completion.

### Updated native compiler and runtimes pass (2026-12-06)

compiler-driver-native-machine completed with checker exit zero, synced guest
shutdown and saved compiler-driver-native-machine-result.img. QMP records
11h38m25s between resume and shutdown. The native compiler subtree and rebuilt
compiler-rt, libm, C++ libraries and loader passed TLS, late C++ runtime loading,
thread/exception/destructor and executable-page cache synchronization checks.
The two TLS relocation rejection diagnostics are expected by mesa-tls-check.sh.

Started compiler-driver-self using that saved image and the verified
compiler-driver-self-incremental-updates.img under four-CPU, 12-GiB KVM.
This stage must remove previous compiler objects, rebuild with the newly built
compiler and pass runtime validation before export and base integration.
The clean self-rebuild and refreshed release qualification remain pending.

### Clean compiler self-rebuild passes (2026-12-06)

compiler-driver-self completed with checker exit zero, synced poweroff and
saved compiler-driver-self-result.img. The clean rebuild used the first-stage
native compiler and passed COMPILER_SELF_HOST_OK, COMPILER_CLEAN_OK and
COMPILER_SELF_REBUILD_OK. Rebuilt compiler-rt, libm, C++ libraries and ld.so
passed TLS, late runtime loading, C++ thread/exception/destructor and executable
page cache synchronization checks. The TLS relocation rejection diagnostics
are expected negative cases in mesa-tls-check.sh.

export-native-compiler.py successfully exported 14 artifacts to
build/compiler-driver-self-export, verifying tracked source overlays and both
installed machine-header locations. The manifest records artifact and source
hashes. The exported Clang is now undergoing the driver-default C/C++ ABI and
mismatch workload in compiler-driver-self-check on a private installed-root
copy under four-CPU KVM. That qualification, native base import/rebuild and
refreshed release artifact validation remain pending.

The compiler-driver-self-check runner subsequently exited zero after all 12 C
and 12 C++ configurations and six mismatch cases passed, with the driver-default
check, four-CPU debugger resumes and synced shutdown. Prepared the verified
compiler-driver-self-import-updates.img and started world-driver-self-import
on a private copy of world-integrated-dns-verified-result.img with four KVM CPUs
and 8 GiB RAM. Import/runtime/rounding checks and preserved native prerequisite
hashes must pass before world-driver-self-import-result.img is used for a
broader base rebuild.

### Qualified compiler imported; full base rebuild started (2026-12-06)

world-driver-self-import exited zero with COMPILER_IMPORT_OK, runtime TLS/C++/
cache checks, four rounding cases, and unchanged hashes for Perl, m4, lex,
makeinfo and install-info. The guest synced and powered down, and the runner
completed saving world-driver-self-import-result.img.

Prepared world-driver-self-updates.img with --native-tools and four build jobs.
Read-only FFS extraction verified all 318 staged files byte-for-byte and the
staging tree matches every current port overlay; the hash inventory is in
build/world-driver-self-preparation.json. Started world-driver-self from the
qualified import checkpoint under four-CPU, 12-GiB KVM, requiring native world
checks and saving world-driver-self-result.img only as a candidate until the
runner succeeds. The full base rebuild and subsequent kernel, installer, sets
and exact-artifact release testing remain pending.

### Full base rebuild passes; clean kernel rebuild started (2026-12-07)

world-driver-self completed with WORLD_BUILD_OK and BINARY_TOOLS_OK, synced
poweroff and the runner's PASS result. The saved 16-GiB checkpoint is
build/world-driver-self-result.img. This completes the full native base rebuild
with the qualified compiler; it does not yet qualify refreshed release sets.

Started kernel-driver-self from that checkpoint under four-CPU, 12-GiB KVM,
using current GENERIC.MP overlays. Its private update payload inserts make clean
before the kernel build so every kernel object uses the freshly rebuilt base
compiler. The run requires native GENERIC.MP validation and will save
build/kernel-driver-self-result.img, including the kernel relink archive.
Kernel completion, installer and release set refresh, and exact-artifact
installation/runtime/device validation remain pending. Host free space was
394 GiB after the completed base build.

Prepared installer-driver-self-updates.img with native-world prerequisites for
61 installer utilities. Read-only FFS extraction verified the build script,
multicall configuration, program inventory and native-world marker. Prepared
ramdisk-driver-self-updates.img for a clean RAMDISK kernel rebuild, inserting
make clean before compilation in its private staged helper. All 178 payload
files passed byte-for-byte FFS readback. Neither preparation is a completed
installer/kernel validation; these inputs await the subsequent build stages.

EFI update preparation now accepts --native-tools and --output. Native mode
preserves the completed world's objcopy instead of installing the bootstrap
copy. Prepared efi-driver-self-updates.img in that mode; shell syntax and
byte-for-byte FFS readback of all staged files passed, with no bootstrap
objcopy payload. Native loader build/runtime validation remains pending.

Prepared release-stage-driver-self-updates.img with --native-tools and
--release-stage --release-kernel-config GENERIC.MP. All 318 payload files
passed byte-for-byte FFS readback; the entry script and release-stage helper
passed shell syntax checks. The preparation hash inventory is retained in
build/release-stage-driver-self-preparation.json. This stage will install
/release-dest, build and exercise a separate randomized kernel relink archive,
and check release file manifests before set creation. Execution and release
qualification remain pending; prepared media alone is not validation.

Native EFI mode now also selects /etc/world-mk.conf, matching the completed
world checkpoint (which has no /etc/kernel-mk.conf). Recreated and verified
all 68 EFI payload files and shell syntax. Started efi-driver-self from a
private copy of world-driver-self-result.img with two KVM CPUs and 4 GiB RAM,
alongside the independent kernel build; the host had 47 GiB available before
launch. Loader build, undefined-symbol audit and saved-checkpoint validation
remain pending.

### Refreshed native EFI loader built and exported (2026-12-07)

efi-driver-self exited zero after NATIVE_EFI_BUILD_OK, NATIVE_EFI_SYMBOLS_OK,
synced poweroff and a successful saved checkpoint. check-native-efi.py
--extract-only validated its LoongArch PE32+ EFI application header and exported
build/BOOTLOONGARCH64.driver-self.EFI, SHA256
efa4602a0ae5d4ad8648996134761d619db98b707d453c579c766baf6339f39d.
Boot validation of this exact loader with the refreshed kernel remains pending.

Started the clean RAMDISK build from efi-driver-self-result.img with four KVM
CPUs and 8 GiB RAM, using the previously verified private update payload.
The runner must validate RAMDISK symbols and synced shutdown before saving
ramdisk-driver-self-result.img. The independent GENERIC.MP build remains in
progress. Host free disk space after EFI export was 376 GiB.

Release staging now preserves timestamps for byte-identical config outputs,
matching the native kernel helper. Regenerating an unchanged Makefile no longer
forces every kernel object to rebuild after the clean qualification build.
A temporary shell fixture verified unchanged timestamps, changed contents and
timestamps, newly generated headers and removed headers. Refreshed the pending
release-stage-driver-self-updates.img and verified all 318 payload files again.
Native staging, distribution installation and randomized relink checks still
run; their outcome remains pending.

### Clean RAMDISK build passes (2026-12-07)

ramdisk-driver-self exited zero with the exact RAMDISK configuration marker,
embedded-root symbols, NATIVE_KERNEL_BUILD_OK and synced poweroff. Exported
build/bsd.ramdisk.driver-self (19,797,200 bytes), SHA256
178b35139558bb81ba66127d76ddf7649c47b7c503d1cc9417a17d32ad9073d8.
The export manifest is build/ramdisk-driver-self-export.json; the kernel still
requires installer-root assembly and boot validation.

Started installer-driver-self from ramdisk-driver-self-result.img with four
KVM CPUs and 8 GiB RAM, using native-world prerequisites for 61 utilities.
Prepared installer-assembly-driver-self-updates.img with the new RAMDISK
kernel and native tools; its shell syntax and payload readback passed.
Installer utility completion, assembly and exact-media tests remain pending.

### Refreshed native installer utilities pass (2026-12-07)

installer-driver-self exited zero and saved its checkpoint after native-world
library selection, generator checks, all selected utility objects, combined
executable linking, LoongArch architecture dispatch and shell checks passed.
The guest synced and powered down. Started installer-assembly-driver-self
from that checkpoint under four-CPU, 8-GiB KVM with the verified assembly
payload and new RAMDISK kernel. Embedded-root round-trip verification, installer
boot/media tests and refreshed release sets remain pending.

### Refreshed installer assembled and direct boot passed (2026-12-07)

installer-assembly-driver-self exited zero after chroot/device/data checks,
embedded-root extraction comparison and synced poweroff. Exported
build/bsd.installer.driver-self (19,797,200 bytes), SHA256
ea96b53695795fb71feb5d66cb7fe6e7b82053b7bf87ac877851cbb68b4c8c35.
installer-driver-self-direct-network passed direct KVM boot, installer menu,
LoongArch shell, root writes, DHCP and the 256-KiB HTTPS transfer checks, then
shut down cleanly.

Started installer-driver-self-miniroot to construct and read back GPT/FAT16/FFS1
media containing that exact installer and BOOTLOONGARCH64.driver-self.EFI.
Media completion/export, EFI installer checks, refreshed sets and actual
installation/upgrade acceptance remain pending.

### Refreshed EFI installer media checks pass (2026-12-07)

installer-driver-self-miniroot completed native GPT/FAT16/FFS1 construction,
filesystem checks, kernel/loader readback and synced poweroff. Exported the
64-MiB build/miniroot80.driver-self.img, SHA256
5a8c34ba09af59afeb9476e05b30483ba99bf1c8e211f250d1b3d7e058474be0;
its provenance manifest is build/installer-driver-self-miniroot-export.json.

installer-driver-self-efi-network passed EFI boot, menu/shell/root writes and
DHCP/download checks with the refreshed native loader and embedded installer.
installer-driver-self-disk subsequently exited zero after exercising the
installer disk/boot hooks on a disposable disk and saving
installer-driver-self-prepared-disk.img. These checks do not substitute for
fresh installation and upgrade of the refreshed release sets, still pending.

### Clean GENERIC.MP build and export pass (2026-12-07)

kernel-driver-self exited zero with the exact GENERIC.MP configuration marker,
NATIVE_KERNEL_BUILD_OK and synced poweroff. extract-generic-kernel.py exported
build/kernel-driver-self-export with 1,671 matching relink objects and a
SHA256 manifest. The native kernel SHA256 is
2ff4915241c0df7cf4a4c336c6e99a1c9144311656b8b75ba77b81a399aed870.

Started release-stage-driver-self on the saved kernel checkpoint under
four-CPU, 12-GiB KVM. Distribution installation, independent randomized relink
and file-inventory qualification remain pending. Also started
kernel-driver-self-efi-boot with the refreshed native loader and a compact
--strip-debug kernel copy, after verifying identical ELF identity, entry,
flags and every PT_LOAD address, size, alignment, flags and byte. The compact
copy and source hashes are in build/kernel-driver-self-device-kernel.json.
Boot completion and exact refreshed release acceptance remain pending.

The preliminary kernel-driver-self-efi-boot attempt stopped before QEMU: the
older gpt-newfs-result.img nested fixture has an ESP mcopy rejects as non-DOS
media. This is not a kernel boot result. The refreshed installer media already
passed EFI boot with the new loader. Started kernel-driver-self-direct with
the verified compact GENERIC.MP, four KVM CPUs and 8 GiB RAM against the small
userland fixture. Exact refreshed release EFI boot remains required.

### Refreshed GENERIC.MP direct and EFI boot pass (2026-12-07)

kernel-driver-self-direct exited zero after four-CPU KVM userland checks and
synced poweroff. build-efi-gpt-image.py now accepts --media-template, allowing
the newly installer-prepared GPT disk to replace the obsolete nested fixture.
The preserved ESP was compared byte-for-byte with the installer-prepared source.
An initial normal-boot run reached userland and completed its checks, but the
single-user harness expectation rejected the result; it is not counted as a
pass. Rebuilt the fixture with --multiuser-crypto and ran the matching checker.

kernel-driver-self-efi-multiuser exited zero with four KVM CPUs and 8 GiB RAM:
new native loader, FFS2 kernel loading, firmware entropy, automatic root, root
filesystem audit, static/shared userland checks and synced poweroff. The
source-equivalent compact kernel is used as recorded above. Release staging
and acceptance of the exact refreshed installed sets remain pending.

### Rebuilt kernel device checks started (2026-12-07)

While release staging continues, started kernel-driver-self-devices under
four-CPU KVM with irqchip off: three Ethernet models with IPv4/IPv6, and
virtio block/SCSI, AHCI, NVMe, xHCI/EHCI/OHCI/UHCI storage audit/write/reboot/read.
Built kernel-driver-self-device-media.img from the previously qualified device
media layout, replacing its kernel and loader with the rebuilt versions and
retaining the test-only single-user launcher. Readback verified all three
payloads byte-for-byte; hashes are in kernel-driver-self-device-media.json.
These checks exercise the newly compiled kernel while final-set acceptance
remains pending; their completion is not yet established.

### Rebuilt kernel device suite passes (2026-12-07)

kernel-driver-self-devices exited zero. Verified all six IPv4/IPv6 cases for
virtio, e1000e and rtl8139 plus all 24 filesystem audit/write/reboot-read phases
for virtio block, virtio SCSI, AHCI, NVMe, xHCI, EHCI, OHCI and UHCI. Each guest
completed synced poweroff. This validates the exported rebuilt GENERIC.MP
kernel with its new native loader in four-CPU KVM; physical hardware remains
unvalidated. Release staging and final installed-set acceptance remain pending.


### Refreshed release staging completed; set generation launched

release-stage-driver-self exited zero with RELEASE_DISTRIBUTION_OK,
RELEASE_KERNEL_RELINK_OK, RELEASE_STAGE_OK, synced shutdown and runner PASS.
The staged distribution passed its complete file-manifest audit. Exported
/bsd.release and /kernel-release.tgz together from the saved stage disk;
the kernel is a LoongArch ELF executable and the archive contains 1671
GENERIC.MP object files plus Makefile, ld.script and makegap.sh.

Matching exports in build/release-stage-driver-self-kernel-export:
- bsd SHA256: ba87f855c0c8ca03280c5eb12cdf7e37d855e3c7f7958049b19af820b5116665
- kernel.tgz SHA256: e236df0dd09cb52f2e91287ac96e983556629aca9d83f70b6fdab5b25b5d7062

Prepared release-sets-driver-self-updates.img with these matching artifacts
and BOOTLOONGARCH64.driver-self.EFI. Launched release-sets-driver-self from
the saved staging checkpoint, with payload readback verification preceding
the runner, four CPUs, 12 GiB RAM and KVM. Its result remains pending; do not
promote these sets until archive checks and fresh installation/upgrade tests
pass. The existing published local development tree remains unchanged.
Host available space was 335 GiB, with no leftover QEMU before this run.

Per the user's monitoring preference, allow routine builds to run without
continuous polling; check at meaningful milestones or on request.


### Refreshed candidate installation inputs prepared

Prepared build/release-driver-self-candidate/8.0/loongarch64 with the four
previously accepted Xenocara archives. Each copied archive matches the
canonical release SHA256 manifest. These are retained builds, not rebuilt
Xenocara; compatibility with the refreshed base still requires installed
Xorg, graphics, input and audio tests. Reverified the new installer kernel
and miniroot hashes against their successful export records. Input hashes
are recorded in build/release-driver-self-candidate-inputs.json.

After release-sets-driver-self finishes successfully, extract its six
artifacts into this candidate directory with tools/extract-release-sets.py.
Run tools/check-release-install.py with --with-xenocara, --release
build/release-driver-self-candidate, --media build/miniroot80.driver-self.img,
--disk build/release-driver-self-fresh-installed.img and --log-prefix
release-driver-self-fresh. Use a separate target for the upgrade test from
build/release-integrated-fresh-installed.img to exercise migration from the
previous development release, retaining the source disk unchanged.
Then run installed-system checks against the refreshed fresh and upgraded
disks. Include native compilation, kernel relinking, network services,
Xorg rendering/input, audio, and the device/runtime suites before promotion.
Do not infer acceptance of the new combination from older test results.
Add installer artifacts and the complete candidate checksum manifest only
with the corresponding successful installation evidence. No routine build
polling was needed for this preparation.


### Event-driven archive-to-install continuation queued

Queued build/release-driver-self-followup.py as a one-shot continuation.
It waits on the live set-generation process with Linux pidfd/select, without
polling compilation. Only an exact runner PASS permits archive extraction;
the existing extractor verifies successful guest shutdown, archive completion
and all six artifact checksums. Retained Xenocara and installer hashes are
rechecked before launching the fresh installation with --with-xenocara and
KVM. The fresh target is build/release-driver-self-fresh-installed.img.
Follow-up output is build/release-driver-self-followup.log; installation
runner output is build/release-driver-self-fresh-runner.log. Any failure
stops the chain. No upgrade, acceptance claim or promotion is automatic.
The one-shot process and its generated artifacts are intentionally untracked.


### Sequential installed acceptance queued

Queued build/release-driver-self-acceptance.py behind the one-shot fresh
installation sequence using pidfd/select, without periodic build polling.
It requires the predecessor's final success line and runs, in order:
release-driver-self-fresh-runtime, release-driver-self-upgrade and
release-driver-self-upgraded-runtime. Both runtime checks require four-CPU
KVM, 8 GiB RAM, irqchip off, native compilation, PF/CARP/traffic, all three
NFS protocol checks and kernel-symbol verification. The upgrade copies the
older accepted release-integrated-fresh-installed.img into the separate
release-driver-self-upgraded.img and installs the candidate base and X sets.
Each runner must exit zero before the next starts. Output is recorded in
build/release-driver-self-acceptance.log and per-test runner logs. This is
queued work, not successful acceptance evidence. Desktop/audio, SMP, paging,
debugger and final-device checks still need completion before promotion.


### Desktop and runtime acceptance queued

Prepared current Xorg/GLX/input, compiler-runtime/audio, 20-round SMP and
bounded paging payloads; generated shell scripts pass syntax checks and
build/release-driver-self-runtime-inputs.json pins every input checksum.
Queued release-driver-self-runtime-sequence.py behind successful installed
acceptance, again with an event-driven pidfd wait. It verifies the payload
hashes before running Xorg/input, runtime/audio, host WAV validation (ten
cycles), SMP and paging sequentially under KVM. The fresh installed disk is
used for the first three guest checks, and the upgraded disk for 3-GiB paging.
No disk is shared by simultaneous guest runs. Any failure stops the sequence.
Output is build/release-driver-self-runtime-sequence.log with individual
release-driver-self-{xorg,runtime,smp,swap} runner logs. These are queued tests,
not completed results. Final device/debugger qualification and promotion are
still outside this sequence.


### Final staged kernel device qualification prepared

Created build/bsd.release-driver-self-device-test from the staged randomized
bsd (SHA256 ba87f855c0c8ca03280c5eb12cdf7e37d855e3c7f7958049b19af820b5116665).
Verified identical ELF identity, type, machine, version, entry, flags and every
PT_LOAD address, size, alignment, flags and byte after stripping debug data.
The compact kernel is 18,920,008 bytes, SHA256
d7bbc3486de540878e48863a66e4f0ba9ffdad3305ffd12a81025bbafb9e8a9a;
evidence is build/release-driver-self-device-kernel.json.
Queued the final virtio/e1000e/rtl8139 IPv4/IPv6 and eight-controller storage
matrix under four-CPU KVM. The one-shot launcher waits for media preparation
without polling, then requires byte-for-byte FAT readback of the kernel,
refreshed loader and test-only single-user launcher before starting QEMU.
Evidence paths: build/release-driver-self-device-sequence.log,
build/release-driver-self-device-media.json and
build/release-driver-self-devices-runner.log. Results are pending.
Host available space was 316 GiB and available RAM 50 GiB before launch.


### Refreshed archive generation and export passed

release-sets-driver-self completed all four strict archive inventories,
RELEASE_SETS_OK, synced poweroff and runner PASS. The queued continuation
exported and checksum-verified bsd, EFI, base80, comp80, game80 and man80 into
build/release-driver-self-candidate/8.0/loongarch64 and started the fresh KVM
installation. The candidate retains the four previously audited Xenocara
archives; all ten candidate SHA256 entries were independently rechecked.
Streaming inspection of base80.tgz verified that its embedded kernel.tgz
matches the staged relink export and its EFI loader matches the native loader.
The standalone bsd and loader also match those exact exports. Audit record:
build/release-driver-self-candidate-audit.json. No candidate promotion occurred.

The final staged-kernel device medium passed byte-for-byte FAT readback of
all three payloads and its KVM device matrix started. Fresh installation,
queued installed acceptance and final device results remain pending.


### Exact installed-kernel debugger acceptance queued

Queued build/release-driver-self-debugger-sequence.py behind successful
completion of the runtime/audio/SMP/paging sequence, using pidfd/select.
It extracts the then-inactive fresh installation's actual relinked /bsd with
GPT/disklabel checks and LoongArch ELF verification, preserving exact symbols
as build/bsd.release-driver-self-efi-ddb. The existing debugger harness then
uses its own private disk copy, the refreshed EFI loader, four KVM CPUs and
boot-configuration checks. It must exit zero before success is recorded.
Logs: build/release-driver-self-debugger-sequence.log and
build/release-driver-self-efi-ddb-runner.log. This test is queued, not passed;
no release promotion is performed by any queued sequence.


### Refreshed release source authentication rechecked

Ran fetch-source.py --component all --verify-only successfully: the cached
SHA256.sig validates against the pinned OpenBSD 8.0 release key and all three
archives match its authenticated manifest. No downloads or extraction occurred.
Archive SHA256 values:
- src.tar.gz: 9984c74ff875b5ff041e4676a7f3e4e1ead2cc47a284d705eb9f37cbec4fe795
- sys.tar.gz: 964b1aed7839b86f4e010a0fdd03dcd409e6f569e69fe85f95e5fceb740c2aaf
- xenocara.tar.gz: 755a5df31871b07681599307c48582a04b8ff12d0f33bd6713227d995d0252c4

check-upstream-baseline.py also passed for all 64 overlaid upstream files.
No files under build/, downloads/ or upstream/ are tracked by git. This
confirms the pinned source inputs and overlay baseline, not runtime acceptance
or the availability of any later upstream release.


### Refreshed fresh installation passed; candidate media included

release-driver-self-fresh completed the normal installer under KVM with all
nine requested kernel/base/X payloads reaching 100% extraction, successful
randomized kernel relinking, CONGRATULATIONS, RELEASE_INSTALL_OK and synced
poweroff. The host runner reports successful normal installation into
build/release-driver-self-fresh-installed.img. The queued fresh-runtime check
has started; upgrade and remaining runtime/device checks are not yet accepted.

Added the exact tested bsd.rd and miniroot80.img to
build/release-driver-self-candidate/8.0/loongarch64 after rechecking their
recorded hashes and copied bytes. All twelve artifact checksums pass; SHA256
was replaced atomically. Evidence and the installation-log digest are in
build/release-driver-self-complete-candidate.json. This directory is a complete
candidate layout, not a promoted or fully accepted release. The canonical
build/release/8.0/loongarch64 checkpoint remains unchanged.


### Latest release and published key reverified (2026-12-07)

The official https://www.openbsd.org/ homepage still identifies OpenBSD 8.0,
released October 20, 2026, as the current release. The release page
https://www.openbsd.org/80.html publishes the base key
RWSMSt0erHTctUxq2JDAgQRo64ztikp8JvQeiSPte3NZ0Geou0TkTEiE,
which matches tools/fetch-source.py. Together with the cached signed-manifest
and archive verification above, this confirms that the refreshed candidate
uses the latest published release and its official source authentication key.
A later upstream release still requires a new verification and porting cycle.


### Refreshed fresh installed runtime passed

release-driver-self-fresh-runtime exited successfully through the queued
acceptance runner. Verified complete console lines for native compilation,
PF/CARP and filtered traffic, NFSv2/UDP, NFSv3/UDP, NFSv3/TCP, kernel symbols,
INSTALLED_RELEASE_OK and synced poweroff. The run used EFI disk boot with
four KVM CPUs, 8 GiB RAM and irqchip off. Evidence:
build/release-driver-self-fresh-runtime-{test,runner}.log and the independent
marker/log-digest record build/release-driver-self-fresh-runtime-audit.json.
The acceptance chain advanced to release-driver-self-upgrade on a private
copy of the previous accepted installed disk. Upgrade, desktop/audio,
SMP/paging, debugger and final device completion remain pending.


### Refreshed upgrade installation passed

release-driver-self-upgrade completed normal same-version upgrade from a
private copy of release-integrated-fresh-installed.img. Independently verified
all nine kernel/base/X payloads reached 100% extraction, successful kernel
relinking, CONGRATULATIONS, RELEASE_UPGRADE_OK, synced poweroff and host runner
success. The source installed disk is preserved; the new target is
build/release-driver-self-upgraded.img. The marker and log-digest audit is
build/release-driver-self-upgrade-audit.json. The acceptance chain has started
release-driver-self-upgraded-runtime; its outcome and subsequent desktop,
audio, SMP, paging, debugger and complete device acceptance remain pending.
Host available disk space is 316 GiB. No promotion has occurred.


### Completed input-image cleanup

Removed release-stage-driver-self-updates.img and
release-sets-driver-self-updates.img after confirming both stage runner PASS
records, retained saved result disks, and no accessible open file handles.
These are reproducible, completed-stage input images, not release artifacts.
Reclaimed 593,502,208 allocated bytes; retained generation directories,
preparation/audit records, successful logs and recovery result disks.
Cleanup record: build/release-driver-self-input-cleanup.json. Active guest
images, candidate artifacts and queued test inputs were not removed.


### Refreshed upgraded runtime and final device suite passed

The installed acceptance sequence exited zero: fresh runtime, normal upgrade
and upgraded runtime all passed. Independently checked complete markers for
native compilation, PF/CARP/traffic, all three NFS protocol cases, symbols and
synced shutdown on the upgraded installation. Evidence:
build/release-driver-self-upgraded-runtime-audit.json. The queued Xorg/input
check has started; desktop/audio, SMP, paging and debugger remain pending.

The final staged-kernel device sequence also exited successfully. Independently
verified 31 fixture results: crypto, six IPv4/IPv6 NIC cases and 24 storage
phases across eight controllers. All six network transfers have host payload
verification; every guest log records synced shutdown without panic or
splassert. One host PASS is concatenated to an unterminated firmware console
fragment, so anchored whole-line counting alone undercounted it; the exact
runner marker and separate guest log confirm that case passed. Audit record:
build/release-driver-self-devices-audit.json. This qualifies the load-equivalent
compact copy of the staged release kernel for these virtual devices, not
physical hardware or arbitrary configurations. No promotion has occurred.


### Refreshed installed desktop and input passed

release-driver-self-xorg exited zero on the fresh installation. Verified
USB_INPUT_OK, GLX_DRAW_OK, X11_INPUT_OK, X11_DRAW_OK and XORG_FRAME_OK as
complete console lines, plus installed extra-check success and synced shutdown.
The check compared all 1280x800 X11 pixels and acknowledged host scanout;
keyboard press/release, pointer movement and button press/release passed.
PNG captures are release-driver-self-xorg-{kernel,display}.png, with hashes
and log evidence in build/release-driver-self-xorg-audit.json.
This validates retained Xenocara with the refreshed base using QEMU framebuffer
and software GLX; it does not establish physical accelerated AMD graphics.
The sequence advanced to release-driver-self-runtime for compiler-runtime and
ten-cycle audio acceptance. SMP, paging and debugger checks remain queued.


### Remaining QEMU platform devices under final-kernel test

Reviewing the final device matrix found that it covered Ethernet/storage but
omitted the existing balloon, RTC and VirtIO RNG fixtures. Started
release-driver-self-platform-sequence.py to exercise these sequentially with
the exact verified final staged-kernel EFI medium, four KVM CPUs and 512 MiB
RAM. The balloon fixture verifies page return and surviving data while QMP
changes the memory target; RTC checks leap-day boot time and clock writes;
VirtIO RNG checks repeated guest completions through QEMU trace evidence.
Each runner must exit zero before the next starts. Log prefixes are
release-driver-self-{balloon,rtc,rng}; sequence output is
build/release-driver-self-platform-sequence.log. Results remain pending.
These use dedicated fixtures, separate from the active installed runtime disk.


### Runtime/audio passed; RNG fixture interval corrected

release-driver-self-runtime passed and the host WAV validator accepted all
ten two-second audio signals (479 Hz, stereo correlation -1.000000), using
its existing unfinalized-header mode. The sequence advanced to SMP stress.
Final-kernel balloon and RTC fixtures also passed. Their separate RNG run
failed the repeated-completion assertion after a clean guest shutdown; retain
release-driver-self-rng logs as a failed test, not a driver pass.

The cause is a fixture/configuration mismatch: BRINGUP sets viornd flags
0x0100 (30-second interval), but GENERIC uses the unchanged upstream default
15 * (1 << 5) = 480 seconds. The old 32-second test observes only one request.
Added --entropy-wait-seconds to check-user.py, retaining the 32-second default,
with bounded argument validation and a corresponding host deadline. Repeated
request/completion assertions remain unchanged. Syntax and invalid-argument
checks passed. Started release-driver-self-rng-default-interval with 490
seconds against the same final EFI kernel; its result remains pending.
No shared driver or release kernel changes were made for this fixture fix.


### Refreshed SMP stress passed and runtime evidence audited

release-driver-self-smp exited successfully and the sequence started paging
acceptance on the upgraded disk. Independently verified all twenty numbered
SMP_STRESS_ROUND_OK lines, INSTALLED_SMP_STRESS_OK for four CPUs and synced
poweroff. Also independently checked the completed compiler-runtime marker,
all ten numbered audio cycles, INTEGRATED_RUNTIME_AUDIO_OK, ten host WAV
validation results and balloon/RTC success markers. None of these guest logs
contains panic or splassert. Log hashes and per-check evidence are recorded in
build/release-driver-self-runtime-smp-platform-audit.json. Paging, exact-symbol
EFI debugger and the default-interval RNG rerun remain pending.


### Default-interval VirtIO RNG acceptance passed

release-driver-self-rng-default-interval exited zero after the 490-second
observation with the unchanged final GENERIC.MP kernel. The QEMU trace contains
two 16-byte guest requests and two 16-byte completions for the single RNG,
confirming rearming across the upstream 480-second interval. Guest completion,
synced shutdown and runner PASS were independently checked. Evidence:
build/release-driver-self-rng-default-interval-audit.json and matching
runner/test/trace logs. This validates the harness timing fix without reducing
the repeated-completion requirement or changing the driver. The earlier
32-second failure remains documented. Paging and exact installed-kernel EFI
debugger acceptance remain pending before final review and promotion.


### Debugger acceptance started independently of paging

After SMP completed, verified that no active QEMU command references the fresh
installed disk. Paging uses the separate upgraded disk. Stopped only the idle
debugger-sequence Python waiter and started the same debugger acceptance now,
using the harness's private copy, rather than unnecessarily waiting for paging.
The stopped waiter is superseded scheduling, not a failed guest test.
Extracted the actual inactive fresh /bsd, SHA256
f1d556c30d30918064516fd400b30aab67a02cce9a837a5b4e73d98feee2ac9b,
for exact symbols; GPT and disklabel checks passed. The active test remains
release-driver-self-efi-ddb with four KVM CPUs, refreshed EFI loader and
boot-configuration checks. Consult its runner/test logs, not the superseded
queue log. Debugger and paging results remain pending.


### Refreshed exact-symbol EFI debugger acceptance passed

release-driver-self-efi-ddb exited zero on its private disk copy with the
fresh installation's exact relinked kernel symbols. The harness validated EFI
symbol handoff, boot configuration, early/triggered C traces, breakpoint,
single-step/return, invalid-memory recovery and three four-CPU resumes, followed
by native work and synced poweroff. Independently verified the three numbered
resume markers, DDB_NATIVE_OK, DDB_GUEST_OK, shutdown and host PASS. Evidence:
build/release-driver-self-efi-ddb-audit.json and matching test/runner logs.
Paging has completed its first data-verification pass with 1,341,583,360 swap
bytes; its second pass, swap removal and clean shutdown remain pending.
This is bounded debugger acceptance, not a claim of exhaustive DDB parity.

### Refreshed paging acceptance and release promotion completed (2026-12-07)

release-driver-self-swap completed both data-verification passes after allocating
3,623,878,656 bytes on a 3 GiB guest. Peak measured swap was 1,341,714,432 bytes.
The shell payload requires successful private swap removal before its success
marker; encrypted swap remained enabled. Extra-check success, synced shutdown
and the parent sequence's successful subprocess completion were independently
verified. Evidence: build/release-driver-self-swap-audit.json and its hashed
payload, test, runner and sequence logs. No QEMU remains active.

Rechecked all previously recorded build/audit hashes, then promoted the twelve
accepted artifacts with tools/promote-release.py. The canonical directory is
build/release/8.0/loongarch64/; the previous checkpoint is preserved at
build/release-before-driver-self/8.0/loongarch64/. Independently reverified both
manifests after promotion and matched the new manifest to the fresh-install
candidate evidence. Records: build/release-driver-self-promotion.json and
build/release-driver-self-acceptance-review.json. The compiler/base refresh is
now present in the canonical sets. Xenocara sets retain their accepted build
and passed desktop/input/software-rendering checks with the refreshed system.

Source archive authentication was repeated without downloading or extracting;
all three official 8.0 archives verified. The upstream baseline check reports
64 matching overlay inputs. README, release evidence and driver coverage now
identify this release instead of the older checkpoint. No generated artifacts
are tracked. Physical devices, public signing/hosting, packages and future
version migration remain outside the completed local acceptance. The stated
architecture and qualification limitations remain; this milestone does not
assert universal device support or exhaustive platform parity.

### Completion audit of the defined QEMU port

On 2026-12-07 the official OpenBSD homepage and 8.0 release page still identify
8.0 (2026-10-20) as the latest release. The release key displayed there matches
the key used for the archive authentication recorded above.

The final audit checked 31 build/audit/log evidence files by digest, native
build success markers, installed runtime and shutdown markers, desktop capture
hashes and the complete network attachment inventory. The inventory was
regenerated from pristine upstream declarations: 189 attachments, 134 configured,
55 reasoned exclusions, no unexplained PCI/USB omissions. Master has no tracked
build, download or upstream artifacts. The canonical release and preserved
backup manifests were verified after promotion. Local audit output is
build/release-driver-self-completion-audit.json.

The native kernel, base userland, toolchain, bootloader, installer, base/X sets
and documented KVM QEMU virt device acceptance now meet the local port goal.
The current release evidence table maps each deliverable to its test/build
results. This conclusion covers the defined machine and acceptance tests;
it does not turn compile-only drivers into hardware-validated drivers.
Physical hardware, accelerated physical graphics, future-version migration,
packages and public distribution remain separately identified work. Coherent
DMA/PCH topology constraints, previous-boot message-buffer persistence and the
other documented limits remain visible in release-8.0.md.

### Physical-machine boot failure and diagnostic correction

USB boot on the development host and an EA Excelsior LoongArch laptop reaches
EFI symbol loading, then powers off. The current loader requires the QEMU FDT
at physical 0x100000 after this point and its failure handler explicitly called
EfiResetShutdown. This is a source-supported likely explanation; the final
physical-console failure text has not been captured. The GPT warning can occur
while scanning other disks and is not evidence that USB set contents are bad.

Changed the normal loader failure handler to retain the error and wait for a
key before returning to firmware, rather than powering off. Cross-build/link
and PE checks passed. The KVM invalid-ELF regression proves that the failure
message remains visible and QEMU stays alive; the four-CPU positive EFI test
passed kernel handoff, entropy, static/shared crypto and synced shutdown
(efi-visible-error-single). Its initial run omitted the test-only single-user
launcher and failed the harness's bootargs assertion despite completing guest
crypto; the corrected launcher run passed. Attempts to replace the firmware
FDT using generic QEMU loader/-dtb options did not change the observed tree;
those experiments do not establish a missing-FDT reproduction.

This diagnostic loader is not yet promoted into release artifacts. The USB is
absent and has not been updated. Physical support is missing, not just untested:
the kernel still needs ACPI-backed CPU/interrupt/PCI attachment and early
console handling. The host is a Loongson XB612B0_v1.1 with Loongson firmware
V5.0.0428-stable202602. Read-only APIC, MCFG, FACP and DSDT snapshots are retained
under build/physical-host-firmware; all table lengths/checksums verified.
The MADT contains 24 core-PIC records and LIO/EIO/MSI/bridge/LPC controllers;
MCFG declares segment zero, buses 0..255. No physical-boot success is claimed.

### ACPI platform inventory started from the physical host

Added tools/inspect-loongarch-acpi.py to decode read-only APIC/MCFG snapshots,
with table signature/length/checksum checks, bounded subtable walks, duplicate
CPU rejection and ECAM range validation. Unknown MADT entries and extensions
remain visible. tools/check-loongarch-acpi-inventory.py passed known-record,
unknown-record, truncated/zero-length record, duplicate CPU, invalid checksum,
overlap and ECAM arithmetic checks. This is an inventory tool, not kernel
attachment code or hardware validation.

The captured XB612B0_v1.1 firmware declares 24 enabled core IDs:
0..3, 6..13, 16..19, 22..23, 26..31. Its LIO PIC is at 0x1fe01400;
EIO cascade is 3, node 0, node map 0xff. MSI doorbell is 0x2ff00000,
with vectors 64..255. Bridge PIC is at 0xe0010000000 with GSI base 64;
LPC is at 0x10002000, cascade 19. MCFG segment 0 covers buses 0..255 at
0xefe00000000. These values come from checksummed tables, not an assumption
that this host has the QEMU wiring. The laptop's tables have not been captured.
Local evidence: build/physical-host-firmware/inventory.json.

The next kernel integration must use the existing MI ACPI/AML framework for
namespace devices, PCI _CRS/_PRT resources and event handling. MADT supplies
core IDs and LoongArch interrupt-controller topology; MCFG alone is not a PCI
resource or interrupt-routing description. Early boot must stop requiring the
QEMU FDT and fixed QEMU UART, retain EFI memory discovery and use a supported
physical console path. The loader already hands off the ACPI RSDP, but the
kernel currently only stores it. The physical support work is still incomplete;
no replacement USB or physical-bootable release has been produced.

### Kernel ACPI topology decoder implemented and checked

Added the allocation-free acpi_boot.c decoder and machine/acpi_boot.h data
structures for LoongArch MADT core/controller records and MCFG ECAM entries.
The decoder validates signature, table length/checksum, record bounds/version,
CPU uniqueness, output capacity, MSI range arithmetic and ECAM bus overlaps.
It preserves disabled-core flags and unknown-record counts. Controller addresses,
node/cascade information, GSI bases, MSI ranges and PCI segments come from the
input tables; no XB612B0 or QEMU platform values are compiled into the decoder.
Consumers must reject unsupported controller arrangements rather than treating
successful parsing as permission to program any hardware.

The actual C source passed tools/check-acpi-boot.py using both synthetic layouts
unrelated to this host and the captured host APIC/MCFG. All 24 CPU records, five
controller records and the ECAM allocation matched the independent inventory.
Malformed/truncated tables, duplicate CPU IDs, unsupported revisions, capacity
limits, checksum errors and range-overflow cases were checked. A LoongArch
kernel-target object compiled with the existing freestanding warning policy;
its only undefined references are memcmp/memset. The initial stricter ad hoc
command exposed upstream sys/time.h sign-compare warnings; the repeat used the
port's existing -Wno-sign-compare setting without changing upstream headers.

This decoder is not yet selected in files.loongarch64 or called during boot.
Next is bounded RSDP/XSDT discovery using the EFI memory map, then wiring the
parsed topology into early CPU/interrupt setup and the existing MI ACPI/AML
framework. The tested QEMU release and external USB remain unchanged.

### Bounded early ACPI root discovery

Added acpi_find.c with RSDP legacy/extended checksums, XSDT/RSDT selection,
bounded entry counts and table sizes, duplicate required-table rejection and
physical-address overflow checks. Mapping is supplied by the caller; the EFI
range helper admits only complete ranges covered by retained ACPI reclaim/NVS
memory, including adjacent descriptors in arbitrary order. It rejects ordinary
reusable RAM. Unknown tables remain for MI ACPI rather than being decoded here.

The actual C source passed tools/check-acpi-boot.py with synthetic noncontiguous
physical addresses, an XSDT above 4 GiB, legacy RSDT, truncated mappings, invalid
checksums, missing/duplicate tables, overflowing pointers and EFI descriptor
boundary cases. The prior actual-host MADT/MCFG comparison also passed. Both
sources compile for the LoongArch freestanding kernel target. This is a tested
discovery building block; platform attachment and the hardware-test installer
remain in progress, and the canonical release is unchanged.

### EFI framebuffer handoff and early ACPI memory integration

The version-5 EFI handoff now carries the firmware's current linear GOP mode
with shared loader/kernel validation for address/size arithmetic, stride,
dimensions and nonoverlapping 8-bit RGB channels. The kernel still accepts
version 3 and 4 handoffs. New efifb rasops/wsdisplay glue is selected in GENERIC
and RAMDISK, with USB keyboard console selection when the framebuffer console
is used. EFI bootinfo is read before console initialization; an ACPI-only
handoff no longer probes the fixed QEMU UART. The loader still requires the
QEMU FDT until physical platform attachment is ready, so this console path is
not yet enabled in a released image or visually validated.

Early EFI memory initialization can now discover ACPI tables from retained
reclaim/NVS ranges when FDT is absent. It decodes MADT/MCFG before giving memory
to UVM and records firmware topology for subsequent platform attachment.

Validation: tools/check-efi-framebuffer.py passed shared bounds/mask tests and
v3/v4/v5 structure offsets; the cross EFI loader built; RAMDISK compiled 408
objects and linked with only linker-script symbols unresolved before the final
link. A local embedded-root test image booted with the new loader in KVM,
passed the release shell and RAMDISK write/read checks, and powered down cleanly
(build/acpi-console-ramdisk-runner.log). This is the preserved QEMU serial path,
not a claim that GOP or physical ACPI attachment has passed runtime testing.
Canonical release files and the absent USB remain unchanged.

### ACPI platform runtime reaches shell and clean shutdown (2026-12-08)

EFI now selects ACPI when firmware supplies an RSDP, without reading QEMU's
fixed FDT address on that path. The kernel uses validated MADT/MCFG topology,
MI ACPI/AML enumeration, firmware PCI resources and interrupt routing. The
serial fallback uses SPCR and preserves the firmware UART divisor; GOP remains
the preferred console. No host-specific physical addresses were added.

The interrupt implementation supports one version-one BIO/EIO/MSI domain,
node zero, with fixed delivery to a boot CPU whose hardware ID is below four.
The BIO hardware identification register supplies the wired-input count.
Undersized firmware BIO aperture metadata is diagnosed before checking that
register and using the documented version-one register aperture. MSI ranges
and doorbells come from MADT. Loongson's OEM-marked MCFG windows use the CFG1
address layout; ordinary MCFG windows use ECAM. PCI roots keep separate routing
and resource state even when they share a configuration window. Duplicate MSI
entries and mixed MSI/MSI-X ownership of one function are rejected.

The first KVM ACPI boot reached a shell but exposed an upstream HW-reduced
sleep-register access bug: the GAS access-size enumeration was used as a byte
count, making zero mean a zero-length mapping. The overlay now accesses these
8-bit registers with one-byte transfers, as specified in ACPI section 4.8.3.7:
https://uefi.org/specs/ACPI/6.5/04_ACPI_Hardware_Specification.html
The AML I2C execution helper is also linked when ACPI is configured without an
I2C controller. Suspend/resume is not implemented and lid-triggered sleep is
disabled.

Validation:
- Actual C ACPI discovery/topology and shared framebuffer validation tests pass.
- A clean cross build compiled 419 RAMDISK objects and linked a bootable kernel.
- `build/acpi-clean-ramdisk-runner.log` records PASS after EFI ACPI discovery,
  SPCR console, PCI enumeration, virtio MSI-X storage, shell execution,
  writable embedded root, synchronization and guest-originated poweroff.
- A separate KVM GOP/ramfb boot attached xHCI and a USB keyboard to wsdisplay.
  QMP key input ran `uname -sm`; visual inspection of
  `build/acpi-gop-uname.png` confirmed `OpenBSD loongarch64`. The guest was
  subsequently shut down through that keyboard. This used the earlier
  integration kernel, before the clean build and PCI ownership safeguards.

These are virtual-hardware results, not physical validation. Remaining work
includes full GENERIC.MP compilation, exact installer assembly and media tests,
physical PCI/interrupt review, and hardware boot trials. Native GENERIC.MP and
installer assembly have been launched under KVM using separate private disks;
their results have not yet been accepted. The installer assembly uses the
clean cross-built RAMDISK and existing qualified native installer utilities.
The published local release directory is unchanged and remains the earlier
QEMU-qualified release. There is not yet a replacement hardware-test USB image.

Known limits include no Loongson DTU/IOMMU programming, no LIO/LPC interrupt
controller attachment, and no physical GPU validation. Nonzero interrupt-link
source indices/alternate link polarities need further handling before claiming
general ACPI PCI routing coverage. No physical machine is claimed supported
merely because its firmware tables decode successfully.

### Physical PM widths and ACPI graphics integration follow-up

The first native GENERIC.MP attempt stopped at duplicate AMD/Radeon ACPI
symbols. LoongArch's machine/param.h did not advertise __HAVE_ACPI, so the DRM
compatibility headers selected stubs despite config selecting the real ACPI
objects. Added the architecture capability declaration; both affected objects
then compiled. A clean full cross GENERIC.MP build also linked successfully.
That cross kernel predates the subsequent PCI routing-handle change and is
not a release candidate. A clean native GENERIC.MP rebuild using the reviewed
sources is now queued/running from the saved failed-build checkpoint.

The initial full installer assembly passed its native filesystem/device/chroot
checks and clean shutdown; its embedded filesystem is reusable with the next
RAMDISK kernel. It still needs the latest kernel fixes and exact-media testing.

Additional fixes from physical-platform review:
- Extended PM register GAS access-size zero now selects the natural register
  width, instead of incorrectly forcing byte accesses. The nonzero enumeration
  is decoded correctly; GPE registers remain byte-accessed. Failed PM mappings
  are not published. No physical register was accessed by these host tests.
- PCI configuration reads/writes share a tested ECAM/CFG1 address translator.
- ACPI PCI interrupt-link routing honors the SourceIndex descriptor and carries
  trigger/polarity flags to interrupt establishment. Missing/disabled links and
  ambiguous current interrupt assignments fail explicitly.

`tools/check-acpi-pm.py --fadt build/physical-host-firmware/FACP` compiles and
runs the actual PM mapping function against mocked bus mappings, including the
captured extended-only FADT, encoded widths, legacy blocks and mapping failure.
`tools/check-acpi-pci.py` compiles the actual address and interrupt-resource
decoders and checks bus/register boundaries, both layouts, source indices,
polarity/trigger modes and invalid interrupt assignments. Both pass. Register
semantics reference: https://uefi.org/specs/ACPI/6.6/05_ACPI_Software_Programming_Model.html

Physical boot, final image assembly and exact-artifact runtime checks remain
pending. The canonical release is unchanged.

### Complete ACPI installer and disk preparation pass in KVM

Embedded the verified native installer filesystem into the clean reviewed
RAMDISK kernel and verified it by extraction and byte comparison. The initial
FAT-only test reached the installer, passed shell/root-write checks and shut
down, but its runner correctly rejected it because that runner also requires
FFS kernel loading. It is not recorded as a runner pass.

Built a proper 64-MiB GPT/FAT16/FFS1 miniroot with native guest tools and ran
`check-installer-boot.py --prepare-disk` on that exact image under KVM. Both
INSTALLER_DISK_OK and INSTALLER_BOOT_OK passed: ACPI boot, FFS kernel loading,
installer menu/shell, root writes, GPT/ESP target preparation, FFS2 creation,
bootloader installation and hash comparison, fsck, persistence readback and
clean shutdown. Evidence: build/installer-acpi-reviewed-ffs-runner.log and its
-test.log. Artifact hashes: build/installer-acpi-reviewed-manifest.json.

The test image is build/miniroot80.acpi-cross.img; it is an intermediate
cross-built installer, not yet the requested all-sets physical-test deliverable.
The clean native GENERIC.MP rebuild and native EFI build remain active under
KVM. Final matching set generation, combined USB image, exact installed-kernel
checks and physical boot validation remain pending. No physical USB was written.

### Native EFI and repeatable all-sets USB packaging qualified

The native EFI build completed and exported
build/BOOTLOONGARCH64.acpi-native.EFI, SHA256
31f09f533bda7ac78592aaca735a42d1a133ea9dc8310a0221acb8f32b8aa860.
It passed the complete installer/disk-preparation test with the reviewed
RAMDISK in build/miniroot80.acpi-native-loader.img. The native loader also
passed the invalid-ELF diagnostic test: the error stayed visible and QEMU did
not power off. Evidence: installer-acpi-native-loader-runner.log and
efi-acpi-visible-error-runner.log.

A separate KVM boot of that exact miniroot as USB storage with ramfb and a USB
keyboard reached the graphical installer menu. Keyboard input selected the
shell and ran `arch -s`, displaying `loongarch64` in
build/acpi-reviewed-gop-arch.png. The earlier `uname` attempt was unavailable
in the compact installer; it is not claimed as a successful command. The guest
was shut down from the USB keyboard after the successful architecture check.

Added tools/build-usb-installer.py to construct a new regular GPT/FAT32 image
with the EFI loader, /bsd.elf installer, and all twelve release artifacts under
8.0/loongarch64. It requires matching SHA256 entries, refuses existing outputs,
checks capacity/FAT file limits, verifies both GPT copies and reads every copied
file back through mtools. It produces a separate construction/hash manifest.
It never writes physical devices. Added tools/check-usb-installer.py to boot
that image as USB storage under KVM, verify the local release hashes from the
installer, check the duplicate boot files and require a clean shutdown.

The packaging smoke test used the existing canonical QEMU release; it does not
qualify the new ACPI full-kernel candidate. Its final run passed in
build/usb-installer-packaging-complete-runner.log. Earlier harness attempts
encountered compact-installer omissions (checksum-list modes and cmp), then an
EOF/process-exit observation race; the tool now uses ordinary SHA256 operations
and waits for process exit. No guest/kernel changes were needed for these test
harness corrections. Invalid/incomplete input manifests and existing output
files were also rejected before writes.

The comp set now lists acpi_boot.h and apmvar.h. Header refresh payloads install
the matching architecture set list, preventing checkflist failures from the new
headers. FFS payload readback verified both new headers, changed architecture
headers and the exact comp manifest; the generated shell script passed syntax
validation.

The native GENERIC.MP build remains active. A one-shot local continuation waits
for its runner through pidfd (no polling), requires its PASS result, exports the
matching kernel/relink objects, builds refreshed sets with the native loader and
current headers, and extracts only into build/release-acpi-candidate. Final
installation, relink, combined-image and hardware checks remain outstanding.

### Offline USB installation: disk identifiers and FAT directory names

The new `tools/check-release-install.py --usb-sets --with-xenocara` path boots
USB mass storage with no guest NIC and installs all eight sets onto a blank
virtio target. It exposed two issues missed by the earlier miniroot preparation
and USB checksum tests:

* A blank target and FAT-only USB both have zero OpenBSD DUIDs. Preparing the
  target ESP before writing its disklabel makes installboot's DUID lookup
  ambiguous. The LoongArch installer now prepares the ESP after successful
  automatic or interactive disklabel setup. Formatter errors still propagate.
* Upstream's FAT short-name mount mode hides `8.0/loongarch64`. The LoongArch
  runlist now adapts the generated installer to mount FAT with long names and
  normalizes the set inventory to lowercase (short DOS entries otherwise appear
  uppercase). Guarded substitutions fail assembly if the upstream patterns
  change. Downloaded upstream sources remain untouched.

The reviewed ACPI installer reproduced the DUID failure in
build/usb-installer-reviewed-integration-test.log. Native reassembly with the
ordering fix passed (build/installer-acpi-duid-runner.log), and the next full
installation successfully wrote the target label, ESP and FFS filesystems
before exposing the FAT pathname issue
(build/usb-installer-duid-integration-test.log). These failures are retained as
evidence, not reported as complete installation passes. Host ksh checks covered
automatic/custom layout ordering and propagated layout/formatter failures;
the guarded VFAT adaptation and generated shell syntax also passed.

Native assembly and a further offline installation with both fixes are queued
as installer-acpi-usb and usb-installer-longname-integration. This fixture uses
the previous canonical sets to isolate installer behavior. Final qualification
still requires the refreshed matching ACPI sets and exact combined USB image.
No physical USB was written, and no physical-hardware validation is claimed.

The first VFAT assembly attempt stopped before producing a qualified image:
a changed runlist caused crunchgen to rebuild utilities against an incomplete
staging include directory. The assembly helper now compares the generated
crunch configuration against the retained native configuration before reusing
its binary/cache; any utility-list difference fails instead of silently reusing
it. The retained/current configurations compared equal. The case conversion
uses the existing installer sed, not an absent tr utility. Host transformation
and shell syntax checks passed. Replacement assembly and offline tests are
installer-acpi-usb-v2 and usb-installer-longname-v2-integration; results remain
pending. Superseded failed-test images were deleted with logs retained, listed
in build/installer-usb-failed-fixture-cleanup.json.

The v2 reuse guard correctly stopped on a bytewise configuration difference;
inspection showed only awk array enumeration order differed between the host
and native generators. The guard now compares sorted directives with each
program represented separately, preserving argument and library link order.
The retained and native configurations passed this semantic comparison.
The v3 native assembly passed its root/chroot and embedding checks in
build/installer-acpi-usb-v3-test.log and is saving its checkpoint. The queued
continuation then runs offline all-sets installation, builds a fresh native
GPT/FAT16/FFS miniroot and tests its EFI boot and disk-preparation hooks. These
later results must be checked before declaring the installer qualified.

### Corrected ACPI installer completes offline all-sets installation

The v3 native assembly passed and exported build/bsd.installer.acpi-usb-v3
(SHA256 f68d742eea0fd85166a2e1f2256e93039641a9a392008a8e8120cab9cdbd569d).
The USB integration test completed normal installation of bsd and all eight
sets, configuration, kernel relinking and clean poweroff without a guest NIC:
build/usb-installer-longname-v3-integration-runner.log and its -test.log.
This used the previous canonical sets, so it validates installer behavior,
not the pending refreshed full kernel.

The native miniroot construction fixture then created and checked GPT, FAT16
and FFS1, with loader/kernel readback after reattachment. Export:
build/miniroot80.acpi-usb-v3.img (SHA256
fb4d3598b03e2421b1833b717937737242fe14c6fd7717ed1e4d45ddcc5a0af2).
Its EFI boot and MD disk preparation passed in
build/installer-acpi-final-miniroot-boot-runner.log, including FFS2, loader
hash, filesystem checks and clean shutdown.

A one-shot continuation now waits on the existing release-set pipeline using
pidfd. It requires the native export and installer qualification, verifies the
six native release hashes plus the exact kernel/loader identities, adds the
four previously qualified X sets and these installer artifacts, writes the
complete twelve-file manifest, and builds build/install80-loongarch64-acpi-usb.img.
It then runs ACPI USB checksum/boot verification, offline all-sets installation,
and installed four-CPU EFI boot with native compilation, symbols, USB input and
20 SMP workload rounds. Evidence will be in build/acpi-final-candidate-pipeline.log
and its named child logs. These final tests have not run yet; documentation and
exact-artifact completion audit remain required after they pass. The canonical
release remains unchanged, and no USB device has been written.

### Native full ACPI kernel exported; matching sets underway

The clean native GENERIC.MP build passed in
build/kernel-acpi-reviewed-runner.log. Its export contains bsd SHA256
d1efbc88370df5b9013f5f8b862d00524515c6b6b1be15c9cbb0c8b268982bf0
and matching kernel.tgz SHA256
b08270de17948c090b11154c65edcc8b836a672a3f7f8f9effd5d02d796f9865.
The existing continuation advanced to native release-set generation without
restarting the build. The final-image continuation is waiting for those sets.

Draft physical-test instructions are in docs/physical-acpi-test.md. They
explicitly mark final image qualification pending, cover whole-device writing
and backup-GPT relocation, initial shell/dmesg capture, offline installation
and remaining physical platform limits. They do not claim a USB was written
or a physical machine was tested.

### Exact final USB image passes offline installation

The matching native release sets completed and exported successfully. The
combined 2 GiB image is build/install80-loongarch64-acpi-usb.img, SHA256
35483f9eab71f9395146cbd6a523ff4027fbc00b6fc2ba4c231c012a77dae9a8.
Its construction manifest is the adjacent .img.json. The exact image passed
ACPI EFI USB boot and all local file hashes (acpi-final-usb-check), then normal
offline installation of all eight sets and kernel relinking
(acpi-final-offline-install). Its installed full kernel reached multiuser
startup with ACPI, and native compilation, symbols and USB input passed;
the 20-round four-CPU stress test is still running.

The installed-runtime harness now brings up a newly attached test NIC with
DHCP only when the offline installation has no /etc/hostname.vio0. Existing
configured-network boot checks retain their original behavior. This temporary
setup succeeded on the final installed fixture and does not create persistent
network configuration. The archive audit separately verified the native EFI
loader and exact kernel.tgz in base, plus param.h/acpi_boot.h/apmvar.h in comp
against their source/export hashes (build/acpi-final-archive-audit.json).

### ACPI hardware-test candidate qualification complete

The exact image 35483f9eab71f9395146cbd6a523ff4027fbc00b6fc2ba4c231c012a77dae9a8
completed the final pipeline. Installed runtime passed native compilation,
EFI kernel symbols, USB keyboard/mouse input and all 20 four-CPU COW/mapping/FP
stress rounds, followed by clean shutdown. Evidence:
build/acpi-final-installed-runtime-{test,runner}.log and
build/acpi-final-candidate-pipeline.log. The hardware-test guide now marks this
candidate ready for the user's first physical boot attempt, not physically
validated or a finished general hardware release.

Final source-level ACPI discovery/topology, PM access-width, PCI IRQ routing
and GOP mode checks passed, including the captured physical firmware tables:
build/acpi-final-{table,pm,pci,framebuffer}-check.log. A disposable larger-media
GPT relocation test preserved the original partition entries and passed
sgdisk validation (build/acpi-usb-gpt-relocation-test.log). No physical device
was written. The FAT-only USB's nonfatal GPT/FFS-search diagnostic is documented;
boot then succeeds through the FAT bsd.elf path in the verified final-image log.

The final artifact/evidence audit is recorded in
build/acpi-hardware-test-qualification.json, including all twelve release hashes,
the USB digest, source commit and test-log hashes. The canonical earlier release
is retained; the new matching layout is build/release-acpi-candidate/8.0/loongarch64.
Physical boot, device DMA, physical SMP, GPU acceleration, RTC and suspend/resume
limits remain explicit in docs/physical-acpi-test.md.
