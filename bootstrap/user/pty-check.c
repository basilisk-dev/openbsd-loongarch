/* Validate PTM allocation, terminal controls and an exec'd controlling shell. */
#include <sys/types.h>
#include <sys/ioctl.h>
#include <sys/wait.h>
#include <err.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <termios.h>
#include <unistd.h>
#include <util.h>

static void
transfer(int writer, int reader, const unsigned char *data, size_t size)
{
	unsigned char received[256];
	size_t offset;
	ssize_t n;
	for (offset = 0; offset < size; offset += n) {
		n = write(writer, data + offset, size - offset);
		if (n <= 0) err(1, "pty write");
	}
	for (offset = 0; offset < size; offset += n) {
		n = read(reader, received + offset, size - offset);
		if (n <= 0) err(1, "pty read");
	}
	if (memcmp(received, data, size)) errx(1, "pty binary data mismatch");
}
int
main(void)
{
	int masters[20], slaves[20], master, slave, status;
	struct termios original, raw;
	struct winsize window = { .ws_row = 37, .ws_col = 91 }, actual;
	unsigned char data[256];
	char name[16], output[2048];
	const char input[] = "loongarch-pty\n";
	size_t used = 0;
	ssize_t n;
	pid_t child;

	alarm(20);
	/* Exceed the configured initial count to exercise table growth. */
	for (unsigned i = 0; i < 20; i++)
		if (openpty(&masters[i], &slaves[i], NULL, NULL, NULL)) err(1, "openpty growth");
	for (unsigned i = 0; i < 20; i++) {
		close(masters[i]);
		close(slaves[i]);
	}
	if (openpty(&master, &slave, name, NULL, &window)) err(1, "openpty reuse");
	if (!isatty(master) || !isatty(slave) || strncmp(name, "/dev/tty", 8)) errx(1, "pty identity");
	if (ioctl(slave, TIOCGWINSZ, &actual) || actual.ws_row != 37 || actual.ws_col != 91)
		errx(1, "pty window size");
	if (tcgetattr(slave, &original)) err(1, "tcgetattr");
	raw = original;
	cfmakeraw(&raw);
	if (tcsetattr(slave, TCSANOW, &raw)) err(1, "tcsetattr");
	for (unsigned i = 0; i < sizeof(data); i++) data[i] = i;
	transfer(master, slave, data, sizeof(data));
	transfer(slave, master, data, sizeof(data));
	close(master);
	close(slave);
	puts("PTY_IO_OK: allocation growth/reuse, window size and binary transfers");

	if ((child = forkpty(&master, name, &original, &window)) == -1) err(1, "forkpty");
	if (!child) {
		if (getsid(0) != getpid() || tcgetpgrp(0) != getpgrp() ||
		    !isatty(0) || !isatty(1) || !isatty(2)) _exit(2);
		execl("/bin/sh", "sh", "-c",
		    "read token; test \"$token\" = loongarch-pty || exit 3; printf 'PTY_SHELL_REPLY:%s\\n' \"$token\"; exit 23", (char *)NULL);
		_exit(4);
	}
	if (write(master, input, sizeof(input) - 1) != sizeof(input) - 1) err(1, "shell input");
	output[0] = '\0';
	while (!strstr(output, "PTY_SHELL_REPLY:loongarch-pty")) {
		if (used == sizeof(output) - 1) errx(1, "shell output overflow");
		n = read(master, output + used, sizeof(output) - used - 1);
		if (n <= 0) errx(1, "missing shell response");
		used += n;
		output[used] = '\0';
	}
	if (waitpid(child, &status, 0) != child || !WIFEXITED(status) || WEXITSTATUS(status) != 23)
		errx(1, "shell exit status");
	close(master);
	puts("PTY_SHELL_OK: forkpty controlling session, shell exec, input/output and exit status");
	return 0;
}
