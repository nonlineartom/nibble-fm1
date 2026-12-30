// SPDX-License-Identifier: MPL-2.0
// Song, chain, phrase and table clocks. The interrupt never allocates or follows
// an unbounded jump. At 125 BPM in EXACT mode a tick lasts 882 samples.
#include "nibble.h"
#define THRESHOLD (NB_RATE * 60u)

static uint32_t rnd(NbEngine *e) {
    uint32_t r = e->random;
    r ^= r << 13;
    r ^= r >> 17;
    r ^= r << 5;
    return e->random = r;
}
static int audible(const NbEngine *e, int ch) {
    return e->solo >= 0 ? e->solo == ch : !(e->mute & (1 << ch));
}
static void midi_off(NbLane *v, int ch) {
    if (v->midi_note >= 0) {
        nb_out(0x80 | ch, v->midi_note, 0);
        v->midi_note = -1;
    }
}
static void kill(NbLane *v, int ch) {
    v->active = 0;
    v->tone.muted_osc = v->tone.env_strobe = v->tone.sweep_write = v->tone.sweep_confirm = 0;
    v->dac.bias = 0;
    v->prior.wait = 0;
    v->table = NB_NONE;
    v->release = 0;
    v->live_key = -1;
    v->delay = 0;
    v->retrig = 0;
    v->kill = -1;
    v->resync = 0;
    midi_off(v, ch);
}
// K sends the volume of an enabled pulse or noise channel to zero.
// The duty phase or shift register keeps advancing. An E command can
// make the channel audible again without a new note or a new phase.
static void note_cut(NbLane *v, int ch) {
    int running = ch != WAV && (v->active || v->tone.muted_osc);
    kill(v, ch);
    if (running) {
        v->tone.muted_osc = OSC_KILLED;
        v->tone.level = v->tone.env_rate = 0;
        v->table_env = -1;
    }
}
static void init_lane(NbLane *v, const NbProject *p, int ch) {
    nb_zero(v, sizeof *v);
    v->table = NB_NONE;
    v->table_env = -1;
    v->queued = -1;
    v->midi_note = -1;
    v->live_key = -1;
    v->kill = -1;
    v->inst = p->instrument[ch];
    v->type = nb_type(p, ch, v->inst);
    v->slide_origin = nb_sound_note(1, v->type);
    v->groove = p->groove;
    v->duration = 6;
    v->chain = v->phrase = NB_NONE;
}
void nb_reset(NbEngine *e, const NbProject *p) {
    nb_zero(e, sizeof *e);
    e->random = 0xf15e27bd;
    e->master[0] = e->master[1] = 7;
    e->bpm = nb_bpm(p->tempo);
    e->solo = -1;
    e->stem_pre = e->stem_trim = 1;
    for (int i = 0; i < 4; i++)
        init_lane(&e->v[i], p, i);
}
void nb_stop(NbEngine *e) {
    if (e->playing && e->sync == CLOCK_OUT)
        nb_out(0xfc, 0, 0);
    e->playing = 0;
    e->grid_wait = 0;
    e->ext_pulses = 0;
    e->pulse_read = 0;
    e->env_advance = 0;
    e->short_irq = 0;
    e->env_updates = 0;
    for (int c = 0; c < 4; c++) {
        NbLane *v = e->v + c;
        kill(v, c);
        v->running = 0;
        v->queued = -1;
    }
    e->rev++;
}
static int link_to(NbLane *v, const NbProject *p, int link) {
    if (v->chain >= 128 || link < 0 || link >= 16)
        return 0;
    NbLink x = p->chain[v->chain][link];
    if (x.phrase == NB_NONE)
        return 0;
    v->link = link;
    v->phrase = x.phrase;
    v->transpose = x.transpose;
    v->row = 0;
    v->tick = 0;
    v->need_row = 1;
    return 1;
}
static int enter(NbLane *v, const NbProject *p, int ch, int row, int link) {
    if (row < 0 || row >= 256 || p->song[row][ch] == NB_NONE)
        return 0;
    v->song = row;
    v->chain = p->song[row][ch];
    if (!link_to(v, p, link))
        return 0;
    v->running = 1;
    return 1;
}
static void start_irq(NbEngine *e, const NbProject *p) {
    // CGB-E shortens one interrupt interval at high starting tempos.
    // At 180..223 BPM the first interval is short. From 224 BPM up
    // it is the second one. Row timing alone cannot tell these apart,
    // but R80, the envelopes and fast bends use both interrupts.
    // Snap the measured 70.5 or 61.5 sample advance to the nearest
    // group of four 2 MHz clocks to preserve the NR44 divider phase.
    e->fast = 0;
    e->short_irq = 0;
    if (p->timing == TIMER_CGB && e->sync == CLOCK_INT) {
        if (e->bpm >= 224)
            e->short_irq = 1;
        else if (e->bpm >= 180)
            e->fast = 3352u * (2u * NB_RATE);
    }
}
static int tick_period(int bpm) {
    return (1834828 + (bpm + 1) / 2) / bpm;
}
void nb_start(NbEngine *e, const NbProject *p, int mode, int focus, int row, int link, int phrase) {
    nb_stop(e);
    e->mode = mode;
    e->focus = focus;
    e->start_row = row;
    e->start_link = link;
    e->start_phrase = phrase;
    e->bpm = nb_bpm(p->tempo);
    e->ticks = 0;
    e->first_lead = 0;
    e->first_mask = e->origin = e->apu_delay = e->vibrato_writes = 0;
    e->powered = 0;
    e->elapsed = 0;
    e->beat = 0;
    e->ext_idle = 0;
    nb_zero(e->stem_dc, sizeof e->stem_dc);
    e->grid_wait = 0;
    e->video_busy = 0;
    e->phase = THRESHOLD;
    start_irq(e, p);
    // First 128 Hz sweep edge after the first PU1 trigger, expressed
    // in 2 MHz counts. The saved tempo selects the whole-IRQ group.
    // The remaining spread within each group is at most four counts.
    // Calibrated with a ten-block song in the LSDj save directory.
    // A different directory size can change the boot-time DIV phase.
    // See tests/reference/tempo_gate_test.py for the eleven-block control.
    static const uint16_t delay[2][20] = {
        {16172, 10352, 4496,  15024, 9162,  3312,  13840, 7974,  2158, 12688,
         6832,  974,   11500, 5680,  16206, 10352, 4492,  15022, 9130, 3340},
        {1348,  11438, 8979,  3123,  13652, 7796,  1940, 12468, 6606,  772,
         11300, 5442,  15971, 10114, 4276,  14819, 8963, 3108,  13633, 7760}};
    e->hw = NB_RATE / 2;
    e->sweep_phase = 0;
    if (p->timing) {
        int irq = tick_period(e->bpm) >> 11;
        int cgb = p->timing == TIMER_CGB;
        int gap = delay[cgb][nb_limit(irq - 3, 0, 19)];
        // APU writes straddle the sample boundary. Color has half the
        // write latency and nearly one frame of initial renderer phase.
        // Round down so a simultaneous reload sees the updated pitch.
        uint32_t to = (gap - (cgb ? 1 : 2)) * NB_RATE / 8192 + (cgb ? 256 : 0);
        e->sweep_phase = to <= NB_RATE;
        e->hw = (2 - e->sweep_phase) * NB_RATE - to;
    }
    // nb_reset seeds the sequence once. Stop and Play should let a
    // chance phrase give a different performance on the next pass.
    for (int c = 0; c < 4; c++) {
        NbLane *v = &e->v[c];
        init_lane(v, p, c);
        if (c != focus && mode != MODE_SONG)
            continue;
        if (mode == MODE_PHRASE && phrase < NB_PHRASES && phrase >= 0) {
            v->song = row;
            v->link = link;
            v->chain = p->song[row][c];
            v->phrase = phrase;
            if (v->chain < 128 && p->chain[v->chain][link].phrase == phrase)
                v->transpose = p->chain[v->chain][link].transpose;
            v->need_row = v->running = 1;
        } else if (!enter(v, p, c, row, mode == MODE_CHAIN ? link : 0) && mode == MODE_SONG) {
            // A shorter track in a contiguous section cycles independently.
            for (int i = row - 1; i >= 0; i--)
                if (enter(v, p, c, i, 0))
                    break;
        }
        if (v->running)
            e->playing = 1;
    }
    if (e->playing && e->sync == CLOCK_OUT)
        nb_out(0xfa, 0, 0);
}
// Joining a new track during overdub should not restart the other three.
// The UI has already allocated an empty link at this song row. Copy only the
// running sequencer's clock, never the lead voice, transposition or commands.
int nb_join_record(NbEngine *e, const NbProject *p, int ch, int song, int source) {
    if (!e->playing || e->mode != MODE_SONG || source < 0 || source >= 4 || ch < 0 || ch >= 4)
        return 0;
    NbLane *lead = &e->v[source], *v = &e->v[ch];
    if (v->running || !lead->running || song < 0 || song > 255 || p->song[song][ch] >= 128)
        return 0;
    midi_off(v, ch);
    init_lane(v, p, ch);
    if (!enter(v, p, ch, song, 0))
        return 0;
    v->need_row = lead->need_row;
    v->row = lead->row;
    v->tick = lead->tick;
    v->duration = lead->duration;
    v->groove = lead->groove;
    v->gi = lead->gi;
    e->rev++;
    return 1;
}
void nb_queue(NbEngine *e, const NbProject *p, int ch, int row) {
    if (!e->playing) {
        if (row >= 0)
            nb_start(e, p, MODE_LIVE, ch, row, 0, 0);
        return;
    }
    if (e->mode != MODE_LIVE)
        e->mode = MODE_LIVE;
    NbLane *v = e->v + ch;
    int target = (row < 0 || p->song[row][ch] == NB_NONE) ? -2 : row;
    if (v->queued == target)
        v->fast_queue = 1;
    else {
        v->queued = target;
        v->fast_queue = 0;
    }
    e->rev++;
}
static int launch(NbLane *v, const NbProject *p, int ch) {
    int target = v->queued;
    v->queued = -1;
    v->fast_queue = 0;
    v->overdue = 0;
    if (target >= 0 && enter(v, p, ch, target, 0))
        return 1;
    kill(v, ch);
    v->running = 0;
    return 0;
}
static int next_phrase(NbEngine *e, const NbProject *p, int ch) {
    NbLane *v = e->v + ch;
    if (e->mode == MODE_PHRASE) {
        v->row = 0;
        return 1;
    }
    if (e->mode == MODE_LIVE && v->queued != -1 && v->fast_queue)
        return launch(v, p, ch);
    if (link_to(v, p, v->link + 1))
        return 1;
    if (e->mode == MODE_LIVE && v->queued != -1)
        return launch(v, p, ch);
    if (e->mode == MODE_CHAIN || e->mode == MODE_LIVE)
        return link_to(v, p, 0);
    int row = v->song + 1;
    if (row < 256 && enter(v, p, ch, row, 0))
        return 1;
    // At a gap, go to the beginning of this channel's contiguous block.
    row = v->song;
    while (row > 0 && p->song[row - 1][ch] < 128)
        row--;
    return enter(v, p, ch, row, 0);
}

