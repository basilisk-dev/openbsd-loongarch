/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <cstdio>
#include <exception>
#include <stdexcept>
#include <thread>

#define NOINLINE __attribute__((noinline))
static thread_local int live;
static thread_local int destroyed;

struct guard {
	guard() { ++live; }
	~guard() { --live; ++destroyed; }
};

struct base {
	virtual ~base() = default;
	virtual int value() const = 0;
};

struct failure : std::runtime_error, base {
	int code;
	explicit failure(int n) : std::runtime_error("loongarch unwind"), code(n) {}
	int value() const override { return code; }
};

NOINLINE static void
unwind(unsigned depth)
{
	guard g;
	volatile unsigned char frame[129];
	frame[depth] = depth;
	if (depth == 0)
		throw failure(73);
	unwind(depth - 1);
	/* Retain work after the call so these are real unwind frames. */
	if (frame[depth] != depth)
		std::terminate();
}

NOINLINE static bool
run()
{
	live = destroyed = 0;
	std::exception_ptr saved;
	try {
		unwind(12);
		return false;
	} catch (const base &e) {
		if (e.value() != 73 || live != 0 || destroyed != 13)
			return false;
		saved = std::current_exception();
	}
	try {
		std::rethrow_exception(saved);
	} catch (const failure &e) {
		return e.code == 73 && live == 0 && destroyed == 13;
	}
	return false;
}

int
main()
{
	if (!run())
		return 1;
	bool passed = false;
	std::thread worker([&passed] { passed = run(); });
	worker.join();
	if (!passed || live != 0 || destroyed != 13)
		return 2;
	std::puts("COMPILER_RETURN_CXX_OK");
	return 0;
}
