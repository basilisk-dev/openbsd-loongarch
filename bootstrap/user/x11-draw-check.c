/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <X11/Xlib.h>
#include <X11/Xutil.h>

int
main(int argc, char **argv)
{
    int hold = argc == 2 && strcmp(argv[1], "--hold") == 0;
    assert(argc == 1 || hold);
    Display *display = XOpenDisplay(NULL);
    assert(display != NULL);
    int screen = DefaultScreen(display);
    Window root = RootWindow(display, screen);
    int width = DisplayWidth(display, screen);
    int height = DisplayHeight(display, screen);
    assert(width >= 4 && width % 4 == 0 && height > 0);
    Visual *visual = DefaultVisual(display, screen);
    assert(visual->class == TrueColor);
    assert(visual->red_mask && visual->green_mask && visual->blue_mask);
    Colormap map = DefaultColormap(display, screen);
    XColor colors[4] = {
        { .red = 65535 }, { .green = 65535 }, { .blue = 65535 },
        { .red = 65535, .green = 65535, .blue = 65535 }
    };
    GC gc = XCreateGC(display, root, 0, NULL);
    assert(gc != NULL);
    for (int band = 0; band < 4; band++) {
        assert(XAllocColor(display, map, &colors[band]));
        unsigned long expected =
            ((band == 0 || band == 3) ? visual->red_mask : 0) |
            ((band == 1 || band == 3) ? visual->green_mask : 0) |
            ((band == 2 || band == 3) ? visual->blue_mask : 0);
        assert(colors[band].pixel == expected);
        XSetForeground(display, gc, colors[band].pixel);
        XFillRectangle(display, root, gc, band * (width / 4), 0,
            width / 4, height);
    }
    XSync(display, False);
    XImage *image = XGetImage(display, root, 0, 0, width, height,
        AllPlanes, ZPixmap);
    assert(image != NULL);
    for (int y = 0; y < height; y++)
        for (int x = 0; x < width; x++)
            assert(XGetPixel(image, x, y) == colors[x / (width / 4)].pixel);
    printf("X11_DRAW_OK: %dx%d, four color bands, all server pixels verified\n",
        width, height);
    if (hold) {
        puts("X11_FRAME_READY");
        fflush(stdout);
        assert(getchar() == '\n');
    }
    XDestroyImage(image);
    XFreeGC(display, gc);
    XCloseDisplay(display);
    return 0;
}
