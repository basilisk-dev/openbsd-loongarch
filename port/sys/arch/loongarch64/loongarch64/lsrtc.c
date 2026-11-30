/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
/* QEMU virt LS7A time-of-year clock. Alarm interrupts are not used. */
#include <sys/param.h>
#include <sys/device.h>
#include <sys/systm.h>
#include <sys/errno.h>
#include <machine/mainbus.h>
#include <dev/clock_subr.h>

#define LSRTC_BASE 0x100d0100UL
#define LSRTC_SIZE 0x100
#define TOYWRITE0 0x24
#define TOYWRITE1 0x28
#define TOYREAD0 0x2c
#define TOYREAD1 0x30
#define RTCCTRL 0x40
#define TOY_ENABLE ((1U << 11) | (1U << 8))

struct lsrtc_softc {
	struct device sc_dev;
	bus_space_tag_t sc_iot;
	bus_space_handle_t sc_ioh;
	struct todr_chip_handle sc_todr;
};
static int lsrtc_match(struct device *, void *, void *);
static void lsrtc_attach(struct device *, struct device *, void *);
static int lsrtc_gettime(todr_chip_handle_t, struct timeval *);
static int lsrtc_settime(todr_chip_handle_t, struct timeval *);
const struct cfattach lsrtc_ca = {
	sizeof(struct lsrtc_softc), lsrtc_match, lsrtc_attach
};
struct cfdriver lsrtc_cd = { NULL, "lsrtc", DV_DULL };

static int
lsrtc_match(struct device *parent, void *match, void *aux)
{
	struct mainbus_attach_args *ma = aux;
	return strcmp(ma->ma_name, "lsrtc") == 0;
}

static void
lsrtc_attach(struct device *parent, struct device *self, void *aux)
{
	struct lsrtc_softc *sc = (struct lsrtc_softc *)self;
	struct mainbus_attach_args *ma = aux;
	u_int32_t ctrl;
	sc->sc_iot = ma->ma_iot;
	if (bus_space_map(sc->sc_iot, LSRTC_BASE, LSRTC_SIZE, 0, &sc->sc_ioh)) {
		printf(": cannot map registers\n");
		return;
	}
	ctrl = bus_space_read_4(sc->sc_iot, sc->sc_ioh, RTCCTRL);
	bus_space_write_4(sc->sc_iot, sc->sc_ioh, RTCCTRL, ctrl | TOY_ENABLE);
	sc->sc_todr.cookie = sc;
	sc->sc_todr.todr_gettime = lsrtc_gettime;
	sc->sc_todr.todr_settime = lsrtc_settime;
	sc->sc_todr.todr_quality = 1000;
	todr_attach(&sc->sc_todr);
	printf(": LS7A time-of-year clock\n");
}

static int
lsrtc_gettime(todr_chip_handle_t handle, struct timeval *tv)
{
	struct lsrtc_softc *sc = handle->cookie;
	struct clock_ymdhms dt, check;
	u_int32_t year, packed;
	int retry;
	/* Read a consistent pair even across a second or year rollover. */
	for (retry = 0; retry < 8; retry++) {
		year = bus_space_read_4(sc->sc_iot, sc->sc_ioh, TOYREAD1);
		packed = bus_space_read_4(sc->sc_iot, sc->sc_ioh, TOYREAD0);
		if (year == bus_space_read_4(sc->sc_iot, sc->sc_ioh, TOYREAD1) &&
		    packed == bus_space_read_4(sc->sc_iot, sc->sc_ioh, TOYREAD0))
			break;
	}
	if (retry == 8 || year < 70 || year > 8099)
		return EIO;
	memset(&dt, 0, sizeof(dt));
	dt.dt_year = year + 1900;
	dt.dt_mon = (packed >> 26) & 0x3f;
	dt.dt_day = (packed >> 21) & 0x1f;
	dt.dt_hour = (packed >> 16) & 0x1f;
	dt.dt_min = (packed >> 10) & 0x3f;
	dt.dt_sec = (packed >> 4) & 0x3f;
	if (dt.dt_mon < 1 || dt.dt_mon > 12 || dt.dt_day < 1 ||
	    dt.dt_day > 31 || dt.dt_hour > 23 || dt.dt_min > 59 || dt.dt_sec > 59)
		return EINVAL;
	tv->tv_sec = clock_ymdhms_to_secs(&dt);
	clock_secs_to_ymdhms(tv->tv_sec, &check);
	if (check.dt_year != dt.dt_year || check.dt_mon != dt.dt_mon ||
	    check.dt_day != dt.dt_day)
		return EINVAL;
	tv->tv_usec = 0;
	return 0;
}

static int
lsrtc_settime(todr_chip_handle_t handle, struct timeval *tv)
{
	struct lsrtc_softc *sc = handle->cookie;
	struct clock_ymdhms dt;
	u_int32_t packed;
	if (tv->tv_sec < 0 || tv->tv_sec > 253402300799LL)
		return EINVAL;
	clock_secs_to_ymdhms(tv->tv_sec, &dt);
	packed = (dt.dt_mon << 26) | (dt.dt_day << 21) |
	    (dt.dt_hour << 16) | (dt.dt_min << 10) | (dt.dt_sec << 4);
	/* Set a valid neutral date before changing year (e.g. from Feb 29). */
	bus_space_write_4(sc->sc_iot, sc->sc_ioh, TOYWRITE0,
	    (1U << 26) | (1U << 21));
	bus_space_write_4(sc->sc_iot, sc->sc_ioh, TOYWRITE1, dt.dt_year - 1900);
	bus_space_write_4(sc->sc_iot, sc->sc_ioh, TOYWRITE0, packed);
	return 0;
}
