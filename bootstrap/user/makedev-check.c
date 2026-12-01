/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/types.h>
#include <sys/stat.h>
#include <err.h>
#include <stdio.h>
int
main(void)
{
	static const struct { const char *name; mode_t type; unsigned int maj, min; } nodes[] = {
		{ "console", S_IFCHR, 0, 0 }, { "null", S_IFCHR, 2, 2 },
		{ "zero", S_IFCHR, 2, 12 }, { "diskmap", S_IFCHR, 90, 0 },
		{ "sd0a", S_IFBLK, 4, 0 }, { "rsd0a", S_IFCHR, 13, 0 },
		{ "sd1a", S_IFBLK, 4, 64 }, { "rsd1a", S_IFCHR, 13, 64 },
		{ "vnd0i", S_IFBLK, 14, 8 }, { "rvnd0i", S_IFCHR, 41, 8 },
		{ "ptm", S_IFCHR, 81, 0 }, { "tty00", S_IFCHR, 8, 0 }
	};
	struct stat sb;
	unsigned int i;
	for (i = 0; i < sizeof(nodes) / sizeof(nodes[0]); i++) {
		if (stat(nodes[i].name, &sb) == -1)
			err(1, "%s", nodes[i].name);
		if ((sb.st_mode & S_IFMT) != nodes[i].type ||
		    major(sb.st_rdev) != nodes[i].maj || minor(sb.st_rdev) != nodes[i].min)
			errx(1, "%s: incorrect device type or number", nodes[i].name);
	}
	puts("MAKEDEV_OK: generated script created standard, disk, UID and terminal nodes");
	return 0;
}
