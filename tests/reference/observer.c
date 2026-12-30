// SPDX-License-Identifier: MPL-2.0
// Test-only translation unit. Compile the normal oscillator exactly once and
// inspect the private noise divider between its input strobes.
#include "tone.c"

static void clocks_only(NbTone *t, int time) {
    // A zero level holds the DAC fixed. All oscillator state still advances.
    NbDac d = {.last = 240};
    while (time > 0) {
        int cycles = nb_min(time, APU / NB_RATE);
        noise_advance(t, &d, 0, 0, cycles * NB_RATE);
        t->noise_grid += cycles * NB_RATE;
        if (t->noise_grid >= TICK_PERIOD)
            t->noise_grid -= TICK_PERIOD;
        time -= cycles;
    }
}

// Input is the trigger alignment, initial pitch and subsequent timed pitch
// and trigger writes only. Observe the state just before each write, leaving
// the indicated number of outstanding clocks unprocessed until afterwards.
int divider_trace(int timer, int shape, int align, int count, const int32_t events[][4],
                  int32_t output[][4]) {
    if (timer < TIMER_DMG || timer > TIMER_CGB || (unsigned)shape > 255 || count < 0 || count > 4096)
        return -1;
    NbTone t = {0};
    t.profile = timer;
    t.noise_grid = (align & 3) * NB_RATE;
    nb_tone_noise(&t, shape);
    noise_restart(&t, 0, NOISE_COLD);
    int last = 0;
    for (int j = 0; j < count; j++) {
        int at = events[j][0], pending = events[j][1], next = events[j][2];
        if (at < last || at > 4194304 || pending < 0 || pending > at - last || (unsigned)next > 255)
            return -2;
        clocks_only(&t, at - last - pending);
        output[j][0] = t.phase >> 17;
        output[j][1] = t.timer_left / NB_RATE;
        output[j][2] = t.lfsr ^ 0x7fff;
        output[j][3] = t.noise_latch ^ 1;
        clocks_only(&t, pending);
        if (events[j][3] == 0x22)
            noise_clock_select(&t, next, 0);
        else if (events[j][3] == 0x23 && next >= 128) {
            if (timer == TIMER_DMG && noise_align(&t, 0)) {
                clocks_only(&t, 6);
                at += 6;
            }
            noise_restart(&t, 0, NOISE_RUNNING);
        } else
            return -3;
        last = at;
    }
    return count;
}

// Replay repeated strikes with the actual synth's fractional start path.
// Events are NR44 time, NR43 value, and the next readout time, in 2 MHz
// clocks from the first trigger. No recorded oscillator state is supplied.
// The new pitch reaches the counter 15 CPU machine cycles before NR44.
int repeat_trace(int timer, int align, int gated, int count, const int32_t events[][3], int32_t output[][4]) {
    if (timer < TIMER_DMG || timer > TIMER_CGB || count < 0 || count > 4096)
        return -1;
    NbTone old = {0};
    int last = 0;
    for (int j = 0; j < count; j++) {
        int at = events[j][0], shape = events[j][1], end = events[j][2];
        if (at < last || at > 4194304 || end < at + 48 || end > 4194304 || at - last > 24000 ||
            (unsigned)shape > 255)
            return -2;
        // Alternate between early and late sample positions as the
        // sequencer and sample clocks move in and out of alignment.
        int lag = (int)(((int64_t)at * NB_RATE + APU / 2) % APU) - APU / 2;
        NbTone next = {.profile = timer, .phase = old.phase};
        nb_tone_noise(&next, shape);
        noise_start(&next, j ? &old : 0, (at - last) * NB_RATE, lag, (align + at) & 3);
        // Short gates in this test always retire before the next attack.
        // Only the free-running divider is compared in that condition.
        if (gated)
            next.muted_osc = OSC_GATED;
        int64_t left = (int64_t)(end - at) * NB_RATE + lag;
        while (left > 0) {
            int step = left > APU ? APU : (int)left;
            noise_advance(&next, 0, 0, 0, step);
            left -= step;
        }
        output[j][0] = next.phase >> 17;
        output[j][1] = next.timer_left / NB_RATE;
        output[j][2] = next.lfsr ^ 0x7fff;
        output[j][3] = next.noise_latch ^ 1;
        old = next;
        last = end;
    }
    return count;
}

// Supply the exact state at one change of the divider tap, away from a reload.
int divider_bits(int prev, int next, int counter, int state, int before7) {
    NbTone t = {0};
    t.profile = TIMER_CGB;
    t.phase = ((uint32_t)counter & 0x3fffu) << 17;
    t.noise_history = (prev & 8) ? 2 | (before7 & 1) : 0;
    t.lfsr = (state & 0x7fff) ^ 0x7fff;
    noise_glitch(&t, prev, next, 0);
    return t.lfsr ^ 0x7fff;
}

// Independent scheduling check. Give the firmware the starting note,
// chord command and tick number only, then read the computed NR43 delay.
int chord_latency(int timer, int safe, int note, int command, int tick) {
    NbLane lane = {0};
    lane.tone.profile = timer;
    lane.voice.safe = safe;
    lane.note = note;
    lane.arp = command;
    lane.tone.noise_tick = tick;
    return noise_latency(&lane);
}

int chord_group(int note, int command) {
    return chord_delay_row(note, command, 0) - NOISE_CHORD_BASE;
}
