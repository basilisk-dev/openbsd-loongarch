/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/device.h>
#include <sys/softintr.h>
#include <sys/reboot.h>
#include <machine/bus.h>

int cold = 1;

void
cpu_configure(void)
{
	splhigh();
	softintr_init();
	bus_dma_init();
	if (config_rootfound("mainbus", NULL) == NULL)
		panic("cpu_configure: no root bus");
	cold = 0;
	spl0();
	intr_enable();
}

void
device_register(struct device *dev, void *aux)
{
	/* MI setroot matches the loader-supplied disklabel UID after attachment. */
	(void)dev;
	(void)aux;
}

const struct nam2blk nam2blk[] = {
	{"wd", 0}, {"sd", 4}, {"cd", 6}, {"rd", 8}, {"vnd", 14},
	{NULL, -1}
};

void
diskconf(void)
{
	/* MI root selection uses bootduid, with an interactive fallback when
	 * no matching disk is available. Crash-dump placement remains pending. */
	setroot(NULL, 0, RB_USERREQ);
}
