/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/types.h>
#include <sys/queue.h>
#include <sys/gmon.h>
#include <sys/sysctl.h>
#include <sys/wait.h>
#include <err.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

static void
readprof(int cpu, int op, void *buffer, size_t size)
{
	int mib[] = { CTL_KERN, KERN_PROF, op, cpu };
	size_t actual = size;
	if (sysctl(mib, 4, buffer, &actual, NULL, 0) == -1)
		err(1, "read profiling cpu %d op %d", cpu, op);
	if (actual != size)
		errx(1, "unexpected profiling buffer size");
}

static void
state(int cpu, int wanted)
{
	int mib[] = { CTL_KERN, KERN_PROF, GPROF_STATE, cpu }, actual;
	if (sysctl(mib, 4, NULL, NULL, &wanted, sizeof(wanted)) == -1)
		err(1, "set profiling state cpu %d", cpu);
	readprof(cpu, GPROF_STATE, &actual, sizeof(actual));
	if (actual != wanted)
		errx(1, "profiling state did not change");
}

static void
inspect(int cpu, int empty)
{
	struct gmonparam p;
	struct tostruct *arcs;
	u_short *ticks;
	uint64_t calls = 0, samples = 0;
	size_t i;
	readprof(cpu, GPROF_GMONPARAM, &p, sizeof(p));
	if (p.state != GMON_PROF_OFF || p.highpc <= p.lowpc ||
	    p.tossize == 0 || p.tossize > 16*1024*1024 ||
	    p.kcountsize == 0 || p.kcountsize > 128*1024*1024 ||
	    p.tossize % sizeof(*arcs) || p.kcountsize % sizeof(*ticks))
		errx(1, "invalid profiling metadata cpu %d", cpu);
	arcs = malloc(p.tossize);
	ticks = malloc(p.kcountsize);
	if (arcs == NULL || ticks == NULL)
		err(1, "malloc profiling data");
	readprof(cpu, GPROF_TOS, arcs, p.tossize);
	readprof(cpu, GPROF_COUNT, ticks, p.kcountsize);
	for (i = 1; i < p.tossize / sizeof(*arcs); i++) {
		if (arcs[i].count < 0 || (arcs[i].count &&
		    (arcs[i].selfpc < p.lowpc || arcs[i].selfpc >= p.highpc)))
			errx(1, "invalid recorded call arc cpu %d", cpu);
		calls += arcs[i].count;
	}
	for (i = 0; i < p.kcountsize / sizeof(*ticks); i++)
		samples += ticks[i];
	printf("KERNEL_PROFILE_CPU: %d calls %llu samples %llu\n", cpu,
	    (unsigned long long)calls, (unsigned long long)samples);
	if (empty ? (calls != 0 || samples != 0) : (calls == 0 || samples == 0))
		errx(1, "unexpected profiling counters cpu %d", cpu);
	free(arcs);
	free(ticks);
}

static void
work(void)
{
	struct timespec start, now;
	char buffer[4096];
	int fd = open("/dev/zero", O_RDONLY);
	if (fd == -1 || clock_gettime(CLOCK_MONOTONIC, &start) == -1)
		err(1, "start workload");
	do {
		if (read(fd, buffer, sizeof(buffer)) != sizeof(buffer) ||
		    getppid() <= 1 || clock_gettime(CLOCK_MONOTONIC, &now) == -1)
			errx(1, "workload syscall failed");
	} while (now.tv_sec - start.tv_sec < 10);
	close(fd);
}

int
main(int argc, char **argv)
{
	int mib[] = { CTL_HW, HW_NCPUONLINE }, cpus, cpu, status;
	size_t size = sizeof(cpus);
	pid_t child;
	if (argc != 2 || (strcmp(argv[1], "empty") && strcmp(argv[1], "run")))
		errx(1, "usage: check empty|run");
	if (sysctl(mib, 2, &cpus, &size, NULL, 0) == -1 || cpus < 1 || cpus > 4)
		errx(1, "invalid CPU count");
	if (!strcmp(argv[1], "empty")) {
		for (cpu = 0; cpu < cpus; cpu++)
			inspect(cpu, 1);
		puts("KERNEL_PROFILE_RESET_OK");
		return 0;
	}
	for (cpu = 0; cpu < cpus; cpu++)
		state(cpu, GMON_PROF_ON);
	for (cpu = 0; cpu < cpus; cpu++) {
		child = fork();
		if (child == -1)
			err(1, "fork");
		if (child == 0) {
			work();
			_exit(0);
		}
	}
	for (cpu = 0; cpu < cpus; cpu++)
		if (wait(&status) == -1 || !WIFEXITED(status) || WEXITSTATUS(status))
			errx(1, "workload child failed");
	for (cpu = 0; cpu < cpus; cpu++)
		state(cpu, GMON_PROF_OFF);
	for (cpu = 0; cpu < cpus; cpu++)
		inspect(cpu, 0);
	puts("KERNEL_PROFILE_COLLECTION_OK");
	return 0;
}
