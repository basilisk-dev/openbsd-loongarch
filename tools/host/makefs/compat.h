/* Linux host adaptation only; never included by target code. */
#include <sys/types.h>
#include <stdint.h>
/* OpenBSD disk addresses are 64-bit; Linux daddr_t is only 32-bit.
 * Keep block-to-byte arithmetic wide in the imported FFS image writer. */
typedef int64_t openbsd_daddr_t;
#define daddr_t openbsd_daddr_t
#include <time.h>
#include <bsd/err.h>
#include <stddef.h>
#include <sys/param.h>
#include <sys/queue.h>
#include <sys/sysmacros.h>
#include <endian.h>
#include <bsd/stdlib.h>
#include <bsd/string.h>
#define __dead __attribute__((__noreturn__))
#ifndef __packed
#define __packed __attribute__((__packed__))
#endif
#ifndef __printflike
#define __printflike(a,b) __attribute__((__format__(__printf__,a,b)))
#endif
#define __unused __attribute__((__unused__))
#define MAXBSIZE (64 * 1024)
#define nitems(a) (sizeof(a) / sizeof((a)[0]))
#define betoh16 be16toh
#define betoh32 be32toh
#define betoh64 be64toh
#define letoh16 le16toh
#define letoh32 le32toh
#define letoh64 le64toh
/* Linux has no pledge/unveil. These host-only shims provide no sandbox. */
static inline int pledge(const char *a, const char *b) { return 0; }
static inline int unveil(const char *a, const char *b) { return 0; }

#define srandom_deterministic srandom
