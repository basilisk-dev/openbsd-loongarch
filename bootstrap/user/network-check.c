/* Socket/driver integration fixture, run by release init's single-user shell. */
#include <sys/types.h>
#include <sys/socket.h>
#include <sys/ioctl.h>
#include <net/if.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <err.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define LENGTH (256 * 1024)
static unsigned char sent[LENGTH], received[LENGTH];


int
main(int argc, char **argv)
{
	struct sockaddr_in peer = { .sin_len = sizeof(peer), .sin_family = AF_INET };
	const char *error;
	int fd;
	size_t offset;
	ssize_t n;

	if (argc != 2)
		errx(1, "usage: network-check port");
	peer.sin_port = htons(strtonum(argv[1], 1, 65535, &error));
	if (error)
		errx(1, "port: %s", error);
	alarm(25);
	if ((fd = socket(AF_INET, SOCK_STREAM, 0)) == -1)
		err(1, "socket");
	inet_pton(AF_INET, "10.0.2.2", &peer.sin_addr);
	if (connect(fd, (struct sockaddr *)&peer, sizeof(peer)) == -1)
		err(1, "connect");
	for (offset = 0; offset < LENGTH; offset++)
		sent[offset] = (offset * 37 + offset / 251) & 255;
	for (offset = 0; offset < LENGTH; offset += n) {
		n = write(fd, sent + offset, LENGTH - offset);
		if (n <= 0)
			err(1, "write");
	}
	if (shutdown(fd, SHUT_WR) == -1)
		err(1, "shutdown");
	for (offset = 0; offset < LENGTH; offset += n) {
		n = read(fd, received + offset, LENGTH - offset);
		if (n <= 0)
			errx(1, "short read at %zu: %zd", offset, n);
	}
	for (offset = 0; offset < LENGTH; offset++)
		if (received[offset] != (unsigned char)(sent[offset] ^ 0xa5))
			errx(1, "bad response at %zu", offset);
	if (read(fd, received, 1) != 0)
		errx(1, "expected EOF");
	close(fd);
	puts("NETWORK_OK: TCP 262144 bytes each direction verified");
	return 0;
}
