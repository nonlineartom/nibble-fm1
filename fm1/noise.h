// SPDX-License-Identifier: MPL-2.0
// Clock and trigger model for the Game Boy noise channel. Included by tone.c.
// Hardware investigation and revision-specific observations by Lior Halphon
// and the SameBoy project, https://github.com/LIJI32/SameBoy/issues/397.
// The tests in tests/reference/ replay actual NR43 writes from the tracker.
#include "noise_timing.h"

// Time units are APU clocks at 2,097,152 Hz, scaled by the sample rate.
// The divider advances on its old schedule until it reloads. A new pitch
// can select a different tap before that happens. This is audible on drums.
enum { APU = 2097152, TICK_PERIOD = 5852 * NB_RATE };
static inline uint32_t noise_back(uint32_t r) {
    return (r ^ (r >> 1)) & 1;
}
static inline uint32_t noise_step(uint32_t r, int shape, uint32_t fb) {
    uint32_t both = (shape & 8) ? 0x4040 : 0x4000;
    return ((r >> 1) & ~both) | (fb ? both : 0);
}
static inline uint32_t noise_step_now(uint32_t r, int shape) {
    return noise_step(r, shape, noise_back(r));
}
static inline unsigned noise_span(int shape) {
    int d = shape & 7;
    return (d ? 4 * d : 2) * NB_RATE;
}
static inline int noise_align(NbTone *t, unsigned part) {
    return (int)((t->noise_grid + part + NB_RATE / 2) / NB_RATE) & 3;
}
enum { NOISE_COLD, NOISE_RUNNING, NOISE_BACKGROUND };
static void noise_prime(NbTone *t, int pos, int state) {
    int active = state == NOISE_RUNNING;
    int d = t->noise_live & 7;
    // NR44 clears the sequencer within the divider but preserves the
    // 14-bit ripple counter. Store the complement of the physical LFSR.
    t->phase &= 0x7ffe0000u;
    t->lfsr = 0x7fff;
    t->noise_bit = 1;
    t->noise_latch = t->profile == TIMER_DMG;
    int extra = 0;
    if (t->profile) {
        // On the DMG a cold NR44 at phase 2 starts six clocks later.
        // A CGB-E starts immediately, even on an odd alignment.
        int delayed = !state && t->profile == TIMER_DMG && pos == 2;
        if (delayed)
            pos = 0;
        extra = d ? 2 + ((-pos) & 3) : 4;
        if (d == 1) {
            if (active && pos == 1)
                extra -= 4;
            if ((!pos && state != NOISE_BACKGROUND && (!active || t->noise_live >> 4)) ||
                (pos == 3 && !active))
                extra += 4;
        }
        if (!d && (pos & 1) && t->profile == TIMER_CGB)
            extra += state ? -1 : 1;
        if (delayed)
            extra += 6;
        // A retrigger can coincide with a divider increment. At divisor
        // one it can also clock the freshly cleared register immediately.
        int carry = active && d == 1 && !pos && t->timer_left == 2 * NB_RATE;
        if (carry || (d > 1 && state && t->timer_left == NB_RATE)) {
            t->phase = (t->phase + 0x20000u) & 0x7fffffffu;
            uint32_t mask = 1u << (t->noise_live >> 4);
            if (carry && (((t->phase >> 17) & (2 * mask - 1)) == mask)) {
                t->lfsr = noise_step_now(t->lfsr, t->noise_live);
                t->noise_history = (t->noise_live & 8) ? 2 : 0;
            }
        }
        if (active && d == 0) {
            if (pos == 3 && t->profile == TIMER_CGB) {
                // Divisor zero at phase 3 on CGB-E can seed an alternating
                // pattern. The DAC still waits for the first clock.
                t->lfsr ^= 0x55;
            }
            if (!pos && t->timer_left == 2 * NB_RATE)
                extra += 28;
        }
    }
    t->timer_left = t->noise_period + extra * NB_RATE;
}
static void noise_restart(NbTone *t, unsigned part, int state) {
    noise_prime(t, t->profile ? noise_align(t, part) : 0, state);
}
static int noise_reload_bias(const NbTone *t, int align) {
    if (!(t->noise_live & 7))
        return 0;
    return t->profile == TIMER_DMG ? 4 - ((align + 2) & 3) : ((2 - align) & 3);
}

