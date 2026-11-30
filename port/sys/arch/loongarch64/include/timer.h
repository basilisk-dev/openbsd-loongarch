/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#ifndef _MACHINE_TIMER_H_
#define _MACHINE_TIMER_H_
extern uint64_t loongarch_timer_frequency;
extern uint64_t loongarch_timer_max_ticks;
void loongarch_timer_init(void);
uint64_t loongarch_timer_ticks(uint64_t);
void loongarch_timer_rearm(void *, uint64_t);
void loongarch_timer_trigger(void *);
void loongarch_timer_stop(void);
#endif
