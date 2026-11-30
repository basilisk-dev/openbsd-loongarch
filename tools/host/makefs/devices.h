/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
/* Optional host-only device metadata for unprivileged image construction.
 * Manifest lines: relative-path type(c/b) octal-mode major minor.
 * Entries must name existing regular placeholders, never host device nodes.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
static void
host_device_metadata(const char *relative, struct stat *st)
{
    /* Root-image ownership is target metadata, not the Linux builder's uid. */
    const char *owner = getenv("OPENBSD_MAKEFS_ROOT_OWNER");
    if (owner) {
        if (strcmp(owner, "1")) errx(1, "invalid root ownership setting");
        st->st_uid = st->st_gid = 0;
    }
    const char *manifest = getenv("OPENBSD_MAKEFS_DEVICE_MANIFEST");
    if (!manifest) return;
    FILE *file = fopen(manifest, "r");
    if (!file) err(1, "device manifest");
    char line[4096], name[2048], type, extra;
    unsigned int mode, major_number, minor_number;
    while (fgets(line, sizeof(line), file)) {
        if (sscanf(line, "%2047s %c %o %u %u %c", name, &type, &mode,
            &major_number, &minor_number, &extra) != 5 ||
            (type != 'c' && type != 'b') || mode > 07777 ||
            major_number > 255 || minor_number > 0xffffff)
            errx(1, "invalid device manifest line");
        while (relative[0] == '.' && relative[1] == '/') relative += 2;
        if (strcmp(name, relative)) continue;
        if (!S_ISREG(st->st_mode) || st->st_size != 0 || st->st_nlink != 1)
            errx(1, "device placeholder must be an empty regular file: %s", name);
        st->st_mode = (type == 'c' ? S_IFCHR : S_IFBLK) | mode;
        /* OpenBSD dev_t encoding, independent of Linux's makedev(). */
        st->st_rdev = (major_number << 8) | (minor_number & 255) |
            ((minor_number & 0xffff00) << 8);
        st->st_uid = st->st_gid = 0;
        break;
    }
    if (ferror(file)) err(1, "read device manifest");
    fclose(file);
}
