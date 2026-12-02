#!/bin/sh
# ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors.
set -eu
test "$(machine -a)" = loongarch64
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/X11R6/bin
cd /usr/xenocara/lib/freetype
make build
/sbin/ldconfig /usr/X11R6/lib
work=$(mktemp -d /tmp/freetype-check.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
cd "$work"
cat > check.c <<'SOURCE_END'
#include <assert.h>
#include <stdio.h>
#include <ft2build.h>
#include FT_FREETYPE_H
int main(void)
{
    FT_Library library;
    FT_Face face;
    unsigned int coverage = 0;
    assert(FT_Init_FreeType(&library) == 0);
    assert(FT_New_Face(library,
        "/usr/xenocara/font/dejavu-ttf/ttf/DejaVuSans.ttf", 0, &face) == 0);
    assert(FT_Set_Pixel_Sizes(face, 0, 32) == 0);
    for (unsigned int c = 'A'; c <= 'Z'; c++) {
        assert(FT_Get_Char_Index(face, c) != 0);
        assert(FT_Load_Char(face, c, FT_LOAD_RENDER) == 0);
        FT_Bitmap *b = &face->glyph->bitmap;
        assert(b->pixel_mode == FT_PIXEL_MODE_GRAY && b->pitch > 0);
        assert(b->width > 0 && b->rows > 0 && face->glyph->advance.x > 0);
        unsigned int glyph = 0;
        for (unsigned int y = 0; y < b->rows; y++)
            for (unsigned int x = 0; x < b->width; x++)
                glyph += b->buffer[y * b->pitch + x];
        assert(glyph > 0);
        coverage += glyph;
    }
    assert(FT_Done_Face(face) == 0);
    assert(FT_Done_FreeType(library) == 0);
    printf("FREETYPE_RENDER_OK: 26 glyphs, coverage %u\n", coverage);
    return 0;
}
SOURCE_END
cc -O2 -Wall -Wextra -Werror -I/usr/X11R6/include/freetype2 check.c \
    -L/usr/X11R6/lib -Wl,-rpath,/usr/X11R6/lib -lfreetype -o check
./check
printf 'XENOCARA_FREETYPE_OK: native library and glyph rasterization\n'
