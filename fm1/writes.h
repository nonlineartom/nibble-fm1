// SPDX-License-Identifier: MPL-2.0
// Measured SM83 machine cycles *before* the high register is written.
// The normal-speed CPU runs at 1,048,576 machine cycles per second.
// Color runs the same instructions at twice this rate.
static int lead_clocks(const NbEngine *e, int ch) {
    int cmd = e->attack_cmd[ch];
    if (ch == WAV)
        return 0;
    if (cmd == FX_E)
        return ch == PU1 ? 62 : ch == PU2 ? 63 : 61;
    if (cmd == FX_F)
        return 3;
    if (cmd == FX_L && ch < WAV && !e->v[ch].prior.velocity)
        return ch == PU1 ? -44 : -49;
    if (cmd == FX_S && ch == NOI)
        return !e->attack_arg[ch] ? 24 : e->attack_arg[ch] < 8 ? 88 : 90;
    return 0;
}
// Additional time from the high write through the end of the command.
// Includes an initial volume write when the patch has an envelope rate.
static int note_clocks(const NbEngine *e, int ch) {
    const NbLane *v = &e->v[ch];
    int cmd = e->attack_cmd[ch], arg = e->attack_arg[ch];
    static const uint16_t more[FX_COUNT] = {
        [FX_A] = 295, [FX_B] = 50,  [FX_C] = 67,  [FX_G] = 50,  [FX_H] = 50,
        [FX_K] = 158, [FX_L] = 183, [FX_M] = 101, [FX_R] = 490, [FX_T] = 280,
    };
    static const uint16_t per_channel[3][3] = {
        {78, 192, 262},
        {96, 190, 260},
        {0, 197, 268},
    };
    if (cmd == FX_E) {
        if (ch == WAV)
            return 0;
        int rate = !(arg & 7) ? 0 : (arg & 8) ? 50 : 47;
        return rate + (ch == PU1 ? 174 + (v->voice.length ? 73 : 0) : 183 + (v->voice.length ? 65 : 0));
    }
    int env = ch != WAV && (v->voice.env[0] & 15);
    if (cmd == FX_S && ch == PU1)
        return 154 + 100 * env;
    int time = cmd == FX_F      ? per_channel[ch][0]
               : cmd == FX_P    ? per_channel[ch][1]
               : cmd == FX_V    ? per_channel[ch][2] + 14 * !arg
               : cmd == FX_W    ? (ch == WAV   ? 78 + 8 * !!(arg & 0xf0) + 29 * !!(arg & 15)
                                   : ch == PU1 ? 81
                                               : 86)
               : cmd == FX_S    ? (ch == PU2 ? 60 : 92)
               : cmd < FX_COUNT ? more[cmd]
                                : 0;
    if (cmd == FX_O) {
        static const uint8_t pan[4] = {1, 8, 3, 7};
        time = pan[arg & 3];
    }
    return time + (env ? (ch == PU1 ? 50 : 53) : 0);
}
static int pulse_origin(const NbEngine *e) {
    if (e->first_mask & 4)
        return 0;
    int lead = e->first_lead;
    int first = 155 - lead;
    if (e->first_mask & 1)
        return first;
    first -= e->v[PU1].running ? 85 : 16;
    if (e->first_mask & 2)
        return first;
    return first + (e->v[PU2].running ? 7 : 76);
}
// When all four tracks start, the time from NR34 to the next TIMA overflow
// depends on which commands ran before the wave trigger. Measured in CPU
// machine cycles, independent of the sample clock. G loads a groove before
// processing the note. A lone command on a pulse can take a different path.
static int first_limit(const NbEngine *e, int model, int *color_cost) {
    int n = 0, groove = 0;
    for (int j = 0; j < 4; j++) {
        n += e->attack_cmd[j] != 0;
        groove += e->attack_cmd[j] == FX_G;
    }
    int p = e->attack_cmd[PU1], q = e->attack_cmd[PU2];
    int lone = (!p != !q) && p != FX_G && q != FX_G;
    // Increment the Game Boy timer every 16 machine cycles. The write
    // instruction can finish in the two cycles following overflow.
    int timer;
    if (model == TIMER_DMG) {
        static const int8_t phase[5][5] = {
            {1}, {3, 0}, {3, 3, 3}, {0, 1, 0, 1}, {1, 3, 1, 3, 1},
        };
        timer = 1920 + phase[n][groove];
        if (lone && groove == 1)
            timer += n == 2 ? -1 : 2;
    } else {
        timer = 1917;
        // A single pulse command moves the CGB interrupt to an
        // earlier display slot. The extra V00 setup changes that slot.
        if (n == 1 && lone) {
            int ch = p ? PU1 : PU2;
            int swap = e->attack_cmd[ch] == FX_V && !e->attack_arg[ch];
            *color_cost = ((ch == PU1) != swap) ? 170 : 162;
        }
        if ((n == 1 && lone) || (n == 2 && !groove))
            timer++;
        if ((n == 3 && (!groove || (groove == 1 && !lone))) || (n == 4 && (groove & 1)))
            timer += 2;
    }
    int w = e->attack_cmd[WAV];
    timer -= w == FX_E ? 80 : w == FX_F ? 25 : w == FX_L ? -44 : 0;
    return timer + 3;
}
// The original Game Boy services active voices during the interrupt.
// A pitch update uses roughly two display lines (228 machine cycles).
// When work reaches a busy part of the display cycle, the measured
// delay increases in eight-cycle steps. Limits measured on the first row
// give an estimate on later rows with a different display phase.
static int dmg_irq(const NbEngine *e, int mask, int pu2_at, int limit) {
    int time = 261, bends = 0, changes = 0;
    for (int j = 0; j <= WAV; j++) {
        const NbLane *v = e->v + j;
        if (!(mask & (1 << j))) {
            // A pitch update on a note carried over from an earlier row
            // still runs during the interrupt.
            if (e->ticks > 1 && (v->active || v->tone.muted_osc || (v->running && v->tone.length_enabled))) {
                if (j == WAV && v->type == WAVE) {
                    int band = wave_band(v);
                    if (band)
                        time += 3 + 6 * band;
                } else if (j < WAV && v->tone.env_rate && v->table_env < 0) {
                    time += 8;
                    if (v->tone.env_time == 1 && v->tone.level > 1) {
                        time += 67;
                        ++changes;
                    }
                }
                if (v->vib_state || v->bend_rate) {
                    time += nb_bend_cycles(v, j, v->vib_state ? FX_V : FX_P,
                                           v->vib_state ? v->vib : (uint8_t)v->bend_rate);
                    ++bends;
                }
            }
            continue;
        }
        int cmd = e->attack_cmd[j], arg = e->attack_arg[j];
        int moving = v->voice.env[0] & 15;
        if (j == WAV) {
            if (v->type == WAVE) {
                int band = wave_band(v);
                if (band)
                    time += 3 + 6 * band;
            }
        } else {
            // E installs the command envelope only after processing
            // its length gate. On PU2 this can follow the interrupt.
            int ready = cmd == FX_E ? 509 + 65 * !!v->voice.length + 3 * !!(arg & 8) : 53 + 3 * (cmd == FX_F);
            if ((j != PU2 || pu2_at + ready < limit) && (cmd == FX_E ? arg & 7 : moving)) {
                time += 8;
                if (cmd != FX_E && v->tone.env_rate == 1) {
                    time += 67;
                    ++changes;
                }
            }
        }
        if (cmd != FX_V && (cmd != FX_P || !arg))
            continue;
        // The bend must already have been enabled when the IRQ starts.
        // V00 takes 14 extra cycles before enabling the shallow preset.
        int enable = cmd == FX_P ? 404 : 478 + 14 * !arg;
        if (j == PU2 && pu2_at + 53 * !!moving + enable >= limit)
            continue;
        time += nb_bend_cycles(v, j, cmd, arg);
        ++bends;
    }
    int phase = time - 228 * bends - (changes == 2 ? 114 : 0);
    if (phase >= 306 && phase < 369)
        time += 8 * ((376 - phase) / 8);
    return time;
}
static int pulse_spacing(const NbEngine *e, int ch, int mask, int model, int span) {
    int later = e->ticks > 1;
    int wave = mask & 4;
    int base = pulse_origin(e);
    int at = wave ? 651 + note_clocks(e, WAV) : -155;
    if (!wave && later)
        at += 24 * solo_command(e->attack_cmd[WAV], WAV);
    if (ch != PU1) {
        if (mask & 1)
            at += 596 + note_clocks(e, PU1) + lead_clocks(e, PU1);
        else
            at += (e->v[PU1].running ? 85 : 16) + 24 * solo_command(e->attack_cmd[PU1], PU1);
    }
    int pu2_at = at;
    if (ch == NOI) {
        if (mask & 2)
            at += 518 + note_clocks(e, PU2) + lead_clocks(e, PU2);
        else
            at -= (e->v[PU2].running ? 7 : 76) - 24 * solo_command(e->attack_cmd[PU2], PU2);
    }
    at += lead_clocks(e, ch);
    if (later) {
        int busy = wave ? 16 : (mask & (mask - 1)) ? 15 : 8;
        if (wave && e->attack_cmd[WAV] == FX_E)
            busy += 80;
        static const int8_t slot_adjust[2][6] = {{-6, -4, -2, 0, -14, -10}, {-10, -6, -2, 2, 6, -14}};
        // The coarse scheduler charges 13 samples for V, ten for P.
        // At machine-cycle resolution this is closer to 304 and 240.
        int extra = busy + 24 * e->apu_delay - 8 * e->vibrato_writes + 25 * e->env_delay +
                    slot_adjust[model == TIMER_CGB][e->video_slot];
        at += extra;
        pu2_at += extra;
    }
    at += span;
    int cost = 0;
    // VBlank can delay writes independently of TIMA. The extra
    // work on a one-tick row is estimated from the observed tempo range.
    if (model == TIMER_DMG && e->video_slot == 3 && at >= 730) {
        cost = 256;
        if (!later && e->bpm >= 224)
            cost += 181;
        if (later && e->v[ch].duration == 1 && e->bpm >= 86 && e->bpm <= 156)
            cost += 200;
    }
    int color_cost = 186;
    int limit = later || model == TIMER_DMG ? 1924 : 1922;
    if (!later && mask == 15)
        limit = first_limit(e, model, &color_cost);
    else if (wave && !later) {
        if (e->attack_cmd[WAV] == FX_E)
            limit -= 80;
        if (e->attack_cmd[WAV] == FX_F)
            limit -= 25;
    }
    // The display interrupts the row partway through the writes.
    // During vertical blank the timer reload occurs one count earlier.
    if (cost)
        limit -= 16;
    if (at + cost >= limit) {
        if (model == TIMER_CGB) {
            static const uint8_t color_slot[6] = {178, 74, 112, 164, 81, 104};
            cost += later ? color_slot[e->video_slot] : color_cost;
            if (e->video_slot == 4 && at + cost >= 2472)
                cost += 256;
        } else
            cost += dmg_irq(e, mask, pu2_at, limit - cost);
    }
    int full = at + base + cost;
#ifdef NB_TRACE_TIMING
    extern void nb_trace_write(int, int, int);
    nb_trace_write(ch, span != 0, full);
#endif
    return full * (model == TIMER_CGB ? NB_RATE / 2 : NB_RATE) + (int)pulse_fraction(e);
}
#include "pulse.h"
