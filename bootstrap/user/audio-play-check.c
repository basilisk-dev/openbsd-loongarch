/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <sndio.h>
#include <unistd.h>

static int frames;
static void
onmove(void *arg, int delta)
{
    (void)arg;
    frames += delta;
}

int
main(int argc, char **argv)
{
    struct sio_hdl *hdl = sio_open(argc > 1 ? argv[1] : "rsnd/0", SIO_PLAY, 0);
    struct sio_par par;
    int16_t samples[96000 * 2];
    assert(hdl != NULL);
    sio_initpar(&par);
    par.bits = 16;
    par.bps = 2;
    par.sig = 1;
    par.le = 1;
    par.pchan = 2;
    par.rate = 48000;
    assert(sio_setpar(hdl, &par));
    assert(sio_getpar(hdl, &par));
    assert(par.bits == 16 && par.bps == 2 && par.sig == 1 && par.le == 1);
    assert(par.pchan == 2 && par.rate == 48000);
    sio_onmove(hdl, onmove, NULL);
    for (int i = 0; i < 96000; i++) {
        samples[2*i] = i % 100 < 50 ? 8000 : -8000;
        samples[2*i+1] = -samples[2*i];
    }
    assert(sio_start(hdl));
    size_t done = 0;
    while (done < sizeof(samples)) {
        size_t n = sio_write(hdl, (char *)samples + done, sizeof(samples) - done);
        assert(n > 0);
        done += n;
    }
    /* Direct audio(4) stop does not drain; let the queued frames play first. */
    unsigned wait = (par.bufsz + par.rate - 1) / par.rate + 1;
    while ((wait = sleep(wait)) != 0)
        ;
    assert(sio_stop(hdl));
    assert(frames > 0);
    sio_close(hdl);
    printf("AUDIO_PLAY_OK: %zu bytes, %d playback frames\n", done, frames);
    return 0;
}