// Advance just the counter through the outgoing note. An early trigger
// may require backing up over the last few clocks of an already mixed
// frame. The old shift register will be cleared at the new trigger.
static int noise_count(NbTone *t, int period, int left, int elapsed) {
    int remaining = left - elapsed;
    int n = remaining <= 0 ? 1 + (-remaining) / period : elapsed >= 0 ? 0 : -((remaining - 1) / period);
    t->phase = (t->phase + ((uint32_t)n << 17)) & 0x7ffe0000u;
    return remaining + n * period;
}
static inline void noise_advance(NbTone *t, NbDac *d, int level, unsigned start, unsigned end);

// NR43 selects the new divisor 15 CPU machine cycles before NR44. An
// interrupt between the writes can stretch this interval in the tracker.
// The outgoing divider finishes its countdown, even after a length gate.
// time measures from the sequencer frame, lag from the audible switch.
static void noise_start(NbTone *t, const NbTone *old, int time, int lag, int pos) {
    if (!t->noise_period)
        return;
    int state = NOISE_COLD;
    int delayed = t->profile == TIMER_DMG && pos == 2 ? 6 : 0;
    int lead = t->profile == TIMER_CGB ? 15 : 30;
    if (old && old->noise_period && old->timer_left) {
        state = old->muted_osc == OSC_GATED ? NOISE_BACKGROUND : NOISE_RUNNING;
        int left = noise_count(t, old->noise_period, old->timer_left, time - lead * NB_RATE);
        if (left == (int)old->noise_period)
            left = t->noise_period + noise_reload_bias(t, (pos - lead) & 3) * NB_RATE;
        t->timer_left = noise_count(t, t->noise_period, left, (lead + delayed) * NB_RATE);
    }
    noise_prime(t, (pos + delayed) & 3, state);
    lag += delayed * NB_RATE;
    if (lag < 0)
        noise_advance(t, 0, 0, 0, -lag);
    else
        t->timer_left += lag;
}
void nb_noise_start(NbLane *v, int time, int delay, int second, int fraction) {
    NbTone *t = &v->tone;
    // Approximate renderer phase and initial APU divider alignment.
    // A calibration with four playing tracks placed the average noise
    // edge about six CPU machine cycles into the output frame.
    int offset = (t->profile == TIMER_CGB ? 6 : 12) * NB_RATE;
    int pos = (((time - fraction) / NB_RATE) + 2) & 3;
    time += offset;
    v->prior.clocked = 1;
    noise_start(t, v->prior.velocity ? &v->prior.tone : 0, time, time - delay * APU, pos);
    if (t->env_strobe) {
        // The E command with length enabled strobes NR44 a second time.
        t->noise_pair = 1 + ((((second - fraction) / NB_RATE) + 2) & 3);
        t->noise_lag = second + offset - (delay + t->env_strobe - 1) * APU;
    }
}
// Remember the bit that short mode replaced at the feedback tap.
static inline uint8_t noise_history(uint32_t r, int shape) {
    return (shape & 8) ? 2u | (((r >> 7) ^ 1) & 1) : 0;
}
// CGB-E can transiently select the new bank with the old low address.
// In the upper bank the observed transfer is sometimes only partial.
// Use physical polarity inside this helper. The masks describe the
// response to synthetic counter and LFSR states in the register tests.
static uint32_t color_partial(NbTone *t, int prev, int shape, int high) {
    int src = prev >> 4, dst = (shape >> 4) & 7;
    unsigned seed = (shape & 8) ? 0x4040u : 0x4000u;
    unsigned old = t->lfsr ^ 0x7fffu;
    if (high) {
        if (!(dst & ~src))
            return t->lfsr;
        unsigned state = (old & ~128u) | ((old >> 1) & 128u);
        if (dst == 3 && (src == 0 || src == 2 || src == 4)) {
            unsigned keep = 0x545;
            if (src == 2) {
                keep = 0x555;
                if ((state & 12) == 12)
                    keep |= 8;
                if ((state & 0xc00) == 0xc00)
                    keep |= 0x800;
            }
            state &= (state >> 1) | keep;
        }
        if (!(shape & 8) && (prev & 8) && (t->noise_history & 2))
            state = (state & ~64u) | ((t->noise_history & 1u) << 6);
        t->noise_history = (shape & 8) ? (t->noise_history | 2) : 0;
        return (state | seed) ^ 0x7fff;
    }
    // A brief rising glitch can propagate to only the low latch.
    if (src == 2 && (dst == 4 || dst == 5)) {
        if (dst == 4) {
            if ((old & 3u) == 2)
                old &= ~seed;
            if ((old & 25u) == 8)
                old &= ~8u;
        }
        t->noise_history = (shape & 8) ? (t->noise_history | 2) : 0;
        return ((old & ~1u) | ((old >> 1) & 1u)) ^ 0x7fff;
    }
    // Bit k in each byte selects destination tap k+8. Here the old
    // value and the shifted value overlap, so both stages must be high.
    static const unsigned char overlap[8] = {0x38, 0x34, 0x02, 0x30, 0x0e, 0x0c};
    t->noise_history = noise_history(t->lfsr, shape);
    uint32_t out = noise_step_now(t->lfsr, shape) ^ 0x7fffu;
    if (overlap[src] & (1u << dst))
        out &= old | 1u;
    else if ((src == 0 && dst == 2) || (src == 1 && dst == 3))
        out &= old | ~((seed >> 1) | 2u);
    else if ((src == 2 && (dst == 0 || dst == 3)) || (src == 5 && !dst)) {
        if (src == 5) {
            unsigned lo = out & 0x71u, hi = out & 0x7001u;
            if (((shape & 8) && lo == 0x20u) || lo == 0x61u)
                out &= ~32u;
            if (hi == 0x2000u || hi == 0x6001u)
                out &= ~0x2000u;
        }
        if (!(out & 1u))
            out &= ~2u;
    }
    return out ^ 0x7fffu;
}
static inline void noise_glitch(NbTone *t, int prev, int shape, int reload) {
    uint32_t i = t->phase >> 17;
    uint32_t r = t->lfsr;
    int old = prev >> 4, n = shape >> 4;
    if (t->profile == TIMER_DMG) {
        // NR43 passes through FF. On the reload edge the tap selector
        // can see both adjacent counter values. A fall captures feedback
        // even when it is followed by a rise in the same audio sample.
        // When the carry crosses the two selected taps on the exact
        // reload boundary, bit 7 can pass a second edge on the old tap.
        if (reload) {
            if ((i & 128) && old < n && n < 7 && ((i & ((2u << n) - 1)) == (1u << n)))
                r = noise_step_now(r, prev);
            i |= (i - 1) & 0x3fff;
        }
        int before = (i >> old) & 1, high = (i >> (old | 8)) & 1;
        if (before && !high)
            t->noise_latch = noise_back(r);
        if (!before && high)
            r = noise_step(r, 8, t->noise_latch);
        if (high)
            t->noise_latch = noise_back(r);
        if (n < 14) {
            int mid = n < 8 && (i & 128), end = (i >> n) & 1;
            if (end) {
                r = noise_step(r, 8, t->noise_latch);
                if (n < 3 && mid && !(i & 8)) {
                    uint32_t bits = shape & 8 ? 0x4040 : 0x4000;
                    r = noise_step_now(r, shape);
                    r = (r & ~bits) | ((r << 1) & bits);
                }
            } else if (mid) {
                r = noise_step(r, shape, t->noise_latch);
                t->noise_latch = noise_back(r);
            } else if (n < 3 && (i & 8)) {
                r = noise_step_now(r, shape);
            }
        }
    } else if (old != n) {
        int pre = (i >> old) & 1, post = (i >> n) & 1, mid = (i >> ((old & 7) | (n & 8))) & 1;
        int transient = t->profile == TIMER_CGB && pre == post && mid != post;
        if (transient && n >= 8 && old < 8)
            r = color_partial(t, prev, shape, post);
        else if ((!pre && post) || transient) {
            t->noise_history = noise_history(r, shape);
            r = noise_step_now(r, shape);
        }
    }
    if (t->lfsr != r)
        t->noise_bit = r & 1;
    t->lfsr = r;
}
static void noise_clock_select(NbTone *t, int shape, unsigned part) {
    int reload = t->noise_period && t->timer_left == t->noise_period;
    if (t->timer_left && t->noise_period && (t->profile == TIMER_DMG || t->noise_live != shape))
        noise_glitch(t, t->noise_live, shape, reload);
    t->noise_live = shape;
    t->noise_period = noise_span(shape);
    if (reload) {
        int offset = noise_reload_bias(t, noise_align(t, part));
        t->timer_left = t->noise_period + offset * NB_RATE;
    }
}
void nb_tone_noise(NbTone *t, int shape) {
    t->shape = shape;
    t->noise_retrigger = t->noise_wait = 0;
    // Recalculating a steady pitch makes no bus write. An actual write
    // of that same value (e.g. a new note) can still glitch on a DMG.
    if (!t->noise_period || shape != t->noise_live)
        noise_clock_select(t, shape, 0);
}
// These pitch bands take different paths through the timing model.
// The fastest five short-noise settings have distinct write schedules.
static inline int noise_band(int n) {
    return n <= 60 ? 0 : n < 96 ? 1 : n < 116 ? 2 : n <= 120 ? n - 113 : 8;
}
static int chord_delay_row(int note, int arp, int page) {
    int x = arp >> 4, y = arp & 15;
    int direction = !x ? 4 : !y ? 2 : x == y ? 3 : y < x;
    int code =
        (noise_band(note) << 12) | (noise_band(note + x) << 8) | (noise_band(note + y) << 4) | direction;
    int lo = 0, hi = NOISE_CHORDS;
    while (lo < hi) {
        int m = (lo + hi) / 2;
        if (noise_keys[m] < code)
            lo = m + 1;
        else
            hi = m;
    }
    return NOISE_CHORD_BASE + page * NOISE_CHORDS + (lo < NOISE_CHORDS ? lo : 0);
}
// Calibrated interrupt work between the tick and NR43. These times are
// representative. A busy four-track arrangement can move individual writes.
static int noise_latency(const NbLane *v) {
    const NbTone *t = &v->tone;
    int region = v->note <= 60 ? 0 : v->note < 96 ? 1 : 2;
    int color = t->profile == TIMER_CGB;
    int group = (color * 2 + !!v->voice.safe) * 3 + region;
    int track = group * 7;
    if (v->vib_state) {
        int depth = v->vib & 15;
        int fast = (v->vib >> 4) >= 8;
        // At divisor zero an NR44 write one clock later can be audible.
        // Only SAFE on Color uses the additional LFO timing measurements.
        if (color && v->voice.safe && (depth < 6 || fast || depth >= 10)) {
            int mode = depth < 6 ? (fast ? 0 : 1) : depth < 10 ? 2 : (fast ? 4 : 3);
            track = 84 + region * 5 + mode;
        } else
            track += 6;
    } else if (v->arp) {
        track = chord_delay_row(v->note, v->arp, color * 2 + !!v->voice.safe);
    } else {
        int rate = v->bend_rate < 0 ? -v->bend_rate : v->bend_rate;
        track += (v->bend_rate < 0) + (rate == 1 ? 4 : rate == 2 ? 2 : 0);
    }
    unsigned tick = (t->noise_tick + 63u) & 63u;
    return (100 + noise_delay[track][tick]) * (color ? 1 : 2);
}
static void noise_schedule(NbLane *v, int trig) {
    NbTone *t = &v->tone;
    int clocks = noise_latency(v);
    // The sequencer runs on audio frame boundaries. Recover the fractional
    // position on its interrupt grid. External clock and manual changes can
    // be far off that grid. In that case keep just the divider alignment.
    int skew = t->noise_grid;
    if (skew > TICK_PERIOD / 2)
        skew -= TICK_PERIOD;
    if (skew > APU * 2 || skew < -APU * 2)
        skew %= 4 * NB_RATE;
    t->noise_wait = clocks * NB_RATE - skew;
    if (trig) {
        // SAFE always re-triggers. FREE takes a longer path when it
        // enters short mode. Unaligned DMG starts wait six more clocks.
        int tail = (v->voice.safe ? 37 : 46) * (t->profile == TIMER_DMG ? 2 : 1);
        if (t->profile == TIMER_DMG && ((clocks + tail) & 3))
            tail += 6;
        t->noise_retrigger = t->noise_wait + tail * NB_RATE;
    } else
        t->noise_retrigger = 0;
}