static void begin_table(NbLane *v, int n, int step) {
    v->table = n < 32 ? n : NB_NONE;
    v->table_row = v->table_right = 0;
    v->table_time = 0;
    v->table_groove = NB_NONE;
    v->table_gi = 0;
    v->table_trans = 0;
    v->table_env = -1;
    v->table_env_row = 0;
    v->table_env_time = 0;
    if (!step)
        nb_zero(v->table_loops, sizeof v->table_loops);
    // Z recalls the last literal in each column across re-attacks.
}
static void set_table(NbLane *v, int n) {
    if (n >= 32)
        v->table = NB_NONE; // A20 holds the final amplitude and pitch
    else
        begin_table(v, n, 0);
}
static void transpose(NbLane *v, int ch) {
    if (ch == NOI)
        v->detune = 0;
    else if (ch == WAV)
        v->detune = (int8_t)v->voice.fine;
    else
        v->detune = v->voice.fine * (ch == PU1 ? -1 : 1) + (ch == PU2 ? v->voice.pu2 * 256 : 0);
}
// LSDj computes the speed once. At L04 a 12-semitone interval advances
// by 614 units per update. A sixth update takes care of the last two units.
static void slide_step(NbLane *v) {
    int next = v->slide + v->slide_rate;
    // The cartridge accumulates a signed 8.8 offset from the integer source
    // note. A very fast slide across nearly the whole DRUM scale can wrap.
    if (next - v->slide_base > 32767)
        next -= 108 * 256;
    else if (next - v->slide_base < -32768)
        next += 108 * 256;
    else if (v->slide_rate > 0 ? next >= v->slide_to : next <= v->slide_to) {
        next = v->slide_to;
        v->slide_rate = 0;
    }
    v->slide = next;
}
static inline int early_pitch(const NbEngine *e, const NbLane *v) {
    return e->env_advance && v->live_key < 0 && (v->type == PULSE || v->type == WAVE);
}
static void slide_begin(NbEngine *e, NbLane *v, int target, int duration, int fraction) {
    int gap = target - v->slide;
    v->slide_base = v->slide - fraction;
    v->slide_to = target;
    v->slide_rate = gap / (duration + 1);
    v->slide_wait = 0;
    if (!duration || !v->slide_rate) {
        v->slide = target;
        v->slide_rate = 0;
    } else if (v->voice.pitch == TICK)
        slide_step(v);
    else
        // Skip a coincident update only when it still lies ahead.
        // In chip-timed playback, modulation already ran before this tick.
        v->slide_wait = !early_pitch(e, v) && e->fast >= NB_RATE * 11704u;
}
// Chain and project shifts are summed in note-code space. When the signed
// byte crosses a limit the tracker preserves the pitch class, folding the
// result an octave at a time into 1..108. The table and LFO stages use a
// different scale and run after this step.
static int transpose_note(int note, int type, int amount) {
    int base = type == WAVE ? 23 : 35;
    int code = (int8_t)(note - base + amount);
    if (code < 1)
        code = 12 + code % 12;
    else if (code > 108)
        code = 97 + (code - 109) % 12;
    return code + base;
}
// Preserve the oscillator that is still audible while the tracker
// writes the other channels on this tick. No extra audio block or
// dynamic allocation. WAV is always written first.
static void before_strike(NbEngine *e, int ch) {
    if (e->attacks & (1u << ch))
        return;
    e->attacks |= 1u << ch;
    if (ch == WAV)
        return;
    NbLane *v = e->v + ch;
    int running = v->active || v->tone.muted_osc;
    v->prior.clocked = 0;
    v->prior.velocity = running ? v->velocity : 0;
    v->prior.tone.length_enabled = v->tone.length_enabled;
    if (running) {
        v->prior.tone = v->tone;
        // A new attack supersedes the previous C arpeggio. During
        // register latency the old note stays on its last actual period.
        if (ch < WAV && v->prior.tone.reload_wait) {
            v->prior.tone.divisor = v->prior.tone.reload_old;
            v->prior.tone.reload_wait = 0;
        }
        v->prior.duty = v->voice.duty;
        v->prior.level = v->tone.muted_osc ? 0 : v->table_env >= 0 ? v->table_env : v->tone.level;
        v->prior.pan = v->voice.pan;
    }
}
static void trigger(NbEngine *e, const NbProject *p, int ch, int note, int id, int key, int vel, int slide) {
    NbLane *v = e->v + ch;
    // A tied S edit still changes the previous sweep when its first
    // trigger overflowed or the hardware length counter expired.
    int tied_sweep = ch == PU1 && key < 0 && v->note && e->attack_cmd[PU1] == FX_S;
    int legato = id == NB_NONE && (v->active || tied_sweep);
    int from = v->note * 256 + v->pitch, from_div = v->tone.divisor;
    int sounded = v->active;
    if (id == NB_NONE)
        id = v->inst;
    if (id > NB_SPEECH)
        id = p->instrument[ch];
    int type = nb_type(p, ch, id);
    // An instrument can change type while a row is sounding. A tie
    // across a patch edit needs the new voice's own clock and storage.
    legato = legato && v->type == type;
    v->type = type;
    NbInst sound = p->inst[id == NB_SPEECH ? 2 : id];
    if (v->type == SPEECH) {
        sound.level = 3;
        sound.table = NB_NONE;
        sound.pan = 3;
        sound.transpose = 0;
    }
    if (v->type == PULSE || v->type == WAVE) {
        if (key < 0 && sound.transpose)
            note = transpose_note(note, v->type, p->transpose + v->transpose);
        else
            note = nb_limit(note, 1, v->type == WAVE ? 120 : 132);
    } else if (v->type == NOISE) {
        // NOI follows chain transpose only. Zero suppresses the note.
        note = nb_limit(note, 1, 120);
        if (key < 0 && sound.transpose) {
            note = (uint8_t)(note + v->transpose);
            if (!note)
                return;
            // Stay on the noise scale outside its defined 120 shapes.
            // Never index memory beyond the register table.
            if (note > 128 && note < 249)
                note = 1 + (note - 1) % 120;
        }
    } else if (v->type == SPEECH)
        note = nb_limit(note, 1, 14);
    v->prior.wait = 0;
    if (key < 0 && p->timing && !legato)
        before_strike(e, ch);
    midi_off(v, ch);
    v->live_key = key;
    v->pressure = 0;
    v->release = 0;
    v->kill = -1;
    v->delay = 0;
    if (!legato) {
        if (!sounded && !v->tone.muted_osc) {
            nb_zero(&v->dac, sizeof v->dac);
            // An idle, powered pulse or noise DAC already outputs digital
            // zero. Only its excursion from that bias reaches the mixer.
            // Otherwise a silent attack makes a full-scale DC pop.
            if (ch != WAV)
                v->dac.last = 15 * 16;
        }
        int step = (v->inst == id && sound.step && sound.table < 32 && v->table == sound.table);
        int next = step ? v->table_row : 0, right = step ? v->table_right : 0;
        v->voice = sound;
        v->slice = p->slice[id == NB_SPEECH ? 2 : id];
        v->inst = id;
        v->velocity = nb_limit(vel, 1, 127);
        v->arp = v->arp_step = v->arp_cursor = v->vib = v->vib_state = v->vib_phase = v->rate = v->bend =
            v->bend_rate = v->noise_previous = v->noise_fraction = 0;
        v->slide = v->slide_rate = v->slide_to = v->slide_wait = v->retrig = v->retrig_t = v->resync = 0;
        v->retrig_vol = 0;
        transpose(v, ch);
        begin_table(v, sound.table, step);
        v->table_row = next;
        v->table_right = right;
        nb_tone_on(v, p, e->user, ch, note, e->hw);
    } else {
        if (!slide && v->voice.pitch == TICK) {
            // A tie during a glide starts the interval again, using the
            // last plain note as its origin even across consecutive Ls.
            v->slide = v->slide_base = 0;
            if (v->slide_rate)
                v->slide_to += (v->note - v->slide_origin) * 256;
            else
                v->slide_to = 0;
        }
        v->note = note;
    }
    if (!slide)
        v->slide_origin = note;
    // L does not interpolate the noise register. Changing the noise
    // note on an L row writes the new shape at the row boundary.
    if (sounded && slide > 0 && ch != NOI) {
        int to = note * 256 + v->detune + v->bend;
        if (v->voice.pitch == DRUM && (v->type == PULSE || v->type == WAVE)) {
            from = nb_drum_index(from_div);
            v->slide = 0;
            nb_tone_pitch(v, ch);
            to = nb_drum_index(v->tone.divisor);
        }
        v->slide = nb_limit(from - to, -65536, 65536);
        slide_begin(e, v, 0, slide, from & 255);
    }
    if ((legato || slide) && v->type != KIT && v->type != SPEECH)
        nb_tone_tie(v, ch);
    if (e->midi_out && audible(e, ch) && key < 128) {
        int m = key >= 0 ? key : note;
        if (key < 0 && v->type == KIT)
            m = 35 + nb_max(note >> 4, note & 15);
        v->midi_note = nb_limit(m, 0, 127);
        nb_out(0x90 | ch, v->midi_note, v->velocity);
    }
}
static int gain_command(int last, int nibble) {
    return nibble < 8 ? nibble : nb_limit(last + (nibble < 12 ? nibble - 8 : nibble - 16), 0, 7);
}
static void retrigger(NbEngine *e, const NbProject *p, int ch, int mod) {
    NbLane *v = &e->v[ch];
    if (!v->note)
        return;
    if (v->live_key < 0 && p->timing) {
        if (ch < WAV && !(e->attacks & (1 << ch)))
            e->repeats |= 1 << ch;
        before_strike(e, ch);
    }
    nb_tone_on(v, p, e->user, ch, v->note, e->hw);
    if (ch != WAV) {
        // R modifies the starting envelope nibble, saturating at F.
        // An all-zero envelope stays disabled until the next note.
        int base = v->tone.level;
        int last = base + v->retrig_vol;
        v->tone.level = (last || (v->voice.env[0] & 15)) ? nb_limit(last + mod, 0, 15) : 0;
        v->retrig_vol = v->tone.level - base;
    }
}
// v9 S offsets the *ordered* 120-note noise scale. P moves through
// the same scale in quarter-note units once per sequencer tick.
static void noise_shift(NbLane *v, int amount) {
    if (!amount)
        return;
    v->bend = (v->bend + amount * 256) % (256 * 256);
    nb_tone_pitch(v, NOI);
}
// Z is evaluated before the note and before any jump. This allows a
// repeated D, B or L to delay, drop or slide the note on the same row.
// Keep the original literal so consecutive Z offsets never accumulate.
static void resolve(NbEngine *e, uint8_t *fx, uint8_t *a, int *last, int *arg) {
    if (!*fx || *fx == FX_H)
        return;
    if (*fx != FX_Z) {
        *last = *fx;
        *arg = *a;
        return;
    }
    *fx = *last;
    if (!*last)
        return;
    // Consume the two draws in the same order on every compiler.
    int diff = (int)(rnd(e) % ((*a >> 4) + 1)) * 16;
    diff += (int)(rnd(e) % ((*a & 15) + 1));
    *a = (*arg + diff) & 255;
}
static int chord_step(int next, int arp) {
    return next > ((arp & 15) ? 2 : 1) ? 0 : next;
}
#include "resync.h"
#include "manual.h"

