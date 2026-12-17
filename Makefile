CLANG ?= clang
LD_LLD ?= ld.lld
QEMU ?= qemu-system-loongarch64
TARGET = loongarch64-unknown-openbsd
OPENBSD_SYS = upstream/openbsd-8.0/sys
MD_INCLUDE = port/sys/arch/loongarch64/include
C_ONLY_FLAGS = -Xclang -no-implicit-float -fno-vectorize -fno-slp-vectorize
KERN_FLAGS = $(PROBE_FLAGS) $(C_ONLY_FLAGS) -Wno-sign-compare -Wno-unused-parameter -D_KERNEL -nostdinc -Ibuild/include -I$(OPENBSD_SYS)
LIBKERN_NAMES = strlen strcmp strlcpy memcmp memcpy memset ffs
LIBKERN_OBJS = $(addprefix build/libkern/,$(addsuffix .o,$(LIBKERN_NAMES)))
PROBE_FLAGS = --target=$(TARGET) -march=loongarch64 -mabi=lp64d -ffreestanding -fno-stack-protector -fno-pic -fno-pie -mno-relax -O2 -gdwarf-4 -Wall -Wextra -Werror -Iport/sys/arch/loongarch64/include

.PHONY: all source probe check clean host-tools check-host kernel-config kernel-objects
all: probe
.PHONY: check-contributor check-contributor-upstream
# Fast contribution checks: no downloads, generated fixtures or QEMU required.
check-contributor:
	python3 tools/check-contributor.py
# These additional regressions require the authenticated upstream headers.
check-contributor-upstream: check-contributor check-upstream-baseline
	python3 tools/check-acpi-pci.py
	python3 tools/check-usb-pci-bars.py
source:
	python3 tools/fetch-source.py
host-tools:
	python3 tools/build-config.py
check-host: host-tools
	python3 tools/check-config.py
kernel-config: host-tools
	python3 tools/configure-kernel.py
kernel-objects: kernel-config
	python3 tools/build-kernel-objects.py
.PHONY: kernel check-kernel-entry
kernel: kernel-objects
	$(LD_LLD) -m elf64loongarch -X --no-relax -T port/sys/arch/loongarch64/conf/kern.ldscript build/kernel/BRINGUP/kernel-core.o -o build/kernel/BRINGUP/bsd
check-kernel-entry: kernel
	python3 tools/check-kernel-entry.py $(QEMU)
# Keep experimental scheduler integration separate from the qualified UP kernel.
.PHONY: smp-kernel
smp-kernel: host-tools
	python3 tools/configure-kernel.py --config SMP
	python3 tools/build-kernel-objects.py --config SMP
	$(LD_LLD) -m elf64loongarch -X --no-relax -T port/sys/arch/loongarch64/conf/kern.ldscript build/kernel/SMP/kernel-core.o -o build/kernel/SMP/bsd

.PHONY: ramdisk-kernel ramdisk-image check-ramdisk check-ramdisk-efi
ramdisk-kernel: host-tools
	python3 tools/configure-kernel.py --config RAMDISK
	python3 tools/build-kernel-objects.py --config RAMDISK
.PHONY: ramdisk-diag-kernel
ramdisk-diag-kernel: host-tools
	python3 tools/configure-kernel.py --config RAMDISK.DIAG
	python3 tools/build-kernel-objects.py --config RAMDISK.DIAG
	$(LD_LLD) -m elf64loongarch -X --no-relax -T port/sys/arch/loongarch64/conf/kern.ldscript build/kernel/RAMDISK.DIAG/kernel-core.o -o build/kernel/RAMDISK.DIAG/bsd
ramdisk-image: ramdisk-kernel init-image
	python3 tools/build-ramdisk-image.py
check-ramdisk: ramdisk-image
	python3 tools/check-user.py $(QEMU) build/init-test.img --kernel build/kernel/RAMDISK/bsd.rd --ramdisk-root
check-ramdisk-efi: ramdisk-image efi-loader check-gpt-newfs
	python3 tools/build-efi-kernel-media.py --kernel build/kernel/RAMDISK/bsd.rd --output build/ramdisk-efi-media.img
	python3 tools/check-user.py $(QEMU) build/init-test.img --ramdisk-root --efi-media build/ramdisk-efi-media.img --require-efi-entropy --log-prefix ramdisk-efi

.PHONY: large-kernel check-large-kernel check-large-kernel-efi
large-kernel: kernel
	python3 tools/build-large-kernel.py
check-large-kernel: large-kernel crypto-image
	python3 tools/check-user.py $(QEMU) build/crypto-test.img --kernel build/entry-large/bsd --log-prefix entry-large-direct
check-large-kernel-efi: large-kernel efi-loader check-gpt-newfs crypto-image
	python3 tools/build-efi-gpt-image.py --ffs-version 2 --kernel build/entry-large/bsd --output-dir build/efi-entry-large
	python3 tools/check-user.py $(QEMU) build/efi-entry-large/crypto-test.img --efi-boot-root --require-efi-ffs --require-efi-ffs-version 2 --require-auto-root --require-efi-entropy --require-root-fsck --log-prefix entry-large-efi

.PHONY: host-makefs root-image check-root
host-makefs:
	python3 tools/build-makefs.py
root-image: host-makefs
	python3 tools/build-root-image.py
check-root: kernel root-image
	python3 tools/check-root.py $(QEMU)
.PHONY: check-pci check-pci-high check-pci-high-alloc check-pci-bridge check-pci-nested
check-pci: kernel
	python3 tools/check-pci.py $(QEMU)
check-pci-high: kernel
	python3 tools/check-pci.py $(QEMU) --high-bars
check-pci-high-alloc: kernel
	python3 tools/check-pci.py $(QEMU) --allocate-high
check-pci-bridge: kernel
	python3 tools/check-pci.py $(QEMU) --bridge
check-pci-nested: kernel
	python3 tools/check-pci.py $(QEMU) --nested-bridge
probe: build/boot-probe.elf
build:
	mkdir -p build
build/include/machine: | build
	mkdir -p build/include
	ln -s ../../$(MD_INCLUDE) $@
build/libkern/%.o: $(OPENBSD_SYS)/lib/libkern/%.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	mkdir -p build/libkern
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/libkern-check.o: bootstrap/libkern-check.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/start.o: bootstrap/start.S | build
	$(CLANG) $(PROBE_FLAGS) -c $< -o $@
build/smp-start-entry.o: bootstrap/smp-start.S | build
	$(CLANG) $(PROBE_FLAGS) -c $< -o $@
build/smp-start-%.o: bootstrap/smp-start.c | build
	$(CLANG) $(PROBE_FLAGS) $(C_ONLY_FLAGS) -DPROBE_CPUS=$* -c $< -o $@
build/smp-start-%.elf: build/smp-start-%.o build/start.o build/smp-start-entry.o bootstrap/link.ld
	$(LD_LLD) -m elf64loongarch --no-relax -T bootstrap/link.ld build/start.o build/smp-start-entry.o $< -o $@
