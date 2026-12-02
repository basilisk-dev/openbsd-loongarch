/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/kernel.h>
#include <sys/systm.h>
#include <sys/clockintr.h>
#include <sys/evcount.h>
#include <sys/timetc.h>
#include <machine/timer.h>

static struct evcount clock_count;
static const struct intrclock timer_intrclock = {
	.ic_rearm = loongarch_timer_rearm,
	.ic_trigger = loongarch_timer_trigger,
};

static u_int
timer_get_timecount(struct timecounter *tc)
{
	return cpu_counter();
}

static struct timecounter timer_timecounter = {
	.tc_get_timecount = timer_get_timecount,
	.tc_counter_mask = 0xffffffff,
	.tc_name = "stable",
	.tc_quality = 0,
};

static void
timer_intr(void *arg, struct trapframe *tf)
{
	loongarch_timer_stop();
	clockintr_dispatch(tf);
	evcount_inc(&clock_count);
}

void
cpu_initclocks(void)
{
	loongarch_timer_init();
	loongarch_timer_stop();
	timer_timecounter.tc_frequency = loongarch_timer_frequency;
	tc_init(&timer_timecounter);
	stathz = hz;
	profhz = stathz * 10;
	statclock_is_randomized = 1;
	evcount_attach(&clock_count, "clock", NULL);
	evcount_percpu(&clock_count);
}

void
cpu_startclock(void)
{
	/* Each CPU owns its interrupt table and local timer. Global clock and
	 * event-counter setup belongs to cpu_initclocks() on the boot CPU.
	 */
	loongarch_timer_stop();
	loongarch_cpu_intr_establish(11, IPL_CLOCK, timer_intr, NULL);
	clockintr_cpu_init(&timer_intrclock);
	clockintr_trigger();
}

void
setstatclockrate(int newhz)
{
	/* As on riscv64, MI clockintr manages profiling/statclock scheduling. */
	(void)newhz;
}