static void command(NbEngine *e, const NbProject *p, int ch, int fx, int a, int table, int tp) {
    NbLane *v = e->v + ch;
    int hi = a >> 4, lo = a & 15;
    switch (fx) {
    case FX_A:
        set_table(v, a);
        nb_tone_pitch(v, ch);
        break;
    case FX_C:
        v->arp = a;
        // A new C on a held note edits the offsets in place. The
        // current index wraps according to the new number of pitches.
        v->arp_step = a ? chord_step(v->arp_cursor, a) : 0;
        nb_tone_pitch(v, ch);
        break;
    case FX_E:
        v->table_env = -1;
        if (ch != WAV && v->note && (v->tone.muted_osc == OSC_KILLED || v->voice.length)) {
            v->active = 1;
            v->tone.muted_osc = 0;
            if (v->voice.length) {
                // E with a hardware length rewrites NRx4. When it
                // accompanies a note, two triggers are visible on the bus.
                if ((e->attacks & (1u << ch)) && p->timing) {
                    v->tone.env_strobe = 1 + nb_trigger_samples(ch, 0, 0, p->timing);
                } else
                    nb_tone_strobe(v, ch);
            }
        }
        nb_tone_amp(v, a);
        break;
    case FX_F:
        if (ch == WAV && v->type == WAVE && v->voice.play == MANUAL && table)
            manual_table(e, p, a, table);
        else if (v->type == WAVE) {
            v->voice.frame = (uint8_t)(v->voice.frame + a);
            nb_wave_load(&v->tone, v->tone.frame + a, nb_wave_latched(&v->tone, p));
        } else if (v->type == KIT) {
            nb_kit_seek(v, (int8_t)a);
        } else if (ch < 2) {
            v->voice.fine = (uint8_t)(lo * 8);
            v->voice.pu2 = (int8_t)hi;
            transpose(v, ch);
            nb_tone_pitch(v, ch);
        }
        break;
    case FX_G:
        if (table) {
            v->table_groove = a & 31;
            v->table_gi = 0;
        } else {
            v->groove = a & 31;
            v->gi = 0;
        }
        break;
    case FX_K:
        if (!a)
            note_cut(v, ch);
        else
            v->kill = a;
        break;
    case FX_L:
        if (table) {
            slide_begin(e, v, tp * 256, a, v->slide & 255);
            nb_tone_pitch(v, ch);
        }
        break;
    case FX_M:
        e->master[0] = gain_command(e->master[0], hi);
        e->master[1] = gain_command(e->master[1], lo);
        break;
    case FX_O:
        v->voice.pan = a & 3;
        break;
    case FX_P:
        if (v->type == KIT) {
            int amount = (int8_t)a;
            v->bend_rate = v->voice.pitch == STEP ? 0 : amount;
            v->bend = (v->bend + (v->voice.pitch == STEP ? 3 : 1) * amount) % 2048;
            nb_tone_pitch(v, ch);
        } else if (v->voice.pitch == STEP && ch != NOI) {
            v->bend = nb_limit(v->bend + (int8_t)a * 8, -65536, 65536);
            nb_tone_pitch(v, ch);
        } else {
            v->bend_rate = (int8_t)a;
            if (v->voice.pitch == DRUM && ch != NOI)
                nb_tone_pitch(v, ch);
        }
        break;
    case FX_R:
        if (hi == 8) {
            v->resync = lo == 15 ? 0 : lo + 1;
            v->resync_t = v->resync_pos = 0;
        } else {
            // R x1 always strikes the next tick. The RATE divider
            // stretches only the remaining y-1 intervals.
            v->retrig = lo ? 1 + (lo - 1) * (v->voice.rate + 1) : 0;
            v->retrig_t = v->retrig;
            v->gate = nb_signed4(hi);
            retrigger(e, p, ch, v->gate);
        }
        break;
    case FX_S:
        if (ch == PU1) {
            if (!v->note)
                break;
            NbTone *t = &v->tone;
            int prev = t->sweep_write ? t->sweep_write & 127 : v->voice.sweep;
            int next = nb_sweep_next(prev, a);
            int paired = p->timing && (e->attacks & (1u << PU1));
            if (p->timing && !table && !paired && e->sync == CLOCK_INT) {
                // A held S also writes NR14. Save the duty and timer
                // before applying it, as for a fresh note.
                before_strike(e, ch);
                v->prior.negate = v->active && !(prev & 8) && (next & 8);
            }
            t->sweep_write = 128 | next;
            if (paired) {
                // A note followed by S has two NR14 triggers. This
                // countdown ticks before sampling, including frame zero.
                t->env_strobe = 1 + nb_trigger_samples(PU1, 1, v->voice.env[0], p->timing);
            } else
                nb_tone_strobe(v, ch);
        } else if (ch == NOI)
            noise_shift(v, (int8_t)a);
        else if (v->type == KIT) {
            nb_kit_loop(v, a);
        }
        break;
    case FX_T:
        if (e->sync < CLOCK_USB)
            e->bpm = nb_bpm((uint8_t)a);
        break;
    case FX_V:
        // A fast V command leaves the initial note alone. The first
        // subsequent update writes phase zero before advancing the LFO.
        v->vib_state =
            p->timing && ch != NOI && v->voice.pitch != TICK && v->type != KIT ? VIB_ARMED : VIB_RUNNING;
        v->vib = a;
        v->vib_phase = 0;
        nb_tone_pitch(v, ch);
        break;
    case FX_W:
        if (ch < 2) {
            v->voice.duty = a & 3;
            v->tone.length = v->voice.length;
        } else if (v->type == WAVE) {
            if (hi) {
                v->voice.speed = hi;
                v->tone.frame_time = hi;
            }
            if (lo) {
                v->voice.frames = lo;
                v->tone.frame_pos = 0;
                v->tone.frame_dir = 1;
                v->tone.frame_time = v->voice.speed + 1;
            }
        }
        break;
    default:
        break;
    }
}
static int length(const uint8_t *groove, int *index) {
    int i = *index;
    if (i >= 16 || !groove[i])
        i = 0;
    *index = (i + 1) & 15;
    return nb_max(1, groove[i]);
}
static int hop(int *count, int times) {
    if (!times)
        return 1;
    if (*count < times) {
        (*count)++;
        return 1;
    }
    *count = 0;
    return 0;
}
static void table_step(NbEngine *e, const NbProject *p, int ch) {
    NbLane *v = e->v + ch;
    if (v->table >= 32 || !v->active)
        return;
    int id = v->table;
    const NbTableCell *seq = p->table[id];
    // The envelope has its own tick clock even in STEP mode and under
    // a G command. A zero duration ends it. A low F is a hop.
    if (v->table_env_time == 0 || (v->table_env_time > 0 && --v->table_env_time == 0)) {
        v->table_env_time = -1;
        for (int guard = 0; guard < 16; guard++) {
            int a = seq[v->table_env_row].env;
            if ((a & 15) == 15) {
                v->table_env_row = a >> 4;
                continue;
            }
            if (!(a & 15))
                break;
            v->table_env = a >> 4;
            v->table_env_time = a & 15;
            v->table_env_row = (v->table_env_row + 1) & 15;
            break;
        }
    }
    if (v->table_time < 0)
        return;
    if (v->table_time > 0 && --v->table_time > 0)
        return;
    // G clocks both command columns. H and B jump in just one.
    // Pitch comes from the left column, alongside its slide target.
    for (int col = 0; col < 2; col++) {
        int *cursor = col ? &v->table_right : &v->table_row;
        // The destination is played on this tick even if it holds another jump.
        for (int jumped = 0; jumped < 2; jumped++) {
            int at = *cursor;
            NbTableCell r = seq[at];
            if (col) {
                r.fx = r.fx2;
                r.arg = r.arg2;
            }
            resolve(e, &r.fx, &r.arg, v->table_last + col, v->table_arg + col);
            int fx = r.fx, arg = r.arg;
            if (!jumped && (fx == FX_H || fx == FX_B)) {
                int go =
                    fx == FX_B ? ((int)(rnd(e) & 15) < (arg >> 4)) : hop(&v->table_loops[col][at], arg >> 4);
                if (go) {
                    *cursor = arg & 15;
                    continue;
                }
            }
            if (!col && fx != FX_L && v->table_trans != r.transpose) {
                v->table_trans = r.transpose;
                nb_tone_pitch(v, ch);
            }
            *cursor = (at + 1) & 15;
            if (!col || fx != FX_L)
                command(e, p, ch, fx, arg, col + 1, r.transpose);
            if (v->table != id || fx == FX_A)
                return;
            break;
        }
    }
    v->table_time = v->voice.step          ? -1
                    : v->table_groove < 32 ? length(p->grooves[v->table_groove], &v->table_gi)
                                           : 1;
}
void nb_key_on(NbEngine *e, const NbProject *p, int ch, int note, int inst, int key, int vel) {
    nb_key_preview(e, p, ch, note, inst, key, vel, -1);
}
void nb_key_preview(NbEngine *e, const NbProject *p, int ch, int note, int inst, int key, int vel,
                    int table) {
    if (!e->playing)
        e->bpm = nb_bpm(p->tempo);
    trigger(e, p, ch, note, inst, key, vel, 0);
    if (table >= 0 && table != e->v[ch].table)
        begin_table(e->v + ch, table, 0);
    table_step(e, p, ch);
    // Give a stopped, isolated animated WAV strike the same first tick
    // and fractional interrupt grid as a phrase trigger. Never rephase
    // a running transport or a held note on another channel.
    NbLane *v = &e->v[ch];
    // Start a live syllable immediately. Sequenced words first advance
    // the duration counter on the music tick following a phrase note.
    if (ch == WAV && v->active && v->type == SPEECH) {
        v->tone.speech_wait = 1;
        v->tone.speech_ready = SPEECH_RUN;
    }
    if (ch == WAV && !e->playing && v->active && v->type == WAVE && v->voice.play && !e->v[PU1].active &&
        !e->v[PU2].active && !e->v[NOI].active) {
        start_irq(e, p);
        e->phase = 0;
        if (p->timing && e->sync == CLOCK_INT) {
            int period = tick_period(e->bpm);
            e->grid_wait = (period & 2047) - 2047 + period;
        }
        nb_tone_frame(v, p, e->fast, WAV);
    }
    e->rev++;
}
// A held audition note follows edits while sequenced notes keep the patch
// and effect state with which they were triggered.
void nb_monitor(NbEngine *e, const NbProject *p, int ch, int patch) {
    NbLane *v = &e->v[ch];
    if (v->live_key < 0 || v->inst != patch || patch >= NB_INST || !v->active)
        return;
    const NbInst *next = &p->inst[patch];
    int type = nb_type(p, ch, patch);
    int restart = v->type != type || type == KIT || v->voice.env[0] != next->env[0] ||
                  v->voice.env[1] != next->env[1] || v->voice.env[2] != next->env[2];
    int table = v->voice.table != next->table || v->voice.step != next->step;
    int sweep = v->voice.sweep != next->sweep;
    if (type == WAVE) {
        if (v->voice.frame != next->frame || v->voice.play != next->play || v->voice.frames != next->frames ||
            v->voice.loop != next->loop) {
            v->tone.frame_pos = 0;
            v->tone.frame_dir = 1;
            nb_wave_load(&v->tone, next->frame, nb_wave_latched(&v->tone, p));
        }
        if (v->voice.speed != next->speed)
            v->tone.frame_time = next->speed;
    }
    if (v->voice.length != next->length) {
        v->tone.length = next->length;
        v->tone.length_enabled = next->length != 0;
    }
    v->type = type;
    v->voice = *next;
    v->slice = p->slice[patch];
    transpose(v, ch);
    if (table)
        begin_table(v, v->voice.table, 0);
    if (restart)
        nb_tone_on(v, p, e->user, ch, v->note, e->hw);
    else {
        nb_tone_pitch(v, ch);
        if (type == WAVE)
            nb_tone_amp(v, v->voice.level);
        if (sweep && ch == PU1)
            nb_tone_sweep(v);
    }
    if (table)
        table_step(e, p, ch);
    e->rev++;
}
void nb_pressure(NbLane *v, int ch, int pressure) {
    int before = v->pressure;
    v->pressure = nb_limit(pressure, 0, 127);
    if (v->active && before && !v->pressure)
        nb_tone_pitch(v, ch);
}
void nb_key_off(NbEngine *e, int key) {
    for (int ch = 0; ch < 4; ch++) {
        NbLane *v = &e->v[ch];
        if (v->live_key != key || key < 0)
            continue;
        if (v->type == SPEECH) {
            // Let a finite word finish after the key goes up, but never
            // leave a sustained 00 sound running after a live audition.
            v->tone.speech_released = 1;
            if (!v->tone.phone_time)
                v->release = 128;
        } else if (v->type != KIT || v->slice.loop[0] || v->slice.loop[1])
            v->release = 128;
        v->live_key = -1;
        midi_off(v, ch);
    }
}

