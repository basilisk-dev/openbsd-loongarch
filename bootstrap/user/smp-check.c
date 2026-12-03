/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/types.h>
#include <sys/mman.h>
#include <sys/sysctl.h>
#include <sys/sched.h>
#include <sys/wait.h>
#include <err.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <unistd.h>

#define PAGES 512
#define MAXWORKERS 8
static double
seconds(void)
{
	struct timespec ts;
	if (clock_gettime(CLOCK_MONOTONIC, &ts)) err(1, "clock_gettime");
	return ts.tv_sec + ts.tv_nsec / 1e9;
}

static uint64_t
user_ticks(int cpu)
{
	int mib[] = { CTL_KERN, KERN_CPTIME2, cpu };
	uint64_t ticks[CPUSTATES];
	size_t size = sizeof(ticks);
	if (sysctl(mib, 3, ticks, &size, NULL, 0) || size != sizeof(ticks))
		err(1, "cp_time2 cpu %d", cpu);
	return ticks[CP_USER];
}

static void
worker(unsigned int id, uint64_t *base, size_t pagesize, int start)
{
	char token;
	unsigned int rounds = 0;
	uint64_t *map;
	volatile double sum = 0;
	uint64_t additions = 0;
	if (read(start, &token, 1) != 1) errx(1, "start barrier");
	close(start);
	double end = seconds() + 10;
	do {
		/* Every worker inherits identical private pages; writes must COW. */
		for (unsigned int page = 0; page < PAGES; page++) {
			size_t word = page * pagesize / sizeof(*base);
			uint64_t old = rounds ? ((uint64_t)id << 32) | (rounds - 1) : page;
			if (base[word] != old) errx(1, "private/COW contents");
			base[word] = ((uint64_t)id << 32) | rounds;
		}
		map = mmap(NULL, pagesize * 8, PROT_READ | PROT_WRITE,
		    MAP_PRIVATE | MAP_ANON, -1, 0);
		if (map == MAP_FAILED) err(1, "mmap");
		for (size_t word = 0; word < pagesize; word++) map[word] = word ^ id ^ rounds;
		if (mprotect(map, pagesize * 8, PROT_READ)) err(1, "mprotect");
		for (size_t word = 0; word < pagesize; word++)
			if (map[word] != (word ^ id ^ rounds)) errx(1, "mapping contents");
		if (munmap(map, pagesize * 8)) err(1, "munmap");
		/* Exact binary arithmetic survives timer preemption and migration. */
		for (unsigned int i = 0; i < 200000; i++) sum += 0.5;
		additions += 200000;
		if (sum != additions * 0.5) errx(1, "floating-point context");
		rounds++;
	} while (seconds() < end || rounds < 8);
	_exit(0);
}

int
main(int argc, char **argv)
{
	int mib[] = { CTL_HW, HW_NCPUONLINE }, online, gate[2];
	size_t size = sizeof(online), pagesize = getpagesize();
	uint64_t before[4], *base;
	pid_t children[MAXWORKERS];
	int expected = argc == 2 ? atoi(argv[1]) : 0;
	if (expected != 2 && expected != 4) errx(1, "expected CPU count 2 or 4");
	if (sysctl(mib, 2, &online, &size, NULL, 0)) err(1, "ncpuonline");
	if (online != expected) errx(1, "online CPUs %d expected %d", online, expected);
	for (int cpu = 0; cpu < online; cpu++) before[cpu] = user_ticks(cpu);
	base = mmap(NULL, PAGES * pagesize, PROT_READ | PROT_WRITE,
	    MAP_PRIVATE | MAP_ANON, -1, 0);
	if (base == MAP_FAILED || pipe(gate)) err(1, "setup");
	for (unsigned int page = 0; page < PAGES; page++)
		base[page * pagesize / sizeof(*base)] = page;
	for (int i = 0; i < online * 2; i++) {
		children[i] = fork();
		if (children[i] == -1) err(1, "fork");
		if (children[i] == 0) {
			close(gate[1]);
			worker(i + 1, base, pagesize, gate[0]);
		}
	}
	close(gate[0]);
	for (int i = 0; i < online * 2; i++)
		if (write(gate[1], "x", 1) != 1) err(1, "start worker");
	close(gate[1]);
	for (int i = 0; i < online * 2; i++) {
		int status;
		if (waitpid(children[i], &status, 0) != children[i] ||
		    !WIFEXITED(status) || WEXITSTATUS(status)) errx(1, "worker %d failed", i);
	}
	for (unsigned int page = 0; page < PAGES; page++)
		if (base[page * pagesize / sizeof(*base)] != page) errx(1, "parent COW contents");
	for (int cpu = 0; cpu < online; cpu++) {
		uint64_t after = user_ticks(cpu);
		if (after <= before[cpu]) errx(1, "CPU %d ran no sampled user work", cpu);
		printf("SMP_CPU_WORK: cpu %d user ticks %llu\n", cpu,
		    (unsigned long long)(after - before[cpu]));
	}
	if (munmap(base, PAGES * pagesize)) err(1, "parent munmap");
	printf("SMP_USER_OK: %d CPUs, %d workers, COW, mappings and FP\n", online, online * 2);
	return 0;
}
