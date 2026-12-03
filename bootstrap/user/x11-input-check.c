/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <assert.h>
#include <poll.h>
#include <stdio.h>
#include <time.h>
#include <X11/Xlib.h>
#include <X11/keysym.h>

int
main(void)
{
    Display *d = XOpenDisplay(NULL);
    assert(d != NULL);
    setvbuf(stdout, NULL, _IONBF, 0);
    Window w = XCreateSimpleWindow(d, DefaultRootWindow(d), 100, 100,
        200, 200, 0, 0, 0);
    XSelectInput(d, w, KeyPressMask | KeyReleaseMask | ButtonPressMask |
        ButtonReleaseMask | PointerMotionMask);
    XMapRaised(d, w);
    XSetInputFocus(d, w, RevertToParent, CurrentTime);
    XWarpPointer(d, None, w, 0, 0, 0, 0, 100, 100);
    XSync(d, False);
    while (XPending(d)) { XEvent e; XNextEvent(d, &e); }
    puts("X11_INPUT_READY");
    int keydown = 0, keyup = 0, down = 0, up = 0, motion = 0, release = 0;
    struct timespec start, now;
    assert(clock_gettime(CLOCK_MONOTONIC, &start) == 0);
    for (;;) {
        while (XPending(d)) {
            XEvent e;
            XNextEvent(d, &e);
            assert(!e.xany.send_event);
            if ((e.type == KeyPress || e.type == KeyRelease) &&
                XLookupKeysym(&e.xkey, 0) == XK_a) {
                if (e.type == KeyPress) keydown = 1;
                else { assert(release); keyup = 1; }
            }
            if ((e.type == ButtonPress || e.type == ButtonRelease) &&
                e.xbutton.button == Button1) {
                if (e.type == ButtonPress) down = 1;
                else { assert(release); up = 1; }
            }
            if (e.type == MotionNotify && e.xmotion.x != 100) motion = 1;
        }
        if (keydown && down && motion && !release) {
            release = 1;
            puts("X11_INPUT_RELEASE_READY");
        }
        if (release && keyup && up) break;
        assert(clock_gettime(CLOCK_MONOTONIC, &now) == 0);
        if (now.tv_sec - start.tv_sec >= 20) {
            fprintf(stderr, "X11 input timeout: key=%d/%d button=%d/%d motion=%d\n",
                keydown, keyup, down, up, motion);
            return 1;
        }
        struct pollfd fd = { .fd = ConnectionNumber(d), .events = POLLIN };
        assert(poll(&fd, 1, 100) >= 0);
    }
    XDestroyWindow(d, w);
    XCloseDisplay(d);
    puts("X11_INPUT_OK: key press/release, pointer motion and button press/release");
    return 0;
}