static void modulate(NbLane *v, int ch, int fast, int ordinary) {
    if (!v->active)
        return;
    if (fast && ordinary && v->resync && ++v->resync_t >= v->resync) {
        v->resync_t = 0;
#ifdef NB_TRACE_TIMING
        extern void nb_observe_resync(int, int);
        nb_observe_resync(ch, 1);
#endif
        // On a pulse channel triggering reloads the frequency timer but
        // leaves the three-bit duty counter untouched. R80 can lower pitch.
        v->tone.timer_left = 0;
        v->tone.wave_hold = 0;
        v->tone.phase &= ch < 2 ? 0xe00000u : ch == NOI ? 0x7ffe0000u : 0;
        v->tone.lfsr = 0x7fff;
        v->tone.noise_latch = v->tone.profile == TIMER_DMG;
        v->tone.noise_bit = 1;
    }
    // Noise uses the tick LFO even with an instrument pitch byte of zero.
    if ((ch == NOI || v->voice.pitch == TICK) ? fast : (!fast && v->type != KIT))
        return;
    int changed = 0;
    if (v->voice.pitch == TICK && v->slide_rate)
        // The tick pass runs after the note and the table. A new L
        // replaces this step and starts from the last audible pitch.
        v->slide_wait = 1;
    else if (v->slide_wait)
        v->slide_wait = 0;
    else if (v->slide_rate) {
        slide_step(v);
        changed = 1;
    }
    if (v->bend_rate && v->type == KIT) {
        v->bend = (v->bend + v->bend_rate) % 2048;
        changed = 1;
    } else if (v->bend_rate && ch != NOI) {
        int diff = nb_bend_step(v->bend_rate);
        if (v->voice.pitch == TICK)
            diff *= 4;
        v->bend += diff;
        if (v->bend > 65536)
            v->bend -= 108 * 256;
        if (v->bend < -65536)
            v->bend += 108 * 256;
        changed = 1;
    }
    if (v->vib_state == VIB_ARMED) {
        v->vib_state = VIB_RUNNING;
        changed = 1;
    } else if (v->vib_state || v->pressure) {
        // In sync mode successive triplets are a straight, triplet and
        // binary division of the beat. Use a 16-bit phase accumulator.
        static const uint16_t tick_step[16] = {683,  910,  1024, 1365, 1820,  2048,  2731,  3641,
                                               4096, 5461, 7282, 8192, 10923, 14564, 16384, 21845};
        int hi = v->vib_state ? v->vib >> 4 : 3;
        int step = fast || (v->type == KIT && v->voice.pitch != TICK) ? (hi + 1) * 1024 : tick_step[hi];
        // The descending saw has a distinct rate at whole phase steps.
        if (v->voice.vibrato == 2 && !(step & 1023))
            step += 256;
        v->vib_phase = (v->vib_phase + step) & 65535;
        changed = 1;
    }
    if (changed)
        nb_tone_pitch(v, ch);
}
static void effects(NbEngine *e, const NbProject *p, int ch) {
    NbLane *v = &e->v[ch];
    if (v->delay > 0 && !--v->delay) {
        NbCell c = v->pending;
        trigger(e, p, ch, c.note, c.ins, -1, 127, 0);
        return;
    }
    if (v->kill > 0 && !--v->kill) {
        int delayed = v->delay;
        note_cut(v, ch);
        v->delay = delayed;
        return;
    }
    if (!v->active)
        return;
    if (v->type == SPEECH)
        nb_tone_frame(v, p, e->fast, ch);
    if (++v->rate > v->voice.rate) {
        v->rate = 0;
        if (ch == NOI)
            v->tone.noise_tick++;
        if (ch == NOI && v->bend_rate) {
            v->noise_fraction += v->bend_rate;
            noise_shift(v, v->noise_fraction / 4);
            v->noise_fraction %= 4;
        }
        if (v->arp) {
            // The C arpeggiator issues its note write just after the tick.
            if (ch < 2 && p->timing && v->tone.divisor > 0) {
                v->tone.reload_wait = p->timing == TIMER_DMG ? 7 : 3;
                v->tone.reload_old = v->tone.divisor;
            }
            v->arp_cursor = v->arp_step + 1;
            v->arp_step = chord_step(v->arp_cursor, v->arp);
            nb_tone_pitch(v, ch);
        }
        modulate(v, ch, 0, 0);
    }
}
// Phrase B uses fifteenths with exact endpoints. A table B hop
// instead uses sixteenths, so even BFx can fall through.
static int chance(NbEngine *e, int x) {
    return x == 15 || (x && (int)(rnd(e) % 15u) < x);
}
static int play_cell(NbEngine *e, const NbProject *p, int ch, NbCell r) {
    NbLane *v = e->v + ch;
    e->attack_cmd[ch] = r.fx;
    e->attack_arg[ch] = r.arg;
    int id = r.ins == NB_NONE ? v->inst : r.ins;
    int type = nb_type(p, ch, id);
    if (r.fx == FX_B) {
        int left = chance(e, r.arg >> 4);
        int right = chance(e, r.arg & 15);
        // The digits address individual kit hits. On a pitched or
        // noise voice, either one plays the whole note at its own pitch.
        if (!left && !right)
            return 0;
        if (type == KIT)
            r.note &= (left ? 240 : 0) | (right ? 15 : 0);
    }
    if (r.note) {
        if (r.note == NB_CUT && type != KIT)
            kill(v, ch);
        else {
            r.note = nb_sound_note(r.note, type);
            if (r.fx == FX_D && r.arg) {
                v->pending = r;
                v->delay = r.arg;
            } else
                trigger(e, p, ch, r.note, r.ins, -1, 127, r.fx == FX_L ? r.arg : 0);
        }
    }
    if (ch == WAV && v->active && v->type == WAVE && v->voice.play == MANUAL) {
        manual_row(e, p, r);
        if (r.fx == FX_F)
            return 1;
    }
    // An explicit instrument beside a bare S supplies a fresh base
    // even on a held note. A blank instrument continues to accumulate.
    if (ch == PU1 && !r.note && r.ins < NB_INST && r.fx == FX_S)
        v->voice.sweep = p->inst[r.ins].sweep;
    command(e, p, ch, r.fx, r.arg, 0, 0);
    return 1;
}
static void row_start(NbEngine *e, const NbProject *p, int ch) {
    NbLane *v = e->v + ch;
    v->tick = 0;
    v->need_row = 0;
    // Execute at most one jump. A second H at the destination
    // lets the note on that row sound without consuming its count.
    for (int jumped = 0; jumped < 2; jumped++) {
        if (v->phrase >= 255 || v->row >= 16)
            break;
        NbCell r = p->phrase[v->phrase][v->row];
        if (!jumped && r.fx == FX_H) {
            if (r.arg == 255) {
                if (e->mode != MODE_LIVE)
                    nb_stop(e);
                break;
            }
            if (r.arg <= 15) {
                if (!next_phrase(e, p, ch))
                    break;
                v->row = r.arg;
                v->need_row = 0;
                continue;
            }
            // The phrase counter belongs to this track. A forward
            // hop can leave a count for another H in a later phrase.
            // Each table position has its own counter instead.
            if (!v->hops)
                v->hops = (r.arg >> 4) + 1;
            if (--v->hops) {
                v->row = r.arg & 15;
                continue;
            }
        }
        resolve(e, &r.fx, &r.arg, &v->last_fx, &v->last_arg);
        if (!play_cell(e, p, ch, r)) {
            // A missed B still takes a whole groove step. Leave any
            // overdue time from a D for the next played row.
            v->duration = length(p->grooves[v->groove], &v->gi);
            return;
        }
        // A D longer than the current row stalls just this lane. The
        // following rows then catch up one per tick until back on the grid.
        int available = length(p->grooves[v->groove], &v->gi) - v->overdue;
        int wait = r.fx == FX_D ? r.arg : 0;
        v->duration = nb_max(available, wait + 1);
        v->overdue = nb_min(65535, v->duration - available);
        return;
    }
    v->running = 0;
    kill(v, ch);
}
// Isolate the compiler's reciprocal multiply from loads (AC79 pipeline erratum).
__attribute__((noinline)) static uint32_t beat_number(uint32_t ticks) {
    return ticks / 24u;
}
// Spacing from the tracker's sound-register writes at 44.1 kHz.
// The first active voice is immediate. A command uses extra cycles
// before and after its trigger. CGB double speed halves these offsets.
static int command_time(int cmd, int ch) {
    // Approximate extra time between this trigger and the next. Kept
    // separate from tick math so a slow row cannot change song tempo.
    static const uint8_t extra[FX_COUNT] = {
        [FX_A] = 9, [FX_B] = 4, [FX_C] = 3,  [FX_E] = 13, [FX_F] = 4,  [FX_G] = 2,  [FX_K] = 7, [FX_L] = 5,
        [FX_M] = 5, [FX_P] = 9, [FX_R] = 12, [FX_S] = 4,  [FX_T] = 12, [FX_V] = 11, [FX_W] = 4, [FX_Z] = 5,
    };
    if (ch == WAV && (cmd == FX_F || cmd == FX_E))
        return 0;
    if (ch == PU1 && cmd == FX_S)
        return 15;
    return cmd < FX_COUNT ? extra[cmd] : 0;
}
// Time within this output sample when the fast interrupt fell. The
// pulse timer counts at 1/4 of the master clock. An explicit tick from
// a test fixture or an external clock need not coincide with an IRQ.
static uint32_t pulse_fraction(const NbEngine *e) {
    uint32_t after = e->fast - NB_RATE * 11704u;
    return after < 4194304u ? (4194304u - after) >> 2 : 0;
}
// The first write sets the origin of the interrupt grid. When a later
// row omits a wave trigger, the pulse write can precede that origin.
// Preserve the duty counter at the earlier instant and run the new
// divider up to now. The attack cannot rewrite an already mixed frame.
static void advance_pulse(NbLane *v, uint32_t before, uint32_t units, int div) {
    NbTone *t = &v->tone, *old = &v->prior.tone;
    uint32_t step = t->phase >> 21;
    if (v->prior.velocity && old->timer_left && old->divisor > 0) {
        uint32_t span = (uint32_t)old->divisor * NB_RATE;
        uint32_t to = old->timer_left + before;
        if (to > span)
            step -= (to - 1) / span;
    }
    if (div > 0) {
        uint32_t span = (uint32_t)div * NB_RATE;
        uint32_t clock = units / span;
        if (clock)
            t->pulse_latch = nb_duty(v->voice.duty, step + clock);
        else if (v->prior.velocity && (step & 7) != (t->phase >> 21))
            t->pulse_latch = nb_duty(v->prior.duty, step);
        t->phase = ((step + clock) & 7) << 21;
        t->timer_left = (clock + 1) * span - units;
    }
}
// A command without a note still runs before the later channels.
// These spans use normal-speed 44.1 kHz frames, like command_time.
static int solo_command(int cmd, int ch) {
    if (!cmd)
        return 0;
    if (ch == WAV) {
        if (cmd == FX_F)
            return 26;
        if (cmd == FX_R)
            return 24;
        return 11 + command_time(cmd, ch);
    }
    if (cmd == FX_E)
        return 26;
    if (cmd == FX_R)
        return 17;
    return command_time(cmd, ch);
}
static int lane_count(const NbEngine *e) {
    return e->v[0].running + e->v[1].running + e->v[2].running + e->v[3].running;
}
// Profiles model the spacing of writes to NR13/14, NR23/24 and
// NR33/34 within a tick. The pitch visible to the editor and LFO
// changes immediately. Only the actual timer reload waits.
static int fine_write(const NbLane *v, int ch) {
    if (!v->active || !v->detune || v->slide || v->tone.env_strobe || !v->tone.reload_old)
        return 0;
    // Leave the high-band WAV approximation and sample playback alone.
    return ch < WAV || (ch == WAV && v->type == WAVE && v->tone.reload_old >= 16 && v->tone.divisor >= 16);
}
static void schedule_pitch(NbEngine *e, int mask, int model) {
    if (e->sync != CLOCK_INT)
        return;
    int tune = 0;
    for (int ch = PU1; ch <= WAV; ch++)
        if ((mask & (1 << ch)) && fine_write(e->v + ch, ch))
            tune |= 1 << ch;
    if (!tune && !(e->v[PU1].tone.reload_wait || e->v[PU2].tone.reload_wait))
        return;
    // A C arpeggio continues even on rows with no note. A detuned
    // instrument starts at the plain divisor and gets a second write.
    // Both use the tracker pass after the attacks have been processed.
    static const uint8_t work[4] = {29, 23, 40, 21};
    int load = 0, rows = 0, playing = 0;
    for (int c = 0; c < 4; c++) {
        const NbLane *v = e->v + c;
        if (!v->running)
            continue;
        playing++;
        rows += v->tick == 0;
        if (mask & (1 << c)) {
            load += work[c] + command_time(e->attack_cmd[c], c);
            if (c == PU2 && e->v[PU1].arp && !(mask & 1))
                load += 4;
            // E can strobe NR44 twice. The pitch update only waits
            // for the first pass through the envelope command.
            if (c == NOI && e->attack_cmd[c] == FX_E && !v->voice.length)
                load -= 2;
        } else if (e->repeats & (1 << c))
            load += e->attack_cmd[c] == FX_R ? 41 : 20;
        else if (e->cut_mask & (1 << c))
            load += c < WAV ? 14 : 12;
        else if (v->kill > 0 || v->retrig)
            load += 2;
    }
    if (playing < 2 && !tune)
        return; // single-lane C already scheduled in effects()
    int base = playing * 2 + e->origin + load + rows + (rows > 1) + e->apu_delay;
    if (e->origin && playing < 4)
        base--;
    for (int ch = PU1; ch <= WAV; ch++) {
        NbLane *v = e->v + ch;
        int fresh = tune & (1 << ch);
        if (!v->running || !(fresh || v->tone.reload_wait))
            continue;
        int wait = base;
        if (ch == PU2) {
            const NbLane *p = e->v + PU1;
            wait += p->running ? 5 : e->first_mask && !(e->first_mask & 4) ? 3 : 0;
            if (p->arp && p->active && !(mask & 1))
                wait += 8;
        }
        if (fresh)
            wait += ch == WAV ? -10 - 6 * (mask & 1) : ch == PU1 ? -5 : (mask & 1) ? 2 : 5;
        if (wait - e->origin >= 84)
            wait += model == TIMER_DMG ? 13 : 5;
        if (!fresh)
            wait += e->env_delay + (v->detune ? 3 : 0) - (v->arp_step != 2);
        if (fresh && playing < 2)
            wait = 32 + command_time(e->attack_cmd[ch], ch);
        // P and V take over on the fast interrupt. Its period is the
        // same on both models even with the CGB CPU at double speed.
        if (fresh && (v->bend_rate || v->vib_state))
            wait = (model == TIMER_DMG ? 104 : 227) + e->origin - (ch == WAV ? 5 : 0);
        if (!fresh && e->fast >= NB_RATE * 11704u) {
            // C writes NR13/18 then NR14/19, 44 CPU clocks apart.
            // Center the integer estimate within its sample. Preserve
            // the IRQ fraction, also for an odd number of CGB cycles.
            uint32_t offset = (uint32_t)nb_max(1, wait) * NB_PULSE_HZ + 11u * NB_RATE;
            if (model == TIMER_CGB)
                offset >>= 1;
            offset += pulse_fraction(e) + NB_PULSE_HZ / 2;
            wait = (int)(offset / NB_PULSE_HZ) + 1;
            v->tone.reload_part = offset % NB_PULSE_HZ + 1;
        } else if (model == TIMER_CGB)
            wait = (wait + 1) / 2;
        if (fresh)
            wait -= v->prior.wait;
        v->tone.reload_wait = nb_max(1, wait);
    }
}
// Time of the trigger on NR44 relative to the tick. Each bit of the
// index represents an earlier strike in the WAV, PU1, PU2 write order.
// The first tick starts the playback clock at its first audible write.
// Later ticks run on the interrupt grid even when that voice is silent.
static int noise_write(NbEngine *e, int mask, int extra, int commands) {
    static const int8_t first[8] = {0, 21, 22, 47, 25, 48, 50, 74};
    static const int8_t later[8] = {-3, 20, 20, 43, 31, 55, 54, 77};
    int prior = mask & 7;
    int grid = e->sync == CLOCK_INT;
    if (grid && e->ticks > 1) {
        int at = later[prior] + extra + commands + e->apu_delay + e->env_delay;
        return nb_max(0, at + e->origin);
    }
    if (grid && !prior)
        return 0;
    int at = first[prior] + extra;
    if (grid && prior != 7 && lane_count(e) == 4)
        at += (prior & 4) ? (prior & 1 ? 4 : 5) : (prior == 1 ? 3 : 0);
    return at;
}
// A long group of writes can be interrupted in the middle. On DMG
// one in six fast-clock positions shares VBlank. After that delay
// the next audio interrupt may also arrive, including pitch updates.
// Work in normal-speed sample units until the final CGB conversion.
static int interrupt_cost(const NbEngine *e, int model, int at, int ch) {
    int cost = model == TIMER_DMG && e->video_slot == 3 && at >= 31 ? 11 : 0;
    if (at + cost < (e->ticks == 1 ? 82 : 84))
        return cost;
    if (model == TIMER_CGB)
        return 5;
    cost += 12;
    for (int i = 0; i < ch && i < WAV; i++) {
        int cmd = e->attack_cmd[i];
        if (cmd == FX_V || cmd == FX_P)
            cost += cmd == FX_V ? 11 : 8;
    }
    return cost;
}

