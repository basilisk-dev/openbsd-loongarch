/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <fenv.h>

#define FLAGS (0x1fU << 16)
#define CAUSES (0x1fU << 24)
#define ROUND (3U << 8)
fenv_t __fe_dfl_env = 0;
static inline unsigned int
get(void)
{
	unsigned int v;
	__asm volatile("movfcsr2gr %0, $fcsr0" : "=r"(v));
	return v;
}
static inline void
set(unsigned int v)
{
	__asm volatile("movgr2fcsr $fcsr0, %0" :: "r"(v) : "memory");
}
int feclearexcept(int e) {
	unsigned int bits = e & FE_ALL_EXCEPT;
	set(get() & ~((bits << 16) | (bits << 24))); return 0;
}
DEF_STD(feclearexcept);
int fegetexceptflag(fexcept_t *p, int e) {
	*p = (get() >> 16) & e & FE_ALL_EXCEPT; return 0;
}
int fesetexceptflag(const fexcept_t *p, int e) {
	unsigned int bits = e & FE_ALL_EXCEPT;
	set((get() & ~((bits << 16) | (bits << 24))) | ((*p & bits) << 16));
	return 0;
}
DEF_STD(fesetexceptflag);
int fetestexcept(int e) { return (get() >> 16) & e & FE_ALL_EXCEPT; }
DEF_STD(fetestexcept);
int fegetround(void) { return (get() >> 8) & 3; }
DEF_STD(fegetround);
int fesetround(int r) {
	if ((unsigned)r > 3) return -1;
	set((get() & ~ROUND) | ((unsigned)r << 8)); return 0;
}
DEF_STD(fesetround);
int fegetenv(fenv_t *p) { *p = get(); return 0; }
DEF_STD(fegetenv);
int fesetenv(const fenv_t *p) { set(*p); return 0; }
DEF_STD(fesetenv);
int feholdexcept(fenv_t *p) {
	*p = get(); set(*p & ~(FLAGS | CAUSES | FE_ALL_EXCEPT)); return 0;
}
DEF_STD(feholdexcept);
/* Arithmetic raises exceptions even when traps are enabled; merely setting
 * sticky flags would not implement feraiseexcept's trapping semantics. */
int feraiseexcept(int e) {
	volatile double zero = 0.0, one = 1.0, large = 0x1p1023, small = 0x1p-1022;
	volatile double result = 0.0;
	if (e & FE_INVALID) result = zero / zero;
	if (e & FE_DIVBYZERO) result = one / zero;
	if (e & FE_OVERFLOW) result = large * large;
	if (e & FE_UNDERFLOW) result = small * small;
	if (e & FE_INEXACT) result = one / 3.0;
	(void)result;
	return 0;
}
DEF_STD(feraiseexcept);
int feupdateenv(const fenv_t *p) {
	unsigned int flags = (get() >> 16) & FE_ALL_EXCEPT;
	fesetenv(p); return feraiseexcept(flags);
}
DEF_STD(feupdateenv);
int feenableexcept(int e) {
	unsigned int old = get(); set(old | (e & FE_ALL_EXCEPT));
	return old & FE_ALL_EXCEPT;
}
int fedisableexcept(int e) {
	unsigned int old = get(); set(old & ~(e & FE_ALL_EXCEPT));
	return old & FE_ALL_EXCEPT;
}
int fegetexcept(void) { return get() & FE_ALL_EXCEPT; }
