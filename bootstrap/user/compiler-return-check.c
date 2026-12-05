/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <stdlib.h>
#include <setjmp.h>
#include <signal.h>
#include <stdarg.h>
#include <stdio.h>

#define NOINLINE __attribute__((noinline))
static jmp_buf jump;
static volatile sig_atomic_t signalled;
struct triple { long a, b, c; };

NOINLINE long
leaf(long a, long b)
{
	return a * 7 + b;
}

NOINLINE long
array(long seed)
{
	volatile unsigned char data[64];
	long sum = 0;
	for (int i = 0; i < 64; i++) {
		data[i] = (seed + i) & 255;
		sum += data[i];
	}
	return sum;
}

NOINLINE long
nonleaf(long x)
{
	return leaf(x, 5) + array(x);
}

NOINLINE long
stack_args(long a, long b, long c, long d, long e, long f, long g,
    long h, long i, long j, long k, long l)
{
	return a + 2*b + 3*c + 4*d + 5*e + 6*f + 7*g + 8*h +
	    9*i + 10*j + 11*k + 12*l;
}

NOINLINE double
fp_args(double a, double b, double c, double d, double e, double f,
    double g, double h, double i, double j)
{
	return a + b + c + d + e + f + g + h + i + j;
}

NOINLINE struct triple
aggregate(struct triple x, long n)
{
	x.a += n;
	x.b = leaf(x.b, n);
	x.c -= n;
	return x;
}

NOINLINE long
variadic(int n, ...)
{
	va_list ap;
	long sum = 0;
	va_start(ap, n);
	for (int i = 0; i < n; i++)
		sum += va_arg(ap, long);
	va_end(ap);
	return sum;
}

NOINLINE long
dynamic_stack(unsigned n)
{
	volatile unsigned char *p = alloca(n);
	long sum = 0;
	for (unsigned i = 0; i < n; i++)
		p[i] = i & 255;
	for (unsigned i = 0; i < n; i++)
		sum += p[i];
	return sum + leaf(n, 1);
}

NOINLINE long
recursive(long n)
{
	volatile long saved = n;
	if (n == 0)
		return 0;
	return recursive(n - 1) + saved;
}

NOINLINE void
jump_out(void)
{
	volatile unsigned char data[64];
	data[0] = 23;
	longjmp(jump, data[0]);
}

static void
handler(int sig)
{
	signalled = sig;
}

int
main(void)
{
	struct triple x = aggregate((struct triple){ 3, 4, 5 }, 2);
	if (leaf(3, 4) != 25 || array(10) != 2656 || nonleaf(3) != 2234)
		return 1;
	if (stack_args(1,2,3,4,5,6,7,8,9,10,11,12) != 650 ||
	    fp_args(1,2,3,4,5,6,7,8,9,10) != 55.0 ||
	    x.a != 5 || x.b != 30 || x.c != 3)
		return 2;
	if (variadic(12, 1L,2L,3L,4L,5L,6L,7L,8L,9L,10L,11L,12L) != 78 ||
	    dynamic_stack(513) != 68872 || recursive(32) != 528)
		return 3;
	switch (setjmp(jump)) {
	case 0:
		jump_out();
		return 4;
	case 23:
		break;
	default:
		return 5;
	}
	if (signal(SIGUSR1, handler) == SIG_ERR || raise(SIGUSR1) != 0 ||
	    signalled != SIGUSR1 || nonleaf(3) != 2234)
		return 6;
	puts("COMPILER_RETURN_PROGRAM_OK");
	return 0;
}