#include "writes.h"
static void schedule_strikes(NbEngine *e, int model) {
    int mask = e->attacks & ~e->repeats;
    // LSDj updates envelopes earlier in the fast interrupt than the
    // sequencer. Anchor this clock to the first active lane. A fresh
    // attack must keep its starting level until the next interrupt.
    if (e->ticks == 1 && model && e->sync == CLOCK_INT) {
        e->first_mask = mask;
        // The frame sequencer runs continuously. The alignment above
        // uses the first NR14 write. A lone NR24 arrives about one
        // sample later. A lone NR44 leads by three (one on Color).
        // These shifts stay within the starting 256 Hz interval.
        if (mask == (1u << PU2))
            e->hw += 256;
        else if (mask == (1u << NOI))
            e->hw -= model == TIMER_CGB ? 256u : 768u;
        int first = mask & 4 ? WAV : mask & 1 ? PU1 : mask & 2 ? PU2 : NOI;
        e->first_lead = first == WAV ? 0 : lead_clocks(e, first);
        int lead = first == WAV ? 31 : first == NOI ? 18 : 21;
        if (first != WAV && e->attack_cmd[first] == FX_E)
            lead += first == NOI ? 2 : 3;
        if (model == TIMER_CGB)
            lead = (lead + 1) / 2;
        e->env_advance = lead * 4194304u;
        e->origin = (first == WAV   ? 0
                     : first == PU1 ? 7
                                    : 3) -
                    ((first != WAV && e->attack_cmd[first] == FX_E) ? 3 : 0);
    }
    if (!model)
        return;
    if (!e->attacks) {
        schedule_pitch(e, mask, model);
        return;
    }
    // One initial connection per DAC. A stopped DMG mixer holds its
    // previous charge, approximated as the bias of its first voice.
    // Live and EXACT start with a precharged mixer for quiet key attacks.
    if (e->sync == CLOCK_INT) {
        static const uint8_t order[] = {WAV, PU1, PU2, NOI};
        for (int i = 0; i < 4; i++) {
            int ch = order[i], bit = 1 << ch;
            NbLane *v = e->v + ch;
            if (!(mask & bit) || (e->powered & bit) || !v->active || v->live_key >= 0)
                continue;
            // WAV already includes its positive offset in the sample stream.
            // Compensate only at the first DMG attack. On Color the DAC
            // connects before the delayed digital signal arrives.
            if (model == TIMER_CGB && (ch != WAV || v->type == WAVE))
                v->dac.bias = 1;
            else if (model == TIMER_DMG && (ch == WAV ? !e->powered && v->type == WAVE : e->powered))
                v->dac.bias = 33;
            e->powered |= bit;
        }
    }
    int wave = (mask >> WAV) & 1, a = mask & 1, b = (mask >> PU2) & 1;
    int w = wave * command_time(e->attack_cmd[WAV], WAV);
    int left = a * command_time(e->attack_cmd[PU1], PU1);
    int right = b * command_time(e->attack_cmd[PU2], PU2);
    if (a && e->attack_cmd[PU1] == FX_E)
        left += e->v[PU1].voice.length ? 1 : -2;
    if (b && e->attack_cmd[PU2] == FX_E)
        right += e->v[PU2].voice.length ? 1 : -2;
    int running = e->sync == CLOCK_INT && e->ticks > 1;
    int wav_cmd = !wave && running ? solo_command(e->attack_cmd[WAV], WAV) : 0;
    int pu1_cmd = !a && running ? solo_command(e->attack_cmd[PU1], PU1) : 0;
    int pu2_cmd = !b && running ? solo_command(e->attack_cmd[PU2], PU2) : 0;
    for (int ch = 0; ch < 4; ch++) {
        if (ch == WAV || !(e->attacks & (1 << ch)))
            continue;
        NbLane *v = e->v + ch;
        if (!v->active && !v->tone.env_strobe)
            continue;
        int held = ch == PU1 && e->attack_cmd[PU1] == FX_S && !v->tone.env_strobe;
        int delay = 0;
        int lead = e->attack_cmd[ch] == FX_E ? 3 : 0;
        if (e->repeats & (1 << ch)) {
            // Standalone R is applied after the current row's strikes.
            // Later automatic repeats run on an earlier interrupt path.
            if (e->attack_cmd[ch] == FX_R) {
                int noise = (mask >> NOI) & 1;
                delay =
                    (e->first_mask & 4 ? 14 : 24) + wave * 34 + (a + b) * 24 + w + left + right + noise * 21;
                if (noise && e->attack_cmd[NOI] == FX_E)
                    delay += e->v[NOI].voice.length ? 25 : 10;
            } else
                delay = e->first_mask & 4 ? 2 : 4;
        } else if (ch == NOI)
            delay = noise_write(e, mask, w + left + right + lead, wav_cmd + pu1_cmd + pu2_cmd);
        else if (running && lane_count(e) > 1) {
            // Pulses can arrive before the initial WAV time if a later
            // row has no WAV. PU2 also waits for a simultaneous PU1.
            delay = e->origin + e->apu_delay + e->env_delay + lead + w + wave * 34 + wav_cmd;
            delay += ch == PU1 ? -6 : -2 + a * 22 + left + pu1_cmd;
        } else if (ch == PU1 && wave)
            delay = 27 + w + lead;
        else if (ch == PU2 && (wave || a))
            delay = wave * (a ? 27 : 29) + a * 25 + w + left + lead;
        if (held)
            delay -= 7;
        if (e->sync == CLOCK_INT && !(e->repeats & (1u << ch))) {
            int at = delay - e->origin;
            int cost = interrupt_cost(e, model, at, ch);
            int span = v->tone.env_strobe;
            if (span) {
                if (model == TIMER_CGB)
                    span *= 2;
                int extra = interrupt_cost(e, model, at + span, ch) - cost;
                v->tone.env_strobe += model == TIMER_CGB ? (extra + 1) / 2 : extra;
            }
            delay += cost;
        }
        if (model == TIMER_CGB)
            delay = (delay + (delay < 0 ? -1 : 1)) / 2;
        int pulse_time = 0;
        int paced = e->sync == CLOCK_INT && lane_count(e) > 1 && !held && !(e->repeats & (1u << ch));
        int multi = paced && ch < WAV && !v->resync && !v->tone.sweep_write && !v->tone.sweep_period &&
                    !v->tone.env_strobe && v->tone.divisor > 0 && !(v->detune && v->arp);
        if (multi || (paced && (ch == NOI || v->tone.env_strobe))) {
            pulse_time = pulse_spacing(e, ch, mask, model, 0);
            delay = pulse_time >= 0 ? (pulse_time + 524288) >> 20 : -((-pulse_time + 524288) >> 20);
            if (ch == NOI || !multi)
                delay = nb_max(0, delay);
            int second = 0;
            if (v->tone.env_strobe && !v->tone.sweep_write) {
                int clocks = nb_trigger_gap(ch, 0, 0);
                second = pulse_spacing(e, ch, mask, model, clocks);
                v->tone.env_strobe = nb_max(2, 1 + ((second + 524288) >> 20) - delay);
            }
            if (ch == NOI)
                nb_noise_start(v, 2 * pulse_time, delay, 2 * second, 2 * (int)pulse_fraction(e));
        }
#ifdef NB_TRACE_TIMING
        extern void nb_time_write(const NbEngine *, int, int);
        nb_time_write(e, ch, delay);
#endif
        // A C arpeggio can leave a pulse running across dozens of
        // pitch writes. Its initial fractional timer matters at each
        // subsequent reload, including when the attack was early.
        int chord = ch < WAV && running && v->arp;
        uint32_t fraction = chord ? pulse_fraction(e) : 0;
        int div = chord && v->detune && v->tone.reload_old ? v->tone.reload_old : v->tone.divisor;
        if (multi) {
            int initial = v->detune && v->tone.reload_old ? v->tone.reload_old : div;
            nb_pulse_start(v, pulse_time, delay, initial);
            if (delay < 0)
                continue;
        } else if (delay < 0) {
            uint32_t elapsed = (uint32_t)(-delay) * NB_PULSE_HZ - fraction;
            uint32_t before = elapsed;
            if (held && lane_count(e) == 1) {
                // Relative to a lone PU1 note, a held S lands roughly
                // 154.5 pulse ticks early on DMG, 74.5 on Color. Only
                // the latter has a full frame of initial renderer phase.
                uint32_t lead_time =
                    model == TIMER_DMG ? 309u * (NB_RATE / 2) : 149u * (NB_RATE / 2) - NB_PULSE_HZ;
                before = lead_time - pulse_fraction(e);
                int cold = !v->prior.velocity || v->prior.tone.muted_osc || v->prior.negate;
                elapsed = before - (cold ? 2u : 1u) * NB_RATE;
                // Clearing sweep negate stops a Color duty counter
                // at NR10, 100 normal-speed clocks ahead of NR14.
                if (model == TIMER_CGB && v->prior.negate)
                    before += 25u * NB_RATE;
            }
            advance_pulse(v, before, elapsed, div);
            continue;
        }
        if (ch < WAV && v->resync && e->env_advance && div > 0) {
            // First pulse expiry takes two extra counts at 1 MHz.
            // Color's first pulse is displaced by half a count in
            // the isolated start. R8x preserves that sub-sample phase.
            v->tone.timer_left =
                (div + 2) * NB_RATE + NB_PULSE_HZ + (model == TIMER_CGB && ch == PU1 ? NB_RATE / 2 : 0);
        }
        if (ch == PU1 && (v->tone.sweep_write || v->tone.sweep_period) && div > 0) {
            v->tone.timer_left = (div + 2) * NB_RATE + (model == TIMER_CGB ? NB_PULSE_HZ + NB_RATE / 2 : 0);
            // LSDj confirms the pitch after a note, even if the chip
            // has already taken the first sweep step. At 60-63 BPM
            // a DMG can reach that step within the first 27 samples.
            if (!e->attack_cmd[ch] && v->tone.sweep_period == 1)
                v->tone.sweep_confirm = model == TIMER_DMG ? 28 : 15;
        }
        if (!multi && chord && div > 0)
            v->tone.timer_left = (uint32_t)div * NB_RATE + fraction;
        if (!delay)
            continue;
        v->prior.wait = delay;
        if (v->voice.length && !v->prior.tone.length_enabled) {
            uint32_t at = e->hw + (uint32_t)v->prior.wait * 256;
            if (at >= NB_RATE)
                at -= NB_RATE;
            int n = v->voice.length;
            v->tone.length = at < NB_RATE / 2 ? (n == 1 ? 63 : n - 1) : n;
        }
    }
    schedule_pitch(e, mask, model);
}
void nb_tick(NbEngine *e, const NbProject *p) {
    e->attacks = e->repeats = 0;
    // A running bend or vibrato issues a timer write before the sequencer.
    // Read its state before this row can replace the instrument.
    e->apu_delay = e->vibrato_writes = e->cut_mask = e->env_delay = 0;
    if (e->sync == CLOCK_INT && p->timing && e->playing)
        for (int c = 0; c < 4; c++) {
            const NbLane *v = e->v + c;
            // A cut that expires on a new note shares its trigger.
            // The pitch pass also waits for changed envelope levels.
            if (v->kill == 1)
                e->cut_mask |= 1 << c;
            if (e->env_updates & (1 << c))
                e->env_delay += 3;
            if (c < WAV && (v->active || v->tone.muted_osc || (v->running && v->tone.length_enabled))) {
                e->apu_delay += v->vib_state ? 13 : v->bend_rate ? 10 : 0;
                e->vibrato_writes += !!v->vib_state;
            }
        }
    for (int ch = 0; ch < 4; ch++)
        e->attack_cmd[ch] = 0;
    if (e->playing) {
        if (e->sync == CLOCK_OUT)
            nb_out(0xf8, 0, 0);
        e->beat = beat_number(e->ticks);
        e->ticks++;
    }
    int any = 0, boundary = 0;
    e->v[WAV].tone.ram_cost = e->v[WAV].tone.ram_column = 0;
    for (int ch = 0; ch < 4; ch++) {
        NbLane *v = e->v + ch;
        effects(e, p, ch);
        if (v->active && v->retrig)
            v->retrig_t--;
        if (e->playing && v->running) {
            if (v->need_row || ++v->tick >= v->duration) {
                if (!v->need_row && ++v->row >= 16) {
                    boundary = 1;
                    if (!next_phrase(e, p, ch)) {
                        v->running = 0;
                        kill(v, ch);
                        continue;
                    }
                }
                row_start(e, p, ch);
                e->rev++;
            }
            if (v->running)
                any = 1;
        }
        table_step(e, p, ch);
        if (v->voice.pitch == TICK && v->slide_wait) {
            v->slide_wait = 0;
            if (v->slide_rate && v->active) {
                slide_step(v);
                nb_tone_pitch(v, ch);
            }
        }
        // A fresh note or R command on this row takes priority over a
        // coincident repeat from a previous row.
        if (v->active && v->retrig && v->retrig_t <= 0) {
            v->retrig_t = v->retrig;
            retrigger(e, p, ch, v->gate);
        }
        if (v->resync && e->playing && resync_end(e, p, ch))
            v->resync = 0;
        // A Wxx on this tick has priority over the old frame timer.
        if (ch == WAV && v->active && v->type == WAVE)
            nb_tone_frame(v, p, e->fast, ch);
    }
    if (e->playing && e->mode == MODE_LIVE && (boundary || !any)) {
        for (int ch = 0; ch < 4; ch++) {
            NbLane *v = e->v + ch;
            if (!v->running && v->queued != -1 && launch(v, p, ch)) {
                row_start(e, p, ch);
                table_step(e, p, ch);
                any |= v->running;
            }
        }
    }
    if (e->playing && !any)
        nb_stop(e);
    if (e->playing) {
        schedule_strikes(e, p->timing);
        NbTone *wave = &e->v[WAV].tone;
        if (e->video_slot == 3 && p->timing == TIMER_DMG && wave->ram_column && wave->ram_cost <= 1698)
            e->video_busy = 7;
    }
}
void nb_pulse(NbEngine *e, const NbProject *p) {
    (void)p;
    nb_pulse_at(e, e->frames);
}
void nb_pulse_at(NbEngine *e, uint32_t frame) {
    uint32_t elapsed = frame - e->last_clock;
    e->last_clock = frame;
    if (elapsed >= 320 && elapsed <= 3000) {
        uint32_t bpm = NB_RATE * 60u / (elapsed * 24);
        e->bpm = nb_limit((e->bpm * 3 + (int)bpm + 2) / 4, 40, 295);
    }
    e->ext_idle = 0;
    if (e->playing && e->ext_pulses < 24) {
        e->pulse_frame[(e->pulse_read + e->ext_pulses) % 24] = frame;
        e->ext_pulses++;
    }
}
static int32_t clip(float value) {
    if (value > 8388607.0f)
        return 8388607;
    if (value < -8388608.0f)
        return -8388608;
    return (int32_t)value;
}
// CGB-E freezes the duty counter after gate expiry. Finish timer
// steps through the sweep write and the subsequent overflow test.
// A length expiry closes the gate immediately.
static void freeze_duty(NbLane *v, int old, uint32_t boundary, int length) {
    NbTone *t = &v->tone;
    uint32_t left = t->timer_left, step = t->phase >> 21;
    if (old <= 0 || t->divisor <= 0 || !left)
        return;
    if (left <= boundary) {
        uint32_t period = old * NB_RATE;
        unsigned n = 1 + (boundary - left) / period;
        step += n;
        left += n * period;
    }
    left -= boundary;
    if (length != 1) {
        uint32_t gate = (1 + ((~v->voice.sweep) & 7)) * NB_RATE;
        if (left <= gate) {
            uint32_t period = t->divisor * NB_RATE;
            unsigned n = 1 + (gate - left) / period;
            step += n;
            left += period * n;
        }
        left -= gate;
    }
    t->timer_left = left;
    if ((step & 7) != (t->phase >> 21)) {
        t->phase = (step & 7) << 21;
        t->pulse_latch = nb_duty(v->voice.duty, step);
    }
}

