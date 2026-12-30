// SPDX-License-Identifier: MPL-2.0
// Manual F commands copy and restart wave RAM even though no note
// was struck. A held frame change is decoded ahead of the note path.
// Averaged over isolated 9.4.2 traces in 2,097,152 Hz wave clocks.
static int wave_band(const NbLane *v) {
    int key = nb_note_code(v->note, WAVE);
    return (key >= 37) + (key >= 49) + (key >= 61) + (key >= 73) + (key >= 86);
}
static int manual_offset(const NbLane *v, int color) {
    static const int16_t offset[2][6] = {{-322, -295, -284, -273, -263, -251},
                                         {-173, -160, -152, -146, -141, -135}};
    return offset[color][wave_band(v)];
}

static void manual_queue(NbTone *t, int frame, int wait) {
    t->ram_wait = t->ram_lag = t->ram_bias = 0;
    t->ram_count = 0;
    t->ram_pending = 1;
    t->ram_ready = frame;
    t->ram_clock = wait;
}

// The table interpreter runs after the phrase. Measure deadlines in
// wave clocks relative to the start of that row and translate to the
// engine's Q16 samples only at the end of the calculation.
static int table_deadline(const NbEngine *e, int extra, uint32_t after) {
    const NbLane *v = e->v + WAV;
    int color = v->tone.profile == TIMER_CGB;
    if (e->ticks <= 1) {
        // At startup the table follows the first instrument copy.
        // On DMG that longer path can cross a display update. The
        // short first Color IRQ affects the second column only.
        int offset = (2980 + extra) >> color;
        if (!color && e->video_slot == 3)
            offset += e->bpm < 100 ? (extra > 206 ? 1052 : 512) : (extra > 206 ? 1544 : 876);
        else if (color && extra > 206 && e->bpm >= 180 && e->bpm < 224)
            offset += 354;
        return offset * NB_RATE / 32;
    }
    int cost = v->tone.ram_cost ? v->tone.ram_cost : 1698;
    int clocks = manual_offset(v, color) + ((cost + extra) >> color);
    // A table-only DMG transfer during display service can also
    // delay another in the next video frame, especially a double copy.
    if (!color && e->video_busy && cost == 1698)
        clocks += extra >= 206 ? 240 : 64;
    // The video service mostly affects long DMG rows, one in six
    // interrupts. The shorter Color transfers usually finish first.
    // If the write overlaps the next audio update, it can arrive
    // near the end of the interrupt instead.
    if (!color && e->video_slot == 3 && clocks >= 1800) {
        if (e->bpm < 85)
            clocks += clocks < 3200 ? 520 : 1050;
        else
            clocks = clocks < 3200 ? clocks + 912 : clocks >= 4130 ? 5760 : clocks + 1520;
    } else if (clocks >= (color ? 2080 : 4160))
        clocks += color ? 100 : 600;
    else if (color)
        clocks += e->bpm >= 180 && e->bpm < 224 ? -12 : 12;
    return 65536 - (int)(after >> 6) + clocks * NB_RATE / 32;
}

static void manual_table(NbEngine *e, const NbProject *p, int value, int column) {
    if (!value)
        return;
    NbLane *v = e->v + WAV;
    NbTone *t = &v->tone;
    int frame = v->voice.frame = (uint8_t)(v->voice.frame + value);
    t->frame = frame;
    uint32_t after = e->fast - 11704u * NB_RATE;
    if (!e->playing || !p->timing || e->sync != CLOCK_INT || v->live_key >= 0 ||
        (e->ticks > 1 && after >= 4194304u)) {
        nb_wave_load(t, frame, nb_wave_latched(t, p));
        return;
    }
    int wait;
    if (t->ram_column && t->ram_pending) {
        // Both commands are decoded before either is heard. Budget
        // 206 clocks for the extra column, 876 for another transfer.
        int first = table_deadline(e, 206, after);
        if (t->ram_count)
            t->ram_delta[0] = first - t->ram_clock;
        else
            t->ram_clock = first;
        wait = table_deadline(e, 206 + 876, after) - first;
    } else {
        wait = table_deadline(e, column == 2 ? 16 : 0, after);
        if (t->ram_pending)
            wait -= t->ram_clock;
    }
    t->ram_column = 1;
    if (!t->ram_pending)
        manual_queue(t, frame, wait);
    else if (t->ram_count < 2) {
        t->ram_next[t->ram_count] = frame;
        t->ram_delta[t->ram_count++] = nb_max(65536, wait);
    }
}

