/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/types.h>
#include <sys/wait.h>
#include <err.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <unistd.h>

long checked_sum(long, long, long, long, long, long, long, long);
long checked_call(void);
void checked_bad_cookie(void), checked_bad_return(void);
extern uint64_t __retguard_checked_sum;
static volatile sig_atomic_t signals;

static void
handler(int sig)
{
	(void)sig;
	signals++;
}

long
return_check_helper(void)
{
	if (raise(SIGUSR1) != 0)
		err(1, "raise");
	return 0x12345678;
}

static void
mismatch(void (*function)(void))
{
	int status;
	pid_t child = fork();
	if (child == -1)
		err(1, "fork");
	if (child == 0) {
		function();
		_exit(99);
	}
	if (waitpid(child, &status, 0) != child || !WIFSIGNALED(status) ||
	    WTERMSIG(status) != SIGTRAP)
		errx(1, "return check mismatch did not stop at the trap");
}

int
main(void)
{
	if (__retguard_checked_sum == 0)
		errx(1, "assembly cookie was not initialized by the loader");
	if (signal(SIGUSR1, handler) == SIG_ERR)
		err(1, "signal");
	if (checked_sum(1, 2, 3, 4, 5, 6, 7, 8) != 36 ||
	    checked_call() != 0x12345678 || signals != 1)
		errx(1, "argument, result, saved cookie or signal state mismatch");
	mismatch(checked_bad_cookie);
	mismatch(checked_bad_return);
	puts("ASM_RETURN_CHECK_OK");
	return 0;
}
