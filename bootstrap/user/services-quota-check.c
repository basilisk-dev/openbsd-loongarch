/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/types.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <ufs/ufs/quota.h>
#include <err.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static int
writer(const char *name, int limited)
{
	char buf[4096];
	int fd, i;
	ssize_t n;
	memset(buf, 0x5a, sizeof(buf));
	if (setgroups(0, NULL) || setgid(65534) || setuid(65534))
		err(1, "drop credentials");
	if ((fd = open(name, O_CREAT | O_TRUNC | O_WRONLY, 0600)) == -1)
		err(1, "open data");
	for (i = 0; i < 256; i++) {
		n = write(fd, buf, sizeof(buf));
		if (n == -1 && errno == EDQUOT && limited && i > 0) {
			close(fd);
			return 0;
		}
		if (n != sizeof(buf))
			err(1, "write data");
	}
	if (fsync(fd) || close(fd))
		err(1, "flush data");
	return limited ? 1 : 0;
}

static void
run(const char *name, int limited)
{
	int status;
	pid_t pid = fork();
	if (pid == -1)
		err(1, "fork");
	if (pid == 0)
		_exit(writer(name, limited));
	if (waitpid(pid, &status, 0) != pid || !WIFEXITED(status) ||
	    WEXITSTATUS(status) != 0)
		errx(1, "quota writer failed (%s)", name);
}

int
main(int argc, char **argv)
{
	char path[PATH_MAX];
	struct dqblk dq = {0};
	int fd, len;
	if (argc != 2)
		errx(1, "usage: quota-check mountpoint");
	if (chdir(argv[1]) || chmod(".", 0777))
		err(1, "prepare directory");
	len = snprintf(path, sizeof(path), "%s/quota.user", argv[1]);
	if (len < 0 || (size_t)len >= sizeof(path))
		errx(1, "path too long");
	if ((fd = open(path, O_CREAT | O_EXCL | O_RDWR, 0600)) == -1)
		err(1, "quota file");
	close(fd);
	if (quotactl(argv[1], QCMD(Q_QUOTAON, USRQUOTA), 0, path))
		err(1, "quotaon");
	dq.dqb_bhardlimit = 128;
	if (quotactl(argv[1], QCMD(Q_SETQUOTA, USRQUOTA), 65534, &dq))
		err(1, "setquota");
	run("limited", 1);
	if (quotactl(argv[1], QCMD(Q_GETQUOTA, USRQUOTA), 65534, &dq))
		err(1, "getquota");
	if (dq.dqb_curblocks == 0 || dq.dqb_curblocks > dq.dqb_bhardlimit)
		errx(1, "invalid quota accounting");
	if (quotactl(argv[1], QCMD(Q_QUOTAOFF, USRQUOTA), 0, NULL))
		err(1, "quotaoff");
	run("unlimited", 0);
	puts("SERVICES_QUOTA_ENFORCEMENT_OK");
	return 0;
}
