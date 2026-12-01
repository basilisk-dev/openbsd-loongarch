/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/wait.h>
#include <err.h>
#include <fenv.h>
#include <math.h>
#include <signal.h>
#include <stdio.h>
#include <unistd.h>
#ifdef NATIVE_SHARED_CHECK
#include <link.h>
#include <string.h>
static int loaded_math(struct dl_phdr_info *info, size_t size, void *arg) {
	(void)size;
	if (info->dlpi_name &&
	    strstr(info->dlpi_name, "/tmp/native-tools/usr/lib/libm.so."))
		*(int *)arg = 1;
	return 0;
}
#endif
#define REQUIRE(x) do { if (!(x)) errx(1, "line %d: %s", __LINE__, #x); } while (0)
static int expected_code;
static void trapped(int sig, siginfo_t *info, void *context) {
	(void)context;
	_exit(sig == SIGFPE && info->si_code == expected_code ? 42 : 43);
}
int main(void) {
#ifdef NATIVE_SHARED_CHECK
	int native_math_loaded = 0;
	dl_iterate_phdr(loaded_math, &native_math_loaded);
	REQUIRE(native_math_loaded);
#endif
	fenv_t saved, held;
	fexcept_t flags;
	volatile double x = 2.25;
	volatile long double lx = 4.0L;
	REQUIRE(fegetenv(&saved) == 0);
	REQUIRE(fesetenv(FE_DFL_ENV) == 0);
	REQUIRE(fegetround() == FE_TONEAREST && fegetexcept() == 0);
	REQUIRE(sqrt(x) == 1.5 && sqrtl(lx) == 2.0L);
	REQUIRE(fabs(sin(x) - 0.7780731968879212) < 1e-15);
	REQUIRE(fabsl(logl(lx) - 1.386294361119890618834464242916353136L) < 1e-32L);
	REQUIRE(fesetround(FE_UPWARD) == 0 && rint(x) == 3.0);
	REQUIRE(fesetround(FE_DOWNWARD) == 0 && rint(x) == 2.0);
	REQUIRE(fesetround(FE_TOWARDZERO) == 0 && rint(-x) == -2.0);
	REQUIRE(fesetround(4) == -1 && fegetround() == FE_TOWARDZERO);
	REQUIRE(fesetenv(FE_DFL_ENV) == 0);
	REQUIRE(feraiseexcept(FE_INVALID | FE_DIVBYZERO) == 0);
	REQUIRE(fetestexcept(FE_ALL_EXCEPT) == (FE_INVALID | FE_DIVBYZERO));
	REQUIRE(fegetexceptflag(&flags, FE_ALL_EXCEPT) == 0);
	REQUIRE(feclearexcept(FE_INVALID) == 0 && fetestexcept(FE_ALL_EXCEPT) == FE_DIVBYZERO);
	REQUIRE(fesetexceptflag(&flags, FE_INVALID) == 0);
	REQUIRE(feholdexcept(&held) == 0 && fetestexcept(FE_ALL_EXCEPT) == 0 && fegetexcept() == 0);
	REQUIRE(feraiseexcept(FE_INEXACT) == 0);
	REQUIRE(feupdateenv(&held) == 0);
	REQUIRE(fetestexcept(FE_ALL_EXCEPT) == (FE_INVALID | FE_DIVBYZERO | FE_INEXACT));
	REQUIRE(fesetenv(FE_DFL_ENV) == 0);
	const int exceptions[] = { FE_INVALID, FE_DIVBYZERO, FE_OVERFLOW, FE_UNDERFLOW, FE_INEXACT };
	const int codes[] = { FPE_FLTINV, FPE_FLTDIV, FPE_FLTOVF, FPE_FLTUND, FPE_FLTRES };
	for (unsigned i = 0; i < 5; i++) {
		int status;
		pid_t child = fork();
		REQUIRE(child != -1);
		if (child == 0) {
			struct sigaction sa = { .sa_sigaction = trapped, .sa_flags = SA_SIGINFO };
			expected_code = codes[i];
			sigemptyset(&sa.sa_mask);
			REQUIRE(sigaction(SIGFPE, &sa, NULL) == 0);
			REQUIRE(feenableexcept(exceptions[i]) == 0);
			REQUIRE(fegetexcept() == exceptions[i]);
			REQUIRE(feholdexcept(&held) == 0 && fegetexcept() == 0);
			REQUIRE(fesetenv(&held) == 0 && fegetexcept() == exceptions[i]);
			feraiseexcept(exceptions[i]);
			_exit(44);
		}
		REQUIRE(waitpid(child, &status, 0) == child);
		REQUIRE(WIFEXITED(status) && WEXITSTATUS(status) == 42);
	}
	REQUIRE(feenableexcept(FE_ALL_EXCEPT) == 0);
	REQUIRE(fedisableexcept(FE_ALL_EXCEPT) == FE_ALL_EXCEPT && fegetexcept() == 0);
	REQUIRE(fesetenv(&saved) == 0);
	puts("MATH_OK: libm, binary128, rounding, flags and five SIGFPE traps");
	return 0;
}
