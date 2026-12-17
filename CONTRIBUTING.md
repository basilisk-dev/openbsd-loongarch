# Contributing

Start with the [project status](README.md) and [getting started](docs/getting-started.md).
You can review code, improve documentation and run the source-only checks on a
Linux host without LoongArch hardware. KVM boot tests require a LoongArch Linux
host with access to `/dev/kvm`.

## Submitting changes

1. Create a topic branch from `master` in your clone or fork. Maintainer changes
   and accepted contributions land on `master`.
2. Keep a change focused. Explain the failing case and the resulting behavior.
   Include the source of register definitions, ABI rules or hardware quirks when
   they affect the implementation.
3. Run `make check-contributor`, plus the build and runtime checks appropriate
   to the affected code. Report the exact commands and results, including checks
   you could not run. Documentation-only changes do not need an OS rebuild.
4. Submit a pull request against `master`, or attach a `git format-patch` series
   to an issue on the project's hosting service. Include the tested commit,
   host/toolchain versions and any remaining limitations.

Use your own author identity. Preserve existing copyright and license notices.
Original project code follows the ISC terms in `LICENSE`; changes to adapted
files must respect their existing terms. See [THIRD_PARTY.md](THIRD_PARTY.md).

## Source layout and maintenance

Do not edit downloaded trees under `upstream/`. Add or change adaptations in
`port/` and scripts in `tools/` or `bootstrap/`. Keep architecture-independent
changes narrowly scoped and preserve other architectures' behavior.

For a new overlay of an existing upstream file, record the SHA256 of its
**pristine** version in `docs/upstream-baseline.json`. Run
`make check-upstream-baseline`. A mismatch is a request to review and merge the
upstream change, not a reason to blindly replace the recorded hash.

Do not commit `build/`, `downloads/`, `upstream/`, VM disks, release archives or
generated logs. Small, deliberately selected test fixtures should have clear
provenance. Generated release artifacts belong in release downloads.

## Validation and hardware reports

Always distinguish these levels:

- **Compiled:** source compiled/linked; no device behavior established.
- **Virtual hardware tested:** name the QEMU device, options and tested behavior.
- **Physical hardware tested:** name the machine/controller, firmware and tested
  behavior. A successful boot does not establish all attached drivers work.

Use KVM for QEMU runs on the LoongArch development host (`-accel kvm -cpu host`).
Some established tests use `kernel-irqchip=off` while CPU execution remains KVM.
Investigate acceleration failures; do not silently switch to TCG. Keep each
test's scope clear: a mocked controller regression cannot qualify hardware.

For hardware reports include the image checksum and source commit, board/CPU,
firmware version, relevant controller IDs, last boot marker, and whether the
timer/user interface continues updating. Text logs or the short diagnostic
fields in the [physical test guide](docs/physical-acpi-test.md) are sufficient;
photographs are optional. Report on the hosting service so others can follow.

Avoid introducing board-specific addresses where ACPI or other firmware data
provides the resource. Do not disable drivers just to hide architecture bugs;
document exclusions and their platform requirements in the driver records.

## Working on larger builds

Check disk usage and existing QEMU processes before starting another large
build. Preserve the last usable checkpoint and its provenance; remove obsolete
artifacts only after identifying their replacement. Do not repeatedly poll a
routine compile. Record meaningful completion/failure results in the change.
