/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/types.h>
#include <sys/sysctl.h>
#include <err.h>
#include <fcntl.h>
#include <kvm.h>
#include <limits.h>
#include <nlist.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#define REQUIRE(x) do { if (!(x)) errx(1, "line %d: %s", __LINE__, #x); } while (0)
volatile uint64_t kvm_test_symbol = 0x123456789abcdef0ULL;
int main(void) {
	char error[_POSIX2_LINE_MAX], buf[32], **argv;
	kvm_t *kd;
	struct kinfo_proc *proc;
	struct kinfo_file *files;
	unsigned descriptors = 0;
	int count;
	struct nlist names[] = {{.n_name = "_kvm_test_symbol"}, {.n_name = NULL}};
	kd = kvm_openfiles(NULL, NULL, NULL, KVM_NO_FILES, error);
	REQUIRE(kd != NULL);
	proc = kvm_getprocs(kd, KERN_PROC_PID, getpid(), sizeof(*proc), &count);
	REQUIRE(proc != NULL && count == 1 && proc->p_pid == getpid());
	argv = kvm_getargv(kd, proc, 0);
	REQUIRE(argv != NULL && argv[0] != NULL && strstr(argv[0], "kvm-check") != NULL);
	files = kvm_getfiles(kd, KERN_FILE_BYPID, getpid(), sizeof(*files), &count);
	REQUIRE(files != NULL && count >= 3);
	for (int i = 0; i < count; i++)
		if (files[i].p_pid == getpid() && files[i].fd_fd >= 0 && files[i].fd_fd <= 2)
			descriptors |= 1U << files[i].fd_fd;
	REQUIRE(descriptors == 7);
	REQUIRE(kvm_close(kd) == 0);
	kd = kvm_openfiles("/bin/kvm-check", "/etc/kvm-valid.core", NULL, O_RDONLY, error);
	if (!kd) errx(1, "%s", error);
	REQUIRE(kvm_nlist(kd, names) == 0);
	REQUIRE(names[0].n_value == (unsigned long)&kvm_test_symbol);
	REQUIRE(kvm_read(kd, 0xffff800000200ff0UL, buf, 32) == 32);
	for (int i = 0; i < 32; i++) REQUIRE(buf[i] == (i < 16 ? 'A' : 'B'));
	REQUIRE(kvm_read(kd, 0x9000000080000000UL, buf, 32) == 32);
	for (int i = 0; i < 32; i++) REQUIRE(buf[i] == 'B');
	REQUIRE(kvm_read(kd, 0xffff800000202000UL, buf, 1) == -1);
	REQUIRE(kvm_read(kd, 0xffff800000400000UL, buf, 1) == -1);
	REQUIRE(kvm_read(kd, 0x9000000070000000UL, buf, 1) == -1);
	REQUIRE(kvm_read(kd, 0x1000UL, buf, 1) == -1);
	REQUIRE(kvm_close(kd) == 0);
	kd = kvm_openfiles("/bin/kvm-check", "/etc/kvm-truncated.core", NULL, O_RDONLY, error);
	REQUIRE(kd != NULL);
	REQUIRE(kvm_read(kd, 0xffff800000200ff0UL, buf, 32) != 32);
	REQUIRE(kvm_close(kd) == 0);
	for (int i = 0; i < 4; i++) {
		char path[64];
		snprintf(path, sizeof(path), "/etc/kvm-invalid%d.core", i);
		kd = kvm_openfiles("/bin/kvm-check", path, NULL, O_RDONLY, error);
		REQUIRE(kd == NULL);
	}
	puts("KVM_OK: live process/argv, dump page walk, direct map and invalid-input rejection");
	return 0;
}
