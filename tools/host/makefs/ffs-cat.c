/* Read-only extraction from the little-endian FFS1/FFS2 disks used by the bootstrap.
 * Uses the release's on-disk declarations; no guest disk is modified.
 */
#include <sys/stat.h>
#include <fcntl.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <ufs/ufs/dinode.h>
#include <ufs/ffs/fs.h>

static int fd;
static uint64_t image_size;
static uint64_t image_offset;
static struct fs fs;
static int ufs2;
static size_t inode_size, address_size;

static void
read_at(void *buf, size_t len, uint64_t off)
{
    if (off > image_size || len > image_size - off)
        errx(1, "read outside image");
    while (len) {
        ssize_t n = pread(fd, buf, len, (off_t)(image_offset + off));
        if (n < 0 && errno == EINTR) continue;
        if (n < 0) err(1, "pread");
        if (!n) errx(1, "truncated image");
        buf = (char *)buf + n;
        off += n;
        len -= n;
    }
}

static uint64_t
fragment(int64_t address)
{
    if (address < 0 || (uint64_t)address > image_size / fs.fs_fsize)
        errx(1, "invalid fragment address");
    return (uint64_t)address * fs.fs_fsize;
}

static struct ufs2_dinode
inode(uint32_t ino)
{
    struct ufs2_dinode d = {0};
    if (!ino || ino >= (uint64_t)fs.fs_ncg * fs.fs_ipg)
        errx(1, "invalid inode number");
    uint64_t cg = ino / fs.fs_ipg;
    uint64_t frag = cg * fs.fs_fpg +
        (uint64_t)fs.fs_cgoffset * (cg & ~(uint32_t)fs.fs_cgmask) +
        fs.fs_iblkno + (ino % fs.fs_ipg / fs.fs_inopb) *
        (uint64_t)(fs.fs_bsize / fs.fs_fsize);
    uint64_t off = fragment(frag) + (ino % fs.fs_inopb) * inode_size;
    if (ufs2) {
        read_at(&d, sizeof d, off);
    } else {
        struct ufs1_dinode old;
        read_at(&old, sizeof old, off);
        d.di_mode = old.di_mode;
        d.di_size = old.di_size;
        for (unsigned i = 0; i < NDADDR; i++) d.di_db[i] = old.di_db[i];
        for (unsigned i = 0; i < NIADDR; i++) d.di_ib[i] = old.di_ib[i];
    }
    return d;
}

static int64_t
block(const struct ufs2_dinode *d, uint64_t lbn)
{
    if (lbn < NDADDR) return d->di_db[lbn];
    lbn -= NDADDR;
    uint64_t count = fs.fs_bsize / address_size, span = count;
    for (unsigned depth = 1; depth <= NIADDR; depth++, span *= count) {
        if (lbn >= span) { lbn -= span; continue; }
        int64_t address = d->di_ib[depth - 1];
        for (uint64_t step = span / count; ; step /= count) {
            if (!address) return 0;
            uint64_t index = lbn / step;
            lbn %= step;
            uint64_t off = fragment(address) + index * address_size;
            if (ufs2) read_at(&address, sizeof address, off);
            else {
                int32_t old;
                read_at(&old, sizeof old, off);
                address = old;
            }
            if (step == 1) return address;
        }
    }
    errx(1, "file exceeds triple-indirect capacity");
}

static size_t
file_block(const struct ufs2_dinode *d, uint64_t lbn, void *buf)
{
    uint64_t off = lbn * fs.fs_bsize;
    if (off >= d->di_size) return 0;
    size_t len = d->di_size - off < (uint64_t)fs.fs_bsize ?
        d->di_size - off : (uint64_t)fs.fs_bsize;
    int64_t address = block(d, lbn);
    if (!address) memset(buf, 0, len);
    else read_at(buf, len, fragment(address));
    return len;
}

