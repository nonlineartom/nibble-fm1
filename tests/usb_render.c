// SPDX-License-Identifier: MPL-2.0
// Render the first hit from a user bank in isolation. The native test
// must reach the same code through file upload, playback and USB audio.
#include "nibble.h"
#include <stdio.h>
#include <stdlib.h>

void nb_out(uint8_t status, uint8_t a, uint8_t b) {
    (void)status;
    (void)a;
    (void)b;
}
// A pulse can be silent for seven of its eight duty steps. Determine
// each onset relative to a known tick, independently of panel, timestamp
// conversion and USB transport. The two-row interval is twelve clocks.
static int clock_reference(int ms) {
    if (ms < 8 || ms > 63)
        return 1;
    static NbProject p;
    static NbEngine e;
    static int32_t lr[2 * 3000];
    static int16_t stems[4 * 3000];
    nb_init(&p, 1);
    nb_reset(&e, &p);
    e.sync = CLOCK_USB;
    nb_start(&e, &p, MODE_SONG, 0, 0, 0, 0);
    int pos = 0;
    for (int i = 0; i < 16; i++) {
        int next = (NB_RATE * ms * (i + 1) + 500) / 1000;
        nb_pulse(&e, &p);
        nb_render_stems(&e, &p, lr, next - pos, 4096, stems);
        if ((int)fwrite(stems, sizeof stems[0] * 4, next - pos, stdout) != next - pos)
            return 1;
        pos = next;
    }
    return 0;
}
// Two independent presses of PLAY. HFF ends each pass after 31 rows.
// B controls a pulse, two simultaneous kit hits and a table jump. Z
// varies pulse width, noise delay and the rate of tied glides.
static int pattern_reference(int color, int test) {
    static NbProject p;
    static NbEngine e;
    static int32_t lr[256];
    static int16_t stems[512];
    const uint8_t args[16] = {0xff, 0xf0, 0x0f, 0,    0x88, 0x60, 0x08, 0x11,
                              0x18, 0xee, 0x80, 0xa3, 0x3b, 0xf1, 0x54, 0};
    nb_init(&p, 0);
    p.timing = color ? TIMER_CGB : TIMER_DMG;
    p.grooves[0][0] = 3;
    p.grooves[0][1] = 0;
    if (test == 'R' || test == 'W') {
        // First hold a low pulse on PU1 and PU2 across divider changes.
        // Release to free run, then include the high-frequency branch on
        // both pitched channels. This second pass should be deterministic.
        const int key[4] = {11, 11, 68, 55}, other[4] = {97, 37, 96, 117};
        p.inst[2].play = 0;
        p.inst[2].rate = 0;
        p.inst[2].frame = 0;
        for (int i = 0; i < 32; ++i)
            nb_pack(p.wave[0], i, i < 16 ? i : 31 - i);
        for (int i = 0; i < 4; ++i) {
            if (nb_ensure(&p, 0, i, 0, 1) != i)
                return 1;
            p.chain[i][1] = (NbLink){i, 0};
            p.phrase[i][0] = (NbCell){key[i], i, FX_R, 0x80};
            p.phrase[i][4] = (NbCell){0, NB_NONE, FX_R, 0x83};
            p.phrase[i][7] = (NbCell){0, NB_NONE, FX_R, 0x8e};
            p.phrase[i][8] = (NbCell){key[i], i, FX_R, 0x86};
            p.phrase[i][11] = (NbCell){0, NB_NONE, FX_R, 0x8f};
            p.phrase[i][13] = (NbCell){other[i], i, FX_R, 0x80};
        }
    } else {
        p.inst[1].pitch = TICK;
        p.inst[1].table = 0;
        nb_zero(p.table[0], sizeof p.table[0]);
        p.table[0][0] = (NbTableCell){0, 0, FX_B, 0x82, 0, 0};
        p.table[0][2].transpose = 12;
        for (int i = 0; i < 4; i++) {
            int id = nb_ensure(&p, 0, i, 0, 1);
            if (id != i)
                return 1;
            p.chain[i][1] = (NbLink){i, 0};
        }
        for (int i = 0; i < 16; i++) {
            p.phrase[0][i] = (NbCell){34, 0, FX_B, args[i]};
            p.phrase[1][i] = (NbCell){29, 1, FX_Z, 3};
            p.phrase[2][i] = (NbCell){0x12, 4, FX_B, args[15 - i]};
            p.phrase[3][i] = (NbCell){55, 3, FX_Z, 2};
        }
        p.phrase[1][0] = (NbCell){29, 1, FX_W, 0};
        p.phrase[1][5] = (NbCell){41, NB_NONE, FX_L, 0x06};
        p.phrase[1][6] = (NbCell){35, NB_NONE, FX_Z, 0x05};
        p.phrase[1][7] = (NbCell){29, NB_NONE, 0, 0};
        p.phrase[1][8] = (NbCell){29, 1, FX_W, 0};
        p.phrase[3][0] = (NbCell){55, 3, FX_D, 0};
    }
    if (test == 'W') {
        // Exercise three transfers in a tick on the actual processor
        // while the other channels use fast resync. Include F00, a tie,
        // an instrument-only row, wraparound and a fresh table attack.
        p.tempo = 128;
        p.inst[2].table = 1;
        p.inst[2].frame = 254;
        for (int f = 0; f < 256; ++f)
            for (int i = 0; i < 32; ++i)
                nb_pack(p.wave[f], i, ((i * (1 + (f & 3)) + f) >> 1) & 15);
        for (int i = 0; i < 16; ++i) {
            p.table[1][i] = (NbTableCell){0, 0, FX_F, (i & 3) ? 1 : 255, FX_F, (i & 2) ? 2 : 0};
            p.phrase[2][i] = (NbCell){0, NB_NONE, FX_F, i == 12 ? 0 : args[i]};
        }
        p.phrase[2][0] = (NbCell){46, 2, FX_F, 2};
        p.phrase[2][2] = (NbCell){0, 2, FX_F, 0};
        p.phrase[2][5] = (NbCell){46, NB_NONE, FX_F, 3};
        p.phrase[2][7] = (NbCell){85, 2, FX_F, 255};
        p.phrase[2][13] = (NbCell){93, 2, FX_F, 8};
    }
    p.chain[0][1].phrase = 4;
    nb_copy(p.phrase[4], p.phrase[0], sizeof p.phrase[0]);
    p.phrase[4][15] = (NbCell){0, NB_NONE, FX_H, 0xff};
    nb_seal(&p, sizeof p);
    if (!nb_valid(&p) || fwrite(&p, sizeof p, 1, stdout) != 1)
        return 1;
    nb_reset(&e, &p);
    for (int pass = 0; pass < 2; pass++) {
        nb_start(&e, &p, MODE_SONG, 0, 0, 0, 0);
        for (int k = 0; k < 660; k++) {
            nb_render_stems(&e, &p, lr, 128, 4096, stems);
            if (fwrite(stems, sizeof stems, 1, stdout) != 1)
                return 1;
        }
        if (e.playing)
            return 1;
    }
    return 0;
}
int main(int argc, char **argv) {
    if (argc == 2 && (argv[1][0] == 'B' || argv[1][0] == 'R' || argv[1][0] == 'W'))
        return pattern_reference(argv[1][1] == 'C', argv[1][0]);
    int last = argc == 2 && argv[1][0] == 'F';
    if (argc == 2 && !last)
        return clock_reference(atoi(argv[1]));
    static NbKit bank;
    static NbProject p;
    static NbEngine e;
    static int32_t lr[256];
    static int16_t stems[512], mono[128];
    if (fread(&bank, sizeof bank, 1, stdin) != 1 || !nb_kit_valid(&bank) || nb_hit_end(&bank, 0) < 1)
        return 1;
    nb_init(&p, 1);
    nb_reset(&e, &p);
    e.user = &bank;
    nb_key_on(&e, &p, WAV, last ? 0xf0 : 0x10, 11, last ? 67 : 53, 127);
    for (int block = 0; block < (last ? 940 : 48); ++block) {
        nb_render_stems(&e, &p, lr, 128, 4096, stems);
        for (int i = 0; i < 128; ++i)
            mono[i] = stems[4 * i + WAV];
        if (fwrite(mono, sizeof mono, 1, stdout) != 1)
            return 1;
    }
    return e.v[WAV].active ? 1 : 0;
}
