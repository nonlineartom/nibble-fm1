// SPDX-License-Identifier: MPL-2.0
// Replay the firmware check page through the unmodified mixer and resampler.
// No board-facing callbacks run in this diagnostic.
#include "nibble.h"
#include "pulse.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define PLAT_POOL
enum { PG_CHECK = 0 };
static struct {
    int pos[1], need;
    uint32_t toast_end;
} ed;
static struct {
    int stem_pre, stem_trim;
} prefs;
static uint32_t plat_lock(void) {
    return 0;
}
static void plat_unlock(uint32_t x) {
    (void)x;
}
void nb_out(uint8_t s, uint8_t a, uint8_t b) {
    (void)s;
    (void)a;
    (void)b;
}
#include "check.h"

static int tick, capture, panel;
static int16_t stems[2 * NB_RATE][4];
void nb_trace_dac(int value, int fraction) {
    assert(fraction >= 0 && fraction <= 32);
    if (value == 0 || tick >= capture)
        return; // DAC disconnected
    assert(value >= -240 && value <= 240 && (240 - value) % 32 == 0);
    int frame = panel ? 0 : check_synth.v[WAV].tone.ram_frame;
    printf("%d %d %d\n", tick * 32 + fraction, (240 - value) / 32, frame);
}

// A note plus S rewrites PU1. Expose the timer and gate during
// both triggers using the exact same audio loop as normal playback.
static int sweep(int note, int nr10, int arg) {
    if ((unsigned)note > 132 || note < 1 || (unsigned)nr10 > 127 || (unsigned)arg > 255)
        return 1;
    nb_init(&check_patch, 0);
    check_patch.timing = TIMER_DMG;
    check_patch.tempo = 128;
    check_patch.song[0][0] = 0;
    check_patch.chain[0][0].phrase = 0;
    check_patch.phrase[0][0] = (NbCell){note, 0, FX_S, arg};
    nb_preset(check_patch.inst, PULSE);
    check_patch.inst[0].env[0] = 0xf0;
    check_patch.inst[0].duty = 0;
    check_patch.inst[0].sweep = nr10 ^ 127;
    nb_reset(&check_synth, &check_patch);
    nb_start(&check_synth, &check_patch, MODE_SONG, PU1, 0, 0, 0);
    int32_t lr[2];
    NbLane *v = check_synth.v;
    for (int i = 0; i < 24; i++) {
        nb_render(&check_synth, &check_patch, lr, 1, 4096);
        printf("%d\n", v->active ? v->tone.divisor : 0);
    }
    return 0;
}

// Exercise the production reload and sample paths with exact register
// timestamps. Probe every timer rollover before the output filter.
// Input and output are in DMG crystal clocks relative to each trigger.
static int pulses(int late) {
    NbLane v = {0};
    int ch, period, duty, clocks, next, distance = 0;
    while (scanf("%d%d%d%d%d", &ch, &period, &duty, &clocks, &next) == 5) {
        assert((unsigned)ch < 2 && period >= 24 && period <= 2048 && clocks > 0 && clocks < 20000);
        assert((unsigned)duty <= 3 && (unsigned)next <= 3);
        v.prior.velocity = v.active;
        v.prior.tone = v.tone;
        v.prior.duty = v.voice.duty;
        v.active = 1;
        v.velocity = 127;
        v.voice.duty = duty;
        v.table_env = -1;
        v.tone.level = 15;
        v.tone.profile = TIMER_DMG;
        v.tone.divisor = period;
        int wait = distance > 0 ? (distance + NB_PULSE_HZ / 2) / NB_PULSE_HZ : 0;
        nb_pulse_start(&v, distance, wait, period);
        // Start the audio frame at the rounded write. A late trigger is
        // observed in the first frame after the sequencer catches up.
        int pos = wait * NB_PULSE_HZ - distance;
        int end = clocks * (NB_RATE / 4);
        NbLane audible = v;
        int saved = 0;
        while (pos < end) {
            if (!late && !saved && pos + 3 * NB_PULSE_HZ >= end) {
                v = audible;
                distance = end - pos;
                saved = 1;
            }
            int before = audible.tone.phase >> 21;
            int due = pos + audible.tone.timer_left;
            audible.voice.duty = due >= end - 35 * NB_RATE ? next : duty;
            nb_sample(&audible, &check_patch, NULL, ch);
            pos += NB_PULSE_HZ;
            if ((int)(audible.tone.phase >> 21) != before && due < end) {
                assert(due > 0 && due % (NB_RATE / 4) == 0);
                printf("%d %d\n", due / (NB_RATE / 4), audible.tone.pulse_latch == 2 ? 15 : 0);
            }
        }
        if (late) {
            v = audible;
            v.voice.duty = duty;
            distance = end - pos;
        }
        puts("end");
    }
    return 0;
}

int main(int argc, char **argv) {
    if (argc == 3 && !strcmp(argv[1], "pulses"))
        return pulses(atoi(argv[2]));
    if (argc == 5 && !strcmp(argv[1], "sweep"))
        return sweep(atoi(argv[2]), atoi(argv[3]), atoi(argv[4]));
    if (argc != 4)
        return 1;
    int index = atoi(argv[1]);
    capture = atoi(argv[2]);
    if (index < 0 || index > CHECK_COUNT || capture < 1 || capture > CHECK_ON)
        return 2;
    prefs.stem_pre = prefs.stem_trim = 1;
    panel = index < CHECK_COUNT;
    if (panel) {
        nb_check_enter();
        nb_check_play(index, 0);
    } else {
        nb_init(&check_patch, NB_KEY_WAVES);
        check_patch.timing = TIMER_DMG;
        nb_reset(&check_synth, &check_patch);
        nb_start(&check_synth, &check_patch, MODE_SONG, WAV, 0, 0, 0);
    }
    int32_t lr[2];
    int count = panel ? CHECK_ON : 2 * NB_RATE;
    for (tick = 0; tick < count; tick++) {
        if (!panel)
            nb_render_stems(&check_synth, &check_patch, lr, 1, 4096, stems[tick]);
        else
            nb_check_render(lr, 1, 4096, stems[tick]);
    }
    FILE *file = fopen(argv[3], "wb");
    if (!file)
        return 3;
    size_t written = fwrite(stems, sizeof *stems, count, file);
    return fclose(file) || written != (size_t)count;
}
