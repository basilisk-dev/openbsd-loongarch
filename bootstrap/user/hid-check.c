/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/types.h>
#include <sys/time.h>
#include <dev/wscons/wsconsio.h>
#include <err.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <unistd.h>
#define REQUIRE(x) do { if (!(x)) errx(1, "line %d: %s", __LINE__, #x); } while (0)
static int check_input(int pass) {
	struct pollfd fds[2];
	unsigned seen = 0;
	fds[0].fd = open("/dev/wskbd0", O_RDONLY|O_NONBLOCK);
	fds[1].fd = open("/dev/wsmouse0", O_RDONLY|O_NONBLOCK);
	REQUIRE(fds[0].fd >= 0 && fds[1].fd >= 0);
	fds[0].events = fds[1].events = POLLIN;
	printf("HID_READY_%d\n", pass);
	fflush(stdout);
	for (int rounds = 0; rounds < 40 && seen != 31; rounds++) {
		REQUIRE(poll(fds, 2, 250) >= 0);
		for (int i = 0; i < 2; i++) {
			struct wscons_event events[16];
			ssize_t len;
			if (!(fds[i].revents & POLLIN)) continue;
			len = read(fds[i].fd, events, sizeof(events));
			REQUIRE(len > 0 && len % sizeof(events[0]) == 0);
			for (size_t j = 0; j < len / sizeof(events[0]); j++) {
				struct wscons_event *e = &events[j];
				printf("HID_EVENT %d %u %d\n", i, e->type, e->value);
				if (i == 0 && e->value == 4) {
					if (e->type == WSCONS_EVENT_KEY_DOWN) seen |= 1;
					if (e->type == WSCONS_EVENT_KEY_UP) seen |= 2;
				}
				if (i == 1) {
					if (e->type == WSCONS_EVENT_MOUSE_DELTA_X && e->value == 17) seen |= 4;
					if (e->type == WSCONS_EVENT_MOUSE_DOWN && e->value == 0) seen |= 8;
					if (e->type == WSCONS_EVENT_MOUSE_UP && e->value == 0) seen |= 16;
				}
			}
		}
	}
	REQUIRE(seen == 31);
	REQUIRE(close(fds[0].fd) == 0 && close(fds[1].fd) == 0);
	puts("HID_OK: USB key press/release, mouse motion and button press/release");
	return 0;
}

int main(void) {
	char response;
	REQUIRE(check_input(1) == 0);
	puts("HID_CLOSED");
	fflush(stdout);
	REQUIRE(read(STDIN_FILENO, &response, 1) == 1 && response == '\n');
	REQUIRE(check_input(2) == 0);
	puts("HID_HOTPLUG_OK: keyboard and mouse reattached and usable");
	return 0;
}
