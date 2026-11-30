/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <sys/time.h>
#include <err.h>
#include <stdio.h>
#include <unistd.h>
#define REQUIRE(x) do { if (!(x)) errx(1, "line %d: %s", __LINE__, #x); } while (0)
int main(void) {
	struct timeval tv;
	char response;
	REQUIRE(gettimeofday(&tv, NULL) == 0);
	printf("RTC_INITIAL=%lld\n", (long long)tv.tv_sec);
	REQUIRE(tv.tv_sec >= 1835440496LL && tv.tv_sec < 1835440526LL);
	tv.tv_sec = 1898557323LL;
	tv.tv_usec = 0;
	REQUIRE(settimeofday(&tv, NULL) == 0);
	REQUIRE(gettimeofday(&tv, NULL) == 0);
	REQUIRE(tv.tv_sec >= 1898557323LL && tv.tv_sec < 1898557333LL);
	puts("RTC_SET");
	fflush(stdout);
	REQUIRE(read(STDIN_FILENO, &response, 1) == 1 && response == '\n');
	puts("RTC_OK: leap-day boot time and clock update");
	return 0;
}
