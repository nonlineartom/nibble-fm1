// SPDX-License-Identifier: MPL-2.0
// R80..R8E restart the frequency timer at a subdivision of the fast
// interrupt. These writes do not restart the instrument or send MIDI.
// The command is separate from ordinary Rxy echoes.
#include "resync_times.h"

// Read the destination without advancing song transport, consuming an
// H counter, launch cue, or drawing from the probability generator.
typedef struct {
    int song, chain, link, phrase, queued;
} ResyncCursor;

static int resync_follow(ResyncCursor *at, const NbEngine *e, const NbProject *p, int ch) {
    if (e->mode == MODE_PHRASE)
        return at->phrase;
    if ((unsigned)at->song >= 256 || (unsigned)at->chain >= NB_CHAINS || (unsigned)at->link >= 16 ||
        at->queued >= 256)
        return NB_NONE;
    int live = e->mode == MODE_LIVE;
    if (!live || at->queued == -1 || !e->v[ch].fast_queue) {
        if (at->link < 15) {
            int next = p->chain[at->chain][at->link + 1].phrase;
            if (next != NB_NONE) {
                ++at->link;
                return at->phrase = next;
            }
        }
    }
    if (live && at->queued != -1) {
        if (at->queued < 0)
            return NB_NONE;
        at->song = at->queued;
        at->queued = -1;
    } else if (!live && e->mode != MODE_CHAIN) {
        int next = at->song + 1;
        int chain = next < 256 ? p->song[next][ch] : NB_NONE;
        if (chain < 128 && p->chain[chain][0].phrase != NB_NONE)
            at->song = next;
        else
            while (at->song > 0 && p->song[at->song - 1][ch] < 128)
                --at->song;
    }
    if (live || e->mode == MODE_SONG)
        at->chain = p->song[at->song][ch];
    at->link = 0;
    if (at->chain >= 128)
        return NB_NONE;
    return at->phrase = p->chain[at->chain][0].phrase;
}

// In the running tracker a new instrument takes the old voice out of
// resync one sequencer tick before its attack. Instrumentless notes
// continue the train. A D command moves this cutoff with the note.
static int resync_end(const NbEngine *e, const NbProject *p, int ch) {
    const NbLane *v = &e->v[ch];
    if (!v->running || v->live_key >= 0)
        return 0;
    if (v->delay == 1 && v->pending.ins != NB_NONE)
        return 1;
    if (v->tick + 1 < v->duration)
        return 0;
    ResyncCursor at = {v->song, v->chain, v->link, v->phrase, v->queued};
    int i = v->row + 1;
    if (i == 16) {
        if (resync_follow(&at, e, p, ch) == NB_NONE)
            return 0;
        i = 0;
    }
    if ((unsigned)at.phrase >= NB_PHRASES || (unsigned)i >= 16)
        return 0;
    NbCell next = p->phrase[at.phrase][i];
    if (next.fx == FX_H) {
        if (next.arg == 255)
            return e->mode != MODE_LIVE;
        if (next.arg <= 15) {
            if (resync_follow(&at, e, p, ch) == NB_NONE)
                return 0;
            next = p->phrase[at.phrase][next.arg];
        } else if (v->hops != 1)
            next = p->phrase[at.phrase][next.arg & 15];
    }
    if (next.ins == NB_NONE || (next.fx == FX_D && next.arg) || next.fx == FX_Z)
        return 0;
    // The actual B decision is made on the row. Never preempt a held
    // note on a chance that may turn out to be a rest.
    return next.fx != FX_B || (next.arg >> 4) == 15 || (next.arg & 15) == 15;
}

static int resync_profile(int ch, int color, int note) {
    int base = color ? RESYNC_COLOR : 0;
    if (ch < WAV)
        return base + ch;
    if (ch == NOI) {
        // 60 long notes, two short ranges, then five distinct high settings.
        return base + 2 + (note <= 60 ? 0 : note < 96 ? 1 : note < 116 ? 2 : 3 + nb_min(note - 116, 4));
    }
    int key = nb_note_code(note, WAVE);
    // On DMG one clock decides if the wave RAM read coincides
    // with a restart. Color needs only the six broad timing ranges.
    return base + 10 +
           (color ? (key >= 37) + (key >= 49) + (key >= 61) + (key >= 73) + (key >= 86) : key - 1);
}

// Schedule before the earliest write. 'after' is the fractional time
// already elapsed in this sample relative to that scheduling point.
// All deadlines use units of 1/2^21 of an output sample. The pulse
// oscillator uses half that clock rate and converts at the last moment.
enum { SYNC_LOOKAHEAD = 6 };
static void resync_irq(NbLane *v, int ch, uint32_t after) {
    int rate = v->resync;
    if (!v->active || rate <= 0 || rate > 15 || v->type == KIT || v->type == SPEECH || ++v->resync_t < rate)
        return;
    v->resync_t = 0;
    NbTone *t = &v->tone;
    int color = t->profile == TIMER_CGB;
    int row = resync_profile(ch, color, v->note);
    unsigned count = resync_index[rate] - resync_index[rate - 1];
    if ((unsigned)v->resync_pos >= count)
        v->resync_pos = 0;
    int pos = resync_index[rate - 1] + v->resync_pos;
    if ((unsigned)++v->resync_pos >= count)
        v->resync_pos = 0;

    // Each signed latency is relative to the first NR14/24/34/44
    // write, expressed in 2 MHz timer counts. Preserve the same
    // interrupt origin for a delayed entrance in a four-lane row.
    int clocks = (resync_delta[row][pos] - resync_center[ch]) * (color ? 1 : 2);
    int lead = ch == WAV ? 31 : ch == NOI ? 18 : 21;
    if (color)
        lead = (lead + 1) / 2;
    int stamp = (lead + SYNC_LOOKAHEAD + 1) * NB_WAVE_HZ + clocks * NB_RATE - (int)(after >> 1);
#ifdef NB_TRACE_TIMING
    extern void nb_observe_resync(int, int);
    nb_observe_resync(ch, stamp);
#endif
    if (ch == NOI) {
        // DMG delays an unaligned NR44 by six wave clocks. The
        // noise filter already accounts for one sample of DAC latency.
        if (!color && ((t->noise_grid + stamp + NB_RATE / 2) / NB_RATE & 3))
            stamp += 6 * NB_RATE;
        t->noise_retrigger = stamp;
    } else {
        // Half a frame of trigger alignment plus half a frame at
        // the converter, shared with the cold oscillator start.
        t->pulse_half = color && !((clocks + ch) & 1);
        t->restart = stamp + NB_WAVE_HZ;
    }
}
