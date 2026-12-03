# LoongArch64 release artifacts; kernel selection is handled by release staging.
bootblocks:
	cp -p ${DESTDIR}/usr/mdec/BOOTLOONGARCH64.EFI ${RELEASEDIR}

MDEXT=	bsd.rd BOOTLOONGARCH64.EFI miniroot${OSrev}.img
