/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/socket.h>
#include <sys/wait.h>
#include <err.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <tls.h>
#include <unistd.h>
#ifndef STATIC_CHECK
#include <link.h>
static int loaded(struct dl_phdr_info *info, size_t size, void *arg)
{
    (void)size;
    unsigned *bits = arg;
    if (info->dlpi_name) {
        if (strstr(info->dlpi_name, "/usr/lib/libtls.so.")) *bits |= 1;
        if (strstr(info->dlpi_name, "/usr/lib/libssl.so.")) *bits |= 2;
        if (strstr(info->dlpi_name, "/usr/lib/libcrypto.so.")) *bits |= 4;
    }
    return 0;
}
#endif
#define REQUIRE(x) do { if (!(x)) errx(1, "line %d: %s", __LINE__, #x); } while (0)
static void handshake(struct tls *ctx)
{
    int result;
    do { result = tls_handshake(ctx); } while (result == TLS_WANT_POLLIN || result == TLS_WANT_POLLOUT);
    if (result) errx(1, "handshake: %s", tls_error(ctx));
}
static void transfer(struct tls *ctx, unsigned char *buffer, size_t size, int writing)
{
    size_t offset = 0;
    while (offset < size) {
        ssize_t n = writing ? tls_write(ctx, buffer + offset, size - offset) :
            tls_read(ctx, buffer + offset, size - offset);
        if (n == TLS_WANT_POLLIN || n == TLS_WANT_POLLOUT) continue;
        if (n <= 0) errx(1, "transfer: %s", tls_error(ctx));
        offset += n;
    }
}
static void run(uint32_t protocol, const char *version, int reject)
{
    int sockets[2];
    REQUIRE(socketpair(AF_UNIX, SOCK_STREAM, 0, sockets) == 0);
    pid_t pid = fork();
    REQUIRE(pid != -1);
    struct tls_config *config = tls_config_new();
    REQUIRE(config && tls_config_set_protocols(config, protocol) == 0);
    unsigned char buffer[16384];
    if (!pid) {
        close(sockets[0]);
        struct tls *server = tls_server(), *connection = NULL;
        REQUIRE(server);
        REQUIRE(tls_config_set_cert_file(config, "/etc/tls-test.crt") == 0);
        REQUIRE(tls_config_set_key_file(config, "/etc/tls-test.key") == 0);
        REQUIRE(tls_configure(server, config) == 0);
        REQUIRE(tls_accept_socket(server, &connection, sockets[1]) == 0);
        if (reject) {
            int result;
            do { result = tls_handshake(connection); } while (result == TLS_WANT_POLLIN || result == TLS_WANT_POLLOUT);
            /* TLS 1.3 may finish locally before receiving the client's alert. */
            if (result == 0) REQUIRE(tls_read(connection, buffer, sizeof(buffer)) <= 0);
            _exit(0);
        }
        handshake(connection);
        REQUIRE(!strcmp(tls_conn_version(connection), version));
        transfer(connection, buffer, sizeof(buffer), 0);
        for (size_t i = 0; i < sizeof(buffer); i++) {
            REQUIRE(buffer[i] == (unsigned char)i);
            buffer[i] ^= 0xa5;
        }
        transfer(connection, buffer, sizeof(buffer), 1);
        tls_close(connection);
        tls_free(connection); tls_free(server); tls_config_free(config);
        close(sockets[1]);
        _exit(0);
    }
    close(sockets[1]);
    struct tls *client = tls_client();
    REQUIRE(client && tls_config_set_ca_file(config, reject == 2 ? "/etc/tls-untrusted.crt" : "/etc/tls-test.crt") == 0);
    REQUIRE(tls_configure(client, config) == 0);
    REQUIRE(tls_connect_socket(client, sockets[0], reject == 1 ? "wrong.example" : "localhost") == 0);
    if (reject) {
        int result;
        do { result = tls_handshake(client); } while (result == TLS_WANT_POLLIN || result == TLS_WANT_POLLOUT);
        REQUIRE(result == -1);
    } else {
        handshake(client);
        REQUIRE(!strcmp(tls_conn_version(client), version));
        for (size_t i = 0; i < sizeof(buffer); i++) buffer[i] = (unsigned char)i;
        transfer(client, buffer, sizeof(buffer), 1);
        transfer(client, buffer, sizeof(buffer), 0);
        for (size_t i = 0; i < sizeof(buffer); i++) REQUIRE(buffer[i] == ((unsigned char)i ^ 0xa5));
        tls_close(client);
    }
    tls_free(client); tls_config_free(config); close(sockets[0]);
    int status;
    REQUIRE(waitpid(pid, &status, 0) == pid && WIFEXITED(status) && WEXITSTATUS(status) == 0);
}
int main(void)
{
    signal(SIGPIPE, SIG_IGN);
    alarm(30);
#ifndef STATIC_CHECK
    unsigned bits = 0;
    dl_iterate_phdr(loaded, &bits);
    REQUIRE(bits == 7);
#endif
    REQUIRE(tls_init() == 0);
    run(TLS_PROTOCOL_TLSv1_2, "TLSv1.2", 0);
    run(TLS_PROTOCOL_TLSv1_3, "TLSv1.3", 0);
    run(TLS_PROTOCOL_TLSv1_2, "TLSv1.2", 1);
    run(TLS_PROTOCOL_TLSv1_3, "TLSv1.3", 1);
    run(TLS_PROTOCOL_TLSv1_2, "TLSv1.2", 2);
    run(TLS_PROTOCOL_TLSv1_3, "TLSv1.3", 2);
#ifdef STATIC_CHECK
    puts("TLS_STATIC_OK: TLS 1.2/1.3, certificate verification, untrusted CA and hostname rejection and encrypted transfer");
#else
    puts("TLS_SHARED_OK: shared libraries, TLS 1.2/1.3, certificate verification, untrusted CA and hostname rejection and encrypted transfer");
#endif
    return 0;
}