static void frame_edge(NbLane *v, int ch, int sweep, uint32_t at) {
    NbTone *t = &v->tone;
    int prev = t->divisor, length = t->length, sounded = v->active;
    nb_tone_hw(v, ch, sweep);
    if (ch > PU2)
        return;
    if (sounded && !v->active && t->profile == TIMER_CGB)
        freeze_duty(v, prev, at, length);
    else if (ch == PU1 && prev > 0 && prev != t->divisor && !t->reload_wait && t->timer_left &&
             t->timer_left <= at) {
        // This sample contains an oscillator edge before the sweep
        // write. It still reloads from the old frequency register.
        t->sweep_at = at >> 12;
        t->sweep_old = prev;
    }
}
void nb_render(NbEngine *e, const NbProject *p, int32_t *lr, uint32_t n, uint32_t master) {
    nb_render_stems(e, p, lr, n, master, 0);
}
// Output coupling is independent of CPU timing. Compare the shape of
// these high-pass responses against the plotted low-pulse measurements
// in tests/reference/analog.py. The second stage is bypassed on DMG.
// Discharge its state on a return to DMG to avoid a discontinuity.
static inline float stereo_out(NbEngine *e, int side, float input, float pole, float second) {
    e->dc[side] += (input - e->dc[side]) * pole;
    float ac = input - e->dc[side];
    if (second)
        e->amp_dc[side] += (ac - e->amp_dc[side]) * second;
    else
        e->amp_dc[side] *= 0.992f;
    return ac - e->amp_dc[side];
}
// Split out the mono DACs before panning. Each has independent AC coupling.
// PRE ignores performance mutes, pan and level. POST follows level, silence
// and mutes. Neither takes the stereo master or USB return into the stems.
void nb_render_stems(NbEngine *e, const NbProject *p, int32_t *lr, uint32_t n, uint32_t master,
                     int16_t *stems) {
    float gain = (float)master / 4096.0f;
    // 1 - exp(-2*pi*f/44100), for 28 Hz, 35/75 Hz and 85/145 Hz.
    float pole = 0.003987f, second = 0;
    if (p->amp == AMP_POCKET) {
        pole = 0.004974242f;
        second = 0.0106288f;
    } else if (p->amp == AMP_COLOR) {
        pole = 0.012037412f;
        second = 0.020447064f;
    }
    float trim = (float)(1 << e->stem_trim) * (0.305f / 32.0f);
    int mask = 0;
    for (int c = 0; c < 4; c++) {
        if (audible(e, c))
            mask |= 1 << c;
        else
            midi_off(e->v + c, c);
        e->peak[c] = e->peak[c] * 15 / 16;
    }
    for (uint32_t i = 0; i < n; i++) {
        e->frames++;
        if (e->playing)
            e->elapsed++;
        int fast = (e->fast += 4194304u) >= NB_RATE * 11704u;
        if (e->playing && e->sync >= CLOCK_USB) {
            if (e->ext_pulses > 0 && (int32_t)(e->frames - 1 - e->pulse_frame[e->pulse_read]) >= 0) {
                e->pulse_read = (e->pulse_read + 1) % 24;
                e->ext_pulses--;
                nb_tick(e, p);
            }
            if (++e->ext_idle > NB_RATE * 2)
                nb_stop(e);
        } else {
            // LSDj schedules in units of 1/2048 of a fast interrupt. A T
            // command changes the interval *after* the one just scheduled.
            // round(4194304/11704 * 60/24 * 2048 / bpm) without float.
            int grid = p->timing && e->sync == CLOCK_INT &&
                       (e->playing || (e->grid_wait && e->v[WAV].active && e->v[WAV].type == WAVE));
            if (!grid)
                e->grid_wait = 0;
            else if (fast) {
                if (++e->video_slot >= 6)
                    e->video_slot = 0;
                if (e->video_busy)
                    --e->video_busy;
            }
            int due = e->grid_wait ? fast && (e->grid_wait -= 2048) <= 0 : e->phase >= THRESHOLD;
            if (due) {
                if (grid) {
                    int period = tick_period(e->bpm);
                    // The saved tempo already contributed one fractional
                    // period before the first audible tick. The nth tick is
                    // floor((n+1)*period/2048) - floor(period/2048) IRQs in.
                    // A T command changes future periods without rephasing.
                    if (e->playing && !e->ticks) {
                        e->grid_wait = (period & 2047) - 2047;
                        e->video_slot = (period >> 11) % 6;
                    }
                    e->grid_wait += period;
                    e->phase = 0;
                } else
                    e->phase -= THRESHOLD;
                nb_tick(e, p);
            }
            // Preserve the fractional clock when the panel switches to EXACT.
            e->phase += 24u * e->bpm;
        }
        // Six updates per 70,224-clock Game Boy frame, about 358.365 Hz.
        // Test the leading edge of the envelope clock, including EXACT
        // and auditions where the offset is zero.
        if (e->fast + e->env_advance - NB_RATE * 11704u < 4194304u) {
            // The tracker keeps its software envelope after the chip's
            // length counter gates the DAC. A final volume write can
            // precede the next row even when the old note is silent.
            e->env_updates = 0;
            for (int c = 0; c < 4; c++) {
                NbLane *v = e->v + c;
                if (!v->active &&
                    !(c != WAV && v->running && e->env_advance && v->tone.length_enabled && v->tone.env_rate))
                    continue;
                // A pending note cannot consume an earlier envelope tick.
                if (e->env_advance && (v->prior.wait || v->tone.env_strobe))
                    continue;
                int before = v->tone.level;
                nb_tone_env(v);
                if (before != v->tone.level)
                    e->env_updates |= 1 << c;
            }
        }
        // The hardware timer fires before the row is decoded. The tracker
        // writes retriggers first, then bends and vibrato. Retain the grid
        // for tempo, E and the kit DMA clock, with an earlier phase for
        // fast pulse and wave writes in the hardware clock profiles.
        if (e->env_advance) {
            uint32_t ahead = e->fast + MANUAL_AHEAD * 4194304u - NB_RATE * 11704u;
            if (ahead < 4194304u && e->grid_wait > 0 && e->grid_wait <= 2048)
                manual_preview(e, p, ahead);
            uint32_t after = e->fast + e->env_advance + SYNC_LOOKAHEAD * 4194304u - NB_RATE * 11704u;
            if (after < 4194304u) {
                for (int c = 0; c < 4; ++c)
                    resync_irq(e->v + c, c, after);
            }
        }
        if (e->env_advance && e->fast > NB_RATE * 11704u - 36u * 4194304u) {
            for (int c = 0; c <= WAV; ++c) {
                NbLane *v = e->v + c;
                if (!v->active || !early_pitch(e, v))
                    continue;
                int shift = v->resync ? -2 : v->vib_state ? 8 : 5;
                if (p->timing == TIMER_CGB)
                    shift = (shift + 1) / 2;
                uint32_t write = e->fast + e->env_advance - shift * 4194304u;
                if (write - NB_RATE * 11704u < 4194304u)
                    modulate(v, c, 1, 0);
            }
        }
        if (fast) {
            e->fast -= NB_RATE * 11704u;
            if (e->short_irq) {
                e->fast += 2924u * (2u * NB_RATE);
                e->short_irq = 0;
            }
            // NR34 strobe after the fast IRQ, relative to the NR32
            // word onset. Measured at 44.1 kHz on DMG-B and CGB-E.
            NbLane *voice = e->v + WAV;
            if (voice->active && voice->type == SPEECH && voice->tone.speech_ready) {
                NbTone *t = &voice->tone;
                // Changing sounds can push the first copy into the
                // shared VBlank slot. Sustained loops stay on the grid.
                int busy = p->timing == TIMER_DMG && e->video_slot == 3 && t->speech_ready >= SPEECH_CHANGE &&
                           e->playing && e->sync == CLOCK_INT;
                // If a short sound runs out exactly at a busy row, the
                // DMG can miss the handoff until the next music tick.
                // The shortest stop can also collide at startup. The
                // lane tick wraps every row, so it cannot measure how
                // long the word has been running.
                if (busy && (t->speech_ready == SPEECH_BRIEF ||
                             (t->speech_ready == SPEECH_BOUNDARY && voice->tick == 0))) {
                    t->speech_ready = SPEECH_WAIT;
                    t->speech_wait = t->speech_active = 0;
                } else {
                    // Row dispatch already occupies the shared slot.
                    int wait = 6 + 17 * (busy && voice->tick);
                    if (p->timing == TIMER_CGB)
                        wait = e->bpm >= 180 && e->bpm < 224 ? 58 : 65;
                    else if (p->timing == TIMER_DMG && e->bpm >= 224)
                        wait -= 4;
                    t->speech_wait = wait;
                    t->speech_ready = SPEECH_RUN;
                }
            }
            for (int c = 0; c < 4; c++) {
                NbLane *v = e->v + c;
                if (early_pitch(e, v))
                    continue;
                if (v->active)
                    modulate(v, c, 1, !e->env_advance || v->type == KIT);
            }
        }
        if ((e->hw += 256) >= NB_RATE) {
            e->hw -= NB_RATE;
            // Sweep and length use the same free-running divider. A note
            // reloads the sweep counter but cannot restart the divider.
            e->sweep_phase ^= 1;
            for (int c = 0; c < 4; c++)
                if ((e->v[c].active || e->v[c].tone.muted_osc) && !e->v[c].prior.wait)
                    frame_edge(e->v + c, c, !e->sweep_phase, (256u - e->hw) << 12);
        }
        int left = 0, right = 0;
        for (int c = 0; c < 4; c++) {
            NbLane *v = e->v + c;
            if (!v->active && !v->tone.env_strobe && v->midi_note >= 0)
                midi_off(v, c);
            if (!v->active && !v->tone.muted_osc && !v->tone.env_strobe && !stems)
                continue;
            int pan = (v->prior.wait ? v->prior.pan : v->voice.pan) & p->pan[c];
            int s = nb_sample(v, p, e->user, c);
            int hear = mask & (1 << c);
            // Apply the step at the input to each coupling capacitor.
            // This leaves cuts and releases at the usual digital zero.
            if (v->dac.bias && v->dac.cursor == v->dac.bias) {
                int bias = v->velocity * 225;
                if (c == WAV && v->dac.bias == 33)
                    bias = -bias;
                v->dac.bias = c == WAV && v->dac.bias == 1 ? 33 : 0;
                // A mono tap has no shared initial mixer charge.
                if (stems && (c != WAV || v->tone.profile == TIMER_CGB)) {
                    int level = e->stem_pre ? 15 : (pan && hear ? p->gain[c] : 0);
                    e->stem_dc[c] -= (float)(bias * level) * trim;
                }
                if (hear && (pan & 1))
                    e->dc[0] -= (float)(bias * p->gain[c] * (1 + e->master[0])) * 0.305f;
                if (hear && (pan & 2))
                    e->dc[1] -= (float)(bias * p->gain[c] * (1 + e->master[1])) * 0.305f;
            }
            if (stems) {
                int level = e->stem_pre ? 15 : (pan && hear ? p->gain[c] : 0);
                float mono = (float)(s * level) * trim;
                e->stem_dc[c] += (mono - e->stem_dc[c]) * 0.003987f;
                stems[4 * i + c] = (int16_t)nb_limit((int)(mono - e->stem_dc[c]), -32768, 32767);
            }
            if (!hear)
                continue;
            s *= p->gain[c];
            uint32_t level = (uint32_t)(s < 0 ? -s : s);
            if (level > e->peak[c])
                e->peak[c] = level;
            if (pan & 1)
                left += s;
            if (pan & 2)
                right += s;
        }
        // A gentle DC blocker models the output coupling capacitor. Leave peak room
        // for extreme pulse widths and a full-scale attack after a long DC offset.
        float l = (float)(left * (1 + e->master[0])) * 0.305f;
        float r = (float)(right * (1 + e->master[1])) * 0.305f;
        e->gain += (gain - e->gain) * 0.006f;
        lr[i * 2] = clip(stereo_out(e, 0, l, pole, second) * e->gain);
        lr[i * 2 + 1] = clip(stereo_out(e, 1, r, pole, second) * e->gain);
    }
}
