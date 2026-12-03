/* ISC license; Copyright (c) 2026 OpenBSD LoongArch port contributors. */
#include <assert.h>
#include <stdio.h>
#include <X11/Xlib.h>
#include <GL/gl.h>
#include <GL/glx.h>

int
main(void)
{
    enum { width = 64, height = 32 };
    setbuf(stdout, NULL);
    puts("GLX_STAGE: open display");
    Display *display = XOpenDisplay(NULL);
    assert(display != NULL);
    int major, minor, count;
    puts("GLX_STAGE: query version");
    assert(glXQueryVersion(display, &major, &minor));
    assert(major > 1 || (major == 1 && minor >= 3));
    const int attributes[] = {
        GLX_DRAWABLE_TYPE, GLX_PBUFFER_BIT,
        GLX_RENDER_TYPE, GLX_RGBA_BIT,
        GLX_RED_SIZE, 8, GLX_GREEN_SIZE, 8, GLX_BLUE_SIZE, 8,
        GLX_DOUBLEBUFFER, False, None
    };
    puts("GLX_STAGE: choose framebuffer config");
    GLXFBConfig *configs = glXChooseFBConfig(display,
        DefaultScreen(display), attributes, &count);
    assert(configs != NULL && count > 0);
    const int size[] = { GLX_PBUFFER_WIDTH, width,
        GLX_PBUFFER_HEIGHT, height, None };
    puts("GLX_STAGE: create pbuffer");
    GLXPbuffer buffer = glXCreatePbuffer(display, configs[0], size);
    assert(buffer != None);
    puts("GLX_STAGE: create context");
    GLXContext context = glXCreateNewContext(display, configs[0],
        GLX_RGBA_TYPE, NULL, True);
    assert(context != NULL);
    puts("GLX_STAGE: make context current");
    assert(glXMakeContextCurrent(display, buffer, buffer, context));
    printf("GLX: vendor=%s renderer=%s version=%s direct=%d\n",
        glGetString(GL_VENDOR), glGetString(GL_RENDERER),
        glGetString(GL_VERSION), glXIsDirect(display, context));
    glViewport(0, 0, width, height);
    glDisable(GL_DITHER);
    glClearColor(0, 0, 0, 1);
    glClear(GL_COLOR_BUFFER_BIT);
    const unsigned char colors[4][3] = {
        {255, 0, 0}, {0, 255, 0}, {0, 0, 255}, {255, 255, 255}
    };
    glBegin(GL_QUADS);
    for (int band = 0; band < 4; band++) {
        float left = -1.0f + band * 0.5f;
        float right = left + 0.5f;
        glColor3ubv(colors[band]);
        glVertex2f(left, -1);
        glVertex2f(right, -1);
        glVertex2f(right, 1);
        glVertex2f(left, 1);
    }
    glEnd();
    unsigned char pixels[height][width][3];
    glPixelStorei(GL_PACK_ALIGNMENT, 1);
    glReadPixels(0, 0, width, height, GL_RGB, GL_UNSIGNED_BYTE, pixels);
    assert(glGetError() == GL_NO_ERROR);
    for (int y = 0; y < height; y++)
        for (int x = 0; x < width; x++)
            for (int channel = 0; channel < 3; channel++)
                assert(pixels[y][x][channel] == colors[x / (width / 4)][channel]);
    assert(glXMakeContextCurrent(display, None, None, NULL));
    glXDestroyContext(display, context);
    glXDestroyPbuffer(display, buffer);
    XFree(configs);
    XCloseDisplay(display);
    puts("GLX_DRAW_OK: four rasterized color bands, all RGB pixels verified");
    return 0;
}
