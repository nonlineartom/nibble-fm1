// SPDX-License-Identifier: MPL-2.0
// Reconcile the two pulse timers with the write inside a sample.
// One 1.048576 MHz count is NB_RATE units. One sample is NB_PULSE_HZ.
// time is the signed distance from the grid frame to the trigger.
// The audible switch is delayed by an integer number of frames.
#ifndef NIBBLE_PULSE_H
#define NIBBLE_PULSE_H
#include "nibble.h"

static void nb_pulse_start(NbLane *v, int time, int delay, int divisor) {
    NbTone *t = &v->tone;
    const NbTone *old = &v->prior.tone;
    int step = t->phase >> 21;
    int color = t->profile == TIMER_CGB;
    int warm = v->prior.velocity && old->muted_osc != OSC_GATED;
    if (v->prior.velocity && old->timer_left && old->divisor > 0) {
        int span = old->divisor * NB_RATE;
        int left = (int)old->timer_left - time;
        // A negative time means the preceding pulse was already rendered
        // through this point. Rewind to its last completed timer period.
        int elapsed = left <= 0 ? 1 + (-left) / span : time >= 0 ? 0 : -((left - 1) / span);
        left += elapsed * span;
        if (elapsed) {
            step = (step + elapsed) & 7;
            t->pulse_latch = nb_duty(v->prior.duty, step);
        }
        // The tracker changes duty 140 crystal cycles before NR14/NR24.
        // The DMG samples that width on each rollover, including one
        // between the duty write and the trigger.
        if (!color && left <= span && span - left < 35 * NB_RATE)
            t->pulse_latch = nb_duty(v->voice.duty, step);
        if (color && divisor > 1024 && left < 1025 * NB_RATE) {
            step = (step + 1) & 7;
            t->pulse_latch = nb_duty(v->voice.duty, step);
        }
    }
    // DMG-B start latch to the first timer strobe is 4*N+7 crystal
    // cycles on a cold pulse, 4*N+3 on a running pulse. Color has a
    // different trigger phase relative to the renderer.
    int lead = ((warm ? 3 : 7) + (color ? 2 : 0)) * (NB_RATE / 4);
    int span = divisor * NB_RATE;
    int left = span + lead + time - nb_max(delay, 0) * NB_PULSE_HZ;
    if (left <= 0) {
        int clocks = 1 + (-left) / span;
        step = (step + clocks) & 7;
        left += clocks * span;
        t->pulse_latch = nb_duty(v->voice.duty, step);
    }
    t->phase = step << 21;
    t->timer_left = left;
    v->prior.clocked = 1;
}
#endif
