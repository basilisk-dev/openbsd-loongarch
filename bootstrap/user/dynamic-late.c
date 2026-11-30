/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
extern void dynamic_event(int);
static int value = 5;
__attribute__((constructor)) static void prepare(void) { dynamic_event(1); }
__attribute__((destructor)) static void finish(void) { dynamic_event(2); }
int late_function(int x) { return x + value; }
