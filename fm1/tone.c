// SPDX-License-Identifier: MPL-2.0
// The four oscillators run at 44.1 kHz. Phase is Q24, not a free-running
// equal-tempered oscillator. Quantisation happens in the DMG timer domain.
#include "nibble.h"
#include "tables.h"
#define TURN 16777216u
#define MASK (TURN - 1u)

static const char *const hits[15] = {"KIK", "SNR", "CHH", "OHH", "TML", "TMM", "TMH", "RIM",
                                     "CLP", "COW", "BLL", "STK", "SUB", "ZAP", "SHK"};
const char *nb_hit_name(const NbKit *k, int kit, int n) {
    if (n <= 0 || n > 15)
        return "---";
    return kit == 3 ? (k ? k->name[n - 1] : "---") : hits[n - 1];
}
static int kit_edge(const NbKit *k, int kit, int hit) {
    if (kit == 3)
        return k ? nb_hit_end(k, hit - 1) : 0;
    return (int)hit_ends[kit * 15 + hit];
}
// The tracker writes 16 bytes to wave RAM at a time, even when the
// period makes the DAC wrap early or miss the tail of a frame.
static int kit_end(const NbLane *v, int i, int start) {
    return v->slice.size[i] ? nb_min(v->tone.hi[i], start + v->slice.size[i] * 32) : v->tone.hi[i];
}
void nb_tone_slice(NbLane *v, const NbKit *k) {
    NbTone *t = &v->tone;
    for (int i = 0; i < 2; i++) {
        int kit = v->voice.kit[i], h = (v->note >> (i ? 0 : 4)) & 15;
        t->sample[i] = kit;
        int lo = h ? kit_edge(k, kit, h - 1) : 0;
        int hi = h ? kit_edge(k, kit, h) : 0;
        t->lo[i] = lo;
        t->hi[i] = hi;
        // Keep the requested point until F has had a chance to move
        // it back into range. Every actual read is bounded by end.
        t->start[i] = lo + 32 * v->slice.offset[i];
        t->end[i] = kit_end(v, i, t->start[i]);
        t->pos[i] = v->slice.loop[i] == 2 ? lo : t->start[i];
    }
    t->kit_load = 1;
}
void nb_kit_seek(NbLane *v, int delta) {
    // F takes one block per unit through +/-16, two per unit beyond.
    delta += delta > 16 ? delta - 16 : delta < -16 ? delta + 16 : 0;
    NbTone *t = &v->tone;
    for (int i = 0; i < 2; i++) {
        t->pos[i] = nb_limit(t->pos[i] + 32 * delta, t->lo[i], t->hi[i]);
        t->end[i] = kit_end(v, i, t->pos[i]);
    }
}
// Each block occupies 16 bytes in a bank whose data begins at 0x60.
// A backward S move can send the end into the previous 256-byte page.
// On the tracker a nonpositive span is then kept when its low byte
// compares above the read position. Measure this in virtual bank blocks
// only. Never use an emulated address for a sample read.
static int kit_reject(int page_pos, int span) {
    return span <= 0 && page_pos + span >= 0;
}
void nb_kit_loop(NbLane *v, int arg) {
    // S moves repeat points. The read head stays on the current block.
    NbTone *t = &v->tone;
    for (int i = 0; i < 2; i++) {
        int start = t->start[i], hi = t->hi[i];
        if (start >= hi || start >= t->end[i])
            continue;
        int offset = nb_signed4(arg >> 4), length = nb_signed4(arg);
        int before = (nb_min(t->end[i], hi) - start + 31) / 32;
        int count = nb_max(1, before + length);
        int base = t->sample[i] == 3 ? 0 : kit_edge(0, t->sample[i], 0);
        int page_pos = (6 + (start - base) / 32) & 15;
        int limit = hi;
        if (kit_reject(page_pos, offset + before) || kit_reject(page_pos, offset + count)) {
            // Rejected moves can still extend the duration. Preserve
            // that timing using silence beyond the end of the hit.
            limit -= offset * 32;
            offset = 0;
        } else if (offset + before > (hi - start + 31) / 32) {
            // A forward move past the bank end clips the end first,
            // then applies the length nibble relative to the old start.
            count = nb_max(1, (hi - start + 31) / 32 + length);
            offset = 0;
        }
        int at = start + offset * 32;
        t->start[i] = nb_limit(at, t->lo[i], hi);
        t->end[i] = nb_limit(at + count * 32, t->lo[i], limit);
    }
}
int nb_kit_clip(int sum, int clip) {
    switch (clip) {
    case 1:
        if (sum <= -13)
            sum = -8;
        else if (sum < -4)
            sum = nb_max(-7, (sum - 4) / 2);
        else if (sum > 4)
            sum = (sum + 4) / 2;
        break;
    case 2:
        if (sum > 7)
            sum = 14 - sum;
        else if (sum < -8)
            sum = -16 - sum;
        break;
    case 3:
        sum = ((sum + 8) & 15) - 8;
        break;
    }
    return nb_limit(sum + 8, 0, 15);
}
static int kit_block(NbLane *v, const NbKit *k) {
    NbTone *t = &v->tone;
    const uint8_t *src[2] = {0, 0};
    for (int i = 0; i < 2; i++) {
        if (t->pos[i] >= t->end[i]) {
            if (!v->slice.loop[i] || t->start[i] >= t->end[i])
                continue;
            t->pos[i] = t->start[i];
        }
        src[i] = t->sample[i] == 3 ? (k ? k->data : 0) : hit_data;
    }
    if (!src[0] && !src[1])
        return 0;
    for (int j = 0; j < 32; j++) {
        int sum = 0;
        for (int i = 0; i < 2; i++) {
            int at = t->pos[i] + j;
            if (src[i] && at < t->end[i] && at >= t->lo[i] && at < t->hi[i])
                sum += nb_packed(src[i], at) - 8;
        }
        // Pad the last partial frame with digital silence, never
        // reading the beginning of the next user sample.
        nb_pack(t->kit_frame, j, nb_kit_clip(sum, src[0] && src[1] ? v->voice.clip : 0));
    }
    for (int i = 0; i < 2; i++)
        if (src[i])
            t->pos[i] += 32;
    t->phase = t->timer_left = 0;
    nb_tone_period(t, nb_limit(t->kit_period, 1, 2048), 1);
    return 1;
}

// The words contain 16 code / duration pairs. A blank code ends the
// word. Duration 00 leaves the current sound selected indefinitely.
#include "voice_data.h"
static void articulate(NbLane *v, const NbProject *p) {
    NbTone *t = &v->tone;
    const NbWord *w = &p->word[t->word];
    if (t->phone >= 16 || !w->phone[t->phone]) {
        v->active = 0;
        return;
    }
    t->speech_id = w->phone[t->phone];
    t->phone_time = w->duration[t->phone];
    if (!t->phone_time && t->speech_released)
        v->active = 0;
    t->speech_pos = 0;
}

