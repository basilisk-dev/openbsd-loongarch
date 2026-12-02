/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/types.h>
#include <sys/time.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <dev/wscons/wsconsio.h>
#include <err.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <unistd.h>
#define REQUIRE(x) do { if (!(x)) errx(1, "line %d: %s", __LINE__, #x); } while (0)
int
main(void)
{
    int fd = open("/dev/ttyC0", O_RDWR), type, mode;
    struct wsdisplay_fbinfo info;
    const uint32_t colors[] = {0xff0000, 0x00ff00, 0x0000ff, 0xffffff};
    REQUIRE(fd >= 0);
    REQUIRE(ioctl(fd, WSDISPLAYIO_GTYPE, &type) == 0);
    REQUIRE(type == WSDISPLAY_TYPE_VIOGPU);
    REQUIRE(ioctl(fd, WSDISPLAYIO_GINFO, &info) == 0);
    REQUIRE(info.width == 1280 && info.height == 800 && info.depth == 32);
    REQUIRE(info.stride == info.width * 4 && info.offset == 0);
    size_t size = (size_t)info.stride * info.height;
    mode = WSDISPLAYIO_MODE_MAPPED;
    REQUIRE(ioctl(fd, WSDISPLAYIO_SMODE, &mode) == 0);
    volatile uint32_t *pixels = mmap(NULL, size, PROT_READ | PROT_WRITE,
        MAP_SHARED, fd, 0);
    REQUIRE(pixels != MAP_FAILED);
    for (unsigned y = 0; y < info.height; y++)
        for (unsigned x = 0; x < info.width; x++)
            pixels[y * (info.stride / 4) + x] = colors[x / (info.width / 4)];
    sleep(1);
    puts("GPU_FRAME_READY");
    fflush(stdout);
    char response;
    REQUIRE(read(STDIN_FILENO, &response, 1) == 1 && response == '\n');
    REQUIRE(munmap((void *)pixels, size) == 0);
    mode = WSDISPLAYIO_MODE_EMUL;
    REQUIRE(ioctl(fd, WSDISPLAYIO_SMODE, &mode) == 0);
    REQUIRE(close(fd) == 0);
    puts("GPU_OK: wsdisplay identity, geometry, mmap and host-verified pixels");
    return 0;
}
