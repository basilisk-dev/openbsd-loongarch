/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <machine/cpufunc.h>
#include <machine/timer.h>

uint64_t loongarch_timer_frequency;
uint64_t loongarch_timer_max_ticks;

void
loongarch_timer_init(void)
{
	uint64_t base = cpucfg(4), ratio = cpucfg(5);
	unsigned int bits = ((csr_read(LA_CSR_PRCFG1) >> 4) & 0xff) + 1;
	unsigned int mult = ratio & 0xffff, div = ratio >> 16;

	if (base == 0 || mult == 0 || div == 0 || bits < 3 || bits > 64)
		panic("timer: invalid CPU frequency or timer width");
	loongarch_timer_frequency = base * mult / div;
	if (loongarch_timer_frequency == 0)
		panic("timer: zero counter frequency");
	/* A bounded interval keeps nanosecond conversion in 64-bit arithmetic. */
	if (bits > 32)
		bits = 32;
	loongarch_timer_max_ticks = ((1ULL << bits) - 1) & ~3ULL;
}

uint64_t
loongarch_timer_ticks(uint64_t nsecs)
{
	uint64_t ticks, limit;

	KASSERT(loongarch_timer_frequency != 0);
	limit = loongarch_timer_max_ticks * 1000000000ULL / loongarch_timer_frequency;
	if (nsecs >= limit)
		return loongarch_timer_max_ticks;
	ticks = (nsecs * loongarch_timer_frequency + 999999999ULL) / 1000000000ULL;
	ticks = (ticks + 3) & ~3ULL;
	return ticks < 4 ? 4 : ticks;
}

void
loongarch_timer_rearm(void *arg, uint64_t nsecs)
{
	unsigned long state = intr_disable();

	(void)arg;
	csr_write(LA_CSR_TCFG, 0);
	csr_write(LA_CSR_TICLR, LA_TICLR_CLR);
	csr_write(LA_CSR_TCFG, loongarch_timer_ticks(nsecs) | LA_TCFG_EN);
	intr_restore(state);
}

void
loongarch_timer_trigger(void *arg)
{
	loongarch_timer_rearm(arg, 0);
}

void
loongarch_timer_stop(void)
{
	csr_write(LA_CSR_TCFG, 0);
	csr_write(LA_CSR_TICLR, LA_TICLR_CLR);
}

void
delay(unsigned int us)
{
	uint64_t start, ticks, freq;

	if (loongarch_timer_frequency == 0)
		loongarch_timer_init();
	freq = loongarch_timer_frequency;
	/* Quotient/remainder form avoids overflowing us * freq. */
	ticks = (uint64_t)us * (freq / 1000000) +
	    ((uint64_t)us * (freq % 1000000) + 999999) / 1000000;
	start = cpu_counter();
	while (cpu_counter() - start < ticks)
		CPU_BUSY_CYCLE();
}
