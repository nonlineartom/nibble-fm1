// SPDX-License-Identifier: MPL-2.0
#include "nibble.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <math.h>

static NbProject p, saved;
static NbEngine e;
static NbKit kit;
static int32_t out[44101 * 2];
static int events[256];
static int checks;
#define CHECK(expr)                                                                                          \
    do {                                                                                                     \
        if (!(expr)) {                                                                                       \
            fprintf(stderr, "Failed %s:%d: %s\n", __FILE__, __LINE__, #expr);                                \
            abort();                                                                                         \
        }                                                                                                    \
        checks++;                                                                                            \
    } while (0)
void nb_out(uint8_t s, uint8_t a, uint8_t b) {
    (void)a;
    (void)b;
    events[s]++;
}
static void test_project(void) {
    nb_init(&p, 1);
    CHECK(nb_valid(&p));
    p.song[0][0] = 220;
    CHECK(!nb_valid(&p));
    nb_seal(&p, sizeof p);
    CHECK(!nb_valid(&p));
    nb_init(&p, 1);
    p.chain[0][1].phrase = 0;
    int id = nb_clone(&p, OBJ_CHAIN, 0, 1);
    CHECK(id == 8);
    CHECK(p.chain[id][0].phrase == 5 && p.chain[id][1].phrase == 5);
    CHECK(!memcmp(p.phrase[5], p.phrase[0], sizeof p.phrase[0]));
    CHECK(p.chain[id][1].transpose == 5);
    CHECK(nb_clone(&p, OBJ_CHAIN, 0, 0) == 9);
    CHECK(p.chain[9][0].phrase == 0);
    p.song[4][0] = 9;
    nb_clean(&p);
    CHECK(p.song[4][0] == 0);
    CHECK(nb_free(&p, OBJ_CHAIN, NULL) == 7);
    CHECK(nb_ensure(&p, 25, 1, 2, 1) == 5);
    for (int i = 0; i < 255; i++)
        p.phrase[i][0].note = 60;
    saved = p;
    CHECK(nb_clone(&p, OBJ_CHAIN, 0, 1) == -1);
    CHECK(nb_ensure(&p, 1, 3, 6, 1) == -1);
    CHECK(!memcmp(&p, &saved, sizeof p));
    nb_zero(&kit, sizeof kit);
    memcpy(kit.magic, "NBK2", 4);
    kit.ends[14][1] = 210;
    nb_seal(&kit, sizeof kit);
    CHECK(!nb_kit_valid(&kit));
    kit.ends[14][1] = 82;
    nb_seal(&kit, sizeof kit);
    CHECK(nb_kit_valid(&kit));
    for (int i = 0; i < 32; i++) {
        uint8_t a[16] = {0};
        nb_pack(a, i, i % 15);
        CHECK(nb_packed(a, i) == i % 15);
    }
    CHECK(nb_bpm(0) == 256 && nb_bpm(39) == 295 && nb_bpm(40) == 40);
}
static void blank(void) {
    nb_init(&p, 0);
    p.tempo = 125;
    p.timing = 0;
    p.inst[0].vibrato = 0;
    nb_reset(&e, &p);
    nb_ensure(&p, 0, 0, 0, 1);
    p.inst[0].env[0] = 0xf0;
    p.phrase[0][0] = (NbCell){34, 0, 0, 0};
}
static void tick(int n) {
    while (n--)
        nb_tick(&e, &p);
}
static void start(void) {
    nb_start(&e, &p, MODE_SONG, 0, 0, 0, 0);
}
static void test_transpose(void) {
    blank();
    p.phrase[0][0].note = 1;
    p.chain[0][0].transpose = -1;
    start();
    tick(1);
    CHECK(e.v[0].note == 47 && e.v[0].tone.divisor == 1062);
    p.transpose = 12;
    p.phrase[0][0].note = 97;
    p.chain[0][0].transpose = 0;
    start();
    tick(1);
    CHECK(e.v[0].note == 132 && e.v[0].tone.divisor == 8);
    p.chain[0][0].transpose = 24;
    start();
    tick(1);
    CHECK(e.v[0].note == 44 && e.v[0].tone.divisor == 1262);
    p.inst[0].transpose = 0;
    start();
    tick(1);
    CHECK(e.v[0].note == 132);
    p.song[0][0] = NB_NONE;
    p.song[0][NOI] = 0;
    p.phrase[0][0] = (NbCell){55, 3, 0, 0};
    p.chain[0][0].transpose = 6;
    start();
    tick(1);
    CHECK(e.v[NOI].tone.shape == 223);
    p.inst[3].transpose = 0;
    start();
    tick(1);
    CHECK(e.v[NOI].tone.shape == 5);
    p.inst[3].transpose = 1;
    p.chain[0][0].transpose = -55;
    start();
    tick(1);
    CHECK(!e.v[NOI].active);
}
static void test_gates(void) {
    blank();
    p.inst[0].length = 1;
    p.tempo = 128;
    p.timing = TIMER_DMG;
    start();
    nb_render(&e, &p, out, 1, 4096);
    CHECK(e.v[0].tone.length == 63);
    nb_render(&e, &p, out, 10821, 4096);
    CHECK(e.v[0].active);
    nb_render(&e, &p, out, 8, 4096);
    CHECK(!e.v[0].active);
    p.timing = TIMER_CGB;
    nb_seal(&p, sizeof p);
    CHECK(nb_valid(&p));
    start();
    nb_render(&e, &p, out, 65, 4096);
    CHECK(e.v[0].active && e.v[0].tone.length == 1);
    nb_render(&e, &p, out, 4, 4096);
    CHECK(!e.v[0].active);
    p.timing = TIMER_DMG;
    p.inst[0].length = 2;
    p.phrase[0][1] = p.phrase[0][0];
    start();
    nb_render(&e, &p, out, 128, 4096);
    CHECK(e.v[0].active && e.v[0].tone.length == 1);
    nb_render(&e, &p, out, 40, 4096);
    CHECK(!e.v[0].active);
    nb_render(&e, &p, out, 5002, 4096);
    CHECK(e.v[0].active && e.v[0].tone.length == 2);
    p.timing = TIMER_CGB + 1;
    nb_seal(&p, sizeof p);
    CHECK(!nb_valid(&p));
}
static void test_amplitude(void) {
    blank();
    p.tempo = 128;
    p.timing = TIMER_DMG;
    p.inst[0].length = 1;
    p.phrase[0][0] = (NbCell){34, 0, FX_E, 0xc0};
    p.phrase[0][1] = (NbCell){0, NB_NONE, FX_E, 0x60};
    start();
    NbLane *v = e.v;
    nb_render(&e, &p, out, 1, 4096);
    CHECK(v->tone.env_strobe && v->tone.length == 63);
    nb_render(&e, &p, out, 20, 4096);
    CHECK(!v->tone.env_strobe && v->tone.length == 1 && v->tone.level == 12);
    nb_render(&e, &p, out, 135, 4096);
    CHECK(!v->active);
    nb_render(&e, &p, out, 5044, 4096);
    CHECK(v->active && v->tone.level == 6);
    nb_render(&e, &p, out, 120, 4096);
    CHECK(!v->active);
    p.inst[0].length = 0;
    p.phrase[0][0] = (NbCell){34, 0, FX_K, 3};
    start();
    nb_render(&e, &p, out, 2750, 4096);
    CHECK(!v->active && v->tone.muted_osc);
    unsigned phase = v->tone.phase, timer = v->tone.timer_left;
    nb_render(&e, &p, out, 200, 4096);
    CHECK(v->tone.phase != phase || v->tone.timer_left != timer);
    nb_render(&e, &p, out, 2260, 4096);
    CHECK(v->active && !v->tone.muted_osc && v->tone.level == 6);
    p.inst[0].env[0] = 0xc1;
    p.phrase[0][0] = p.phrase[0][1] = (NbCell){34, 0, 0, 0};
    start();
    nb_render(&e, &p, out, 101, 4096);
    CHECK(v->tone.level == 12);
    nb_render(&e, &p, out, 6, 4096);
    CHECK(v->tone.level == 11);
    nb_render(&e, &p, out, 5110, 4096);
    CHECK(v->tone.level == 12);
    nb_render(&e, &p, out, 62, 4096);
    CHECK(v->tone.level == 11);
    nb_stop(&e);
    CHECK(!v->tone.muted_osc && !e.env_advance);
}
static void test_attacks(void) {
    for (int env = 0; env < 4; env++) {
        for (int mode = TIMER_EXACT; mode <= TIMER_CGB; mode++) {
            blank();
            p.timing = mode;
            p.inst[0].env[0] = (env & 1) ? 0x88 : 0xf0;
            p.inst[1].env[0] = (env & 2) ? 0x88 : 0xf0;
            for (int ch = 1; ch < 4; ch++) {
                int f = nb_ensure(&p, 0, ch, 0, 1);
                CHECK(f >= 0);
                p.phrase[f][0] = (NbCell){ch == NOI ? 58 : 34, ch, 0, 0};
            }
            start();
            nb_render(&e, &p, out, 1, 4096);
            // Trigger times measured from an unmodified 9.4.2 four-voice
            // start. A rate on one pulse delays subsequent voices only.
            const int clocks[4][4] = {
                {651, 1247, 0, 1765}, {651, 1297, 0, 1815}, {651, 1247, 0, 1818}, {651, 1297, 0, 1868}};
            for (int ch = 0; ch < 4; ch++) {
                uint32_t when =
                    mode == TIMER_EXACT ? 0 : clocks[env][ch] * (mode == TIMER_CGB ? NB_RATE / 2 : NB_RATE);
                int delay = (when + NB_PULSE_HZ / 2) / NB_PULSE_HZ;
                CHECK(e.v[ch].prior.wait == (delay ? delay - 1 : 0));
                const NbTone *t = &e.v[ch].tone;
                if (ch == NOI) {
                    // Noise 58 is NR43=20. A zero ratio advances the counter
                    // every other APU clock. The prior tone owns a delayed attack.
                    CHECK(t->noise_period == 2u * NB_RATE);
                    CHECK(t->phase == (delay ? 0u : (2097152u / (2 * NB_RATE)) << 17));
                    CHECK(t->noise_grid == (delay ? 0u : 2097152u));
                } else if (ch == WAV) {
                    CHECK(t->divisor > 0);
                    if (mode == TIMER_EXACT) {
                        CHECK(t->phase == (1u << 19));
                        CHECK(t->timer_left == (uint32_t)(32 + t->divisor) * NB_RATE - NB_WAVE_HZ);
                    } else {
                        CHECK(t->phase == 0 && t->wave_hold == 1);
                        CHECK(t->timer_left == 35u * NB_RATE);
                    }
                } else {
                    CHECK(t->divisor > 0);
                    // The pulse is primed for the precise sub-sample write,
                    // even while the old tone still owns the audio output.
                    uint32_t period = (uint32_t)t->divisor * NB_RATE;
                    uint32_t start = (mode == TIMER_CGB ? 9u : 7u) * (NB_RATE / 4);
                    CHECK(t->timer_left ==
                          (delay ? period + start + when - delay * NB_PULSE_HZ : period - NB_PULSE_HZ));
                    CHECK(!!e.v[ch].prior.clocked == !!delay);
                    CHECK(t->phase == 0);
                }
            }
            nb_key_on(&e, &p, PU2, 60, 1, 65, 100);
            CHECK(!e.v[PU2].prior.wait);
            nb_render(&e, &p, out, 90, 4096);
            CHECK(!e.v[NOI].prior.wait && e.v[NOI].active);
            nb_stop(&e);
            for (int ch = 0; ch < 4; ch++)
                CHECK(!e.v[ch].prior.wait);
        }
    }
}
static void test_power_on(void) {
    for (int mode = TIMER_EXACT; mode <= TIMER_CGB; mode++) {
        for (int width = 0; width < 4; width++) {
            blank();
            p.timing = mode;
            p.inst[0].duty = width;
            p.phrase[0][0].note = 1;
            e.gain = 1.0f;
            start();
            nb_render(&e, &p, out, 57, 4096);
            CHECK(e.v[0].tone.pulse_latch == 0);
            CHECK(e.v[0].tone.phase == 0 && !e.v[0].dac.bias);
            CHECK(mode == TIMER_CGB ? out[110] > 800000 : out[110] == 0);
            nb_render(&e, &p, out, 36, 4096);
            CHECK(e.v[0].tone.phase == 1u << 21);
            CHECK(e.v[0].tone.pulse_latch == (width == 3 ? 2 : 1));
            nb_stop(&e);
            CHECK(!e.v[0].dac.bias);
        }
        // A staged DAC connection occurs once per transport, including
        // when the app supplies audio in a different number of blocks.
        blank();
        p.timing = mode;
        p.inst[1].env[0] = 0x70;
        p.inst[1].duty = 0;
        int f = nb_ensure(&p, 0, PU2, 0, 1);
        p.phrase[f][1] = (NbCell){1, 1, 0, 0};
        p.phrase[f][2] = (NbCell){1, 1, 0, 0};
        e.solo = PU2;
        start();
        nb_render(&e, &p, out, 5450, 4096);
        CHECK(e.v[1].active && !e.v[1].dac.bias);
        CHECK(mode == TIMER_EXACT ? out[10850] == 0 : out[10850] > 500000);
        int32_t reference[10900];
        memcpy(reference, out, sizeof reference);
        nb_reset(&e, &p);
        e.solo = PU2;
        start();
        for (int i = 0; i < 5450; i += 37)
            nb_render(&e, &p, &out[2 * i], nb_min(37, 5450 - i), 4096);
        CHECK(!memcmp(reference, out, sizeof reference));
        // Direct key presses do not generate an extra power-on click.
        nb_reset(&e, &p);
        nb_key_on(&e, &p, 1, 36, 1, 36, 127);
        nb_render(&e, &p, out, 50, 4096);
        CHECK(e.v[1].active && out[96] == 0);
    }
}
static void test_noise_modes(void) {
    char label[4];
    const int codes[] = {1, 60, 61, 106, 120};
    const char *labels[] = {"00", "3B", "D-9", "F 2", "C 8"};
    for (int i = 0; i < 5; i++) {
        nb_note_label(label, codes[i], NOISE);
        CHECK(!strcmp(label, labels[i]));
    }
    for (int i = 1; i <= 60; i++)
        CHECK(nb_noise_shape(i + 60) == (8 | nb_noise_shape(i)));
    for (int i = 1; i <= 97; i++) {
        CHECK(nb_note_code(nb_sound_note(i, PULSE), PULSE) == i);
        CHECK(nb_note_code(nb_sound_note(i, WAVE), WAVE) == i);
    }
    for (int mode = TIMER_DMG; mode <= TIMER_CGB; mode++) {
        for (int safe = 0; safe < 2; safe++) {
            for (int code = 59; code <= 60; code++) {
                blank();
                p.timing = mode;
                p.song[0][0] = NB_NONE;
                p.song[0][NOI] = 0;
                p.inst[3].safe = safe;
                p.phrase[0][0] = (NbCell){code, 3, 0, 0};
                start();
                nb_render(&e, &p, out, 100, 4096);
                NbLane *v = e.v + NOI;
                NbTone *t = &v->tone;
                CHECK(t->shape == nb_noise_shape(code) && t->shape == t->noise_live);
                v->bend = 256;
                v->bend_rate = 4;
                nb_tone_pitch(v, NOI);
                int trigger = safe || code == 60;
                CHECK(t->noise_live == nb_noise_shape(code) && t->shape == nb_noise_shape(code + 1));
                // NR43 is written on the chip clock inside the audio frame.
                // NR44 can follow it within the same frame in Color mode.
                unsigned until = t->noise_wait;
                unsigned restart = t->noise_retrigger;
                CHECK(until > 100u * NB_RATE && until < 400u * NB_RATE);
                if (trigger) {
                    CHECK(restart > until && !((restart - until) % NB_RATE));
                    int cycles = (restart - until) / NB_RATE;
                    int base = safe ? 37 : 46;
                    CHECK(mode == TIMER_CGB ? cycles == base : cycles == base * 2 || cycles == base * 2 + 6);
                } else
                    CHECK(!restart);
                for (unsigned el = 2097152u; el < until; el += 2097152u) {
                    nb_sample(v, &p, 0, NOI);
                    CHECK(t->noise_live == nb_noise_shape(code));
                    CHECK(t->noise_wait == until - el);
                }
                nb_sample(v, &p, 0, NOI);
                CHECK(t->noise_live == nb_noise_shape(code + 1) && !t->noise_wait);
                for (unsigned el = 2097152u * ((until + 2097151u) / 2097152u); el < restart; el += 2097152u) {
                    CHECK(t->noise_retrigger == restart - el);
                    nb_sample(v, &p, 0, NOI);
                }
                CHECK(!t->noise_retrigger);
            }
        }
    }
}
static void test_bend_end(void) {
    // The IRQ that decodes P00 also runs one last fast pitch update.
    // Verify the real divider wrap on either side of the tempo boundary.
    for (int mode = TIMER_DMG; mode <= TIMER_CGB; mode++) {
        for (int bpm = 54; bpm <= 55; bpm++) {
            blank();
            p.timing = mode;
            p.tempo = bpm;
            p.grooves[0][0] = 1;
            p.grooves[0][1] = 0;
            for (int c = PU1; c <= WAV; c++) {
                p.song[0][c] = c;
                p.chain[c][0].phrase = c;
                p.phrase[c][0] = (NbCell){97, c, FX_P, 4};
                p.phrase[c][1] = (NbCell){0, NB_NONE, FX_P, 0};
                p.inst[c].pitch = DRUM;
            }
            start();
            nb_render(&e, &p, out, 2480, 4096);
            for (int c = PU1; c <= WAV; c++) {
                CHECK(e.v[c].row == 1 && !e.v[c].bend_rate);
                CHECK(e.v[c].tone.divisor == (bpm == 54 ? 2048 : 1));
            }
        }
    }
}
static void test_period_latch(void) {
    for (int model = TIMER_DMG; model <= TIMER_CGB; model++) {
        blank();
        p.timing = model;
        p.inst[0].vibrato = 1;
        p.phrase[0][0] = (NbCell){25, 0, FX_V, 0x36};
        start();
        NbLane *v = e.v;
        NbTone *t = &v->tone;
        nb_render(&e, &p, out, 1, 4096);
        CHECK(t->divisor == 501 && v->vib_state == VIB_ARMED);
        nb_render(&e, &p, out, 149, 4096);
        CHECK(t->divisor == 501 && v->vib_state == VIB_RUNNING);
        nb_render(&e, &p, out, 100, 4096);
        CHECK(t->divisor == 490);

        // Changing NR13/NR14 mid-step leaves the old countdown intact.
        uint32_t prior = t->timer_left, index = t->phase;
        nb_tone_period(t, 127, 0);
        CHECK(t->timer_left == prior && t->phase == index);
        int span = (int)((prior + 1048575u) / 1048576u);
        CHECK(span > 0 && span < 24);
        nb_render(&e, &p, out, span, 4096);
        CHECK(t->phase == ((index + (1u << 21)) & 0xe00000u));
        CHECK(t->timer_left == prior + 127u * NB_RATE - span * 1048576u);
        nb_tone_strobe(v, PU1);
        CHECK(t->timer_left == 0);
    }
}
static void test_pulse_registers(void) {
    // Start a timer on each side of both writes, once with the two
    // bytes in one sample and once straddling a frame boundary.
    const unsigned old = 780, next = 350;
    unsigned high_bits = (2048 - old) & 0x700;
    unsigned low_bits = (2048 - next) & 255;
    unsigned mixed = 2048 - (high_bits | low_bits);
    for (int model = TIMER_DMG; model <= TIMER_CGB; model++) {
        unsigned gap = model == TIMER_DMG ? 11u * NB_RATE : 11u * NB_RATE / 2;
        for (unsigned frames = 1; frames <= 2; frames++) {
            unsigned high = frames == 1 ? 3 * NB_PULSE_HZ / 4 : NB_PULSE_HZ + NB_PULSE_HZ / 8;
            unsigned low = high - gap;
            unsigned edge[] = {low - 1, low, high - 1, high};
            unsigned expected[] = {old, mixed, mixed, next};
            for (int k = 0; k < 4; k++) {
                NbLane v = {0};
                v.active = 1;
                v.tone.profile = model;
                v.tone.timer_left = edge[k];
                v.tone.divisor = next;
                v.tone.reload_old = old;
                v.tone.reload_wait = frames;
                v.tone.reload_part = high % NB_PULSE_HZ + 1;
                for (unsigned n = 0; n < frames; n++)
                    nb_sample(&v, &p, &kit, PU2);
                CHECK(v.tone.phase == (1u << 21));
                CHECK(v.tone.timer_left == edge[k] + expected[k] * NB_RATE - frames * NB_PULSE_HZ);
                CHECK(!v.tone.reload_wait && !v.tone.reload_part && v.tone.divisor == (int)next);
            }
        }
    }
}
// Exercise writes on both sides of the sensitive clock boundaries.
// No pitch or latency tables are required for these assertions.
static void test_resync(void) {
    blank();
    uint8_t pristine[16];
    for (unsigned i = 0; i < 16; ++i)
        p.wave[0][i] = pristine[i] = (uint8_t)((i * 89 + 45) & 255);
    for (int model = TIMER_DMG; model <= TIMER_CGB; ++model) {
        p.timing = model;
        for (unsigned point = 0; point < 32; ++point)
            for (int clocks = 0; clocks <= 2; clocks++) {
                NbLane v = {.active = 1, .type = WAVE, .table_env = -1};
                NbTone *t = &v.tone;
                v.voice.level = 3;
                t->profile = model;
                t->phase = point << 19;
                nb_tone_period(t, 160, 1);
                t->timer_left = (t->restart = NB_WAVE_HZ / 4) + clocks * NB_RATE;
                nb_sample(&v, &p, 0, WAV);
                uint8_t expected[16];
                memcpy(expected, pristine, 16);
                unsigned address = ((point + 1) & 31) / 2;
                if (clocks == 1 && model == TIMER_DMG) {
                    if (address < 4)
                        expected[0] = pristine[address];
                    else {
                        unsigned from = address & ~3u;
                        memcpy(expected, pristine + from, 4);
                        for (unsigned bit = 1; bit < 256; bit *= 2) {
                            int bits = !!(pristine[0] & bit) + !!(pristine[from] & bit) +
                                       !!(pristine[address] & bit);
                            if (bits >= 2)
                                expected[0] |= bit;
                            else
                                expected[0] &= ~bit;
                        }
                        expected[from] = expected[0];
                    }
                    CHECK(t->ram_glitch && !memcmp(expected, t->wave_ram, 16));
                } else
                    CHECK(!t->ram_glitch);
                int byte = clocks == 1 ? 0 : clocks == 0 ? address : point / 2;
                CHECK(nb_wave_latched(t, &p) == (expected[byte] >> 4));
                CHECK(!t->restart && !t->phase && !t->wave_gate);
                CHECK(t->timer_left == NB_WAVE_HZ / 4 + 163 * NB_RATE - NB_WAVE_HZ);
                CHECK(!memcmp(p.wave[0], pristine, 16));
                nb_wave_load(t, 0, nb_wave_latched(t, &p));
                CHECK(!t->ram_glitch);
            }
        for (int channel = PU1; channel <= PU2; channel++)
            for (unsigned w = 0; w < 4; ++w)
                for (unsigned div = 1024; div <= 2048; div += div == 1024 ? 1 : 1023)
                    for (unsigned rem = 1023; rem <= 1025; ++rem)
                        for (unsigned half = 0; half < 2; ++half) {
                            NbLane v = {.active = 1, .type = PULSE};
                            NbTone *t = &v.tone;
                            v.voice.duty = w;
                            t->profile = model;
                            t->phase = 7u << 21;
                            t->pulse_latch = nb_duty(w, 7);
                            t->divisor = div;
                            unsigned part = NB_PULSE_HZ / 3;
                            t->restart = 2 * part;
                            t->timer_left = part + rem * NB_RATE;
                            t->pulse_half = half;
                            nb_sample(&v, &p, &kit, channel);
                            unsigned step = model == TIMER_CGB && div > 1024 && rem <= 1024 ? 0 : 7;
                            CHECK(t->phase == step << 21);
                            CHECK(t->pulse_latch == nb_duty(w, step));
                            CHECK(!t->restart && t->timer_left == part + (div + 1) * NB_RATE +
                                                                      half * NB_RATE / 2 - NB_PULSE_HZ);
                        }
    }
}
// A phrase can change the manual origin without sounding a new note.
// Check each wrap direction, then two RAM transfers inside one tick.
static void test_manual_frames(void) {
    nb_init(&p, 0);
    nb_ensure(&p, 0, WAV, 0, 1);
    p.tempo = 128;
    p.timing = TIMER_EXACT;
    p.inst[2].play = MANUAL;
    p.inst[2].frame = 255;
    p.inst[7] = p.inst[2];
    p.inst[7].frame = 9;
    p.grooves[0][0] = 1;
    p.grooves[0][1] = 0;
    NbCell *r = p.phrase[0];
    r[0] = (NbCell){46, 2, 0, 0};
    r[1] = (NbCell){0, NB_NONE, FX_F, 1};
    r[2] = (NbCell){0, 7, FX_F, 0};
    r[3] = (NbCell){0, NB_NONE, FX_F, 255};
    r[4] = (NbCell){46, NB_NONE, FX_F, 2};
    r[5] = (NbCell){46, 2, FX_F, 2};
    nb_reset(&e, &p);
    start();
    NbLane *v = e.v + WAV;
    tick(1);
    CHECK(v->tone.ram_frame == 255);
    tick(1);
    CHECK(v->tone.ram_frame == 0);
    v->tone.phase = 123456;
    tick(1);
    CHECK(v->tone.ram_frame == 0 && v->voice.frame == 9 && v->tone.phase == 123456);
    tick(1);
    CHECK(v->tone.ram_frame == 8);
    tick(1);
    CHECK(v->tone.ram_frame == 10);
    tick(1);
    CHECK(v->tone.ram_frame == 1);
    p.inst[2].table = 0;
    p.table[0][0] = (NbTableCell){0, 0, FX_F, 2, FX_F, 4};
    for (int timer = TIMER_DMG; timer <= TIMER_CGB; timer++) {
        p.timing = timer;
        nb_reset(&e, &p);
        start();
        int count = 0, last = -1, log[3] = {0};
        for (int i = 0; i < 128; ++i) {
            nb_render(&e, &p, out, 1, 4096);
            if (v->tone.ram_frame != last) {
                CHECK(count < 3);
                log[count++] = i;
                last = v->tone.ram_frame;
                CHECK(last == (count == 1 ? 255 : count == 2 ? 1 : 5));
            }
        }
        CHECK(count == 3 && log[0] == 0);
        CHECK(log[1] == (timer == TIMER_DMG ? 67 : 34));
        CHECK(log[2] == (timer == TIMER_DMG ? 86 : 43));
        CHECK(!v->tone.ram_pending && !v->tone.ram_count && v->voice.frame == 5);
    }
}

static void test_wave_preview(void) {
    // A stopped, isolated synth should start on its own grid. Vary how
    // long the unit has been idle and cross both short-IRQ thresholds.
    static int32_t first[8192 * 2];
    const int bpms[] = {42, 125, 178, 180, 223, 224, 255, 293};
    for (int timing = TIMER_EXACT; timing <= TIMER_CGB; timing++) {
        for (int i = 0; i < 8; ++i) {
            nb_init(&p, 1);
            p.timing = timing;
            p.tempo = (uint8_t)bpms[i];
            for (int k = 0; k < 4; ++k) {
                nb_reset(&e, &p);
                if (k)
                    nb_render(&e, &p, out, 123 + 347 * k, 4096);
                e.gain = 1;
                nb_key_on(&e, &p, WAV, 69, 2, 16, 110);
                nb_render(&e, &p, out, 8192, 4096);
                CHECK(e.v[WAV].tone.ram_frame > 0);
                if (!k)
                    memcpy(first, out, sizeof first);
                else
                    CHECK(!memcmp(first, out, sizeof first));
                nb_key_off(&e, 16);
                CHECK(!e.playing);
            }
            for (int active = 0; active < 4; active++) {
                nb_reset(&e, &p);
                if (active == WAV)
                    start();
                else
                    nb_key_on(&e, &p, active, active == NOI ? 54 : 69, active, 1, 127);
                nb_render(&e, &p, out, 315, 4096);
                CHECK(e.playing || e.v[active].active);
                uint32_t fast = e.fast, phase = e.phase;
                int wait = e.grid_wait;
                nb_key_on(&e, &p, WAV, 69, 2, 16, 110);
                CHECK(fast == e.fast && phase == e.phase && wait == e.grid_wait);
                nb_stop(&e);
                CHECK(e.grid_wait == 0);
            }
        }
    }
}
static void test_wave_prime(void) {
    blank();
    p.wave[0][2] = 0xab;
    p.wave[1][0] = 0xde;
    for (int model = TIMER_DMG; model <= TIMER_CGB; ++model) {
        p.timing = model;
        // Trigger while the low nibble of AB is playing. The buffer
        // must supply A, followed by E from the new frame, not D.
        for (int level = 0; level <= 3; ++level) {
            NbLane v = {.active = 1, .type = WAVE, .table_env = -1};
            NbTone *t = &v.tone;
            v.voice.level = level;
            t->profile = model;
            t->phase = 5u << 19;
            nb_tone_period(t, 512, 1);
            nb_wave_load(t, 1, nb_wave_latched(t, &p));
            CHECK(t->phase == 0 && t->wave_hold == 11);
            CHECK(t->timer_left == 35 * NB_RATE + NB_WAVE_HZ);
            nb_sample(&v, &p, 0, WAV);
            CHECK(t->wave_hold == 11 && t->timer_left == 35 * NB_RATE);
            // Leave enough time to reconnect the DAC, before the first
            // expiry. Hold the timer beyond the current output frame.
            t->timer_left = NB_WAVE_HZ + NB_RATE;
            nb_sample(&v, &p, 0, WAV);
            CHECK(v.dac.last == 240 - 32 * (level ? 10 >> (3 - level) : 0));
            nb_sample(&v, &p, 0, WAV);
            CHECK(!t->wave_hold && t->phase == (1u << 19));
            CHECK(v.dac.last == 240 - 32 * (level ? 14 >> (3 - level) : 0));
            CHECK(t->timer_left == 513u * NB_RATE - NB_WAVE_HZ);
        }
        // Compare all timer ranges at four fractional trigger times.
        // High tones use the phase of the same first expiry.
        int offset[] = {0, -1, -32768, -65535};
        for (int div = 1; div <= 2048; div++)
            for (int i = 0; i < 4; i++) {
                NbLane v = {.active = 1, .type = WAVE, .table_env = -1};
                NbTone *t = &v.tone;
                v.voice.level = 3;
                v.voice.play = LOOP;
                t->profile = model;
                nb_tone_period(t, div, 1);
                t->ram_clock = offset[i];
                t->ram_ready = 1;
                nb_sample(&v, &p, 0, WAV);
                CHECK(t->ram_frame == 1 && t->ram_ready == -1);
                uint32_t first = 35 * NB_RATE + NB_WAVE_HZ + 32 * offset[i];
                if (div < 16) {
                    uint32_t expected =
                        (1u << 19) + t->inc - (uint32_t)((uint64_t)first * t->inc / NB_WAVE_HZ);
                    CHECK(!t->wave_hold && t->phase == (expected & 0xffffff));
                } else {
                    CHECK(t->timer_left == (first > NB_WAVE_HZ ? first : first + div * NB_RATE) - NB_WAVE_HZ);
                    CHECK(t->phase == (first > NB_WAVE_HZ ? 0u : 1u << 19));
                }
            }
    }
}
// Clock measurements need to see inside the first row. At 224 BPM
// an early first period would still start the second row on time.
static void test_fast_start(void) {
    const uint32_t interval = NB_RATE * 11704u;
    const uint32_t unit = 4194304u;
    for (int timing = TIMER_EXACT; timing <= TIMER_CGB; ++timing)
        for (int bpm = 40; bpm < 296; bpm++) {
            blank();
            p.timing = timing;
            p.tempo = bpm;
            start();
            int shift = timing == TIMER_CGB && bpm >= 180;
            int second = shift && bpm >= 224;
            int first = shift && !second;
            nb_render(&e, &p, out, 50, 4096);
            CHECK(e.fast == 50 * unit + (first ? 3352 * (2u * NB_RATE) : 0));
            CHECK(!!e.short_irq == second);
            nb_render(&e, &p, out, 80, 4096);
            CHECK(!e.short_irq);
            CHECK(e.fast == 130 * unit + (second ? 2924 : first ? 3352 : 0) * (2u * NB_RATE) - interval);
            // Two wraps with all timing profiles by sample 248.
            nb_render(&e, &p, out, 118, 4096);
            CHECK(e.fast == 248 * unit + (second ? 2924 : first ? 3352 : 0) * (2u * NB_RATE) - 2 * interval);
            start();
            nb_stop(&e);
            CHECK(!e.short_irq);
        }
    for (int mode = CLOCK_OUT; mode <= CLOCK_TRS; mode++) {
        blank();
        e.sync = mode;
        p.tempo = 240;
        p.timing = TIMER_CGB;
        start();
        CHECK(!e.short_irq && !e.fast);
        nb_render(&e, &p, out, 130, 4096);
        CHECK(e.fast == 130 * unit - interval);
    }
}
static void test_timing(void) {
    blank();
    for (int b = 40; b <= 295; b += 5) {
        p.tempo = b;
        start();
        nb_render(&e, &p, out, 44100, 4096);
        CHECK(e.ticks == (unsigned)(b * 24 + 59) / 60);
    }
    blank();
    start();
    nb_render(&e, &p, out, 5292, 4096);
    CHECK(e.ticks == 6 && e.v[0].row == 0 && e.v[0].tick == 5);
    nb_render(&e, &p, out, 1, 4096);
    CHECK(e.ticks == 7 && e.v[0].row == 1);
    for (int model = TIMER_DMG; model <= TIMER_CGB; model++) {
        // A saved 125 BPM song advances after 43 whole tracker IRQs
        // on this row. A fresh zero remainder would take 44 IRQs.
        blank();
        p.timing = model;
        start();
        nb_render(&e, &p, out, 5291, 4096);
        CHECK(e.ticks == 6 && e.v[0].row == 0);
        nb_render(&e, &p, out, 1, 4096);
        CHECK(e.ticks == 7 && e.v[0].row == 1);
        e.v[0].tone.phase = 0xabcdecu;
        nb_tone_on(&e.v[0], &p, NULL, PU1, 67, e.hw);
        CHECK(e.v[0].tone.phase == 0xa00000u);
    }
    blank();
    nb_ensure(&p, 0, 1, 0, 1);
    p.phrase[1][0] = (NbCell){25, 1, FX_G, 1};
    start();
    tick(7);
    CHECK(e.v[0].row == 1 && e.v[1].row == 0);
    tick(1);
    CHECK(e.v[1].row == 1);
    tick(5);
    CHECK(e.v[0].row == 2 && e.v[1].row == 2);
    blank();
    p.chain[0][1] = (NbLink){1, 7};
    p.phrase[1][0] = (NbCell){25, 0, 0, 0};
    p.phrase[0][12] = (NbCell){0, NB_NONE, FX_H, 0};
    start();
    tick(73);
    CHECK(e.v[0].phrase == 1 && e.v[0].row == 0 && e.v[0].note == 67);
    tick(96);
    CHECK(e.v[0].phrase == 0);
    p.phrase[0][4] = (NbCell){0, NB_NONE, FX_H, 0x12};
    start();
    tick(25);
    CHECK(e.v[0].row == 2);
    tick(12);
    CHECK(e.v[0].row == 4);
    p.phrase[0][0].fx = FX_H;
    p.phrase[0][0].arg = 0xff;
    start();
    tick(1);
    CHECK(!e.playing);
    p.phrase[0][0].arg = 0;
    p.chain[0][1].phrase = NB_NONE;
    // H00 on the first row of the only phrase returns to the same
    // note. LSDj plays it once and advances instead of chasing H again.
    start();
    tick(1);
    CHECK(e.playing && e.v[0].row == 0 && e.v[0].note == 69);
    tick(6);
    CHECK(e.playing && e.v[0].row == 1);
    blank();
    nb_ensure(&p, 1, 0, 0, 1);
    nb_start(&e, &p, MODE_LIVE, 0, 0, 0, 0);
    nb_queue(&e, &p, 0, 1);
    tick(96);
    CHECK(e.v[0].song == 0);
    tick(1);
    CHECK(e.v[0].song == 1);
    nb_queue(&e, &p, 0, -2);
    tick(96);
    CHECK(!e.playing);
    blank();
    p.chain[0][1] = (NbLink){0, 0};
    nb_ensure(&p, 1, 0, 0, 1);
    nb_start(&e, &p, MODE_LIVE, 0, 0, 0, 0);
    nb_queue(&e, &p, 0, 1);
    nb_queue(&e, &p, 0, 1);
    tick(97);
    CHECK(e.v[0].song == 1);
    blank();
    e.sync = CLOCK_USB;
    start();
    nb_render(&e, &p, out, 44100, 4096);
    CHECK(!e.ticks);
    nb_pulse(&e, &p);
    nb_render(&e, &p, out, 8, 4096);
    CHECK(e.ticks == 1);
    nb_render(&e, &p, out, 44100, 4096);
    nb_render(&e, &p, out, 44100, 4096);
    CHECK(!e.playing);
    blank();
    // Native MIDI time stamps and the sample counter both wrap.
    CHECK(nb_clock_frame(0, 100, 100) == 353);
    CHECK(nb_clock_frame(100, 0xfffffff0u, 23984u) == 497);
    CHECK(nb_clock_frame(400, 1000u, 1000u - 96000u) == 576);
    CHECK(nb_clock_frame(40, 300000u, 2000u) == 40);
    CHECK(nb_clock_frame(0xfffffff0u, 24000u, 24000u) == 337);
    e.sync = CLOCK_TRS;
    start();
    e.frames = 0xffffffc0u;
    for (int i = 0; i < 26; ++i)
        nb_pulse_at(&e, e.frames + 30u + 882u * i);
    CHECK(e.ext_pulses == 24 && e.bpm == 125);
    nb_render(&e, &p, out, 30, 4096);
    CHECK(!e.ticks);
    for (int i = 0; i < 48; ++i) {
        nb_render(&e, &p, out, 1, 4096);
        CHECK(e.ticks == (unsigned)(i + 1));
        if (i < 24)
            nb_pulse_at(&e, e.frames - 1u + 882u * 24);
        nb_render(&e, &p, out, 881, 4096);
        CHECK(e.ticks == (unsigned)(i + 1));
    }
    CHECK(!e.ext_pulses);
    nb_pulse_at(&e, e.frames + 8);
    nb_stop(&e);
    start();
    nb_render(&e, &p, out, 50, 4096);
    CHECK(!e.ticks);
    blank();
    e.sync = CLOCK_OUT;
    e.midi_out = 1;
    start();
    nb_render(&e, &p, out, 44100, 4096);
    nb_stop(&e);
    CHECK(events[0xfa] == 1 && events[0xf8] == 50 && events[0xfc] == 1 && events[0x90] == 1 &&
          events[0x80] == 1);
}
static void fx(int id, int arg) {
    blank();
    p.phrase[0][0].fx = id;
    p.phrase[0][0].arg = arg;
    start();
    tick(1);
}
static void test_sweep_relative(void) {
    NbLane *v = &e.v[PU1];
    blank();
    p.inst[0].sweep = 0x3c ^ 127;
    p.phrase[0][0] = (NbCell){25, 0, FX_S, 0x21};
    p.phrase[0][1] = (NbCell){0, NB_NONE, FX_S, 0x10};
    p.phrase[0][2] = (NbCell){0, 0, FX_S, 0x10};
    p.phrase[0][3] = (NbCell){13, NB_NONE, FX_S, 0x0f};
    p.phrase[0][4] = (NbCell){25, 0, FX_S, 0};
    start();
    tick(1);
    CHECK(v->active && v->voice.sweep == (0x1b ^ 127) && v->tone.sweep_period == 1);
    tick(6);
    CHECK(v->voice.sweep == (0x0b ^ 127) && v->tone.sweep_period == 0);
    tick(6);
    CHECK(v->voice.sweep == (0x2c ^ 127));
    tick(6);
    CHECK(v->voice.sweep == (0x2d ^ 127) && v->tone.divisor == 1002);
    tick(6);
    CHECK(v->voice.sweep == (0x3c ^ 127) && p.inst[0].sweep == (0x3c ^ 127));

    // A sweep can mute the first trigger and re-enable the second
    // or do the opposite. The actual sample loop processes both.
    for (int model = TIMER_DMG; model <= TIMER_CGB; ++model) {
        int wait = model == TIMER_DMG ? 15 : 8;
        for (int initially = 0; initially < 2; ++initially) {
            blank();
            p.timing = model;
            p.inst[0].sweep = (initially ? 1 : 0) ^ 127;
            p.phrase[0][0] = (NbCell){34, 0, FX_S, initially ? 1 : 0x0f};
            start();
            nb_render(&e, &p, out, wait, 4096);
            CHECK(v->active == !initially && v->tone.sweep_write && v->tone.env_strobe == 1);
            nb_render(&e, &p, out, 1, 4096);
            CHECK(v->active == initially && !v->tone.sweep_write && v->tone.divisor == 298);
        }
        blank();
        p.timing = model;
        p.inst[0].sweep = 0x19 ^ 127;
        p.phrase[0][0] = (NbCell){25, 0, FX_S, 0x19};
        start();
        nb_render(&e, &p, out, wait, 4096);
        CHECK(!v->active);
        nb_render(&e, &p, out, 1, 4096);
        CHECK(v->active && v->tone.divisor == 501);
        blank();
        p.timing = model;
        p.inst[0].length = 8;
        p.phrase[0][1] = (NbCell){0, NB_NONE, FX_S, 0x80};
        start();
        nb_render(&e, &p, out, 2800, 4096);
        CHECK(!v->active);
        nb_render(&e, &p, out, 2700, 4096);
        CHECK(v->active && v->tone.length > 0 && v->tone.divisor == 298);
    }
}
static void test_commands(void) {
    NbLane *v = &e.v[0];
    fx(FX_A, 1);
    CHECK(v->table == 1);
    tick(1);
    CHECK(v->table_trans == 3);
    tick(2);
    CHECK(v->table_trans == 0);
    fx(FX_B, 0);
    CHECK(!v->active);
    fx(FX_B, 15);
    CHECK(v->active);
    fx(FX_C, 0x37);
    tick(1);
    CHECK(v->pitch == 768);
    tick(1);
    CHECK(v->pitch == 1792);
    tick(1);
    CHECK(v->pitch == 0);
    fx(FX_D, 2);
    CHECK(!v->active);
    tick(2);
    CHECK(v->active);
    fx(FX_E, 0x81);
    CHECK(v->tone.level == 8);
    fx(FX_F, 3);
    CHECK(v->detune == -24);
    fx(FX_G, 2);
    CHECK(v->duration == 8);
    fx(FX_K, 3);
    tick(2);
    CHECK(v->active);
    tick(1);
    CHECK(!v->active);
    blank();
    p.inst[0].pitch = TICK;
    p.phrase[0][1] = (NbCell){46, NB_NONE, FX_L, 4};
    start();
    tick(7);
    CHECK(v->slide == -2458);
    tick(2);
    CHECK(v->slide == -1230);
    tick(2);
    CHECK(v->slide == -2);
    tick(1);
    CHECK(v->slide == 0 && !v->slide_rate);
    fx(FX_M, 0x46);
    CHECK(e.master[0] == 4 && e.master[1] == 6);
    p.phrase[0][1] = (NbCell){0, NB_NONE, FX_M, 0x9e};
    tick(6);
    CHECK(e.master[0] == 5 && e.master[1] == 4);
    fx(FX_O, 1);
    CHECK(v->voice.pan == 1);
    fx(FX_P, 0xff);
    nb_render(&e, &p, out, 882, 4096);
    CHECK(v->bend < 0);
    fx(FX_R, 0xf2);
    CHECK(v->tone.level == 14);
    tick(4);
    CHECK(v->tone.level == 12);
    fx(FX_S, 0x34);
    CHECK(v->tone.sweep_period == 5);
    fx(FX_T, 0x27);
    CHECK(e.bpm == 295);
    fx(FX_V, 0x44);
    nb_render(&e, &p, out, 370, 4096);
    CHECK(v->pitch == -180);
    nb_render(&e, &p, out, 492, 4096);
    CHECK(v->pitch == 36);
    fx(FX_W, 2);
    CHECK(v->voice.duty == 2);
    p.phrase[0][1] = (NbCell){0, 255, FX_Z, 0};
    tick(6);
    CHECK(v->voice.duty == 2);
}
static void test_chance(void) {
    // Each B digit independently lets a complete synth note through.
    static const uint8_t args[] = {0x00, 0x0f, 0xf0, 0xff};
    static const uint8_t drums[] = {0x00, 0x02, 0x10, 0x12};
    for (int kit_mode = 0; kit_mode <= 1; kit_mode++) {
        blank();
        p.timing = TIMER_DMG;
        p.grooves[0][0] = 1;
        p.grooves[0][1] = 0;
        for (int c = 0; c < 4; c++) {
            if (kit_mode && c != WAV) {
                p.song[0][c] = NB_NONE;
                continue;
            }
            p.inst[c].fine = p.inst[c].pu2 = 0;
            int index = nb_ensure(&p, 0, c, 0, 1);
            CHECK(index >= 0 && index < NB_PHRASES);
            for (int row = 0; row < 16; row++)
                p.phrase[index][row] = (NbCell){kit_mode   ? 0x12
                                                : c == NOI ? 55
                                                           : 34,
                                                kit_mode ? 4 : c, FX_B, args[row % 4]};
        }
        start();
        for (int i = 0; i < 64; i++) {
            tick(1);
            CHECK(e.attacks == (i % 4 ? (kit_mode ? 4 : 15) : 0));
            if (kit_mode) {
                if (i % 4)
                    CHECK(e.v[WAV].note == drums[i % 4]);
            } else if (i % 4)
                for (int c = 0; c < 4; c++)
                    CHECK(c == NOI ? e.v[c].tone.shape == 5 : e.v[c].tone.divisor == 298);
        }
    }
    // Two starts advance the random stream. Reloading starts it again.
    uint64_t runs[3] = {0};
    blank();
    p.timing = TIMER_DMG;
    p.grooves[0][0] = 1;
    p.grooves[0][1] = 0;
    for (int r = 0; r < 16; r++)
        p.phrase[0][r] = (NbCell){34, 0, FX_B, 0x80};
    for (int pass = 0; pass < 3; pass++) {
        if (pass == 2)
            nb_reset(&e, &p);
        start();
        for (int i = 0; i < 64; i++) {
            tick(1);
            runs[pass] = (runs[pass] << 1) | e.attacks;
        }
        nb_stop(&e);
    }
    CHECK(runs[0] != runs[1] && runs[0] == runs[2]);
    // Z offsets apply to the previous literal parameter, without accumulating.
    p.phrase[0][0] = (NbCell){34, 0, FX_M, 0x12};
    for (int r = 1; r < 16; r++)
        p.phrase[0][r] = (NbCell){34, 0, FX_Z, 0x22};
    int values = 0;
    start();
    for (int i = 0; i < 512; i++) {
        tick(1);
        int x = e.master[0] - 1, y = e.master[1] - 2;
        CHECK(x >= 0 && x <= 2 && y >= 0 && y <= 2);
        if (!(i & 15))
            CHECK(!x && !y);
        else
            values |= 1 << (3 * x + y);
    }
    CHECK(values == 511);
    // A table BF2 hops with probability 15/16 and can fall through.
    blank();
    p.timing = TIMER_DMG;
    p.grooves[0][0] = 1;
    p.grooves[0][1] = 0;
    for (int r = 0; r < 16; r++)
        p.phrase[0][r] = (NbCell){34, 0, 0, 0};
    p.inst[0].table = 0;
    nb_zero(p.table[0], sizeof p.table[0]);
    p.table[0][0] = (NbTableCell){0, 0, FX_B, 0xf2, 0, 0};
    p.table[0][2].transpose = 12;
    start();
    int jumps = 0;
    for (int i = 0; i < 1024; i++) {
        tick(1);
        CHECK(e.v[0].table_trans == 0 || e.v[0].table_trans == 12);
        jumps += e.v[0].table_trans == 12;
    }
    CHECK(jumps >= 920 && jumps < 1000);
}
static void test_kit_blocks(void) {
    blank();
    p.timing = TIMER_DMG;
    nb_zero(&kit, sizeof kit);
    memcpy(kit.magic, "NBK2", 4);
    for (int j = 0; j < 15; ++j)
        kit.ends[j][0] = j ? 65 : 33;
    for (int j = 0; j < 65; ++j)
        nb_pack(kit.data, j, j < 32 ? (j & 15) : j == 32 ? 4 : 15);
    nb_seal(&kit, sizeof kit);
    CHECK(nb_kit_valid(&kit));
    nb_preset(&p.inst[2], KIT);
    p.inst[2].kit[0] = p.inst[2].kit[1] = 3;
    e.user = &kit;
    NbLane *v = &e.v[WAV];
    NbTone *t = &v->tone;
    for (int half = 0; half <= 1; ++half) {
        p.inst[2].half = half;
        p.inst[2].fine = (uint8_t)(half ? -57 : 127);
        nb_key_on(&e, &p, WAV, 0x10, 2, 53, 127);
        int n = (NB_RATE * 11704 * (1 + half) + 4194303) / 4194304;
        nb_render(&e, &p, out, n, 4096);
        CHECK(v->active && t->kit_load && t->pos[0] == 32);
        CHECK(t->divisor == (half ? 423 : 56));
        CHECK(!memcmp(kit.data, t->kit_frame, 16));
        nb_render(&e, &p, out, 1, 4096);
        CHECK(t->pos[0] == 64 && nb_packed(t->kit_frame, 0) == 4);
        for (int j = 1; j < 32; ++j)
            CHECK(nb_packed(t->kit_frame, j) == 8);
        nb_render(&e, &p, out, n, 4096);
        CHECK(!v->active);
    }
    for (int clip = 0; clip < 4; ++clip) {
        p.inst[2].clip = clip;
        nb_key_on(&e, &p, WAV, 0x12, 2, 53, 127);
        nb_render(&e, &p, out, 1, 4096);
        CHECK(nb_packed(t->kit_frame, 0) == 7);
        int peak[] = {15, 15, 8, 6};
        CHECK(nb_packed(t->kit_frame, 15) == peak[clip]);
        CHECK(t->pos[1] == 65);
    }
    // A missing bank, a past-end offset and a one-block loop at the
    // beginning of the next sample must not cross sample boundaries.
    p.slice[2].size[0] = p.slice[2].loop[0] = 1;
    nb_key_on(&e, &p, WAV, 0x20, 2, 53, 127);
    for (int i = 0; i < 256; ++i) {
        nb_kit_loop(v, i);
        nb_kit_seek(v, (int8_t)i);
        nb_render(&e, &p, out, 250, 4096);
        CHECK(v->active);
        for (int j = 0; j < 32; ++j)
            CHECK(nb_packed(t->kit_frame, j) == 15);
    }
    p.slice[2].offset[0] = 255;
    nb_key_on(&e, &p, WAV, 0x20, 2, 53, 127);
    nb_render(&e, &p, out, 1, 4096);
    CHECK(!v->active);
    e.user = NULL;
    p.slice[2].offset[0] = 0;
    nb_key_on(&e, &p, WAV, 0x12, 2, 53, 127);
    nb_render(&e, &p, out, 1, 4096);
    CHECK(!v->active);
    e.user = &kit;
    // Tied note following an instrument type edit.
    nb_preset(&p.inst[2], WAVE);
    nb_key_on(&e, &p, WAV, 48, 2, 53, 127);
    nb_render(&e, &p, out, 16, 4096);
    nb_preset(&p.inst[2], KIT);
    p.inst[2].kit[0] = 3;
    nb_key_on(&e, &p, WAV, 0x20, NB_NONE, 53, 127);
    nb_render(&e, &p, out, 1, 4096);
    CHECK(v->type == KIT && v->active && t->divisor == 183 && t->pos[0] == 65);
}
static void test_kit_bounds(void) {
    blank();
    p.timing = TIMER_DMG;
    nb_zero(&kit, sizeof kit);
    memcpy(kit.magic, "NBK2", 4);
    nb_preset(&p.inst[2], KIT);
    p.inst[2].kit[0] = 3;
    p.slice[2].size[0] = 1;
    NbLane *v = &e.v[WAV];
    NbTone *t = &v->tone;
    // Reject S86 in the final block of hit 1. Timing extends six frames
    // past its end, but none may expose the adjacent hit or the next loop.
    for (int i = 0; i < 15; ++i) {
        int edge = (i ? 50 : 42) * 32;
        kit.ends[i][0] = (uint8_t)edge;
        kit.ends[i][1] = (uint8_t)(edge >> 8);
    }
    for (int i = 0; i < 50 * 32; ++i)
        nb_pack(kit.data, i, i < 42 * 32 ? 3 : 15);
    nb_seal(&kit, sizeof kit);
    CHECK(nb_kit_valid(&kit));
    e.user = &kit;
    p.inst[2].half = 0;
    p.slice[2].loop[0] = 0;
    p.slice[2].offset[0] = 41;
    nb_key_on(&e, &p, WAV, 0x10, 2, 53, 127);
    nb_kit_loop(v, 0x86);
    CHECK(t->hi[0] == 42 * 32 && t->end[0] == 48 * 32);
    for (int block = 0; block < 7; ++block) {
        nb_render(&e, &p, out, block ? 123 : 10, 4096);
        CHECK(v->active && t->pos[0] == (42 + block) * 32);
        for (int j = 0; j < 32; ++j)
            CHECK(nb_packed(t->kit_frame, j) == (block ? 8 : 3));
    }
    nb_render(&e, &p, out, 123, 4096);
    CHECK(!v->active);
}
static void test_outputs(void) {
    // The amplifier sits behind the mixer. DAC feeds and timing remain identical.
    static int16_t reference[44100 * 4], stems[44100 * 4];
    double power[NB_AMPS] = {0};
    blank();
    p.inst[0].env[0] = 0xa0;
    p.inst[0].duty = 2;
    for (int a = 0; a < NB_AMPS; a++) {
        p.amp = a;
        nb_seal(&p, sizeof p);
        CHECK(nb_valid(&p));
        nb_reset(&e, &p);
        nb_key_on(&e, &p, 0, 36, 0, 36, 127);
        nb_render_stems(&e, &p, out, 44100, 4096, stems);
        if (a == 0)
            memcpy(reference, stems, sizeof stems);
        CHECK(!memcmp(reference, stems, sizeof stems));
        for (int i = 5000; i < 33000; i++) {
            CHECK(out[2 * i] == out[2 * i + 1]);
            power[a] += (double)out[2 * i] * out[2 * i];
        }
    }
    double pocket = 10 * log10(power[AMP_POCKET] / power[0]);
    double color = 10 * log10(power[AMP_COLOR] / power[0]);
    printf("Stereo at C2: Pocket %.2f dB, Color %.2f dB vs DMG. Stems identical.\n", pocket, color);
    CHECK(pocket > -3.1 && pocket < -2.9);
    CHECK(color > -6.9 && color < -6.7);
    p.amp = NB_AMPS;
    nb_seal(&p, sizeof p);
    CHECK(!nb_valid(&p));
}
static void test_audio(void) {
    blank();
    for (int c = 0; c < 4; c++) {
        nb_reset(&e, &p);
        p.inst[c].env[0] = 0xf0;
        if (c == 2) {
            p.inst[2].play = MANUAL;
            for (int i = 0; i < 32; i++)
                nb_pack(p.wave[0], i, i < 16 ? 0 : 15);
        }
        nb_key_on(&e, &p, c, c == 3 ? 54 : 69, c, 69, 127);
        nb_render(&e, &p, out, 44100, 4096);
        int count = 0, max = 0, below = 0;
        for (int i = 1; i < 44100; i++) {
            // Ignore sub-threshold ringing from band-limited edges.
            if (out[2 * i] < -75000)
                below = 1;
            if (below && out[2 * i] > 75000) {
                count++;
                below = 0;
            }
            int n = abs(out[2 * i]);
            if (n > max)
                max = n;
            CHECK(out[2 * i + 1] == out[2 * i]);
        }
        printf("Voice %d: %d positive crossings / s, peak %.1f dBFS\n", c, count, 20 * log10(max / 8388608.));
        CHECK(max > 300000);
        if (c < 3)
            CHECK(abs(count - 440) <= 2);
        nb_key_off(&e, 69);
        nb_render(&e, &p, out, 44100, 4096);
        CHECK(abs(out[88198]) < 16);
    }
    nb_key_on(&e, &p, 2, 0x12, 4, 36, 127);
    nb_render(&e, &p, out, 4000, 4096);
    CHECK(e.peak[2] > 20000);
    nb_render(&e, &p, out, 44100, 4096);
    CHECK(!e.v[2].active);
    nb_key_on(&e, &p, 2, 1, NB_SPEECH, 36, 127);
    nb_render(&e, &p, out, 4000, 4096);
    CHECK(e.peak[2] > 20000);
    nb_render(&e, &p, out, 44100, 4096);
    CHECK(!e.v[2].active);
    nb_init(&p, 1);
    nb_reset(&e, &p);
    start();
    int clipped = 0;
    for (int i = 0; i < 32; i++) {
        nb_render(&e, &p, out, 44100, 4096);
        for (int k = 0; k < 88200; k++)
            if (abs(out[k]) > 8388600)
                clipped++;
    }
    CHECK(!clipped && e.playing && e.ticks == 1600);
}
static void test_words(void) {
    nb_init(&p, 0);
    nb_reset(&e, &p);
    NbWord *w = &p.word[0];
    *w = (NbWord){{'H', 'O', 'L', 'D'}, {26, 59}, {0, 1}};
    nb_key_on(&e, &p, WAV, 1, NB_SPEECH, 47, 127);
    NbLane *v = e.v + WAV;
    for (int i = 0; i < 12; ++i) {
        nb_render(&e, &p, out, 44100, 4096);
        CHECK(v->active && v->tone.speech_active && v->tone.phone == 0);
        CHECK(v->tone.divisor == 183 && v->tone.speech_id == 26);
    }
    nb_key_off(&e, 47);
    nb_render(&e, &p, out, 128, 4096);
    CHECK(!v->active);
    // Releasing before reaching a sustained sound must also avoid a stuck voice.
    *w = (NbWord){{0}, {9, 1}, {3, 0}};
    nb_key_on(&e, &p, WAV, 1, NB_SPEECH, 47, 127);
    nb_render(&e, &p, out, 140, 4096);
    nb_key_off(&e, 47);
    nb_render(&e, &p, out, 10000, 4096);
    CHECK(!v->active);
    *w = (NbWord){{0}, {59}, {0}};
    nb_key_on(&e, &p, WAV, 1, NB_SPEECH, 47, 127);
    nb_render(&e, &p, out, 100, 4096);
    CHECK(v->active && v->tone.speech_id == 59);
    nb_render(&e, &p, out, 4500, 4096);
    CHECK(!v->active);
    *w = (NbWord){{0}, {0, 1}, {5, 0}};
    nb_key_on(&e, &p, WAV, 1, NB_SPEECH, 47, 127);
    CHECK(!v->active);
    for (int i = 0; i < 16; i++) {
        w->phone[i] = 1;
        w->duration[i] = 1;
    }
    nb_key_on(&e, &p, WAV, 1, NB_SPEECH, 47, 127);
    nb_render(&e, &p, out, 18000, 4096);
    CHECK(!v->active && v->tone.phone == 16);
}
static void stress(void) {
    srand(51);
    for (int pass = 0; pass < 180; pass++) {
        nb_init(&p, 1);
        nb_reset(&e, &p);
        for (int i = 0; i < 16; i++) {
            uint8_t *a = (uint8_t *)&p.synth[i];
            for (int j = 4; j < 16; j++)
                a[j] = (uint8_t)rand();
            p.synth[i].phase = pass & 3;
            p.synth[i].signal = (pass >> 2) & 3;
            p.synth[i].dist = pass % 3;
            nb_generate(&p, i);
        }
        for (int i = 0; i < 16; i++) {
            p.grooves[0][i] = 1;
            for (int ch = 0; ch < 4; ch++) {
                int ins = ch == 2 ? (int[]){2, 4, 64, 11}[rand() % 4] : ch;
                p.phrase[ch][i] = (NbCell){rand() & 255, ins, rand() % FX_COUNT, rand() & 255};
                p.inst[ch].table = ch;
                p.table[ch][i] = (NbTableCell){rand() & 255, (int8_t)rand(),    rand() % FX_COUNT,
                                               rand() & 255, rand() % FX_COUNT, rand() & 255};
            }
        }
        nb_seal(&p, sizeof p);
        CHECK(nb_valid(&p));
        e.user = &kit;
        start();
        nb_render(&e, &p, out, 44100, 4096);
    }
}
int main(void) {
    test_project();
    test_timing();
    test_fast_start();
    test_attacks();
    test_power_on();
    test_noise_modes();
    test_bend_end();
    test_period_latch();
    test_pulse_registers();
    test_wave_prime();
    test_wave_preview();
    test_manual_frames();
    test_resync();
    test_gates();
    test_amplitude();
    test_transpose();
    test_commands();
    test_sweep_relative();
    test_chance();
    test_kit_blocks();
    test_kit_bounds();
    test_outputs();
    test_audio();
    test_words();
    stress();
    printf("Engine checks passed (%d assertions).\n", checks);
    return 0;
}
