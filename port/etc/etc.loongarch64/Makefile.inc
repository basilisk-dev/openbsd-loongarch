# LoongArch64 release artifacts. GENERIC.MP awaits SMP support.
bootblocks:
	cp -p ${DESTDIR}/usr/mdec/BOOTLOONGARCH64.EFI ${RELEASEDIR}

MDEXT=	bsd.rd BOOTLOONGARCH64.EFI miniroot${OSrev}.img