#define MANUAL_AHEAD 16
static void manual_preview(NbEngine *e, const NbProject *p, uint32_t after) {
    NbLane *v = e->v + WAV;
    if (!e->playing || e->sync != CLOCK_INT || !p->timing || !v->running || v->need_row || !v->active ||
        v->live_key >= 0 || v->type != WAVE || v->voice.play != MANUAL || v->tick + 1 < v->duration ||
        v->kill == 1 || v->delay || v->retrig_t == 1)
        return;
    ResyncCursor at = {v->song, v->chain, v->link, v->phrase, v->queued};
    int row = v->row + 1;
    if (row == 16) {
        if (resync_follow(&at, e, p, WAV) == NB_NONE)
            return;
        row = 0;
    }
    if ((unsigned)at.phrase >= NB_PHRASES || (unsigned)row >= 16)
        return;
    NbCell r = p->phrase[at.phrase][row];
    if (r.note || r.fx != FX_F || !r.arg)
        return;
    int base = r.ins < NB_INST ? p->inst[r.ins].frame : v->voice.frame;
    int wait = (MANUAL_AHEAD + 1) * 65536 - (int)(after >> 6);
    wait += manual_offset(v, p->timing == TIMER_CGB) * NB_RATE / 32;
    v->tone.ram_early = 1;
    manual_queue(&v->tone, (base + r.arg) & 255, wait);
}

// The sequencer's frame cursor and the bytes already playing are
// independent. An instrument alone changes the next F origin. F00
// leaves the waveform and oscillator phase intact.
static void manual_row(NbEngine *e, const NbProject *p, NbCell r) {
    NbLane *v = e->v + WAV;
    NbTone *t = &v->tone;
    // Approximate duration of the phrase work preceding a table F.
    int fresh = (e->attacks & (1 << WAV)) != 0;
    int shift = r.fx == FX_F && r.arg;
    t->ram_cost = fresh ? (shift ? 3374 : 3324)
                        : 1698 + (r.note ? 510 : 0) +
                              (shift          ? 856
                               : r.fx == FX_F ? 198
                                              : 0);
    if (!r.note && r.ins < NB_INST)
        v->voice.frame = p->inst[r.ins].frame;
    // During a new table attack even an unshifted frame is
    // transferred separately from the first command column.
    if (shift || (fresh && r.note && v->table < NB_TABLES && (!r.fx || r.fx == FX_F))) {
        int frame = v->voice.frame = (uint8_t)(v->voice.frame + (shift ? r.arg : 0));
        t->frame = frame;
        uint32_t after = e->fast - NB_RATE * 11704u;
        if (!r.note && t->ram_early && t->ram_frame == frame) {
            t->ram_early = 0;
            return;
        }
        if (r.note && e->ticks > 1 && e->env_advance && after < 4194304u && e->sync == CLOCK_INT &&
            p->timing && v->live_key < 0) {
            int color = p->timing == TIMER_CGB;
            int clocks = manual_offset(v, color) + ((fresh ? (shift ? 394 : 344) : 510) >> color);
            int wait = 65536 - (int)(after >> 6) + clocks * NB_RATE / 32;
            manual_queue(t, frame, wait);
            if (fresh)
                t->ram_pending = 2;
        } else
            nb_wave_load(t, frame, nb_wave_latched(t, p));
    } else if (t->ram_early && t->ram_frame != t->frame) {
        // An edit or live cue in the short prefetch interval won.
        nb_wave_load(t, t->frame, nb_wave_latched(t, p));
    }
    t->ram_early = 0;
}
