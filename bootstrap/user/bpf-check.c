/* Exercise the kernel BPF device, filter validation and loopback capture. */
#include <sys/types.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <net/if.h>
#include <net/bpf.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <err.h>
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static int
listener(struct sockaddr_in *address)
{
	int fd = socket(AF_INET, SOCK_DGRAM, 0);
	socklen_t len = sizeof(*address);
	if (fd == -1) err(1, "socket");
	memset(address, 0, sizeof(*address));
	address->sin_len = sizeof(*address);
	address->sin_family = AF_INET;
	address->sin_addr.s_addr = htonl(INADDR_LOOPBACK);
	if (bind(fd, (struct sockaddr *)address, sizeof(*address)) == -1 ||
	    getsockname(fd, (struct sockaddr *)address, &len) == -1)
		err(1, "bind/getsockname");
	return fd;
}

int
main(void)
{
	struct sockaddr_in accepted, rejected;
	struct ifreq ifr = {0};
	struct bpf_version version;
	struct bpf_stat stats;
	struct timeval timeout = {2, 0};
	struct bpf_insn filter[] = {
		BPF_STMT(BPF_LD | BPF_W | BPF_ABS, 0),
		BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, AF_INET, 0, 6),
		BPF_STMT(BPF_LD | BPF_B | BPF_ABS, 13),
		BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, IPPROTO_UDP, 0, 4),
		BPF_STMT(BPF_LDX | BPF_B | BPF_MSH, 4),
		BPF_STMT(BPF_LD | BPF_H | BPF_IND, 6),
		BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, 0, 0, 1),
		BPF_STMT(BPF_RET | BPF_K, (u_int)-1),
		BPF_STMT(BPF_RET | BPF_K, 0)
	};
	struct bpf_insn invalid[] = { BPF_STMT(BPF_JMP | BPF_JA, 99) };
	struct bpf_program program = {1, invalid};
	const char message[] = "OpenBSD LoongArch64 BPF capture";
	char received[sizeof(message)];
	unsigned char *buffer;
	u_int dlt, length, immediate = 1;
	int fd, good, bad, flags;
	ssize_t count;
	size_t offset;
	unsigned int packets = 0;

	alarm(20);
	good = listener(&accepted);
	bad = listener(&rejected);
	if ((fd = open("/dev/bpf", O_RDWR)) == -1) err(1, "open bpf");
	if (ioctl(fd, BIOCVERSION, &version) == -1) err(1, "BIOCVERSION");
	if (version.bv_major != BPF_MAJOR_VERSION || version.bv_minor < BPF_MINOR_VERSION)
		errx(1, "BPF version mismatch");
	strlcpy(ifr.ifr_name, "lo0", sizeof(ifr.ifr_name));
	if (ioctl(fd, BIOCSETIF, &ifr) == -1 || ioctl(fd, BIOCGDLT, &dlt) == -1)
		err(1, "BPF attach");
	if (dlt != DLT_LOOP) errx(1, "unexpected loopback link type %u", dlt);
	if (ioctl(fd, BIOCSETF, &program) != -1 || errno != EINVAL)
		errx(1, "invalid BPF program accepted");
	filter[6].k = ntohs(accepted.sin_port);
	program.bf_len = sizeof(filter) / sizeof(filter[0]);
	program.bf_insns = filter;
	if (ioctl(fd, BIOCSETF, &program) == -1 ||
	    ioctl(fd, BIOCIMMEDIATE, &immediate) == -1 ||
	    ioctl(fd, BIOCSRTIMEOUT, &timeout) == -1 ||
	    ioctl(fd, BIOCGBLEN, &length) == -1) err(1, "BPF configure");
	if ((buffer = malloc(length)) == NULL) err(1, "malloc");
	if (sendto(bad, message, sizeof(message), 0,
	    (struct sockaddr *)&accepted, sizeof(accepted)) != sizeof(message))
		err(1, "send accepted");
	if (recv(good, received, sizeof(received), 0) != sizeof(message) ||
	    memcmp(received, message, sizeof(message))) errx(1, "UDP payload mismatch");
	if ((count = read(fd, buffer, length)) <= 0) errx(1, "no captured packet");
	for (offset = 0; offset < (size_t)count;) {
		struct bpf_hdr header;
		unsigned char *packet;
		size_t step, payload;
		if ((size_t)count - offset < sizeof(header)) errx(1, "short BPF header");
		memcpy(&header, buffer + offset, sizeof(header));
		if (header.bh_hdrlen < sizeof(header) ||
		    header.bh_hdrlen > (size_t)count - offset ||
		    header.bh_caplen > (size_t)count - offset - header.bh_hdrlen ||
		    header.bh_caplen != header.bh_datalen || header.bh_caplen < 32)
			errx(1, "invalid capture lengths");
		packet = buffer + offset + header.bh_hdrlen;
		payload = 4 + (packet[4] & 15) * 4 + 8;
		if (payload + sizeof(message) != header.bh_caplen ||
		    memcmp(packet + payload, message, sizeof(message)))
			errx(1, "captured payload mismatch");
		step = BPF_WORDALIGN(header.bh_hdrlen + header.bh_caplen);
		offset += step;
		packets++;
	}
	if (!packets) errx(1, "no matching capture");
	if (ioctl(fd, BIOCGSTATS, &stats) == -1 || stats.bs_drop != 0 ||
	    stats.bs_recv < packets) errx(1, "capture statistics mismatch");
	if (ioctl(fd, BIOCFLUSH, NULL) == -1) err(1, "BIOCFLUSH");
	if (sendto(good, message, sizeof(message), 0,
	    (struct sockaddr *)&rejected, sizeof(rejected)) != sizeof(message) ||
	    recv(bad, received, sizeof(received), 0) != sizeof(message))
		err(1, "rejected UDP exchange");
	if ((flags = fcntl(fd, F_GETFL)) == -1 ||
	    fcntl(fd, F_SETFL, flags | O_NONBLOCK) == -1) err(1, "nonblocking BPF");
	/* OpenBSD BPF returns zero for an empty nonblocking read. */
	if ((count = read(fd, buffer, length)) != 0)
		errx(1, "rejected-port capture read returned %zd", count);
	if (ioctl(fd, BIOCGSTATS, &stats) == -1 || stats.bs_recv == 0 || stats.bs_drop)
		errx(1, "rejected packet did not traverse BPF");
	free(buffer);
	close(fd);
	close(good);
	close(bad);
	puts("BPF_OK: loopback capture, UDP filter, invalid-program rejection and flush");
	return 0;
}
