/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/mbuf.h>
#include <sys/socket.h>
#include <netinet/in.h>

int in4_cksum(struct mbuf *, u_int8_t, int, int);

/* Only the probe redirects the upstream diagnostic printf here. A malformed
 * test chain must fail immediately instead of returning a partial checksum. */
int
probe_cksum_printf(const char *fmt, ...)
{
    panic("checksum test exhausted its mbuf chain");
}

static uint16_t
reference(const unsigned char *data, size_t len)
{
    uint32_t sum = 0;
    for (size_t i = 0; i < len; i++)
        sum += (uint32_t)data[i] << ((i & 1) ? 0 : 8);
    while (sum >> 16)
        sum = (sum & 0xffff) + (sum >> 16);
    return htons((uint16_t)~sum);
}

int
probe_checksums(void)
{
    static struct mbuf m[3];
    static unsigned char packet[512], first[514], second[514], pseudo[524];
    const unsigned int lengths[] = {0, 1, 2, 3, 31, 32, 33, 127, 128, 129, 511};
    int ok = 1;

    memset(m, 0, sizeof(m));
    m[0].m_next = &m[1];
    m[1].m_next = &m[2]; /* Include a zero-length intermediate mbuf. */
    for (unsigned int i = 0; i < sizeof(packet); i++)
        packet[i] = (i * 37 + 0x95) & 0xff;
    for (unsigned int n = 0; n < nitems(lengths); n++) {
        unsigned int len = lengths[n];
        for (unsigned int split = 0; split <= len; split++) {
            for (unsigned int align = 0; align < 2; align++) {
                m[0].m_data = (caddr_t)first + align;
                m[0].m_len = split;
                m[2].m_data = (caddr_t)second + (align ^ 1);
                m[2].m_len = len - split;
                memcpy(m[0].m_data, packet, split);
                memcpy(m[2].m_data, packet + split, len - split);
                ok &= in_cksum(m, len) == reference(packet, len);
                if (len > 3)
                    ok &= in4_cksum(m, 0, 3, len - 3) ==
                        reference(packet + 3, len - 3);
            }
        }
    }
    /* IPv4 pseudo-header: independently concatenate addresses, protocol,
     * network-order payload length, and payload after skipped header bytes. */
    for (unsigned int len = 0; len <= 129; len++) {
        unsigned int offset = 24, total = offset + len;
        memcpy(pseudo, packet + 12, 8);
        pseudo[8] = 0;
        pseudo[9] = IPPROTO_UDP;
        pseudo[10] = len >> 8;
        pseudo[11] = len;
        memcpy(pseudo + 12, packet + offset, len);
        for (unsigned int split = 20; split <= total; split++) {
            m[0].m_data = (caddr_t)first;
            m[0].m_len = split;
            m[2].m_data = (caddr_t)second + 1;
            m[2].m_len = total - split;
            memcpy(first, packet, split);
            memcpy(second + 1, packet + split, total - split);
            ok &= in4_cksum(m, IPPROTO_UDP, offset, len) ==
                reference(pseudo, len + 12);
        }
    }
    return ok;
}
