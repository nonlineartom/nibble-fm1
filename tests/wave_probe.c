// SPDX-License-Identifier: MPL-2.0
// A stopped REED audition driven directly at sample zero. The keybed and
// USB paths add variable initial silence. Measure the renderer's own silence
// separately, without searching for a correlation peak in the tracker audio.
#include "nibble.h"
#include <stdio.h>
#include <stdlib.h>

static NbProject p;
static NbEngine e;
void nb_out(uint8_t s, uint8_t a, uint8_t b) {
    (void)s;
    (void)a;
    (void)b;
}
int main(void) {
    nb_init(&p, 1);
    for (int model = TIMER_DMG; model <= TIMER_CGB; model++) {
        p.timing = model;
        for (int high = 0; high < 2; high++) {
            for (int k = 0; k < 16; k++) {
                p.inst[2].play = high ? MANUAL : PINGPONG;
                p.inst[2].frame = high ? k : 16 * k;
                nb_reset(&e, &p);
                e.gain = 1;
                nb_key_on(&e, &p, WAV, high ? 120 : 69, 2, k, 127);
                int first = -1, last = -1, n = 0, times[32];
                for (int i = 0; i < (high ? 256 : 32 * 1764); ++i) {
                    int32_t lr[2];
                    nb_render(&e, &p, lr, 1, 4096);
                    int f = e.v[WAV].tone.ram_frame;
                    if (f != last) {
                        if (n == 32 || f != p.inst[2].frame + (n < 16 ? n : n == 31 ? 1 : 30 - n))
                            return 1;
                        times[n++] = i;
                        last = f;
                    }
                    if (first < 0 && lr[0])
                        first = i;
                }
                if (first < 0 || n != (high ? 1 : 32))
                    return 1;
                printf("%d", first);
                for (int j = 0; j < n; j++)
                    printf(" %d", times[j]);
                putchar('\n');
            }
        }
    }
    return 0;
}

