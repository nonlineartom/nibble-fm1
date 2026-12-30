// SPDX-License-Identifier: MPL-2.0
// Generate valid Nibble projects with controlled ultrasonic pitch bends.
// The panel boots the file and starts it normally. No debug firmware is required.
#include "nibble.h"
#include <stdio.h>
#include <stdlib.h>
#include <assert.h>

static NbProject p;
static NbEngine e;
void nb_out(uint8_t s, uint8_t a, uint8_t b) {
    (void)s;
    (void)a;
    (void)b;
}
static const unsigned char coords[][2] = {{0, 0},  {97, 4}, {88, 6}, {83, 8}, {97, 3}, {95, 3}, {97, 2},
                                          {97, 1}, {95, 1}, {93, 1}, {91, 1}, {90, 1}, {88, 1}, {87, 1},
                                          {86, 1}, {85, 1}, {84, 1}, {83, 1}, {82, 1}, {81, 1}, {80, 1},
                                          {79, 1}, {78, 1}, {77, 2}, {77, 1}};
int main(int argc, char **argv) {
    assert(argc == 3);
    const int pulse = atoi(argv[1]), wave = atoi(argv[2]);
    assert(pulse >= 1 && pulse <= 24 && wave >= 1 && wave <= 24);
    nb_init(&p, 0);
    nb_copy(p.title, "MAX RATE", 8);
    // With a one-tick groove, LSDj 9.4.2 writes sixteen bends before
    // the second row at 55 BPM. At 54 BPM another fast update runs first.
    p.tempo = 55;
    p.grooves[0][0] = 1;
    p.grooves[0][1] = 0;
    for (int i = 0; i < 256; i++)
        for (int j = 0; j < 16; j++)
            p.wave[i][j] = 0x0f;
    for (int c = 0; c < 4; c++) {
        p.song[0][c] = c;
        p.chain[c][0].phrase = c;
        const unsigned char *coord = coords[c == WAV ? wave : pulse];
        p.phrase[c][0] = c == NOI ? (NbCell){60, c, FX_NONE, 0} : (NbCell){coord[0], c, FX_P, coord[1]};
        p.phrase[c][1] = (NbCell){0, NB_NONE, FX_P, 0};
        nb_preset(&p.inst[c], nb_voice_type(c));
        p.inst[c].pitch = DRUM;
        p.inst[c].env[0] = 0xf0;
        p.inst[c].length = 0;
    }
    nb_seal(&p, sizeof p);
    assert(nb_valid(&p));
    nb_reset(&e, &p);
    nb_start(&e, &p, MODE_SONG, 0, 0, 0, 0);
    int32_t lr[2];
    for (int i = 0; i < 26000; i++) {
        nb_render(&e, &p, lr, 1, 4096);
        if (i >= 2300) {
            for (int j = 0; j < 4; j++)
                assert(e.v[j].active);
            assert(e.v[PU1].tone.divisor == pulse && e.v[PU2].tone.divisor == pulse);
            assert(e.v[WAV].tone.divisor == wave && e.v[NOI].tone.shape == 0);
        }
    }
    return fwrite(&p, 1, sizeof p, stdout) != sizeof p;
}
