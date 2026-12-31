#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

/* SDL's own renderers do not call this symbol, so only playfield frames count. */
void SDL_GL_SwapWindow(void *window)
{
    static void (*real)(void *);
    static FILE *out;
    struct timespec t;

    if (!real) {
        const char *path = getenv("VPX_FRAME_LOG");
        real = (void (*)(void *))dlsym(RTLD_NEXT, "SDL_GL_SwapWindow");
        out = path ? fopen(path, "w") : NULL;
        if (out)
            setvbuf(out, NULL, _IOLBF, 0);
    }
    real(window);
    clock_gettime(CLOCK_MONOTONIC, &t);
    if (out)
        fprintf(out, "%lld\n", t.tv_sec * 1000000LL + t.tv_nsec / 1000);
}