.PHONY: check-smp-start
check-smp-start: build/smp-start-2.elf build/smp-start-4.elf
	python3 tools/check-smp-start.py $(QEMU)
build/smp-irq-%.o: bootstrap/smp-start.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -DPROBE_IRQ -DPROBE_CPUS=$* -c $< -o $@
build/ipi.o: port/sys/arch/loongarch64/loongarch64/ipi.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/smp-irq-%.elf: build/smp-irq-%.o build/start.o build/smp-start-entry.o build/exception.o build/cpu_intr.o build/ipi.o build/intr.o build/idle_wait.o bootstrap/link.ld
	$(LD_LLD) -m elf64loongarch --no-relax -T bootstrap/link.ld $(filter %.o,$^) -o $@
.PHONY: check-smp-irq
check-smp-irq: build/smp-irq-2.elf build/smp-irq-4.elf
	python3 tools/check-smp-start.py $(QEMU) --interrupts
build/smp-atomic-entry-%.o: bootstrap/smp-start.c | build
	$(CLANG) $(PROBE_FLAGS) $(C_ONLY_FLAGS) -DPROBE_ATOMIC -DPROBE_CPUS=$* -c $< -o $@
build/smp-atomic-%.o: bootstrap/smp-atomic.c $(wildcard $(MD_INCLUDE)/*.h) upstream/openbsd-8.0/sys/sys/atomic.h | build/include/machine
	$(CLANG) $(KERN_FLAGS) -DPROBE_CPUS=$* -c $< -o $@
build/smp-atomic-%.elf: build/smp-atomic-%.o build/smp-atomic-entry-%.o build/start.o build/smp-start-entry.o bootstrap/link.ld
	$(LD_LLD) -m elf64loongarch --no-relax -T bootstrap/link.ld $(filter %.o,$^) -o $@
.PHONY: check-smp-atomic
check-smp-atomic: build/smp-atomic-2.elf build/smp-atomic-4.elf
	python3 tools/check-smp-start.py $(QEMU) --atomics
build/smp-lock-entry-%.o: bootstrap/smp-start.c | build
	$(CLANG) $(PROBE_FLAGS) $(C_ONLY_FLAGS) -DPROBE_LOCK -DPROBE_CPUS=$* -c $< -o $@
build/smp-lock-%.o: bootstrap/smp-lock.c port/sys/arch/loongarch64/loongarch64/pcie.c port/sys/arch/loongarch64/loongarch64/intc.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -DMULTIPROCESSOR -ffunction-sections -fdata-sections -Wno-missing-field-initializers -DPROBE_CPUS=$* -c $< -o $@
build/smp-kern-lock.o: $(OPENBSD_SYS)/kern/kern_lock.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -DMULTIPROCESSOR -ffunction-sections -fdata-sections -c $< -o $@
build/smp-tlb-service.o: port/sys/arch/loongarch64/loongarch64/tlb_shootdown.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -DMULTIPROCESSOR -ffunction-sections -fdata-sections -c $< -o $@
build/smp-lock-%.elf: build/smp-tlb-service.o build/smp-lock-%.o build/smp-lock-entry-%.o build/smp-kern-lock.o build/start.o build/smp-start-entry.o build/libkern/memset.o bootstrap/link.ld
	$(LD_LLD) -m elf64loongarch --no-relax --gc-sections -T bootstrap/link.ld $(filter %.o,$^) -o $@
.PHONY: check-smp-lock
check-smp-lock: build/smp-lock-2.elf build/smp-lock-4.elf
	python3 tools/check-smp-start.py $(QEMU) --locks
build/smp-fpu-entry-%.o: bootstrap/smp-start.c | build
	$(CLANG) $(PROBE_FLAGS) $(C_ONLY_FLAGS) -DPROBE_FPU -DPROBE_CPUS=$* -c $< -o $@
build/smp-fpu-%.o: bootstrap/smp-fpu.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -DMULTIPROCESSOR -DPROBE_CPUS=$* -c $< -o $@
build/smp-fpu-kernel.o: port/sys/arch/loongarch64/loongarch64/fpu.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -DMULTIPROCESSOR -ffunction-sections -fdata-sections -c $< -o $@
build/smp-fpu-%.elf: build/smp-tlb-service.o build/smp-fpu-%.o build/smp-fpu-entry-%.o build/smp-fpu-kernel.o build/fpu_asm.o build/start.o build/smp-start-entry.o build/libkern/memset.o build/libkern/memcmp.o bootstrap/link.ld
	$(LD_LLD) -m elf64loongarch --no-relax --gc-sections -T bootstrap/link.ld $(filter %.o,$^) -o $@
.PHONY: check-smp-fpu
check-smp-fpu: build/smp-fpu-2.elf build/smp-fpu-4.elf
	python3 tools/check-smp-start.py $(QEMU) --fpu
build/secondary.o: port/sys/arch/loongarch64/loongarch64/secondary.S $(wildcard $(MD_INCLUDE)/*.h) | build
	$(CLANG) $(PROBE_FLAGS) -c $< -o $@
build/smp-entry-%.o: bootstrap/smp-entry.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -DPROBE_CPUS=$* -c $< -o $@
build/tlb_shootdown.o: port/sys/arch/loongarch64/loongarch64/tlb_shootdown.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/pmap_lock.o: port/sys/arch/loongarch64/loongarch64/pmap_lock.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/pmap_sync.o: port/sys/arch/loongarch64/loongarch64/pmap_sync.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/smp-entry-%.elf: build/pmap_activate.o build/idle.o build/cache.o build/pmap_sync.o build/smp-entry-%.o build/start.o build/secondary.o build/exception.o build/tlb.o build/tlb_shootdown.o build/pmap_lock.o build/cpu_intr.o build/ipi.o build/intr.o build/idle_wait.o bootstrap/link.ld
	$(LD_LLD) -m elf64loongarch --no-relax -T bootstrap/link.ld $(filter %.o,$^) -o $@
.PHONY: check-smp-entry
check-smp-entry: build/smp-entry-2.elf build/smp-entry-4.elf
	python3 tools/check-smp-start.py $(QEMU) --mapped-entry
build/probe.o: bootstrap/probe.c port/sys/arch/loongarch64/include/loongarchreg.h | build
	$(CLANG) $(PROBE_FLAGS) $(C_ONLY_FLAGS) -c $< -o $@
build/exception.o: port/sys/arch/loongarch64/loongarch64/exception.S $(wildcard $(MD_INCLUDE)/*.h) | build
	$(CLANG) $(PROBE_FLAGS) -c $< -o $@
build/trap-check.o: bootstrap/trap-check.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/user-check.o: bootstrap/user-check.S $(wildcard $(MD_INCLUDE)/*.h) | build
	$(CLANG) $(PROBE_FLAGS) -c $< -o $@
build/trap-register-check.o: bootstrap/trap-register-check.S | build
	$(CLANG) $(PROBE_FLAGS) -c $< -o $@
build/atomic-check.o: bootstrap/atomic-check.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/process_machdep.o: port/sys/arch/loongarch64/loongarch64/process_machdep.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -DPTRACE -c $< -o $@
build/process-check.o: bootstrap/process-check.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -DPTRACE -c $< -o $@
build/assym.h: port/sys/arch/loongarch64/loongarch64/genassym.cf $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	sh $(OPENBSD_SYS)/kern/genassym.sh $(CLANG) $(KERN_FLAGS) -fno-integrated-as < $< > $@.tmp
	mv $@.tmp $@
build/copy.o: port/sys/arch/loongarch64/loongarch64/copy.S build/assym.h
	$(CLANG) $(PROBE_FLAGS) -D_LOCORE -D_KERNEL -nostdinc -Ibuild -Ibuild/include -I$(OPENBSD_SYS) -c $< -o $@
build/copyfault.o: port/sys/arch/loongarch64/loongarch64/copyfault.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/copy-check.o: bootstrap/copy-check.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/copy-check-entry.o: bootstrap/copy-check.S $(wildcard $(MD_INCLUDE)/*.h) | build
	$(CLANG) $(PROBE_FLAGS) -c $< -o $@
build/tlb.o: port/sys/arch/loongarch64/loongarch64/tlb.S $(wildcard $(MD_INCLUDE)/*.h) | build
	$(CLANG) $(PROBE_FLAGS) -c $< -o $@
build/timer.o: port/sys/arch/loongarch64/loongarch64/timer.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/cpu_intr.o: port/sys/arch/loongarch64/loongarch64/cpu_intr.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/intc.o: port/sys/arch/loongarch64/loongarch64/intc.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/intc-check.o: bootstrap/intc-check.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/cpu-intr-check.o: bootstrap/cpu-intr-check.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/intr.o: port/sys/arch/loongarch64/loongarch64/intr.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/intr-check.o: bootstrap/intr-check.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/syscall-check.o: bootstrap/syscall-check.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/signal_context.o: port/sys/arch/loongarch64/loongarch64/signal_context.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/signal-check.o: bootstrap/signal-check.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/exec_machdep.o: port/sys/arch/loongarch64/loongarch64/exec_machdep.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/exec-check.o: bootstrap/exec-check.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/fork.o: port/sys/arch/loongarch64/loongarch64/fork.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/trampoline.o: port/sys/arch/loongarch64/loongarch64/trampoline.S | build
	$(CLANG) $(PROBE_FLAGS) -c $< -o $@
build/fork-check.o: bootstrap/fork-check.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/switch.o: port/sys/arch/loongarch64/loongarch64/switch.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/switch_asm.o: port/sys/arch/loongarch64/loongarch64/switch_asm.S build/assym.h
	$(CLANG) $(PROBE_FLAGS) -Ibuild -c $< -o $@
build/switch-check.o: bootstrap/switch-check.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/fpu.o: port/sys/arch/loongarch64/loongarch64/fpu.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -DPTRACE -c $< -o $@
build/fpu_asm.o: port/sys/arch/loongarch64/loongarch64/fpu_asm.S $(wildcard $(MD_INCLUDE)/*.h) | build
	$(CLANG) $(PROBE_FLAGS) -c $< -o $@
build/fpu-check.o: bootstrap/fpu-check.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -DPTRACE -c $< -o $@
build/pmap_activate.o: port/sys/arch/loongarch64/loongarch64/pmap_activate.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/pmap_release.o: port/sys/arch/loongarch64/loongarch64/pmap_release.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/pmap_grow.o: port/sys/arch/loongarch64/loongarch64/pmap_grow.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/pmap_protect.o: port/sys/arch/loongarch64/loongarch64/pmap_protect.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/pmap-protect-check.o: bootstrap/pmap-protect-check.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/cache.o: port/sys/arch/loongarch64/loongarch64/cache.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/pmap_bootstrap.o: port/sys/arch/loongarch64/loongarch64/pmap_bootstrap.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/pmap-bootstrap-check.o: bootstrap/pmap-bootstrap-check.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/bus_space.o: port/sys/arch/loongarch64/loongarch64/bus_space.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/bus-space-check.o: bootstrap/bus-space-check.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/dma_sync.o: port/sys/arch/loongarch64/loongarch64/dma_sync.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/dma-check.o: bootstrap/dma-check.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/consinit.o: port/sys/arch/loongarch64/loongarch64/consinit.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/console-check.o: bootstrap/console-check.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/in_cksum.o: $(OPENBSD_SYS)/netinet/in_cksum.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -Dprintf=probe_cksum_printf -c $< -o $@
build/in4_cksum.o: $(OPENBSD_SYS)/netinet/in4_cksum.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -Dprintf=probe_cksum_printf -c $< -o $@
build/checksum-check.o: bootstrap/checksum-check.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/idle.o: port/sys/arch/loongarch64/loongarch64/idle.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/idle_wait.o: port/sys/arch/loongarch64/loongarch64/idle_wait.S $(wildcard $(MD_INCLUDE)/*.h) | build
	$(CLANG) $(PROBE_FLAGS) -c $< -o $@
build/pmap_kernel.o: port/sys/arch/loongarch64/loongarch64/pmap_kernel.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/pmap_lookup.o: port/sys/arch/loongarch64/loongarch64/pmap_lookup.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/pmap_page.o: port/sys/arch/loongarch64/loongarch64/pmap_page.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/mmu-check.o: bootstrap/mmu-check.c $(wildcard $(MD_INCLUDE)/*.h) | build/include/machine
	$(CLANG) $(KERN_FLAGS) -c $< -o $@
build/mmu-check-entry.o: bootstrap/mmu-check.S $(wildcard $(MD_INCLUDE)/*.h) | build
	$(CLANG) $(PROBE_FLAGS) -c $< -o $@
build/support.o: port/sys/arch/loongarch64/loongarch64/support.S | build
	$(CLANG) $(PROBE_FLAGS) -c $< -o $@
build/context-check.o: bootstrap/context-check.S | build
	$(CLANG) $(PROBE_FLAGS) -c $< -o $@
build/boot-probe.elf: build/pmap_sync.o build/pmap_lock.o build/tlb_shootdown.o build/ipi.o build/start.o build/probe.o build/exception.o build/trap-check.o build/user-check.o build/trap-register-check.o build/atomic-check.o build/process_machdep.o build/process-check.o build/copy.o build/copyfault.o build/copy-check.o build/copy-check-entry.o build/tlb.o build/pmap_release.o build/timer.o build/cpu_intr.o build/intc.o build/intc-check.o build/idle.o build/idle_wait.o build/cpu-intr-check.o build/intr.o build/intr-check.o build/syscall-check.o build/exec_machdep.o build/exec-check.o build/signal_context.o build/signal-check.o build/fork.o build/trampoline.o build/fork-check.o build/switch.o build/switch_asm.o build/switch-check.o build/fpu.o build/fpu_asm.o build/fpu-check.o build/pmap_activate.o build/pmap_grow.o build/in_cksum.o build/in4_cksum.o build/checksum-check.o build/consinit.o build/console-check.o build/dma_sync.o build/dma-check.o build/bus_space.o build/bus-space-check.o build/pmap_bootstrap.o build/pmap-bootstrap-check.o build/cache.o build/pmap_protect.o build/pmap-protect-check.o build/pmap_kernel.o build/pmap_lookup.o build/pmap_page.o build/mmu-check.o build/mmu-check-entry.o build/libkern-check.o build/support.o build/context-check.o $(LIBKERN_OBJS) bootstrap/link.ld
	$(LD_LLD) -m elf64loongarch --no-relax -T bootstrap/link.ld $(filter %.o,$^) -o $@
check: probe
	python3 tools/check-boot.py $(QEMU)

.PHONY: check-platform
build/platform.o: port/sys/arch/loongarch64/loongarch64/platform.S $(MD_INCLUDE)/loongarchreg.h | build
	$(CLANG) $(PROBE_FLAGS) -c $< -o $@
build/platform-reset.o: bootstrap/platform-check.S $(MD_INCLUDE)/loongarchreg.h | build
	$(CLANG) $(PROBE_FLAGS) -DTEST_RESET -c $< -o $@
build/platform-powerdown.o: bootstrap/platform-check.S $(MD_INCLUDE)/loongarchreg.h | build
	$(CLANG) $(PROBE_FLAGS) -c $< -o $@
build/platform-%.elf: build/platform-%.o build/platform.o bootstrap/link.ld
	$(LD_LLD) -m elf64loongarch --no-relax -T bootstrap/link.ld $(filter %.o,$^) -o $@
check-platform: build/platform-reset.elf build/platform-powerdown.elf
	python3 tools/check-platform.py $(QEMU)
clean:
	rm -f build/platform.o build/platform-reset.o build/platform-powerdown.o build/platform-reset.elf build/platform-powerdown.elf build/platform-reset.log build/platform-powerdown.log
	rm -f build/start.o build/probe.o build/exception.o build/boot-probe.elf build/boot-probe.log
	rm -f build/libkern-check.o $(LIBKERN_OBJS)
	rm -f build/support.o build/context-check.o
	rm -f build/trap-check.o build/user-check.o
	rm -f build/trap-register-check.o
	rm -f build/atomic-check.o
	rm -f build/process_machdep.o build/process-check.o
	rm -f build/assym.h build/copy.o build/copyfault.o build/copy-check.o build/copy-check-entry.o
	rm -f build/tlb.o build/pmap_release.o build/timer.o build/cpu_intr.o build/intc.o build/intc-check.o build/idle.o build/idle_wait.o build/cpu-intr-check.o build/intr.o build/intr-check.o build/syscall-check.o build/exec_machdep.o build/exec-check.o build/signal_context.o build/signal-check.o build/fork.o build/trampoline.o build/fork-check.o build/switch.o build/switch_asm.o build/switch-check.o build/fpu.o build/fpu_asm.o build/fpu-check.o build/pmap_activate.o build/pmap_grow.o build/in_cksum.o build/in4_cksum.o build/checksum-check.o build/consinit.o build/console-check.o build/dma_sync.o build/dma-check.o build/bus_space.o build/bus-space-check.o build/pmap_bootstrap.o build/pmap-bootstrap-check.o build/cache.o build/pmap_protect.o build/pmap-protect-check.o build/pmap_kernel.o build/pmap_lookup.o build/pmap_page.o build/mmu-check.o build/mmu-check-entry.o

.PHONY: user-image check-user
build/user-init.o: bootstrap/user/init.S $(OPENBSD_SYS)/sys/syscall.h | build
	$(CLANG) --target=loongarch64-unknown-openbsd -mabi=lp64d -march=loongarch64 -mno-relax -fno-pic -fno-pie -I$(OPENBSD_SYS) -c $< -o $@
build/user-init: build/user-init.o bootstrap/user/link.ld
	$(LD_LLD) -m elf64loongarch --no-relax -T bootstrap/user/link.ld $< -o $@
user-image: host-makefs build/user-init
	python3 tools/build-user-image.py
check-user: kernel user-image
	python3 tools/check-user.py $(QEMU)

.PHONY: libc-check-image check-libc
libc-check-image: host-makefs
	CLANG=$(CLANG) LD_LLD=$(LD_LLD) python3 tools/build-libc-check.py
	python3 tools/build-user-image.py --init build/libc-check/init --output build/libc-test.img
check-libc: kernel libc-check-image
	python3 tools/check-user.py $(QEMU) build/libc-test.img

.PHONY: host-make check-make csu-objects
host-make:
	python3 tools/build-make.py
check-make: host-make
	python3 tools/check-make.py
csu-objects:
	CLANG=$(CLANG) python3 tools/build-csu.py

.PHONY: host-rpcgen libc-objects
host-rpcgen:
	python3 tools/build-rpcgen.py
libc-objects: host-make host-rpcgen
	CLANG=$(CLANG) LD_LLD=$(LD_LLD) python3 tools/build-libc.py

.PHONY: compiler-rt csu-check-image check-csu
compiler-rt: host-make
	python3 tools/build-user-headers.py
	CLANG=$(CLANG) python3 tools/build-compiler-rt.py
csu-check-image: libc-objects csu-objects compiler-rt host-makefs
	CLANG=$(CLANG) LD_LLD=$(LD_LLD) python3 tools/build-csu-check.py
	python3 tools/build-user-image.py --init build/csu-check/init --output build/csu-test.img
check-csu: kernel csu-check-image
	python3 tools/check-user.py $(QEMU) build/csu-test.img

.PHONY: curses libutil base-programs shell-check-image check-shell init-image check-init
curses: host-make
	CLANG=$(CLANG) python3 tools/build-curses.py
libutil: host-make
	CLANG=$(CLANG) python3 tools/build-libutil.py
base-programs: libc-objects csu-objects compiler-rt curses libutil libm libkvm libz libpcap libevent tls-libraries
	CLANG=$(CLANG) LD_LLD=$(LD_LLD) python3 tools/build-base-programs.py
shell-check-image: base-programs host-makefs
	CLANG=$(CLANG) LD_LLD=$(LD_LLD) python3 tools/build-shell-check.py
check-shell: kernel shell-check-image
	python3 tools/check-user.py $(QEMU) build/shell-test.img
init-image: shell-check-image
	python3 tools/build-init-image.py
check-init: kernel init-image
	python3 tools/check-user.py $(QEMU) build/init-test.img

.PHONY: storage-image check-storage
storage-image: init-image
	python3 tools/build-storage-image.py
check-storage: kernel storage-image
	python3 tools/check-user.py $(QEMU) build/storage-test.img --storage-phase audit
	python3 tools/check-user.py $(QEMU) build/storage-test.img --storage-phase write --save-image build/storage-written.img
	python3 tools/check-user.py $(QEMU) build/storage-written.img --storage-phase read

.PHONY: network-image check-network
network-image: init-image
	CLANG=$(CLANG) LD_LLD=$(LD_LLD) python3 tools/build-network-image.py
check-network: kernel network-image
	python3 tools/check-network.py $(QEMU)

.PHONY: check-network-em
check-network-em: kernel network-image
	python3 tools/check-network.py $(QEMU) --nic-device e1000 --log-prefix em-ipv4
	python3 tools/check-network.py $(QEMU) --nic-device e1000 --network-ipv6 --log-prefix em-ipv6

.PHONY: check-network-em-pcie
check-network-em-pcie: kernel network-image
	python3 tools/check-network.py $(QEMU) --nic-device e1000e --log-prefix em-pcie-ipv4
	python3 tools/check-network.py $(QEMU) --nic-device e1000e --network-ipv6 --log-prefix em-pcie-ipv6

.PHONY: check-network-re
check-network-re: kernel network-image
	python3 tools/check-network.py $(QEMU) --nic-device rtl8139 --log-prefix re-ipv4
	python3 tools/check-network.py $(QEMU) --nic-device rtl8139 --network-ipv6 --log-prefix re-ipv6

.PHONY: libm math-image check-math
libm: host-make
	CLANG=$(CLANG) python3 tools/build-libm.py
math-image: init-image libm
	CLANG=$(CLANG) LD_LLD=$(LD_LLD) python3 tools/build-math-image.py
check-math: kernel math-image
	python3 tools/check-user.py $(QEMU) build/math-test.img

.PHONY: login-image check-login
login-image: storage-image
	python3 tools/build-login-image.py
check-login: kernel login-image
	python3 tools/check-user.py $(QEMU) build/login-test.img

.PHONY: ldso shared-libc dynamic-image check-dynamic
ldso: host-make
	CLANG=$(CLANG) LD_LLD=$(LD_LLD) python3 tools/build-ldso.py
shared-libc: host-make host-rpcgen compiler-rt
	CLANG=$(CLANG) LD_LLD=$(LD_LLD) python3 tools/build-libc.py --pic
	LD_LLD=$(LD_LLD) python3 tools/link-shared-libc.py
dynamic-image: init-image ldso shared-libc
	CLANG=$(CLANG) LD_LLD=$(LD_LLD) python3 tools/build-dynamic-image.py
check-dynamic: kernel dynamic-image
	python3 tools/check-user.py $(QEMU) build/dynamic-test.img

.PHONY: pie-image check-pie
pie-image: init-image ldso shared-libc
	CLANG=$(CLANG) LD_LLD=$(LD_LLD) python3 tools/build-dynamic-image.py --pie
check-pie: kernel pie-image
	python3 tools/check-user.py $(QEMU) build/pie-test.img

.PHONY: pthread pthread-image check-pthread
pthread: shared-libc
	CLANG=$(CLANG) LD_LLD=$(LD_LLD) python3 tools/build-pthread.py
pthread-image: pie-image pthread
	CLANG=$(CLANG) LD_LLD=$(LD_LLD) python3 tools/build-pthread-image.py
check-pthread: kernel pthread-image
	python3 tools/check-user.py $(QEMU) build/pthread-test.img

.PHONY: check-entropy
check-entropy: kernel init-image
	python3 tools/check-user.py $(QEMU) build/init-test.img --entropy

.PHONY: balloon-image check-balloon
balloon-image: init-image
	CLANG=$(CLANG) LD_LLD=$(LD_LLD) python3 tools/build-balloon-image.py
check-balloon: kernel balloon-image
	python3 tools/check-user.py $(QEMU) build/balloon-test.img

.PHONY: rtc-image check-rtc
rtc-image: init-image
	CLANG=$(CLANG) LD_LLD=$(LD_LLD) python3 tools/build-rtc-image.py
check-rtc: kernel rtc-image
	python3 tools/check-user.py $(QEMU) build/rtc-test.img

.PHONY: check-vioscsi
check-vioscsi: kernel storage-image
	python3 tools/check-user.py $(QEMU) build/storage-test.img --disk-device vioscsi --storage-phase audit --require-interrupt msix
	python3 tools/check-user.py $(QEMU) build/storage-test.img --disk-device vioscsi --storage-phase write --save-image build/vioscsi-written.img --require-interrupt msix
	python3 tools/check-user.py $(QEMU) build/vioscsi-written.img --disk-device vioscsi --storage-phase read --require-interrupt msix

.PHONY: check-vioscsi-efi
check-vioscsi-efi: efi-kernel-media storage-image
	python3 tools/check-user.py $(QEMU) build/storage-test.img --disk-device vioscsi --storage-phase audit --require-interrupt msix --efi-media build/efi-kernel-media.img --require-efi-entropy --log-prefix vioscsi-efi-audit
	python3 tools/check-user.py $(QEMU) build/storage-test.img --disk-device vioscsi --storage-phase write --save-image build/vioscsi-efi-written.img --require-interrupt msix --efi-media build/efi-kernel-media.img --require-efi-entropy --log-prefix vioscsi-efi-write
	python3 tools/check-user.py $(QEMU) build/vioscsi-efi-written.img --disk-device vioscsi --storage-phase read --require-interrupt msix --efi-media build/efi-kernel-media.img --require-efi-entropy --log-prefix vioscsi-efi-read

.PHONY: check-ahci
check-ahci: kernel storage-image
	python3 tools/check-user.py $(QEMU) build/storage-test.img --disk-device ahci --storage-phase audit
	python3 tools/check-user.py $(QEMU) build/storage-test.img --disk-device ahci --storage-phase write --save-image build/ahci-written.img
	python3 tools/check-user.py $(QEMU) build/ahci-written.img --disk-device ahci --storage-phase read

.PHONY: check-nvme
check-nvme: kernel storage-image
	python3 tools/check-user.py $(QEMU) build/storage-test.img --disk-device nvme --storage-phase audit
	python3 tools/check-user.py $(QEMU) build/storage-test.img --disk-device nvme --storage-phase write --save-image build/nvme-written.img
	python3 tools/check-user.py $(QEMU) build/nvme-written.img --disk-device nvme --storage-phase read

.PHONY: check-usb-storage
check-usb-storage: kernel storage-image
	python3 tools/check-user.py $(QEMU) build/storage-test.img --disk-device usb --storage-phase audit
	python3 tools/check-user.py $(QEMU) build/storage-test.img --disk-device usb --storage-phase write --save-image build/usb-written.img
	python3 tools/check-user.py $(QEMU) build/usb-written.img --disk-device usb --storage-phase read

.PHONY: hid-image check-hid
hid-image: init-image
	CLANG=$(CLANG) LD_LLD=$(LD_LLD) python3 tools/build-hid-image.py
check-hid: kernel hid-image
	python3 tools/check-user.py $(QEMU) build/hid-test.img

.PHONY: check-usb2-storage
check-usb2-storage: kernel storage-image
	python3 tools/check-user.py $(QEMU) build/storage-test.img --disk-device usb --usb2 --storage-phase audit
	python3 tools/check-user.py $(QEMU) build/storage-test.img --disk-device usb --usb2 --storage-phase write --save-image build/usb2-written.img
	python3 tools/check-user.py $(QEMU) build/usb2-written.img --disk-device usb --usb2 --storage-phase read

.PHONY: check-msi
check-msi: kernel storage-image network-image hid-image
	python3 tools/check-user.py $(QEMU) build/storage-test.img --disk-device ahci --storage-phase audit --require-interrupt msi
	python3 tools/check-user.py $(QEMU) build/storage-test.img --disk-device nvme --storage-phase audit --require-interrupt msix
	python3 tools/check-user.py $(QEMU) build/storage-test.img --disk-device ahci --storage-phase write --save-image build/msi-ahci-written.img --require-interrupt msi
	python3 tools/check-user.py $(QEMU) build/msi-ahci-written.img --disk-device ahci --storage-phase read --require-interrupt msi
	python3 tools/check-user.py $(QEMU) build/storage-test.img --disk-device nvme --storage-phase write --save-image build/msi-nvme-written.img --require-interrupt msix
	python3 tools/check-user.py $(QEMU) build/msi-nvme-written.img --disk-device nvme --storage-phase read --require-interrupt msix
	python3 tools/check-user.py $(QEMU) build/storage-test.img --storage-phase audit --virtio-intx --require-interrupt intx
	python3 tools/check-network.py $(QEMU) --require-interrupt msix
	python3 tools/check-user.py $(QEMU) build/hid-test.img --require-interrupt msix

.PHONY: check-msi-vectors
check-msi-vectors: kernel init-image
	python3 tools/check-user.py $(QEMU) build/init-test.img --entropy --entropy-devices 20 --require-interrupt msix

.PHONY: utils-image check-utils
utils-image: storage-image shared-libc
	python3 tools/build-utils-image.py
check-utils: kernel utils-image
	python3 tools/check-user.py $(QEMU) build/utils-test.img

.PHONY: libkvm
libkvm: host-make
	CLANG=$(CLANG) python3 tools/build-libkvm.py

.PHONY: kvm-image check-kvm
kvm-image: utils-image libkvm
	CLANG=$(CLANG) LD_LLD=$(LD_LLD) python3 tools/build-kvm-image.py
check-kvm: kernel kvm-image
	python3 tools/check-user.py $(QEMU) build/kvm-test.img

.PHONY: archive-image check-archive
archive-image: utils-image
	python3 tools/build-archive-image.py
check-archive: kernel archive-image
	python3 tools/check-user.py $(QEMU) build/archive-test.img

.PHONY: libz
libz: host-make
	CLANG=$(CLANG) python3 tools/build-libz.py

.PHONY: native-make-image check-native-make
native-make-image: utils-image
	python3 tools/build-native-make-image.py
check-native-make: kernel native-make-image
	python3 tools/check-user.py $(QEMU) build/native-make-test.img

.PHONY: check-compiler-rules
check-compiler-rules: host-make
	python3 tools/check-compiler-rules.py

.PHONY: cross-sdk sdk-image check-sdk
cross-sdk: libc-objects csu-objects compiler-rt libm libutil libz cxx-runtime pthread-static
	CLANG=$(CLANG) LD_LLD=$(LD_LLD) python3 tools/build-cross-sdk.py
sdk-image: cross-sdk init-image
	python3 tools/build-sdk-image.py
check-sdk: kernel sdk-image
	python3 tools/check-user.py $(QEMU) build/sdk-test.img

.PHONY: cxx-runtime pthread-static cxx-image check-cxx
cxx-runtime: host-make
	CLANG=$(CLANG) python3 tools/build-cxx-runtime.py
pthread-static: host-make
	CLANG=$(CLANG) python3 tools/build-pthread.py --static
cxx-image: cross-sdk init-image
	python3 tools/build-cxx-image.py
check-cxx: kernel cxx-image
	python3 tools/check-user.py $(QEMU) build/cxx-test.img

.PHONY: shared-libm shared-cxx-runtime shared-cxx-image check-shared-cxx
shared-libm: shared-libc
	CLANG=$(CLANG) LD_LLD=$(LD_LLD) python3 tools/build-libm.py --shared
shared-cxx-runtime: shared-libm pthread
	CLANG=$(CLANG) LD_LLD=$(LD_LLD) python3 tools/build-cxx-runtime.py --shared
shared-cxx-image: cross-sdk init-image ldso shared-cxx-runtime
	LD_LLD=$(LD_LLD) python3 tools/build-shared-cxx-image.py
check-shared-cxx: kernel shared-cxx-image
	python3 tools/check-user.py $(QEMU) build/cxx-shared-test.img

.PHONY: libcrypto crypto-image check-crypto
libcrypto: shared-libc csu-objects
	CLANG=$(CLANG) LD_LLD=$(LD_LLD) python3 tools/build-libcrypto.py
crypto-image: cross-sdk init-image ldso libcrypto
	LD_LLD=$(LD_LLD) python3 tools/build-crypto-image.py
check-crypto: kernel crypto-image
	python3 tools/check-user.py $(QEMU) build/crypto-test.img

.PHONY: tls-libraries tls-image check-tls
tls-libraries: libcrypto
	CLANG=$(CLANG) LD_LLD=$(LD_LLD) python3 tools/build-tls-libraries.py
tls-image: cross-sdk init-image ldso tls-libraries
	LD_LLD=$(LD_LLD) python3 tools/build-tls-image.py
check-tls: kernel tls-image
	python3 tools/check-user.py $(QEMU) build/tls-test.img

.PHONY: crypto-tools-image check-crypto-tools
crypto-tools-image: utils-image
	python3 tools/build-crypto-tools-image.py
check-crypto-tools: kernel crypto-tools-image
	python3 tools/check-user.py $(QEMU) build/crypto-tools-test.img

.PHONY: world-build-image check-world-build
world-build-image: toolchain-image bootstrap-generators
	python3 tools/build-world-image.py
check-world-build: kernel world-build-image
	python3 tools/check-user.py $(QEMU) build/world-build-test.img --save-image build/world-build-result.img

.PHONY: bootstrap-tools-image check-bootstrap-tools
bootstrap-tools-image: toolchain-image
	python3 tools/build-bootstrap-tools-image.py
check-bootstrap-tools: kernel bootstrap-tools-image
	python3 tools/check-user.py $(QEMU) build/bootstrap-tools-test.img

.PHONY: native-llvm native-llvm-backend native-llvm-libraries native-toolchain tablegen-image check-tablegen
native-llvm: cross-sdk host-make
	python3 tools/build-native-llvm.py
native-llvm-backend: cross-sdk host-make
	python3 tools/build-native-llvm.py --backend
native-llvm-libraries: cross-sdk host-make
	python3 tools/build-native-llvm.py --libraries
native-toolchain: cross-sdk host-make
	python3 tools/build-native-llvm.py --toolchain
	python3 tools/build-native-size.py
tablegen-image: native-llvm utils-image
	python3 tools/build-tablegen-image.py
check-tablegen: kernel tablegen-image
	python3 tools/check-user.py $(QEMU) build/tablegen-test.img

.PHONY: toolchain-image check-toolchain
toolchain-image: native-toolchain utils-image ldso shared-cxx-runtime libc-pie curses libkvm
	python3 tools/build-toolchain-image.py
check-toolchain: kernel toolchain-image
	python3 tools/check-user.py $(QEMU) build/toolchain-test.img

.PHONY: libc-pie
libc-pie: host-make host-rpcgen
	CLANG=$(CLANG) LD_LLD=$(LD_LLD) python3 tools/build-libc.py --pie

.PHONY: memory-image check-memory
memory-image: cross-sdk init-image
	python3 tools/build-memory-image.py
check-memory: kernel memory-image
	python3 tools/check-user.py $(QEMU) build/memory-test.img

.PHONY: vector-image check-vector
vector-image: cross-sdk init-image
	python3 tools/build-vector-image.py
check-vector: kernel vector-image
	python3 tools/check-user.py $(QEMU) build/vector-test.img

.PHONY: build-tools-image check-build-tools
build-tools-image: toolchain-image bootstrap-generators
	python3 tools/build-build-tools-image.py
check-build-tools: kernel build-tools-image
	python3 tools/check-user.py $(QEMU) build/build-tools-test.img --save-image build/native-generators.img

.PHONY: host-yacc bootstrap-generators
host-yacc:
	python3 tools/build-yacc.py
bootstrap-generators: cross-sdk host-make
	python3 tools/build-bootstrap-generators.py

.PHONY: native-library-sources check-native-libraries
native-library-sources:
	python3 tools/build-native-library-sources.py
check-native-libraries: kernel native-library-sources
	python3 tools/check-user.py $(QEMU) build/native-generators.img --library-sources build/native-library-sources.img --save-image build/native-libraries.img

.PHONY: native-csu-sources check-native-csu native-libc-sources check-native-libc
native-csu-sources: native-toolchain host-makefs
	python3 tools/build-native-library-sources.py --with-csu --output build/native-csu-sources.img
check-native-csu: kernel native-csu-sources
	python3 tools/check-user.py $(QEMU) build/native-libraries.img --library-sources build/native-csu-sources.img --require-native-csu --save-image build/native-csu.img
native-libc-sources: native-toolchain host-makefs
	python3 tools/build-native-library-sources.py --with-libc --output build/native-libc-sources.img
check-native-libc: kernel native-libc-sources
	python3 tools/check-user.py $(QEMU) build/native-libraries.img --library-sources build/native-libc-sources.img --require-native-libc --save-image build/native-libc.img

.PHONY: native-pthread-sources check-native-pthread
native-pthread-sources: native-toolchain host-makefs
	python3 tools/build-native-library-sources.py --with-pthread --output build/native-pthread-sources.img
check-native-pthread: kernel native-pthread-sources
	python3 tools/check-user.py $(QEMU) build/native-libraries.img --library-sources build/native-pthread-sources.img --require-native-pthread --save-image build/native-pthread.img

.PHONY: perl-image check-perl
perl-image: bootstrap-tools-image
	python3 tools/build-perl-image.py
check-perl: kernel perl-image
	python3 tools/check-user.py $(QEMU) build/perl-test.img --save-image build/native-perl.img

.PHONY: kernel-config-image check-kernel-config
kernel-config-image: bootstrap-tools-image
	python3 tools/build-kernel-config-image.py
check-kernel-config: kernel kernel-config-image
	python3 tools/check-user.py $(QEMU) build/kernel-config-test.img

.PHONY: native-kernel-image check-native-kernel-build
native-kernel-image: bootstrap-tools-image
	python3 tools/build-kernel-config-image.py --native
check-native-kernel-build: kernel native-kernel-image
	python3 tools/check-user.py $(QEMU) build/kernel-native-test.img --save-image build/native-kernel.img

.PHONY: host-ffs-cat check-ffs-cat
host-ffs-cat: host-makefs
	python3 tools/build-ffs-cat.py
check-ffs-cat: host-ffs-cat
	python3 tools/check-ffs-cat.py

.PHONY: check-network6
check-network6: kernel network-image
	python3 tools/check-network.py $(QEMU) --network-ipv6 --require-interrupt msix

.PHONY: ipc-image check-ipc
ipc-image: cross-sdk storage-image
	python3 tools/build-ipc-image.py
check-ipc: kernel ipc-image
	python3 tools/check-user.py $(QEMU) build/ipc-test.img

.PHONY: filesystems-image check-filesystems
filesystems-image: storage-image
	python3 tools/build-filesystems-image.py
check-filesystems: kernel filesystems-image
	python3 tools/check-filesystems.py $(QEMU)

.PHONY: check-native-kernel-boot
check-native-kernel-boot: check-native-kernel-build host-ffs-cat crypto-image network-image storage-image
	python3 tools/check-native-kernel-boot.py $(QEMU) --storage

.PHONY: pty-image check-pty
pty-image: cross-sdk storage-image
	python3 tools/build-pty-image.py
check-pty: kernel pty-image
	python3 tools/check-user.py $(QEMU) build/pty-test.img

.PHONY: bpf-image check-bpf
bpf-image: cross-sdk storage-image
	python3 tools/build-bpf-image.py
check-bpf: kernel bpf-image
	python3 tools/check-user.py $(QEMU) build/bpf-test.img

.PHONY: libpcap tcpdump-image check-tcpdump
libpcap: host-make host-yacc
	CLANG=$(CLANG) python3 tools/build-libpcap.py
tcpdump-image: bpf-image
	python3 tools/build-tcpdump-image.py
check-tcpdump: kernel tcpdump-image
	python3 tools/check-user.py $(QEMU) build/tcpdump-test.img

.PHONY: vnd-image check-vnd
vnd-image: storage-image
	python3 tools/build-vnd-image.py
check-vnd: kernel vnd-image host-ffs-cat
	python3 tools/check-vnd.py $(QEMU)

.PHONY: newfs-image check-newfs
newfs-image: vnd-image
	python3 tools/build-newfs-image.py
check-newfs: kernel newfs-image
	python3 tools/check-user.py $(QEMU) build/newfs-test.img

.PHONY: gpt-newfs-image check-gpt-newfs
gpt-newfs-image: vnd-image
	python3 tools/build-newfs-image.py --gpt
check-gpt-newfs: kernel gpt-newfs-image host-ffs-cat
	python3 tools/check-user.py $(QEMU) build/gpt-newfs-test.img --log-prefix gpt-newfs --save-image build/gpt-newfs-result.img
	python3 tools/check-gpt-image.py

.PHONY: efi-probe check-efi-probe
efi-probe:
	python3 tools/build-efi-probe.py
check-efi-probe: efi-probe check-gpt-newfs
	python3 tools/check-efi-probe.py $(QEMU)

.PHONY: efi-loader efi-kernel-media check-efi-kernel
efi-loader:
	python3 tools/build-efi-probe.py --loader
efi-kernel-media: efi-loader check-gpt-newfs
	python3 tools/build-efi-kernel-media.py
check-efi-kernel: efi-kernel-media crypto-image
	python3 tools/check-user.py $(QEMU) build/crypto-test.img --efi-media build/efi-kernel-media.img --require-efi-entropy --log-prefix efi-kernel-crypto

.PHONY: check-efi-devices
check-efi-devices: efi-kernel-media crypto-image network-image storage-image
	python3 tools/check-efi-kernel.py $(QEMU) --storage

.PHONY: efi-ffs-image check-efi-ffs
efi-ffs-image: efi-loader check-gpt-newfs crypto-image
	python3 tools/build-efi-ffs-image.py
check-efi-ffs: efi-ffs-image
	python3 tools/check-user.py $(QEMU) build/efi-ffs/crypto-test.img --efi-media build/efi-ffs/efi-media.img --require-efi-entropy --require-efi-ffs --log-prefix efi-ffs --require-auto-root

.PHONY: efi-gpt-image check-efi-gpt
efi-gpt-image: efi-loader check-gpt-newfs crypto-image
	python3 tools/build-efi-gpt-image.py
check-efi-gpt: efi-gpt-image
	python3 tools/check-efi-gpt.py $(QEMU)

.PHONY: efi-gpt2-image check-efi-gpt2
efi-gpt2-image: efi-loader check-gpt-newfs crypto-image
	python3 tools/build-efi-gpt-image.py --ffs-version 2
check-efi-gpt2: efi-gpt2-image
	python3 tools/check-user.py $(QEMU) build/efi-gpt2/crypto-test.img --efi-boot-root --require-efi-ffs --require-efi-ffs-version 2 --require-auto-root --require-efi-entropy --require-root-fsck --log-prefix efi-ffs2

.PHONY: check-pci-bridge-efi
check-pci-bridge-efi: efi-gpt2-image
	python3 tools/check-user.py $(QEMU) build/efi-gpt2/crypto-test.img --disk-bridge --efi-boot-root --require-efi-ffs --require-efi-ffs-version 2 --require-auto-root --require-efi-entropy --require-root-fsck --require-interrupt msix --log-prefix pci-bridge-efi

.PHONY: check-vioscsi-efi-gpt
check-vioscsi-efi-gpt: efi-gpt2-image
	python3 tools/check-user.py $(QEMU) build/efi-gpt2/crypto-test.img --disk-device vioscsi --efi-boot-root --require-efi-ffs --require-efi-ffs-version 2 --require-auto-root --require-efi-entropy --require-root-fsck --require-interrupt msix --log-prefix vioscsi-efi-gpt

.PHONY: check-vioscsi-root
check-vioscsi-root: efi-gpt2-image
	python3 tools/check-vioscsi-root.py $(QEMU)

.PHONY: native-efi-updates check-native-efi-build check-native-efi-boot
native-efi-updates:
	python3 tools/build-native-efi-updates.py
check-native-efi-build: check-native-kernel-build native-efi-updates
	python3 tools/check-user.py $(QEMU) build/native-kernel.img --source-image build/native-efi-updates.img --require-native-efi --memory-mib 8192 --save-image build/native-efi.img
check-native-efi-boot: check-native-efi-build check-gpt-newfs crypto-image host-ffs-cat
	python3 tools/check-native-efi.py $(QEMU)

.PHONY: extent-image check-extent
extent-image: cross-sdk storage-image
	python3 tools/build-extent-image.py
check-extent: kernel extent-image
	python3 tools/check-user.py $(QEMU) build/extent-test.img

.PHONY: futex-image check-futex
futex-image: cross-sdk storage-image
	python3 tools/build-futex-image.py
check-futex: kernel futex-image
	python3 tools/check-user.py $(QEMU) build/futex-test.img

.PHONY: check-installer-md
check-installer-md: kernel efi-loader check-gpt-newfs crypto-image host-ffs-cat
	python3 tools/build-base-programs.py installboot
	python3 tools/build-installboot-image.py --installer-md --loader build/efi-loader/BOOTLOONGARCH64.EFI
	python3 tools/check-user.py $(QEMU) build/installer-md/installboot-test.img --require-installer-md --log-prefix installer-md

.PHONY: check-installboot
check-installboot: efi-loader check-gpt-newfs crypto-image host-ffs-cat
	python3 tools/build-base-programs.py installboot
	python3 tools/check-installboot.py $(QEMU)

.PHONY: check-upstream-baseline
check-upstream-baseline:
	python3 tools/check-upstream-baseline.py

.PHONY: makedev-image check-makedev
makedev-image: cross-sdk storage-image bootstrap-generators
	python3 tools/build-base-programs.py mknod
	python3 tools/build-makedev-image.py
check-makedev: kernel makedev-image
	python3 tools/check-user.py $(QEMU) build/makedev-test.img --save-image build/makedev-result.img

.PHONY: compiler-build-image check-compiler-build
compiler-build-image: world-build-image
	python3 tools/build-compiler-image.py
check-compiler-build: kernel compiler-build-image
	python3 tools/check-user.py $(QEMU) build/compiler-build-test.img --save-image build/native-compiler-result.img

.PHONY: libevent dhcp-image check-dhcp
libevent: host-make
	CLANG=$(CLANG) LD_LLD=$(LD_LLD) python3 tools/build-libevent.py
dhcp-image: network-image
	python3 tools/build-dhcp-image.py
check-dhcp: kernel dhcp-image
	python3 tools/check-network.py $(QEMU) --network-dhcp --log-prefix dhcp-virtio
	python3 tools/check-network.py $(QEMU) --network-dhcp --nic-device e1000 --log-prefix dhcp-em

.PHONY: check-dhcp-em-pcie
check-dhcp-em-pcie: kernel dhcp-image
	python3 tools/check-network.py $(QEMU) --network-dhcp --nic-device e1000e --log-prefix dhcp-em-pcie

.PHONY: check-dhcp-re
check-dhcp-re: kernel dhcp-image
	python3 tools/check-network.py $(QEMU) --network-dhcp --nic-device rtl8139 --log-prefix re-dhcp

.PHONY: gpu-image check-gpu
gpu-image: init-image
	python3 tools/build-gpu-image.py
check-gpu: kernel gpu-image
	python3 tools/check-user.py $(QEMU) build/gpu-test.img
