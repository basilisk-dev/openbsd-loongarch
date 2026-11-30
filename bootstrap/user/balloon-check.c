/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/mman.h>
#include <sys/resource.h>
#include <err.h>
#include <stdint.h>
#include <stdio.h>
#include <unistd.h>
#define REQUIRE(x) do { if (!(x)) errx(1, "line %d: %s", __LINE__, #x); } while (0)
#define SIZE (64UL * 1024 * 1024)
static uint64_t pattern(size_t i) { return 0x9173abcdef123456ULL ^ (i * 0x100000001b3ULL); }
int main(void) {
	volatile uint64_t *p;
	char response;
	struct rlimit limit;
	REQUIRE(getrlimit(RLIMIT_DATA, &limit) == 0);
	limit.rlim_cur = 512UL * 1024 * 1024;
	REQUIRE(setrlimit(RLIMIT_DATA, &limit) == 0);
	p = mmap(NULL, SIZE, PROT_READ|PROT_WRITE, MAP_PRIVATE|MAP_ANON, -1, 0);
	REQUIRE(p != MAP_FAILED);
	for (size_t i = 0; i < SIZE / sizeof(*p); i++) p[i] = pattern(i);
	puts("BALLOON_READY");
	fflush(stdout);
	REQUIRE(read(STDIN_FILENO, &response, 1) == 1 && response == '\n');
	for (size_t i = 0; i < SIZE / sizeof(*p); i++) REQUIRE(p[i] == pattern(i));
	REQUIRE(munmap((void *)p, SIZE) == 0);
	/* Fault and verify 320 MiB after deflation, exceeding the low target. */
	p = mmap(NULL, 5 * SIZE, PROT_READ|PROT_WRITE, MAP_PRIVATE|MAP_ANON, -1, 0);
	REQUIRE(p != MAP_FAILED);
	for (size_t i = 0; i < 5 * SIZE / sizeof(*p); i += 512) p[i] = pattern(i);
	for (size_t i = 0; i < 5 * SIZE / sizeof(*p); i += 512) REQUIRE(p[i] == pattern(i));
	REQUIRE(munmap((void *)p, 5 * SIZE) == 0);
	puts("BALLOON_OK: live memory intact and returned pages usable");
	return 0;
}