static uint32_t
lookup(const struct ufs2_dinode *dir, const char *name)
{
    unsigned char buf[MAXBSIZE];
    size_t len, wanted = strlen(name);
    if (!S_ISDIR(dir->di_mode)) errx(1, "path component is not a directory");
    for (uint64_t lbn = 0; (len = file_block(dir, lbn, buf)) != 0; lbn++) {
        for (size_t off = 0; off < len;) {
            uint32_t ino;
            uint16_t reclen;
            if (len - off < 8) errx(1, "truncated directory entry");
            memcpy(&ino, buf + off, 4);
            memcpy(&reclen, buf + off + 4, 2);
            unsigned namlen = buf[off + 7];
            if (reclen < 8 || reclen % 4 || reclen > len - off || namlen >= (unsigned)reclen - 8)
                errx(1, "invalid directory entry");
            if (ino && namlen == wanted && !memcmp(buf + off + 8, name, wanted))
                return ino;
            off += reclen;
        }
    }
    errx(1, "path component not found: %s", name);
}

int
main(int argc, char **argv)
{
    struct stat st;
    uint16_t endian = 1;
    if (argc != 3 && argc != 4)
        errx(1, "usage: ffs-cat image /regular/file [byte-offset] > output");
    if (*(unsigned char *)&endian != 1 || sizeof(void *) != 8)
        errx(1, "requires a little-endian 64-bit host");
    if ((fd = open(argv[1], O_RDONLY)) < 0) err(1, "%s", argv[1]);
    if (fstat(fd, &st) < 0) err(1, "fstat");
    if (!S_ISREG(st.st_mode) || st.st_size < 0) errx(1, "expected an image file");
    image_size = st.st_size;
    if (argc == 4) {
        char *end;
        if (!*argv[3] || strspn(argv[3], "0123456789") != strlen(argv[3]))
            errx(1, "invalid byte offset");
        errno = 0;
        image_offset = strtoull(argv[3], &end, 10);
        if (errno || *end || image_offset >= image_size)
            errx(1, "byte offset outside image");
        image_size -= image_offset;
    }
    read_at(&fs, sizeof fs, SBLOCK_UFS1);
    if (fs.fs_magic != FS_UFS1_MAGIC) {
        read_at(&fs, sizeof fs, SBLOCK_UFS2);
        if (fs.fs_magic != FS_UFS2_MAGIC)
            errx(1, "unsupported filesystem magic");
        ufs2 = 1;
    }
    inode_size = ufs2 ? sizeof(struct ufs2_dinode) : sizeof(struct ufs1_dinode);
    address_size = ufs2 ? sizeof(int64_t) : sizeof(int32_t);
    if (fs.fs_bsize < 512 || fs.fs_bsize > MAXBSIZE ||
        (fs.fs_bsize & (fs.fs_bsize - 1)) || fs.fs_fsize < 512 ||
        fs.fs_fsize > fs.fs_bsize || (fs.fs_fsize & (fs.fs_fsize - 1)) ||
        fs.fs_inopb != fs.fs_bsize / inode_size ||
        fs.fs_ncg <= 0 || fs.fs_ipg <= 0 || fs.fs_fpg <= 0 ||
        fs.fs_cgoffset < 0 || fs.fs_iblkno < 0)
        errx(1, "unsupported or invalid FFS superblock");
    char *path = strdup(argv[2]), *save, *part;
    if (!path) err(1, "strdup");
    struct ufs2_dinode d = inode(ROOTINO);
    for (part = strtok_r(path, "/", &save); part; part = strtok_r(NULL, "/", &save))
        d = inode(lookup(&d, part));
    if (!S_ISREG(d.di_mode)) errx(1, "not a regular file (symlinks are not followed)");
    unsigned char buf[MAXBSIZE];
    size_t len;
    for (uint64_t lbn = 0; (len = file_block(&d, lbn, buf)) != 0; lbn++)
        if (fwrite(buf, 1, len, stdout) != len) err(1, "write");
    if (fflush(stdout)) err(1, "flush");
    free(path);
    close(fd);
    return 0;
}
