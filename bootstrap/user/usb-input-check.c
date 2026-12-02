/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/types.h>
#include <sys/time.h>
#include <sys/ioctl.h>
#include <dev/wscons/wsconsio.h>
#include <assert.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <unistd.h>

int
main(void)
{
	struct pollfd fds[2];
	unsigned int type;
	int down = 0, up = 0, press = 0, release = 0, x = 0, phase = 0;

	fds[0] = (struct pollfd){ open("/dev/wskbd0", O_RDONLY | O_NONBLOCK), POLLIN, 0 };
	fds[1] = (struct pollfd){ open("/dev/wsmouse0", O_RDONLY | O_NONBLOCK), POLLIN, 0 };
	assert(fds[0].fd >= 0 && fds[1].fd >= 0);
	assert(ioctl(fds[0].fd, WSKBDIO_GTYPE, &type) == 0 && type == WSKBD_TYPE_USB);
	assert(ioctl(fds[1].fd, WSMOUSEIO_GTYPE, &type) == 0 && type == WSMOUSE_TYPE_USB);
	puts("USB_INPUT_READY");
	fflush(stdout);
	for (int round = 0; round < 100 && !(up && release); round++) {
		assert(poll(fds, 2, 10000) > 0);
		for (int i = 0; i < 2; i++) {
			struct wscons_event events[32];
			ssize_t size;
			assert(!(fds[i].revents & (POLLERR | POLLHUP | POLLNVAL)));
			if (!(fds[i].revents & POLLIN))
				continue;
			size = read(fds[i].fd, events, sizeof(events));
			assert(size > 0 && size % sizeof(events[0]) == 0);
			for (size_t j = 0; j < (size_t)size / sizeof(events[0]); j++) {
				struct wscons_event *e = &events[j];
				printf("USB_EVENT: device=%d type=%u value=%d\n", i, e->type, e->value);
				/* USB HID usage 4 is the A key. */
				if (i == 0 && e->value == 4) {
					if (e->type == WSCONS_EVENT_KEY_DOWN) down = 1;
					if (e->type == WSCONS_EVENT_KEY_UP) { assert(down); up = 1; }
				}
				if (i == 1) {
					if (e->type == WSCONS_EVENT_MOUSE_DELTA_X) x += e->value;
					if (e->type == WSCONS_EVENT_MOUSE_DOWN && e->value == 0) press = 1;
					if (e->type == WSCONS_EVENT_MOUSE_UP && e->value == 0) { assert(press); release = 1; }
				}
			}
		}
		if (!phase && down && press && x == 12) {
			phase = 1;
			puts("USB_INPUT_RELEASE_READY");
			fflush(stdout);
		}
	}
	assert(phase && down && up && press && release && x == 12);
	assert(close(fds[0].fd) == 0 && close(fds[1].fd) == 0);
	puts("USB_INPUT_OK: USB identity, key press/release, mouse motion/button");
	return 0;
}