// Pitch in 256ths of a semitone. The register divisor changes in integral steps.
void nb_tone_period(NbTone *t, int div, int wave) {
    t->divisor = div;
    if (wave) {
        // Continuous phase for the high-frequency approximation only.
        // Ordinary pulses and waves advance on integer timer overflows.
        t->inc = (24932236u + (uint32_t)div / 2) / (uint32_t)div;
        // On low notes the refresh interval is a full oscillator cycle.
        // Double it on successively higher octaves up to a 256 Hz ceiling.
        int cycles = div;
        while (cycles < 256)
            cycles *= 2;
        t->ram_period = cycles; // units of 1/65536 s
    }
}
// NR43 selects a tap on a free-running 14-bit divider. Changing the
// ratio changes its speed. Changing the shift selects another counter bit.
#include "noise.h"
// Additional machine cycles when a P or V update is active during
// a DMG audio interrupt. For a pitch bend, measurements on all
// 97 notes follow the bit count of the adjacent period difference.
int nb_bend_cycles(const NbLane *v, int ch, int command, int argument) {
    int cost;
    if (command == FX_V) {
        static const uint8_t depth[16] = {233, 234, 236, 235, 237, 237, 239, 241,
                                          241, 241, 243, 245, 244, 244, 244, 243};
        cost = depth[argument & 15];
        cost -= ch == PU1 ? 0 : ch == PU2 ? 4 : 1;
    } else {
        if (!argument)
            return 0;
        int step = nb_bend_step((int8_t)argument);
        int delta = step < 0 ? -((-step + 255) / 256) : step / 256;
        int k = nb_note_code(v->note, ch == WAV ? WAVE : PULSE) + delta;
        cost = k < -7 ? 261 : 230;
        // Whole semitones bypass interpolation. On WAV this places the
        // pitch write in an earlier display access window, in steps of 8.
        if (k > 0 && !(step & 255)) {
            cost = 224;
            if (ch == WAV) {
                int key = nb_note_code(v->note, WAVE);
                cost -= 8 * ((key >= 37) + (key >= 61) + (key >= 73) + (key >= 86));
            }
        } else if (k >= 0) {
            int diff = nb_period[k] - nb_period[k + 1];
            // Carry from the low timer byte when the fraction rounds up.
            int partial = (diff * (step & 255) + 128) >> 8;
            cost = 239 + 2 * (partial > ((nb_period[k] - 1) & 255));
            for (; diff; diff &= diff - 1)
                ++cost;
        }
        cost -= ch == PU1 ? 0 : ch == PU2 ? 5 : 2;
    }
    return cost - (ch != WAV && v->voice.length ? 6 : 0);
}
static int pitch_divisor(int m) {
    // The timer is 2048 - period. Interpolate in the timer domain with
    // half-unit ties towards the higher register value (shorter period).
    // A note can leave the keyboard range through a bend or C command.
    // In the tracker there is an extra high octave followed by a wrap,
    // and a low plateau of seven semitones before a downward wrap.
    m -= 35 * 256;
    while (m < -7 * 256)
        m += 108 * 256;
    while (m >= 109 * 256)
        m -= 108 * 256;
    if (m <= 0)
        return 2048;
    int k = m >> 8, frac = m & 255;
    int div = (nb_period[k] * (256 - frac) + nb_period[k + 1] * frac + 127) >> 8;
    return div ? div : 2048;
}
// DRUM uses a linear scale of 107 intervals up to timer register 2044.
// Interpolate between the two rounded timer values just as for normal notes.
// The pitch counter has an eight-step lower plateau and wraps over 108
// positions. The last interval crosses the 11-bit register boundary.
int nb_drum_index(int div) {
    int value = nb_limit(2048 - div, 0, 2044);
    int k = value * 107 / 2044;
    int start = (k * 2044 + 53) / 107;
    int span = ((k + 1) * 2044 + 53) / 107 - start;
    return k * 256 + (value - start) * 256 / span;
}
static int drum_period(int div, int delta, int coarse) {
    int pos = nb_drum_index(div) + delta;
    while (pos < -8 * 256)
        pos += 108 * 256;
    while (pos >= 108 * 256)
        pos -= 108 * 256;
    if (pos < 0)
        return 2048;
    int k = pos >> 8;
    int start = (k * 2044 + 53) / 107;
    if (coarse)
        return 2048 - start;
    // The last fractional step rises 73 timer units before the scale
    // restarts. Measured across P01..P7F on the top octave.
    int span = k == 107 ? 73 : ((k + 1) * 2044 + 53) / 107 - start;
    int value = start + (((pos & 255) * span + 128) >> 8);
    return 2048 - (value & 2047);
}
int nb_noise_shape(int code) {
    int n = nb_limit(code, 1, 120) - 1;
    return noise_shape[n % 60] | (n >= 60 ? 8 : 0);
}
// NOI adds a signed step and corrects by 120 once on the side crossed.
// Extremes of S and full-depth square vibrato can cross by up to eight
// places more. These transient clock settings are measured audio responses
// to S80, S7F and VEF in 9.4.2. Keep the ordinary scale lookups bounded.
static int noise_pitch(NbLane *v, int whole) {
    int change = (int8_t)(whole - v->noise_previous);
    v->noise_previous = whole;
    int next = v->noise_position + change;
    if (change < 0 && next < 0)
        next += 120;
    if (change > 0 && next >= 120)
        next -= 120;
    next = v->noise_position = (uint8_t)next;
    if (next >= 248)
        return next == 255 ? (14 << 4) | 8 | 2 : (2 << 4) | 2;
    switch (next) {
    case 120:
        return (2 << 4) | 1;
    case 121:
        return (14 << 4) | 4;
    case 122:
        return (5 << 4) | 8 | 6;
    case 123:
        return noise_shape[22];
    case 124:
        return noise_shape[28] | 8;
    case 125:
        return noise_shape[55];
    case 126:
        return 1;
    case 127:
        return (2 << 4) | 4;
    }
    return nb_noise_shape(next % 120 + 1);
}
static void update_pitch(NbLane *v, int ch, int tie) {
    NbTone *t = &v->tone;
    int chord = v->arp_step == 1 ? v->arp >> 4 : v->arp_step == 2 ? v->arp & 15 : 0;
    int drum = v->voice.pitch == DRUM && (v->type == PULSE || v->type == WAVE);
    int semi = (v->table_trans + chord) * 256 + (drum ? 0 : v->bend + v->slide) + v->wheel + v->detune;
    if (v->type == KIT)
        semi = v->detune + v->bend + (v->wheel * (1 + v->voice.half)) / 24;
    if (v->vib_state == VIB_RUNNING || v->pressure) {
        // Peak excursions in eighths of a semitone. A V00 is shallow, not off.
        static const uint8_t depth[] = {1, 2, 3, 4, 6, 8, 12, 16, 20, 24, 28, 32, 40, 48, 56, 64};
        int z = v->vib_phase >> 10, mode = v->voice.vibrato / 2;
        int mod = mode == 2   ? (z < 32 ? 32 : -32)
                  : mode == 1 ? z - 32
                  : z < 16    ? 2 * z
                  : z < 48    ? 64 - 2 * z
                              : 2 * z - 128;
        if (v->voice.vibrato == 2)
            mod = (((v->vib_phase + 1023) >> 10) & 63) - 31;
        // A depth step is an eighth of a semitone on a pitched voice,
        // but one full position on the 120-entry noise scale.
        int d = v->vib_state == VIB_RUNNING ? depth[v->vib & 15] : 0;
        if (!(v->voice.vibrato & 1))
            mod = -mod;
        semi += v->type == KIT ? mod * d / 2 : mod * d * (ch == NOI ? 8 : 1);
        semi += mod * (v->pressure / 8);
    }
    v->pitch = semi;
    if (v->type == NOISE) {
        // A descending fraction goes to the next lower register.
        if (tie) {
            v->noise_position = v->note - 1;
            v->noise_previous = 0;
        }
        int previous = v->noise_position;
        int shape = noise_pitch(v, semi >> 8);
        // NR44 is also strobed in FREE when entering short mode. A
        // 15-bit LFSR with seven equal low bits could otherwise lock up.
        int entering_short = previous < 60 && v->noise_position >= 60;
        int trigger = !tie && previous != v->noise_position && (v->voice.safe || entering_short);
        if (t->profile && t->noise_period && !tie && shape != t->noise_live &&
            (v->bend_rate || v->arp || v->vib_state)) {
            if (!t->noise_wait || shape != t->shape)
                noise_schedule(v, trigger);
            t->shape = shape;
        } else {
            nb_tone_noise(t, shape);
            if (trigger)
                noise_restart(t, 0, NOISE_RUNNING);
        }
    } else if (v->type == KIT) {
        // Each 32-nibble block starts on the same transfer grid. Tune,
        // P and V change the DAC's 11-bit timer inside that block.
        int period = (v->voice.half ? 366 : 183) - semi;
        t->kit_period = ((period - 1) & 2047) + 1;
    } else if (v->type != SPEECH) {
        int div = pitch_divisor((v->note + (ch == WAV ? 12 : 0)) * 256 + semi);
        if (drum && (v->bend || v->bend_rate || v->slide))
            div = drum_period(div, v->bend + v->slide, !v->slide && !v->bend && v->bend_rate);
        nb_tone_period(t, div, ch == WAV);
    }
}
void nb_tone_pitch(NbLane *v, int ch) {
    update_pitch(v, ch, 0);
}
void nb_tone_tie(NbLane *v, int ch) {
    // A note with no instrument writes NR43 directly, even in SAFE mode.
    update_pitch(v, ch, 1);
}
// A pulse gate and its frequency timer are independent on DMG.
// The original chip advances duty after length or sweep silences
// the voice. Color freezes it. The noise divider runs on both
// models after length expiry, but its shift register stops.
static void gate_closed(NbLane *v, int ch) {
    v->active = 0;
    v->tone.muted_osc =
        (ch == NOI && v->tone.profile) || (ch < WAV && v->tone.profile == TIMER_DMG) ? OSC_GATED : 0;
}
void nb_tone_sweep(NbLane *v) {
    NbTone *t = &v->tone;
    int nr10 = (~v->voice.sweep) & 127;
    t->sweep_shadow = 2048 - t->divisor;
    t->sweep_period = nr10 >> 4;
    t->sweep_time = t->sweep_period;
    // Hardware performs an overflow test at trigger even with a zero pace.
    if ((nr10 & 7) && !(nr10 & 8) && t->sweep_shadow + (t->sweep_shadow >> (nr10 & 7)) >= 2048)
        gate_closed(v, PU1);
}
void nb_tone_hw(NbLane *v, int ch, int sweep_tick) {
    NbTone *t = &v->tone;
    if (t->length > 0 && !--t->length && !t->env_strobe)
        gate_closed(v, ch);
    if (ch != PU1 || !t->sweep_period || !sweep_tick)
        return;
    if (--t->sweep_time > 0)
        return;
    t->sweep_time = t->sweep_period;
    int nr10 = (~v->voice.sweep) & 127, change = nr10 & 7;
    // With shift zero there is no writeback, but the overflow detector
    // still sees the sum of the shadow frequency and itself at expiry.
    if (!change) {
        if (!(nr10 & 8) && t->sweep_shadow >= 1024)
            gate_closed(v, PU1);
        return;
    }
    int delta = t->sweep_shadow >> change;
    int x = t->sweep_shadow + ((nr10 & 8) ? -delta : delta);
    if (x >= 2048)
        gate_closed(v, PU1);
    t->sweep_shadow = x & 2047;
    nb_tone_period(t, 2048 - t->sweep_shadow, 0);
    if (!(nr10 & 8) && x + (x >> change) >= 2048)
        gate_closed(v, PU1);
}
static void strobe(NbLane *v, int ch, int paired) {
    NbTone *t = &v->tone;
    uint32_t left = t->timer_left;
    t->length = v->voice.length;
    t->length_enabled = t->length != 0;
    if (ch == NOI && paired && t->noise_pair) {
        noise_start(t, t, t->noise_lag, t->noise_lag, t->noise_pair - 1);
        t->noise_pair = 0;
        return;
    }
    t->timer_left = 0;
    t->phase &= ch == NOI ? 0x7ffe0000u : 0xe00000u;
    if (ch == NOI) {
        t->lfsr = 0x7fff;
        t->noise_latch = t->profile == TIMER_DMG;
        t->noise_bit = 1;
    } else if (ch == PU1) {
        if (t->sweep_write) {
            // S writes NR13 and NR14 again, using the tracker pitch
            // even if the hardware sweep moved or stopped the pulse.
            int cold = !v->active;
            // NR14 follows a flat envelope by 356 SM83 machine cycles.
            // With an envelope rate, another 50 cycles precede this write.
            // At double speed this lands partway into the eighth
            // sample after the attack. Account for the remaining
            // fraction before the restart, preserving the duty index.
            uint32_t clocks = nb_trigger_gap(PU1, 1, v->voice.env[0]);
            uint32_t span = nb_trigger_samples(PU1, 1, v->voice.env[0], t->profile);
            uint32_t color_part = clocks * (NB_RATE / 2) - (span - 1u) * NB_PULSE_HZ;
            if (paired && t->profile == TIMER_CGB && !cold && left && left <= color_part && t->divisor > 0) {
                uint32_t n = 1 + (color_part - left) / (t->divisor * NB_RATE);
                t->phase = (t->phase + (n << 21)) & 0xe00000u;
                t->pulse_latch = nb_duty(v->voice.duty, t->phase >> 21);
            }
            v->voice.sweep = t->sweep_write & 127;
            t->sweep_write = 0;
            v->active = t->muted_osc != OSC_KILLED;
            if (v->active)
                t->muted_osc = 0;
            nb_tone_pitch(v, ch);
            // A retrigger adds one pulse timer count. A cold start
            // adds two. Color displaces the first step by half a count.
            uint32_t initial = (t->divisor + 1 + cold) * NB_RATE;
            if (paired && t->profile == TIMER_DMG)
                t->timer_left = initial + clocks * NB_RATE - span * NB_PULSE_HZ;
            if (paired && t->profile == TIMER_CGB)
                t->timer_left = initial + NB_RATE / 2 + color_part;
            if (t->profile == TIMER_CGB && t->divisor > 1024 && left && left < 1025u * NB_RATE) {
                t->phase = (t->phase + (1u << 21)) & 0xe00000u;
                t->pulse_latch = nb_duty(v->voice.duty, t->phase >> 21);
            }
        }
        nb_tone_sweep(v);
    }
}
void nb_tone_strobe(NbLane *v, int ch) {
    strobe(v, ch, 0);
}
static void env_start(NbLane *v, int stage) {
    NbTone *t = &v->tone;
    t->env_stage = stage;
    t->level = v->voice.env[stage] >> 4;
    // Counts of fast modulation updates, measured with isolated level ramps.
    static const uint8_t times[16] = {0, 1, 2, 3, 4, 6, 8, 11, 15, 20, 27, 36, 48, 64, 86, 115};
    t->env_rate = times[v->voice.env[stage] & 15];
    t->env_time = t->env_rate;
    t->env_dest = stage == 2 ? 0 : v->voice.env[stage + 1] >> 4;
}
void nb_tone_amp(NbLane *v, int arg) {
    NbTone *t = &v->tone;
    if (v->type == KIT || v->type == WAVE || v->type == SPEECH) {
        v->voice.level = arg & 3;
        t->level = (int[]){0, 4, 8, 15}[arg & 3];
    } else {
        t->env_stage = 3;
        t->level = arg >> 4;
        t->env_dest = (arg & 8) ? 15 : 0;
        // The E command uses a different curve, near 1/64 s per unit.
        t->env_time = t->env_rate = ((arg & 7) * 28 + 2) / 5;
    }
}
void nb_tone_env(NbLane *v) {
    NbTone *t = &v->tone;
    if (!t->env_rate || v->table_env >= 0 || --t->env_time > 0)
        return;
    t->env_time = t->env_rate;
    if (t->level < t->env_dest)
        t->level++;
    else if (t->level > t->env_dest)
        t->level--;
    if (t->level == t->env_dest) {
        if (t->env_stage < 2)
            env_start(v, t->env_stage + 1);
        else
            t->env_rate = 0;
    }
}
void nb_tone_on(NbLane *v, const NbProject *p, const NbKit *k, int ch, int note, uint32_t hw) {
    NbTone *t = &v->tone;
    v->prior.wait = 0;
    int previous_enable = t->length_enabled;
    uint32_t oldphase = t->phase;
    int latch = t->pulse_latch;
    int old = ch == WAV && v->active && v->type == WAVE ? nb_wave_latched(t, p) : 0;
    nb_zero(t, sizeof *t);
    t->profile = p->timing;
    v->note = note;
    v->active = 1;
    v->release = 0;
    t->lfsr = 0x7fff;
    if (ch == NOI) {
        t->phase = oldphase & 0x7ffe0000u;
        t->noise_latch = p->timing == TIMER_DMG;
        t->noise_bit = 1;
        v->noise_position = note - 1;
        v->noise_previous = 0;
    }
    // A pulse trigger reloads the timer inside a duty step. Only the
    // three-bit duty counter survives, as with rapid R8x triggers.
    if (ch < 2) {
        t->phase = oldphase & 0xe00000u;
        t->pulse_latch = latch;
        if (t->profile)
            t->reload_old = pitch_divisor(note * 256);
    }
    if (ch == WAV) {
        nb_tone_amp(v, v->voice.level);
        if (v->type == WAVE) {
            if (t->profile && v->detune)
                t->reload_old = pitch_divisor((note + 12) * 256);
            nb_wave_load(t, v->voice.frame, old);
            t->frame_dir = 1;
            t->frame_time = v->voice.speed + 1;
        } else if (v->type == KIT)
            nb_tone_slice(v, k);
        else {
            nb_tone_period(t, 183, 1);
            t->word = nb_limit(note - 1, 0, NB_WORDS - 1);
            articulate(v, p);
        }
    } else {
        env_start(v, 0);
        t->length = v->voice.length;
        t->length_enabled = t->length != 0;
        // DIV-APU can clock length immediately on a 0->1 enable if
        // the next 512 Hz step skips length. With trigger also set, a
        // counter that just hit zero reloads to 63. An expired gate does
        // not itself clear the register's enable bit.
        if (p->timing && !previous_enable && t->length && hw < NB_RATE / 2)
            t->length = t->length == 1 ? 63 : t->length - 1;
    }
    nb_tone_pitch(v, ch);
    if (ch == PU1)
        nb_tone_sweep(v);
}
void nb_tone_frame(NbLane *v, const NbProject *p, uint32_t fast, int ch) {
    NbTone *t = &v->tone;
    if (ch != WAV)
        return;
    if (v->type == SPEECH) {
        t->speech_ready = SPEECH_RUN;
        if (t->phone_time && !--t->phone_time) {
            int end = nb_voice_blocks[t->speech_id].length;
            int final = end && t->speech_active && t->speech_pos == end;
            t->phone++;
            articulate(v, p);
            t->speech_ready = final ? SPEECH_BOUNDARY : SPEECH_CHANGE;
            if (final && t->phone == 1 && end == 3)
                t->speech_ready = SPEECH_BRIEF;
        }
    } else if (v->type == WAVE && v->voice.play != MANUAL) {
        if (--t->frame_time > 0)
            return;
        t->frame_time = v->voice.speed;
        // The start and loop offsets refer to the 16-step traversal.
        // A shorter traversal skips intermediate waves, always reaching F.
        int last = v->voice.frames, lo = nb_max(0, last + v->voice.loop - 15);
        int next = t->frame_pos + t->frame_dir;
        if (next > last) {
            if (v->voice.play == ONCE) {
                v->active = 0;
                return;
            } else if (v->voice.play == LOOP)
                next = lo;
            else {
                t->frame_dir = -1;
                next = nb_max(last - 1, lo);
            }
        } else if (next < lo && t->frame_dir < 0) {
            t->frame_dir = 1;
            next = nb_min(last, lo + 1);
        }
        int offset = last ? next * 255 / (16 * last) : 0;
        t->frame = (v->voice.frame + offset) & 255;
        t->frame_pos = next;
        if (p->timing == TIMER_EXACT)
            t->ram_frame = t->frame;
        else {
            int color = p->timing == TIMER_CGB;
            t->ram_wait = color ? 109 : 95;
            t->ram_lag = 0;
            // At C1..B1 the elapsed DIV count can wrap in just one
            // oscillator cycle. A late request can miss an entire frame.
            // Measure the end of this IRQ in Q16 samples, then locate
            // the first eligible poll on the following interrupt.
            if (t->ram_period >= 1024 && !t->ram_pending) {
                uint32_t after = fast - 11704u * NB_RATE;
                int phase = after < 4194304u ? 65536 - (int)(after >> 6) : 0;
                // DMG and double-speed CGB polls precede the first trigger
                // by about 3480 CPU clocks. On subsequent refreshes allow
                // 364 clocks from the DIV threshold through the trigger.
                int left = (color ? 23408 - 3476 : 11704 - 3480) + 364;
                int origin = phase + left * NB_RATE / (color ? 128 : 64);
                // A whole number of DIV steps closes admission one step
                // earlier. Leave a previous frame armed if it has already
                // passed that threshold, even when it is still inaudible.
                int wait = origin + (t->ram_remainder ? 0 : NB_RATE * (color ? 2 : 4));
                int delta = t->ram_clock > wait ? 0 : 1 + (nb_max(0, t->ram_clock) + 65535) / 65536;
                t->ram_wait = delta + 1;
                t->ram_lag = 65536 * delta - origin;
            }
        }
    }
}
// Band-limited transitions rather than sampling a discontinuous waveform at
// 44.1 kHz. The ring integrates finite impulses once. Cost is proportional to
// changes of DAC level even when the noise timer clocks several times per frame.
// Fraction 0 denotes a change at the start of this sample, 32 at the next.
// All DAC levels here are Q4. Keep the unwrapped tail in a second
// half so the multiply-add loop is contiguous even at the end of a ring.
static inline __attribute__((always_inline)) void deposit(NbDac *d, int value, const int16_t *ir, int taps) {
    int diff = value - d->last;
    if (!diff)
        return;
#ifdef NB_TRACE_DAC
    // Test-only tap at the exact phase submitted to the band-limiting filter.
    extern void nb_trace_dac(int, int);
    nb_trace_dac(value, (int)(ir - (taps == 48 ? impulse : noise_impulse)) / taps);
#endif
    d->last = value;
    // Center both filters in the same 64-sample window. Noise has one
    // extra sample of measured converter delay on both revisions.
    int32_t *dst = d->delta + d->cursor + (64 - taps) / 2 + (taps == 24);
#ifdef __clang__
#pragma clang loop unroll(full)
#endif
    for (int j = 0; j < taps; j++)
        dst[j] += diff * ir[j];
}
// Pitched voices need a narrow transition band for high harmonics.
// The noise channel has nearly six transitions per output sample at
// its top rate. Use the shorter response calibrated on noise there.
static inline void edge(NbDac *d, int value, int frac) {
    deposit(d, value, impulse + frac * 48, 48);
}
static inline void noise_edge(NbDac *d, int value, int frac) {
    deposit(d, value, noise_impulse + frac * 24, 24);
}
static inline int band(NbDac *d) {
    int at = d->cursor;
    d->sum += d->delta[at] + d->delta[at + 64];
    d->delta[at] = d->delta[at + 64] = 0;
    d->cursor = (at + 1) & 63;
    return (d->sum * 15 + 131072) >> 18;
}
static inline void noise_dac(NbTone *t, NbDac *d, int level, uint32_t pos) {
    int value = t->noise_bit ? 240 : 240 - level * 32;
    if (value != d->last)
        noise_edge(d, value, (int)((pos + 32768u) >> 16));
}
// Advance directly to rising edges. At most 24 divider increments per
// output frame, even at the highest frequency. Use the previous fall
// for the first shift on DMG, then subsequent edges have paired falls.
static inline void noise_advance(NbTone *t, NbDac *d, int level, unsigned start, unsigned end) {
    unsigned span = t->noise_period;
    unsigned next = t->timer_left;
    unsigned dur = end - start;
    if (next > dur) {
        t->timer_left = next - dur;
        return;
    }
    unsigned count = 1u + (dur - next) / span;
    t->timer_left = next + count * span - dur;
    unsigned counter = t->phase >> 17;
    t->phase = ((counter + count) & 16383u) << 17;
    int shape = t->noise_live;
    unsigned clock = shape >> 4;
    if (clock >= 14 || t->muted_osc == OSC_GATED)
        return;
    unsigned half = 1u << clock, period = half << 1;
    unsigned first = ((t->profile ? half : 0) - counter - 1) & (period - 1);
    uint32_t r = t->lfsr;
    int dmg = t->profile == TIMER_DMG;
    uint32_t fb = dmg && !(counter & half) ? t->noise_latch : noise_back(r);
    uint32_t previous = r;
    for (unsigned j = first; j < count; j += period) {
        previous = r;
        r = noise_step(r, shape, fb);
        t->noise_bit = r & 1;
        if (d)
            noise_dac(t, d, level, start + next + j * span);
        fb = noise_back(r);
    }
    if (dmg) {
        if (!((counter + count) & half)) {
            if (first < count || (counter & half))
                t->noise_latch = fb;
        } else if (first < count)
            t->noise_latch = (r >> 14) & 1;
    } else if (first < count && t->profile == TIMER_CGB)
        t->noise_history = noise_history(previous, shape);
    t->lfsr = r;
}
static int noise_sample(NbTone *t, NbDac *d, int level) {
    if (!t->noise_period)
        return band(d);
    if (!t->timer_left)
        noise_restart(t, 0, NOISE_COLD);
    noise_dac(t, d, level, 0);
    unsigned at = 0;
    if (t->noise_wait) {
        if (t->noise_wait <= APU) {
            at = t->noise_wait;
            noise_advance(t, d, level, 0, at);
            noise_clock_select(t, t->shape, at);
            t->noise_wait = 0;
            noise_dac(t, d, level, at);
        } else
            t->noise_wait -= APU;
    }
    if (t->noise_retrigger) {
        if (t->noise_retrigger <= APU) {
            unsigned back = t->noise_retrigger;
            if (back > at)
                noise_advance(t, d, level, at, back);
            noise_restart(t, back, NOISE_RUNNING);
            t->noise_retrigger = 0;
            at = back;
            noise_dac(t, d, level, at);
        } else
            t->noise_retrigger -= APU;
    }
    noise_advance(t, d, level, at, APU);
    if ((t->noise_grid += APU) >= TICK_PERIOD)
        t->noise_grid -= TICK_PERIOD;
    return band(d);
}
static int pulse_sample(NbTone *t, NbDac *d, int level, int width) {
    // APU clock / 4, with one timer tick represented by NB_RATE units.
    // A register write changes the reload value, never a running step.
    uint32_t speed = NB_PULSE_HZ, first_span = 0;
    int div = t->divisor;
    if (t->reload_wait) {
        int more = --t->reload_wait;
        // Only a timer overflow between the low and high writes can
        // latch a mixed period. At least 24 counts means at most one
        // overflow per output sample for each of the two note periods.
        if (t->reload_part && more < 2 && t->reload_old >= 24 && div >= 24) {
            uint32_t high = (uint32_t)more * speed + t->reload_part - 1;
            uint32_t gap = t->profile == TIMER_DMG ? 11u * NB_RATE : 11u * NB_RATE / 2;
            uint32_t crossing = t->timer_left ? t->timer_left : (uint32_t)t->reload_old * NB_RATE;
            if (crossing + gap < high)
                div = t->reload_old;
            else if (crossing < high) {
                // The timer divisor minus one is the complement of
                // the register. Inherit its upper three bits.
                unsigned partial = ((t->reload_old - 1) & 0x700) | ((div - 1) & 0xff);
                first_span = (partial + 1) * NB_RATE;
            }
        } else if (more || !t->reload_part || t->timer_left < t->reload_part)
            div = t->reload_old;
        if (!more)
            t->reload_part = 0;
    }
    if (div <= 0)
        return band(d);
    uint32_t period = div * NB_RATE;
    uint32_t at = t->timer_left ? t->timer_left : period;
    uint32_t step = t->phase >> 21;
    if (t->sweep_old) {
        uint32_t boundary = (uint32_t)t->sweep_at << 12;
        uint32_t old = t->sweep_old * NB_RATE;
        t->sweep_old = 0;
        if (at <= boundary) {
            if (!level || old < 6u * NB_RATE) {
                uint32_t n = 1 + (boundary - at) / old;
                step = (step + n) & 7;
                t->pulse_latch = nb_duty(width, step);
                at += n * old;
            } else if (div >= 6 && at + old > boundary)
                first_span = old;
            else {
                do {
                    step = (step + 1) & 7;
                    t->pulse_latch = nb_duty(width, step);
                    edge(d, t->pulse_latch == 2 ? 240 - 32 * level : 240, (at + 16384u) >> 15);
                    at += old;
                } while (at <= boundary);
            }
        }
    }
    if (t->restart) {
        if (t->restart > NB_WAVE_HZ)
            t->restart -= NB_WAVE_HZ;
        else {
            uint32_t part = t->restart >> 1;
            t->restart = 0;
            // Finish any old duty steps *before* the write, including
            // ones that land in this same 1/44100-second frame.
            while (at <= part) {
                step = (step + 1) & 7;
                t->pulse_latch = nb_duty(width, step);
                if (div >= 6)
                    edge(d, t->pulse_latch == 2 ? 240 - 32 * level : 240, (at + 16384u) >> 15);
                at += period;
            }
            // CGB-D/E can advance the duty once on a restart at low
            // pitch when the running period counter's high bit is set.
            // See SameBoy 1.0.5 Core/apu.c, NR14 and NR24.
            if (t->profile == TIMER_CGB && div > 1024 && at - part < 1025 * NB_RATE) {
                step = (step + 1) & 7;
                t->pulse_latch = nb_duty(width, step);
                edge(d, t->pulse_latch == 2 ? 240 - 32 * level : 240, (part + 16384u) >> 15);
            }
            // A running channel needs one count less than a cold one.
            at = part + period + NB_RATE + t->pulse_half * (NB_RATE / 2);
        }
    }
    if (div < 6) {
        static const uint8_t high[4] = {1, 2, 4, 6};
        edge(d, 240 - 4 * level * high[width], 0);
        if (at <= speed) {
            uint32_t count = 1 + (speed - at) / period;
            step += count;
            t->pulse_latch = nb_duty(width, step);
            at += count * period;
        }
    } else {
        // The duty counter powers up at zero but the output stays low
        // until the first timer clock. DMG samples duty on that clock.
        int latch = t->pulse_latch;
        if (latch && t->profile != TIMER_DMG)
            latch = nb_duty(width, step);
        int value = latch == 2 ? 240 - 32 * level : 240;
        edge(d, value, 0);
        while (at <= speed) {
            step = (step + 1) & 7;
            t->pulse_latch = nb_duty(width, step);
            value = t->pulse_latch == 2 ? 240 - 32 * level : 240;
            if (value != d->last)
                edge(d, value, (at + 16384u) >> 15);
            at += first_span ? first_span : period;
            first_span = 0;
        }
    }
    t->phase = (step & 7) << 21;
    t->timer_left = at - speed;
    return band(d);
}
// At divisor 1 a WAV voice can change the DAC 48 times per sample.
// Only five harmonics or fewer can survive at divisors 1..15. Evaluate
// those harmonics directly and let the ordinary output FIR shape them.
// This bounds even a 0/F waveform while retaining changes in DC bias.
static void spectrum_update(NbTone *t, const uint8_t *ram, int shift) {
    if (t->spectrum && t->spectrum_shift == shift) {
        int i = 0;
        while (i < 16 && ram[i] == t->waveform[i])
            i++;
        if (i == 16)
            return;
    }
    t->spectrum_shift = shift;
    t->spectrum = 1;
    nb_copy(t->waveform, ram, 16);
    int sample[32], sum = 0;
    for (int i = 0; i < 32; i++) {
        int n = nb_packed(t->waveform, i);
        sample[i] = 15 - 2 * (shift == 3 ? 0 : n >> shift);
        sum += sample[i];
    }
    t->mean = sum / 2;
    // The DAC holds each level for 1/32 cycle. Its Fourier coefficient
    // is sinc(h/32) times the DFT evaluated at the centre of each step.
    // Also compensate for two Q7 sinusoids that peak at 127.
    static const int weight[5] = {33233, 33073, 32807, 32437, 31965};
    for (int h = 1; h <= 5; h++) {
        int a = 0, b = 0;
        for (int i = 0; i < 32; i++) {
            int phi = h * (8 * i + 4);
            a += sample[i] * nb_sine[(phi + 64) & 255];
            b += sample[i] * nb_sine[phi & 255];
        }
        t->partial[h - 1][0] = (a * weight[h - 1] + 16384) >> 15;
        t->partial[h - 1][1] = (b * weight[h - 1] + 16384) >> 15;
    }
}
static int fast_wave(NbTone *t, const uint8_t *ram, int shift) {
    spectrum_update(t, ram, shift);
    uint32_t middle = t->phase + t->inc / 2;
    int bandlimit = t->divisor / 3; // floor(22050 * divisor / 65536) for 1..15
    int sum = 0;
    for (int h = 1; h <= bandlimit; h++) {
        int phi = (int)((middle * h + 32768u) >> 16);
        int component =
            t->partial[h - 1][0] * nb_sine[(phi + 64) & 255] + t->partial[h - 1][1] * nb_sine[phi & 255];
        int gain = wave_gain[t->divisor * 5 + h - 1];
        sum += (((component + 32) >> 6) * gain + 32) >> 6;
    }
    return t->mean + ((sum + 8192) >> 14);
}
// The DIV register advances every 256 CPU clocks. Estimate the time
// carried into the next period when setting up a copy runs past the
// threshold. Only animated bass notes use this path.
static int bass_carry(const NbTone *t, int color) {
    // Q16 samples to CPU clocks, 64 / 44100 before the speed factor.
    // At most one 2048-step period plus setup can be pending.
    int irq = color ? 23408 : 11704;
    int until = nb_limit(t->ram_clock + t->ram_lag, 0, 2080 * NB_RATE);
    int elapsed = (until * 16 / 11025) * (color + 1);
    int extra = t->ram_remainder ? 0 : 256;
    int pos = (nb_max(1, elapsed - extra) - 1) % irq + 1 + extra;
    int setup = (color ? 500 : 512) + 24 * (pos < (color + 1) * (64 * (t->ram_period & 255) + 128));
    // When setup fits, a 52-cycle polling loop overshoots into the
    // next 256-cycle DIV byte on 3 of 13 alignments (59 cycles on average).
    int late = setup - pos;
    // Once late, allow 216 clocks after the poll, less half of the
    // unresolved DIV step. Blend both estimates over that one step.
    int carry = 59;
    if (late >= 128)
        carry = late + 88;
    else if (late > -128)
        carry += (late + 128) * ((late + 128) / 2 + 29) / 256;
    return (256 + carry) * NB_RATE / (color ? 128 : 64);
}
// The sequencer requests a new wave on its tick. LSDj transfers it to
// wave RAM on a second clock, synchronized to the waveform, with a short
// delay for the disable / rewrite / prime sequence. Keep only the latest
// request if two ticks fall inside one low note cycle. The transfer times
// are averages of isolated DMG-B and CGB-E traces, in 16.16 samples.
static inline int wave_clock(NbTone *t, const NbProject *p) {
    int timer = p->timing, off = 0;
    if (t->ram_pending == 2 && t->ram_clock > 0) {
        // A fresh attack has already latched the old output sample.
        // Keep it disconnected until the actual frame transfer.
        t->ram_clock -= 65536;
        return 1;
    }
    if (t->ram_wait && !--t->ram_wait) {
        t->ram_bias = t->ram_lag ? bass_carry(t, timer == TIMER_CGB) : 0;
        t->ram_ready = t->frame;
    }
    if (t->ram_clock <= 0) {
        // An elapsed refresh period is rounded down to a 16384 Hz
        // (DMG) or 32768 Hz (CGB) grid. Carry the fraction forward
        // until a transfer starts a new oscillator cycle.
        int mask = timer == TIMER_CGB ? 1 : 3;
        if (t->ram_ready >= 0) {
            nb_wave_prime(t, nb_wave_latched(t, p), t->ram_clock);
            t->ram_frame = t->ram_ready;
            t->ram_ready = -1;
            t->ram_remainder = 0;
            if (t->ram_pending) {
                t->ram_pending = 0;
                if (t->ram_count) {
                    t->ram_pending = 1;
                    t->ram_ready = t->ram_next[0];
                    t->ram_clock += t->ram_delta[0] - 65536;
                    if (--t->ram_count) {
                        t->ram_next[0] = t->ram_next[1];
                        t->ram_delta[0] = t->ram_delta[1];
                    }
                } else
                    t->ram_clock = 0;
                return 0;
            }
            int base = timer == TIMER_CGB ? 5 * NB_RATE / 2 : 41 * NB_RATE / 8;
            t->ram_clock += t->ram_bias ? t->ram_bias : base;
            t->ram_bias = 0;
        }
        int steps = t->ram_remainder + t->ram_period;
        t->ram_clock += (steps & ~mask) * NB_RATE;
        t->ram_remainder = steps & mask;
    } else if (t->ram_ready >= 0 && t->ram_clock <= 4 * 65536) {
        // NR51 disconnects WAV 340 CPU cycles before the observed
        // NR34 trigger. The wave timer counts half as fast as the DMG
        // CPU and a quarter as fast as the double-speed CGB CPU.
        // Convert Q16 samples to 1/2^21 sample units. A positive
        // return encodes the mute position plus one (zero means play).
        int mute = timer == TIMER_CGB ? 85 : 170;
        int left = t->ram_clock * 32 - mute * NB_RATE;
        if (left < 0)
            off = nb_max(0, left + NB_WAVE_HZ) + 1;
    }
    t->ram_clock -= 65536;
    return off;
}
// If an active DMG wave channel retriggers one wave clock before
// a read, the read's address affects the next bytes played. Follow
// the DMG-B model in SameBoy 1.0.5 Core/apu.c (NR34). Individual
// physical units vary. A frame load always discards this private copy.
static void wave_collision(NbTone *t, const uint8_t *ram, unsigned point) {
    if (!t->ram_glitch)
        nb_copy(t->wave_ram, ram, 16);
    uint8_t *buf = t->wave_ram;
    unsigned address = ((point + 1) & 31) >> 1;
    if (address < 4)
        buf[0] = buf[address];
    else {
        unsigned block = address & ~3u;
        // At the source's first byte, matching bits win. For
        // disagreeing bits use the byte at the read address.
        unsigned a = buf[0], b = buf[block];
        buf[block] = (a & b) | ((a ^ b) & buf[address]);
        nb_copy(buf, buf + block, 4);
    }
    t->ram_glitch = 1;
}
// The FM-1 CPU can corrupt a register when a wide product overlaps a
// memory load. Keep both operands in registers, use the result here
// and check the emitted instructions at packaging time (BSP docs/CPU.md).
__attribute__((noinline)) static uint32_t wave_advance(uint32_t increment, uint32_t duration) {
    return (uint32_t)(((uint64_t)increment * duration) >> 21);
}
// R8x triggers the running period directly. No precharge at $7E0,
// RAM transfer or NR51 mute as on a new note or animated frame.
static void wave_restart(NbTone *t, const uint8_t *ram, uint32_t part) {
    unsigned div = t->divisor, point;
    if (!div)
        return;
    uint32_t span = div * NB_RATE;
    int collision = 0;
    if (div < 16) {
        // At very short periods the renderer keeps fractional phase
        // instead of individual steps. Recover the active RAM address.
        unsigned phase = (t->phase + wave_advance(t->inc, part)) & MASK;
        uint32_t tick = (phase * div + (1u << 18)) >> 19;
        point = (tick / div) & 31;
        collision = tick % div == div - 1;
    } else {
        uint32_t at = t->timer_left ? t->timer_left : span;
        point = t->phase >> 19;
        while (at <= part) {
            point = (point + 1) & 31;
            at += span;
        }
        collision = at - part == NB_RATE;
    }
    int old = t->wave_hold ? t->wave_hold - 1 : ram[point >> 1] >> 4;
    if (collision) {
        if (t->profile == TIMER_DMG) {
            wave_collision(t, ram, point);
            ram = t->wave_ram;
        }
        old = ram[0] >> 4;
    }
    t->wave_hold = old + 1;
    t->wave_gate = 0;
    t->timer_left = part + span + 3 * NB_RATE;
    t->phase = 0;
}
static int wave_sample(NbLane *v, const NbProject *p) {
    NbTone *t = &v->tone;
    NbDac *d = &v->dac;
    if (t->ram_pending && !p->timing)
        nb_wave_load(t, t->frame, nb_wave_latched(t, p));
    if (v->type == WAVE && (v->voice.play || t->ram_pending) && p->timing) {
        int off = wave_clock(t, p);
        if (off) {
            edge(d, 0, (off - 1 + 32768) >> 16);
            return band(d);
        }
    }
    const uint8_t *ram = v->type != WAVE ? t->kit_frame : p->wave[t->ram_frame & 255];
    int instant = 0;
    if (t->ram_glitch)
        ram = t->wave_ram;
    if (t->restart) {
        if (t->restart > NB_WAVE_HZ)
            t->restart -= NB_WAVE_HZ;
        else {
            instant = t->restart;
            t->restart = 0;
            wave_restart(t, ram, instant);
            if (t->ram_glitch)
                ram = t->wave_ram;
        }
    }
    uint32_t start = t->phase, sum = start + t->inc;
    int shift = 3 - nb_wave_level(v);
    if (t->divisor < 16) {
        if (t->wave_hold) {
            t->wave_hold = 0;
            // Phase is Q24 turns. Set the phase at the start of this
            // audio sample so that the first expiry lands on point 1
            // of 32. timer_left is in units of 1/2^21 of a sample.
            unsigned advance = wave_advance(t->inc, t->timer_left);
            t->phase = ((1u << 19) - advance) & MASK;
            sum = t->phase + t->inc;
        }
        edge(d, fast_wave(t, ram, shift), 0);
        t->phase = sum & MASK;
        t->timer_left = 0;
        return band(d);
    }
    int div = t->divisor;
    if (t->reload_wait) {
        --t->reload_wait;
        div = t->reload_old;
    }
    uint32_t speed = NB_WAVE_HZ, period = div * NB_RATE;
    uint32_t at = t->timer_left ? t->timer_left : period;
    uint32_t step = start >> 19;
    uint32_t pos = 0;
    if (t->wave_hold) {
        // NR51 reconnects 24 CPU cycles (6 or 12 timer counts) after
        // NR34. The old latch is audible for the remaining 35 minus
        // 6 or 12 counts. The new frame starts at sample 1 below.
        int delay = t->wave_gate ? (int)at - t->wave_gate * NB_RATE : 0;
        if (delay > 0 && d->last != 0)
            edge(d, 0, 0);
        if (delay >= (int)speed) {
            t->timer_left = at - speed;
            return band(d);
        }
        int value = 240 - 32 * (shift == 3 ? 0 : (t->wave_hold - 1) >> shift);
        edge(d, value, (nb_max(instant, delay) + 32768) >> 16);
        if (at > speed) {
            t->timer_left = at - speed;
            return band(d);
        }
        t->wave_hold = 0;
        step = 1;
        pos = at;
        at += period;
    }
    for (;;) {
        int n = nb_packed(ram, step);
        // NR32 shifts each unsigned 4-bit sample before the DAC.
        int value = 240 - 32 * (shift == 3 ? 0 : n >> shift);
        if (value != d->last)
            edge(d, value, (pos + 32768u) >> 16);
        if (at > speed)
            break;
        step = (step + 1) & 31;
        pos = at;
        at += period;
    }
    t->timer_left = at - speed;
    t->phase = step << 19;
    return band(d);
}
// One 16-byte wave RAM write per fast interrupt. Nine sustained sounds
// cycle over a voiced or noise loop. The remaining sounds end early
// when the step lasts longer than the available synthesis.
static int speech_sample(NbLane *v, const NbProject *p) {
    NbTone *t = &v->tone;
    if (t->speech_wait && !--t->speech_wait) {
        int length = nb_voice_blocks[t->speech_id].length;
        if (length && t->speech_pos >= length) {
            t->speech_active = 0;
            if (!t->phone_time)
                v->active = 0;
        } else {
            int old = t->speech_active ? t->kit_frame[(t->phase >> 20) & 15] >> 4 : 8;
            int block = nb_voice_blocks[t->speech_id].start + t->speech_pos++;
            nb_copy(t->kit_frame, nb_voice_frames[block], 16);
            if (!length && t->speech_pos == NB_VOICE_LOOP)
                t->speech_pos = 0;
            nb_wave_prime(t, old, 0);
            t->speech_active = 1;
        }
    }
    if (t->speech_active)
        return wave_sample(v, p);
    edge(&v->dac, 0, 0);
    return band(&v->dac);
}
// Enabling pace before the second trigger can clock the adder early.
// At a neutral start the first sum is just the subtract carry. NR13
// then replaces the low byte, followed by the high bits at NR14.
// These intermediate register states can straddle two DMG samples
// or a single Color sample. Keep the timer phase until the trigger.
static void sweep_lead(NbLane *v) {
    NbTone *t = &v->tone;
    int reg = (~t->sweep_write) & 127;
    // Clearing negate after a subtraction also drops the gate,
    // until the second trigger starts it again.
    int old = (~v->voice.sweep) & 127;
    if ((old & 8) && !(reg & 8))
        gate_closed(v, PU1);
    if (old || !(reg & 0x70))
        return;
    if (!(reg & 7)) {
        if (!(reg & 8) && t->sweep_shadow >= 1024)
            gate_closed(v, PU1);
    } else if (t->env_strobe == 2)
        t->divisor = 2048 - ((reg >> 3) & 1);
    else if (t->env_strobe == 1)
        t->divisor = 2048 - (t->sweep_shadow & 255);
}
int nb_sample(NbLane *v, const NbProject *p, const NbKit *k, int ch) {
    if (v->prior.wait) {
        int last = !--v->prior.wait;
        if (!v->prior.velocity)
            return 0;
        NbTone *old = &v->prior.tone;
        int sample = ch == NOI ? noise_sample(old, &v->dac, v->prior.level)
                               : pulse_sample(old, &v->dac, v->prior.level, v->prior.duty);
        if (last && !v->prior.clocked) {
            v->tone.phase = old->phase & (ch == NOI ? 0x7ffe0000u : 0xe00000u);
            v->tone.pulse_latch = old->pulse_latch;
        }
        return sample * v->prior.velocity;
    }
#ifdef NB_TRACE_TIMING
    extern void nb_trace_switch(const NbLane *, int);
    nb_trace_switch(v, ch);
#endif
    if (v->tone.env_strobe) {
        if (!--v->tone.env_strobe)
            strobe(v, ch, 1);
        else if (v->tone.sweep_write && v->tone.env_strobe <= (v->tone.profile == TIMER_CGB ? 1 : 2))
            sweep_lead(v);
    }
    if (!v->active && !v->tone.muted_osc)
        return 0;
    if (v->tone.sweep_confirm && !--v->tone.sweep_confirm && v->active)
        nb_tone_pitch(v, ch);
    int level = v->tone.muted_osc ? 0 : v->table_env >= 0 ? v->table_env : v->tone.level;
    // A Game Boy DAC maps input zero to positive voltage.
    int s;
    if (ch < 2)
        s = pulse_sample(&v->tone, &v->dac, level, v->voice.duty);
    else if (ch == NOI)
        s = noise_sample(&v->tone, &v->dac, level);
    else if (v->type == KIT) {
        NbTone *t = &v->tone;
        if (t->kit_load) {
            if (!kit_block(v, k)) {
                v->active = 0;
                return 0;
            }
            t->kit_load = 0;
        }
        s = wave_sample(v, p);
        uint32_t cycle = NB_RATE * 11704u * (1 + v->voice.half);
        if ((t->kit_clock += 4194304u) >= cycle) {
            t->kit_clock -= cycle;
            t->kit_load = 1;
        }
    } else if (v->type == WAVE)
        s = wave_sample(v, p);
    else
        s = speech_sample(v, p);
    s *= v->velocity;
    if (v->release) {
        s = s * v->release / 128;
        if (!--v->release)
            v->active = 0;
    }
    return s;
}
