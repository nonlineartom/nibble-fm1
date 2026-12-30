// SPDX-License-Identifier: MPL-2.0
// The knob matrix is also used to generate the labels on the display.
enum {
    PAR_NONE,
    PAR_TYPE,
    PAR_DUTY,
    PAR_LENGTH,
    PAR_OUTPUT,
    PAR_ENV1,
    PAR_ENV2,
    PAR_ENV3,
    PAR_SWEEP,
    PAR_PITCH,
    PAR_VIB,
    PAR_RATE,
    PAR_FINE,
    PAR_TABLE,
    PAR_CLOCK,
    PAR_TRANS,
    PAR_PU2,
    PAR_VOLUME,
    PAR_PLAY,
    PAR_FRAME,
    PAR_SPEED,
    PAR_FRAMES,
    PAR_LOOP,
    PAR_KIT1,
    PAR_KIT2,
    PAR_CLIP,
    PAR_HALF,
    PAR_START1,
    PAR_SIZE1,
    PAR_START2,
    PAR_SIZE2,
    PAR_LOOP1,
    PAR_LOOP2,
    PAR_SAFE,
    PAR_CHAR,
    PAR_NAME,
    PAR_WORD,
    PAR_TEMPO,
    PAR_GROOVE,
    PAR_STEP,
    PAR_SYNC,
    PAR_KEYS,
    PAR_SEND,
    PAR_TOUCH,
    PAR_VEL,
    PAR_DEEP,
    PAR_BRIGHT,
    PAR_THEME,
    PAR_FOLLOW,
    PAR_LISTEN,
    PAR_TUNE,
    PAR_SIGNAL,
    PAR_FILTER,
    PAR_DIST,
    PAR_PHASE,
    PAR_GAIN0,
    PAR_CUT0,
    PAR_Q0,
    PAR_BIAS0,
    PAR_GAIN1,
    PAR_CUT1,
    PAR_Q1,
    PAR_BIAS1,
    PAR_LIMIT0,
    PAR_PH0,
    PAR_LIMIT1,
    PAR_PH1,
    PAR_PANIC,
    PAR_LEVEL,
    PAR_MUTE,
    PAR_SOLO,
    PAR_SLOT,
    PAR_ACTION,
    PAR_TIMING,
    PAR_USB_MODE,
    PAR_STEMS,
    PAR_TRIM,
    PAR_RETURN,
    PAR_COUNT
};
static const char *const nb_param_name[PAR_COUNT] = {
    "-",     "TYPE",    "DUTY",    "LENGTH", "OUTPUT",  "ENV 1", "ENV 2", "ENV 3",   "SWEEP",  "PITCH",
    "VIB",   "RATE",    "FINE",    "TABLE",  "CLOCK",   "TRANS", "PU2 +", "VOLUME",  "PLAY",   "WAVE",
    "SPEED", "LAST",    "LOOP AT", "KIT A",  "KIT B",   "CLIP",  "HALF",  "A OFFS",  "A LEN",  "B OFFS",
    "B LEN", "LOOP A",  "LOOP B",  "PITCH",  "CHAR",    "NAME",  "WORD",  "TEMPO",   "GROOVE", "STRIDE",
    "SYNC",  "MIDI IN", "SEND",    "TOUCH",  "VEL",     "CLONE", "LCD",   "THEME",   "FOLLOW", "LISTEN",
    "TUNE",  "SIGNAL",  "FILTER",  "DIST",   "PHASE",   "VOL A", "CUT A", "Q A",     "BIAS A", "VOL B",
    "CUT B", "Q B",     "BIAS B",  "LIM A",  "PH A",    "LIM B", "PH B",  "PANIC",   "LEVEL",  "MUTE",
    "SOLO",  "SLOT",    "ACTION",  "TIMER",  "USB REC", "STEMS", "TRIM",  "USB PLAY"};
static const uint8_t nb_instr_matrix[4][5][4] = {{{PAR_TYPE, PAR_DUTY, PAR_LENGTH, PAR_OUTPUT},
                                                  {PAR_ENV1, PAR_ENV2, PAR_ENV3, PAR_SWEEP},
                                                  {PAR_PITCH, PAR_VIB, PAR_RATE, PAR_FINE},
                                                  {PAR_TABLE, PAR_CLOCK, PAR_TRANS, PAR_PU2},
                                                  {PAR_CHAR, PAR_NAME, 0, 0}},
                                                 {{PAR_TYPE, PAR_VOLUME, PAR_PLAY, PAR_OUTPUT},
                                                  {PAR_FRAME, PAR_SPEED, PAR_FRAMES, PAR_LOOP},
                                                  {PAR_PITCH, PAR_VIB, PAR_RATE, PAR_FINE},
                                                  {PAR_TABLE, PAR_CLOCK, PAR_TRANS, 0},
                                                  {PAR_CHAR, PAR_NAME, 0, 0}},
                                                 {{PAR_TYPE, PAR_VOLUME, PAR_CLIP, PAR_OUTPUT},
                                                  {PAR_KIT1, PAR_KIT2, PAR_HALF, PAR_FINE},
                                                  {PAR_START1, PAR_SIZE1, PAR_LOOP1, PAR_RATE},
                                                  {PAR_START2, PAR_SIZE2, PAR_LOOP2, PAR_PITCH},
                                                  {PAR_CHAR, PAR_NAME, PAR_TABLE, PAR_CLOCK}},
                                                 {{PAR_TYPE, PAR_SAFE, PAR_LENGTH, PAR_OUTPUT},
                                                  {PAR_ENV1, PAR_ENV2, PAR_ENV3, PAR_RATE},
                                                  {PAR_TRANS, PAR_VIB, PAR_TABLE, PAR_CLOCK},
                                                  {PAR_CHAR, PAR_NAME, 0, 0},
                                                  {0}}};
static const uint8_t nb_project_matrix[5][4] = {{PAR_TEMPO, PAR_TUNE, PAR_GROOVE, PAR_STEP},
                                                {PAR_SYNC, PAR_KEYS, PAR_SEND, PAR_PANIC},
                                                {PAR_VEL, PAR_TOUCH, PAR_LISTEN, PAR_DEEP},
                                                {PAR_THEME, PAR_BRIGHT, PAR_FOLLOW, PAR_TIMING},
                                                {PAR_USB_MODE, PAR_STEMS, PAR_TRIM, PAR_RETURN}};
static const uint8_t nb_synth_matrix[4][4] = {{PAR_SIGNAL, PAR_FILTER, PAR_DIST, PAR_PHASE},
                                              {PAR_GAIN0, PAR_CUT0, PAR_Q0, PAR_BIAS0},
                                              {PAR_GAIN1, PAR_CUT1, PAR_Q1, PAR_BIAS1},
                                              {PAR_LIMIT0, PAR_PH0, PAR_LIMIT1, PAR_PH1}};
static const uint8_t nb_files_matrix[4] = {PAR_SLOT, PAR_ACTION, PAR_CHAR, PAR_NAME};
static int nb_parameter(int page, int row, int knob) {
    if (page == PG_INST) {
        if (ed.ins == NB_SPEECH)
            return knob ? 0 : PAR_WORD;
        return nb_instr_matrix[nb_current_inst()->type][row][knob];
    }
    if (page == PG_PROJECT)
        return nb_project_matrix[row][knob];
    if (page == PG_SYNTH) {
        int id = nb_synth_matrix[row][knob];
        if (songdata.synth[ed.wave >> 4].signal == 3 &&
            (id == PAR_FILTER || id == PAR_CUT0 || id == PAR_CUT1 || id == PAR_Q0 || id == PAR_Q1))
            return 0;
        return id;
    }
    if (page == PG_FILES)
        return nb_files_matrix[knob];
    return 0;
}
static int nb_note_type(void) {
    return nb_type(&songdata, ed.channel, ed.brush[ed.channel]);
}
static int nb_row_count(int page) {
    if (page == PG_SONG || page == PG_LIVE)
        return 256;
    if (page == PG_WAVE)
        return 32;
    if (page == PG_INST)
        return ed.ins == 64 ? 1 : nb_current_inst()->type == NOISE ? 4 : 5;
    if (page == PG_PROJECT)
        return 5;
    if (page == PG_MIX || page == PG_FILES || page == PG_SYNTH)
        return 4;
    if (page == PG_CHECK)
        return CHECK_COUNT;
    if (page == PG_HELP)
        return 8;
    return 16;
}
static int nb_row(void) {
    if (ed.page == PG_SONG || ed.page == PG_LIVE)
        return ed.song;
    if (ed.page == PG_CHAIN)
        return ed.link;
    if (ed.page == PG_PHRASE)
        return ed.row;
    if (ed.page == PG_FILES)
        return ed.slot;
    return ed.pos[ed.page];
}
static void nb_unmark(void) {
    ed.range = ed.anchor = -1;
}
static void nb_select_row(int i) {
    ed.brush_selected = 0;
    i = nb_wrap(i, nb_row_count(ed.page));
    if (ed.page == PG_SONG || ed.page == PG_LIVE) {
        ed.song = i;
        ed.link = 0;
    } else if (ed.page == PG_CHAIN)
        ed.link = i;
    else if (ed.page == PG_PHRASE)
        ed.row = i;
    else if (ed.page == PG_FILES) {
        ed.slot = i;
        ed.confirm = 0;
    } else
        ed.pos[ed.page] = i;
    ed.need = 1;
    history.key = -1;
}
static void nb_brush(int index) {
    ed.ins = nb_limit(index, 0, ed.channel == WAV ? 64 : 63);
    ed.brush[ed.channel] = ed.ins;
    ed.which_char = 0;
    ed.pos[PG_INST] = nb_min(ed.pos[PG_INST], nb_row_count(PG_INST) - 1);
    ed.need = 1;
}
static void nb_channel(int ch) {
    ed.brush_selected = 0;
    ed.channel = nb_wrap(ch, 4);
    nb_brush(ed.brush[ed.channel]);
    nb_unmark();
    history.key = -1;
}
// Follow an explicit manual wave through straight phrase rows. If
// the result depends on a previous phrase, jump or table, do not let
// the FX shortcut open an uncertain destination for editing.
static int nb_frame_target(int *from) {
    int f = nb_chosen_phrase();
    if (ed.page != PG_PHRASE || ed.channel != WAV || ed.armed || f >= NB_PHRASES || ed.range >= 0)
        return -1;
    const NbCell *cells = songdata.phrase[f];
    if (cells[ed.row].fx != FX_F)
        return -1;
    int frame = -1, playing = -1;
    for (int i = 0; i <= ed.row; ++i) {
        NbCell r = cells[i];
        if (r.note == NB_CUT || r.ins == NB_SPEECH ||
            (r.ins < NB_INST && (songdata.inst[r.ins].type != WAVE || songdata.inst[r.ins].play != MANUAL ||
                                 songdata.inst[r.ins].table < NB_TABLES))) {
            frame = playing = -1;
            continue;
        }
        if (r.ins < NB_INST && (r.note || playing >= 0)) {
            frame = songdata.inst[r.ins].frame;
            if (r.note)
                playing = frame;
        }
        if (r.fx == FX_F && frame >= 0) {
            if (from)
                *from = r.arg ? frame : playing;
            if (r.arg)
                playing = frame = (frame + r.arg) & 255;
        } else if (r.fx != FX_NONE && r.fx != FX_E && r.fx != FX_O && r.fx != FX_G && r.fx != FX_T)
            frame = playing = -1;
    }
    return playing;
}
// W on either pulse sets an absolute width. The instrument shortcut
// needs a known origin within this phrase. A bare patch on a held W
// does not reload that pulse. Stop guessing at branches or a table.
static int nb_width_target(int *from, int *patch) {
    int f = nb_chosen_phrase();
    if (ed.page != PG_PHRASE || ed.channel >= WAV || ed.armed || f >= NB_PHRASES || ed.range >= 0)
        return -1;
    const NbCell *cells = songdata.phrase[f];
    if (cells[ed.row].fx != FX_W)
        return -1;
    int id = -1, duty = -1;
    for (int i = 0; i <= ed.row; i++) {
        NbCell r = cells[i];
        if (r.note == NB_CUT || r.ins == NB_SPEECH)
            duty = -1;
        else if (r.note && r.ins < NB_INST) {
            const NbInst *v = &songdata.inst[r.ins];
            id = r.ins;
            duty = v->type == PULSE && v->table >= NB_TABLES ? v->duty : -1;
        }
        if (r.fx == FX_W && duty >= 0) {
            if (from)
                *from = duty;
            if (patch)
                *patch = id;
            duty = r.arg & 3;
        }
        if (r.fx == FX_A || r.fx == FX_B || r.fx == FX_H || r.fx == FX_Z || r.fx == FX_D || r.fx == FX_K)
            duty = -1;
    }
    return duty;
}
static int nb_pulse_keys(void) {
    return ed.page == PG_INST && ed.pos[PG_INST] == 0 && ed.channel < WAV && !ed.armed && ed.ins < NB_INST &&
           nb_current_inst()->type == PULSE;
}
static int nb_wave_keys(void) {
    return ed.page == PG_INST && ed.pos[PG_INST] == 0 && ed.channel == WAV && !ed.armed && ed.ins < NB_INST &&
           nb_current_inst()->type == WAVE;
}
// Manual plays one four-bit frame. The other modes play a bank.
static int nb_wave_choice(const NbInst *v, int w) {
    return v->play == MANUAL ? (v->frame & 240) + w : w << 4;
}
static int nb_wave_index(const NbInst *v) {
    return v->play == MANUAL ? v->frame & 15 : v->frame >> 4;
}
static const char *const wave_mode[4] = {"MANUAL", "ONCE", "LOOP", "PINGPONG"};
static int nb_noise_keys(void) {
    return ed.page == PG_INST && ed.pos[PG_INST] == 0 && ed.channel == NOI && !ed.armed && ed.ins < NB_INST &&
           nb_current_inst()->type == NOISE;
}
// Each adjacent pair selects the same timer in long and short modes.
// Keep the final eight pairs playable by overlapping the preceding bank.
static int nb_pair_note(int w) {
    return 1 + ed.noise_base + (w >> 1) + (w & 1) * 60;
}
static const char *const width_name[4] = {"12.5%", "25%", "50%", "75%"};
// S works on the current PU1 setting. Resolve a straight run only.
// A table, jump, random edit or unknown earlier phrase can change
// the starting point. Never jump to an unverified patch for editing.
static int nb_sweep_target(int *from, int *patch) {
    int f = nb_chosen_phrase();
    if (ed.page != PG_PHRASE || ed.channel != PU1 || ed.armed || f >= NB_PHRASES || ed.range >= 0)
        return -1;
    const NbCell *cells = songdata.phrase[f];
    if (cells[ed.row].fx != FX_S)
        return -1;
    int value = -1, id = -1;
    for (int i = 0; i <= ed.row; ++i) {
        NbCell r = cells[i];
        if (r.note == NB_CUT || r.ins == NB_SPEECH ||
            (r.ins < NB_INST &&
             (songdata.inst[r.ins].type != PULSE || songdata.inst[r.ins].table < NB_TABLES))) {
            value = -1;
            continue;
        }
        if (r.ins < NB_INST) {
            if (r.note || (value >= 0 && r.fx == FX_S)) {
                id = r.ins;
                value = songdata.inst[id].sweep;
            } else
                value = -1;
        }
        if (r.fx == FX_S && value >= 0) {
            if (from)
                *from = value ^ 127;
            if (patch)
                *patch = id;
            value = nb_sweep_next(value, r.arg);
        } else if (r.fx == FX_A || r.fx == FX_B || r.fx == FX_H || r.fx == FX_Z || r.fx == FX_D)
            value = -1;
    }
    return value < 0 ? -1 : value ^ 127;
}
static void nb_page(int pg) {
    if (pg == PG_CHECK) {
        if (player.playing) {
            nb_notice("CHIP CHECK", "STOP SONG FIRST");
            return;
        }
        app_panic();
        nb_check_enter();
    }
    if (ed.page == PG_CHECK)
        nb_check_stop();
    if (pg != PG_WAVE)
        ed.source_bank = 0;
    ed.previous = ed.page;
    ed.page = pg;
    ed.wave_entry = 0;
    ed.knob = 0;
    ed.bank = 0;
    ed.confirm = 0;
    ed.toast_end = 0;
    ed.which_char = 0;
    history.key = -1;
    nb_unmark();
    if (pg == PG_INST || pg == PG_TABLE) {
        if (ed.previous == PG_PHRASE && !ed.brush_selected)
            nb_brush(nb_chosen_inst());
        if (pg == PG_TABLE) {
            int t = nb_current_inst()->table;
            int f = nb_chosen_phrase();
            if (ed.previous == PG_PHRASE && f < 255 && songdata.phrase[f][ed.row].fx == FX_A)
                t = songdata.phrase[f][ed.row].arg;
            if (t < 32)
                ed.table = t;
        }
    }
    if (pg == PG_GROOVE) {
        ed.groove = songdata.groove;
        int f = nb_chosen_phrase();
        if (f < 255 && songdata.phrase[f][ed.row].fx == FX_G)
            ed.groove = songdata.phrase[f][ed.row].arg & 31;
    }
    if (pg == PG_SYNTH && ed.previous != PG_WAVE) {
        int i = ed.previous == PG_PHRASE && ed.channel == WAV && !ed.brush_selected ? nb_chosen_inst()
                                                                                    : ed.brush[WAV];
        if (i < 64 && songdata.inst[i].type == WAVE)
            ed.wave = songdata.inst[i].frame;
    }
    if (pg == PG_FILES) {
        ed.slot = prefs.slot < 4 ? prefs.slot : 0;
        ed.file = prefs.slot < 4 ? FILE_LOAD : FILE_SAVE;
    }
    ed.brush_selected = 0;
    if (pg == PG_HELP)
        ed.pos[pg] = 0;
    nb_force();
    if (ann_on())
        read_panel(-1);
}
static void nb_turn_preset(int d) {
    nb_unmark();
    history.key = -1;
    switch (ed.page) {
    case PG_SONG:
    case PG_LIVE:
        nb_select_row(ed.song + 16 * d);
        break;
    case PG_CHAIN:
        ed.song = nb_wrap(ed.song + d, 256);
        ed.link = 0;
        break;
    case PG_PHRASE:
    case PG_INST:
        nb_brush(ed.brush[ed.channel] + d);
        ed.brush_selected = 1;
        break;
    case PG_TABLE:
        ed.table = nb_wrap(ed.table + d, 32);
        break;
    case PG_GROOVE:
        ed.groove = nb_wrap(ed.groove + d, 32);
        break;
    case PG_SYNTH:
        ed.wave = nb_wrap(ed.wave / 16 + d, 16) * 16;
        break;
    case PG_WAVE:
        ed.wave = nb_wrap(ed.wave + d, 256);
        break;
    case PG_FILES:
        ed.file = nb_wrap(ed.file + d, FILE_COUNT);
        ed.confirm = 0;
        break;
    case PG_WORD:
        ed.word = nb_wrap(ed.word + d, 14);
        break;
    case PG_PROJECT:
    case PG_MIX:
    case PG_HELP:
        nb_select_row(nb_row() + d);
        break;
    }
    ed.need = 1;
}
static int nb_param_value(int id) {
    NbInst *v = nb_current_inst();
    NbSlice *s = &songdata.slice[ed.ins & 63];
    NbSynth *y = &songdata.synth[ed.wave >> 4];
    switch (id) {
    case PAR_TYPE:
        return v->type;
    case PAR_DUTY:
        return v->duty;
    case PAR_LENGTH:
        return v->length;
    case PAR_OUTPUT:
        return v->pan;
    case PAR_ENV1:
    case PAR_ENV2:
    case PAR_ENV3:
        return v->env[id - PAR_ENV1];
    case PAR_SWEEP:
        return v->sweep;
    case PAR_PITCH:
        return v->pitch;
    case PAR_VIB:
        return v->vibrato;
    case PAR_RATE:
        return v->rate;
    case PAR_FINE:
        return v->fine;
    case PAR_TABLE:
        return v->table == 255 ? -1 : v->table;
    case PAR_CLOCK:
        return v->step;
    case PAR_TRANS:
        return v->transpose;
    case PAR_PU2:
        return v->pu2;
    case PAR_VOLUME:
        return v->level;
    case PAR_PLAY:
        return v->play;
    case PAR_FRAME:
        return v->frame;
    case PAR_SPEED:
        return v->speed;
    case PAR_FRAMES:
        return v->frames;
    case PAR_LOOP:
        return v->loop;
    case PAR_KIT1:
    case PAR_KIT2:
        return v->kit[id - PAR_KIT1];
    case PAR_CLIP:
        return v->clip;
    case PAR_HALF:
        return v->half;
    case PAR_START1:
    case PAR_START2:
        return s->offset[id == PAR_START2];
    case PAR_SIZE1:
    case PAR_SIZE2:
        return s->size[id == PAR_SIZE2];
    case PAR_LOOP1:
    case PAR_LOOP2:
        return s->loop[id == PAR_LOOP2];
    case PAR_SAFE:
        return v->safe;
    case PAR_CHAR:
        return ed.which_char;
    case PAR_NAME:
        return ed.page == PG_FILES ? songdata.title[ed.which_char] : v->name[ed.which_char % 5];
    case PAR_WORD:
        return ed.word;
    case PAR_TEMPO:
        return nb_bpm(songdata.tempo);
    case PAR_GROOVE:
        return songdata.groove;
    case PAR_STEP:
        return prefs.step;
    case PAR_SYNC:
        return prefs.sync;
    case PAR_KEYS:
        return prefs.midi_track;
    case PAR_SEND:
        return prefs.thru;
    case PAR_TOUCH:
        return prefs.pressure;
    case PAR_VEL:
        return prefs.velocity;
    case PAR_DEEP:
        return songdata.deep;
    case PAR_BRIGHT:
        return prefs.bright;
    case PAR_THEME:
        return prefs.color;
    case PAR_TIMING:
        return songdata.timing;
    case PAR_USB_MODE:
        return prefs.multitrack;
    case PAR_STEMS:
        return prefs.stem_pre;
    case PAR_TRIM:
        return prefs.stem_trim;
    case PAR_RETURN:
        return prefs.usb_return;
    case PAR_FOLLOW:
        return prefs.autofollow;
    case PAR_LISTEN:
        return prefs.listen;
    case PAR_TUNE:
        return songdata.transpose;
    case PAR_SIGNAL:
        return y->signal;
    case PAR_FILTER:
        return y->filter;
    case PAR_DIST:
        return y->dist;
    case PAR_PHASE:
        return y->phase;
    case PAR_SLOT:
        return ed.slot;
    case PAR_ACTION:
        return ed.file;
    default:
        if (id >= PAR_GAIN0 && id <= PAR_BIAS0)
            return y->start[id - PAR_GAIN0];
        if (id >= PAR_GAIN1 && id <= PAR_BIAS1)
            return y->end[id - PAR_GAIN1];
        if (id == PAR_LIMIT0 || id == PAR_PH0)
            return y->start[id - PAR_LIMIT0 + 4];
        if (id == PAR_LIMIT1 || id == PAR_PH1)
            return y->end[id - PAR_LIMIT1 + 4];
        return 0;
    }
}
static char nb_character(char c, int delta) {
    static const char chars[] = " ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.";
    int i = 0;
    while (chars[i] && chars[i] != c)
        i++;
    return chars[nb_wrap(i + delta, (int)sizeof chars - 1)];
}
static void nb_adjust(int id, int d, int big) {
    NbInst *v = nb_current_inst();
    NbSlice *s = &songdata.slice[ed.ins & 63];
    NbSynth *y = &songdata.synth[ed.wave >> 4];
    int old = nb_param_value(id);
    int x = old + d, xx = old + (big ? 16 : 1) * d;
    int update = 1;
    switch (id) {
    case PAR_TYPE:
        if (x < 0 || x > 3)
            return;
        v->type = x;
        if (x != KIT) {
            v->transpose = 1;
            if (!v->env[0])
                v->env[0] = 0xb3;
        }
        if (x == KIT)
            v->transpose = 0;
        ed.pos[PG_INST] = 0;
        break;
    case PAR_DUTY:
        v->duty = nb_limit(x, 0, 3);
        break;
    case PAR_LENGTH:
        v->length = nb_limit(xx, 0, 64);
        break;
    case PAR_OUTPUT:
        v->pan = nb_limit(x, 0, 3);
        break;
    case PAR_ENV1:
    case PAR_ENV2:
    case PAR_ENV3:
        v->env[id - PAR_ENV1] = nb_limit(xx, 0, 255);
        break;
    case PAR_SWEEP:
        v->sweep = big ? xx & 127 : (old & 0x70) | (x & 15);
        break;
    case PAR_PITCH:
        v->pitch = nb_limit(x, 0, 3);
        break;
    case PAR_VIB:
        v->vibrato = nb_limit(x, 0, 5);
        break;
    case PAR_RATE:
        v->rate = nb_limit(x, 0, 15);
        break;
    case PAR_FINE:
        v->fine = nb_limit(xx, 0, 255);
        break;
    case PAR_TABLE:
        v->table = (uint8_t)nb_limit(x, -1, 31);
        break;
    case PAR_CLOCK:
        v->step = x > 0;
        break;
    case PAR_TRANS:
        v->transpose = x > 0;
        break;
    case PAR_PU2:
        v->pu2 = nb_limit(old + (big ? 12 : 1) * d, -48, 48);
        break;
    case PAR_VOLUME:
        v->level = nb_limit(x, 0, 3);
        break;
    case PAR_PLAY:
        v->play = nb_limit(x, 0, 3);
        break;
    case PAR_FRAME:
        v->frame = nb_limit(xx, 0, 255);
        ed.wave = v->frame;
        break;
    case PAR_SPEED:
        v->speed = nb_limit(xx, 1, 255);
        break;
    case PAR_FRAMES:
        v->frames = nb_limit(x, 0, 15);
        break;
    case PAR_LOOP:
        v->loop = nb_limit(x, 0, 15);
        break;
    case PAR_KIT1:
    case PAR_KIT2:
        v->kit[id - PAR_KIT1] = nb_limit(x, 0, NB_KITS - 1);
        s->cart_kit[id - PAR_KIT1] = 0;
        break;
    case PAR_CLIP:
        v->clip = nb_limit(x, 0, 3);
        break;
    case PAR_HALF:
        v->half = x > 0;
        break;
    case PAR_START1:
    case PAR_START2:
        s->offset[id == PAR_START2] = nb_limit(xx, 0, 255);
        break;
    case PAR_SIZE1:
    case PAR_SIZE2:
        s->size[id == PAR_SIZE2] = nb_limit(xx, 0, 255);
        break;
    case PAR_LOOP1:
    case PAR_LOOP2:
        s->loop[id == PAR_LOOP2] = nb_limit(x, 0, 2);
        break;
    case PAR_SAFE:
        v->safe = x > 0;
        break;
    case PAR_CHAR:
        ed.which_char = nb_wrap(x, ed.page == PG_FILES ? 8 : 5);
        return;
    case PAR_NAME: {
        char *dst = ed.page == PG_FILES ? songdata.title : v->name;
        dst[ed.which_char] = nb_character((char)old, d);
        break;
    }
    case PAR_WORD:
        ed.word = nb_wrap(x, 14);
        return;
    case PAR_TEMPO:
        player.bpm = nb_limit(old + (big ? 10 : 1) * d, 40, 295);
        songdata.tempo = (uint8_t)player.bpm;
        break;
    case PAR_TUNE:
        songdata.transpose = nb_limit(old + (big ? 12 : 1) * d, -48, 48);
        break;
    case PAR_GROOVE:
        ed.groove = songdata.groove = nb_limit(x, 0, 31);
        for (int i = 0; i < 4; i++)
            if (player.v[i].groove == old)
                player.v[i].groove = ed.groove;
        break;
    case PAR_STEP:
        prefs.step = nb_limit(x, 0, 16);
        update = 0;
        break;
    case PAR_SYNC:
        app_panic();
        player.sync = prefs.sync = nb_limit(x, 0, 3);
        update = 0;
        break;
    case PAR_KEYS:
        prefs.midi_track = x > 0;
        update = 0;
        break;
    case PAR_SEND:
        if (x <= 0)
            app_panic();
        player.midi_out = prefs.thru = x > 0;
        update = 0;
        break;
    case PAR_TOUCH:
        prefs.pressure = x > 0;
        update = 0;
        break;
    case PAR_VEL:
        prefs.velocity = nb_limit(x, 0, 2);
        update = 0;
        break;
    case PAR_DEEP:
        songdata.deep = x > 0;
        break;
    case PAR_BRIGHT:
        prefs.bright = nb_limit(x, 4, 16);
        plat_backlight(prefs.bright);
        update = 0;
        break;
    case PAR_TIMING:
        songdata.timing = nb_limit(x, TIMER_EXACT, TIMER_CGB);
        break;
    case PAR_USB_MODE:
        if (!big) {
            nb_notice("SEL + K1", "USB RECONNECTS");
            return;
        }
        if (player.playing || ed.keys || ed.transfer >= 0) {
            nb_notice("STOP AND RELEASE KEYS", "");
            return;
        }
        if ((x > 0) == prefs.multitrack)
            return;
        app_panic();
        prefs.multitrack = x > 0;
        plat_usb_audio_stereo(!prefs.multitrack);
        nb_notice("USB AUDIO", prefs.multitrack ? "MIX + 4 STEMS" : "STEREO");
        update = 0;
        break;
    case PAR_STEMS:
        player.stem_pre = prefs.stem_pre = x > 0;
        update = 0;
        break;
    case PAR_TRIM:
        player.stem_trim = prefs.stem_trim = nb_limit(x, 0, 2);
        update = 0;
        break;
    case PAR_RETURN:
        prefs.usb_return = nb_limit(x, 0, 16);
        plat_usb_play_gain(prefs.usb_return * 256u);
        update = 0;
        break;
    case PAR_THEME:
        prefs.color = nb_limit(x, 0, 2);
        nb_force();
        update = 0;
        break;
    case PAR_FOLLOW:
        prefs.autofollow = x > 0;
        update = 0;
        break;
    case PAR_LISTEN:
        prefs.listen = x > 0;
        update = 0;
        break;
    case PAR_SIGNAL:
        y->signal = nb_limit(x, 0, 3);
        break;
    case PAR_FILTER:
        y->filter = nb_limit(x, 0, 3);
        break;
    case PAR_DIST:
        y->dist = nb_limit(x, 0, 2);
        break;
    case PAR_PHASE:
        y->phase = nb_limit(x, 0, 3);
        break;
    case PAR_PANIC:
        app_panic();
        ed.armed = 0;
        nb_notice("ALL NOTES OFF", "");
        return;
    case PAR_SLOT:
        ed.slot = nb_wrap(x, 4);
        return;
    case PAR_ACTION:
        ed.file = nb_wrap(x, FILE_COUNT);
        return;
    default:
        if (id >= PAR_GAIN0 && id <= PAR_BIAS0)
            y->start[id - PAR_GAIN0] = nb_limit(xx, 0, id == PAR_Q0 ? 15 : 255);
        else if (id >= PAR_GAIN1 && id <= PAR_BIAS1)
            y->end[id - PAR_GAIN1] = nb_limit(xx, 0, id == PAR_Q1 ? 15 : 255);
        else if (id == PAR_LIMIT0 || id == PAR_PH0)
            y->start[id - PAR_LIMIT0 + 4] = nb_limit(xx, 0, id == PAR_PH0 ? 31 : 255);
        else if (id == PAR_LIMIT1 || id == PAR_PH1)
            y->end[id - PAR_LIMIT1 + 4] = nb_limit(xx, 0, id == PAR_PH1 ? 31 : 255);
        else
            return;
    }
    if (!update) {
        if (!prefs.pressure) {
            uint32_t f = plat_lock();
            for (int c = 0; c < 4; c++)
                nb_pressure(player.v + c, c, 0);
            plat_unlock(f);
        }
        ed.file_dirty = 1;
        return;
    }
    if (ed.page == PG_INST && id != PAR_NAME) {
        uint32_t f = plat_lock();
        nb_monitor(&player, &songdata, ed.channel, ed.ins);
        plat_unlock(f);
    }
    if (id >= PAR_SIGNAL && id <= PAR_PH1) {
        int b = ed.wave >> 4;
        nb_generate(&songdata, b);
        songdata.edited[b] = 1;
    }
    nb_changed();
}
// Common clipboard and selection interface for the row editors.
static int nb_clip_type(void) {
    switch (ed.page) {
    case PG_SONG:
        return PAGE_SONG;
    case PG_CHAIN:
        return PAGE_CHAIN;
    case PG_PHRASE:
        return PAGE_PHRASE;
    case PG_TABLE:
        return PAGE_TABLE;
    case PG_GROOVE:
        return PAGE_GROOVE;
    case PG_WAVE:
        return PAGE_WAVE;
    default:
        return PAGE_CLIP_NONE;
    }
}
static int nb_first(void) {
    return ed.range < 0 ? nb_row() : nb_min(ed.range, ed.range_end);
}
static int nb_last(void) {
    return ed.range < 0 ? nb_row() : nb_max(ed.range, ed.range_end);
}
static int nb_materialise(void) {
    int k = ed.page == PG_CHAIN ? 0 : 1;
    int a = nb_ensure(&songdata, ed.song, ed.channel, ed.link, k);
    if (a < 0)
        nb_notice(k ? "NO FREE PHRASE" : "NO FREE CHAIN", "");
    return a;
}
static void nb_copy_range(void) {
    int kind = nb_clip_type();
    if (kind == PAGE_CLIP_NONE) {
        nb_notice("COPY ON GRID", "");
        return;
    }
    int c = nb_chosen_chain(), p = nb_chosen_phrase();
    if ((kind == PAGE_CHAIN && c == 255) || (kind == PAGE_PHRASE && p == 255)) {
        nb_notice("EMPTY", "");
        return;
    }
    ed.clip_page = kind;
    ed.clip_ch = ed.channel;
    int start = nb_first();
    ed.clip_n = nb_min(kind == PAGE_WAVE ? 32 : 16, nb_last() - start + 1);
    for (int j = 0; j < ed.clip_n; j++) {
        uint8_t *q = ed.clipboard[j];
        int i = j + start;
        switch (kind) {
        case PAGE_SONG:
            nb_copy(q, songdata.song[i], 4);
            break;
        case PAGE_CHAIN:
            nb_copy(q, &songdata.chain[c][i], 2);
            break;
        case PAGE_PHRASE:
            nb_copy(q, &songdata.phrase[p][i], 4);
            break;
        case PAGE_TABLE:
            nb_copy(q, &songdata.table[ed.table][i], 6);
            break;
        case PAGE_GROOVE:
            *q = songdata.grooves[ed.groove][i];
            break;
        case PAGE_WAVE:
            *q = nb_packed(songdata.wave[ed.wave], i);
            break;
        }
    }
    nb_unmark();
    nb_notice("COPIED", ed.clip_n > 1 ? "BLOCK" : "ROW");
}
static void nb_paste(void) {
    int kind = nb_clip_type();
    if (kind == PAGE_CLIP_NONE || kind != ed.clip_page || !ed.clip_n) {
        nb_notice("COPY SAME GRID", "");
        return;
    }
    int k = 0;
    if (kind == PAGE_CHAIN || kind == PAGE_PHRASE) {
        k = nb_materialise();
        if (k < 0)
            return;
    }
    int start = nb_row(), count = nb_min(ed.clip_n, nb_row_count(ed.page) - start);
    for (int j = 0; j < count; j++) {
        int i = start + j;
        const uint8_t *q = ed.clipboard[j];
        switch (kind) {
        case PAGE_SONG:
            nb_copy(songdata.song[i], q, 4);
            break;
        case PAGE_CHAIN:
            nb_copy(&songdata.chain[k][i], q, 2);
            break;
        case PAGE_PHRASE:
            nb_copy(&songdata.phrase[k][i], q, 4);
            break;
        case PAGE_TABLE:
            nb_copy(&songdata.table[ed.table][i], q, 6);
            break;
        case PAGE_GROOVE:
            songdata.grooves[ed.groove][i] = i ? *q : nb_max(1, *q);
            break;
        case PAGE_WAVE:
            nb_pack(songdata.wave[ed.wave], i, *q);
            songdata.edited[ed.wave >> 4] = 1;
            break;
        }
    }
    nb_changed();
    nb_unmark();
    nb_notice("PASTED", count < ed.clip_n ? "TO END" : "");
}
static void nb_clear(void) {
    int c = nb_chosen_chain(), p = nb_chosen_phrase(), ch = ed.channel;
    for (int i = nb_first(); i <= nb_last(); i++) {
        switch (ed.page) {
        case PG_SONG:
            songdata.song[i][ch] = NB_NONE;
            break;
        case PG_CHAIN:
            if (c < 128)
                songdata.chain[c][i] = (NbLink){NB_NONE, 0};
            break;
        case PG_PHRASE:
            if (p < 255)
                songdata.phrase[p][i] = (NbCell){0, NB_NONE, 0, 0};
            break;
        case PG_TABLE:
            songdata.table[ed.table][i] = (NbTableCell){0};
            break;
        case PG_GROOVE:
            songdata.grooves[ed.groove][i] = i ? 0 : 6;
            break;
        case PG_WAVE:
            nb_pack(songdata.wave[ed.wave], i, 8);
            songdata.edited[ed.wave >> 4] = 1;
            break;
        case PG_WORD:
            songdata.word[ed.word].phone[i] = 0;
            songdata.word[ed.word].duration[i] = 0;
            break;
        default:
            nb_notice("CLEAR ON GRID", "");
            return;
        }
    }
    nb_changed();
    nb_unmark();
    nb_notice("CLEARED", "");
}
static void nb_duplicate(void) {
    int ch = ed.channel, c = nb_chosen_chain(), p = nb_chosen_phrase(), id = -1;
    switch (ed.page) {
    case PG_SONG:
        id = c < 128 ? nb_clone(&songdata, OBJ_CHAIN, c, songdata.deep) : nb_free(&songdata, OBJ_CHAIN, 0);
        if (id >= 0)
            songdata.song[ed.song][ch] = id;
        break;
    case PG_CHAIN:
    case PG_PHRASE:
        if (p == NB_NONE)
            id = nb_ensure(&songdata, ed.song, ch, ed.link, 1);
        else {
            id = nb_clone(&songdata, OBJ_PHRASE, p, 0);
            if (id >= 0)
                songdata.chain[c][ed.link].phrase = id;
        }
        break;
    case PG_INST:
        if (ed.ins >= 64) {
            nb_notice("VOICE 40 LOCKED", "");
            return;
        }
        id = nb_clone(&songdata, OBJ_INST, ed.ins, 0);
        if (id >= 0) {
            nb_brush(id);
            if (p < 255 && songdata.phrase[p][ed.row].note)
                songdata.phrase[p][ed.row].ins = id;
            else
                songdata.instrument[ch] = id;
        }
        break;
    case PG_TABLE:
        if (ed.ins == NB_SPEECH)
            return;
        id = nb_clone(&songdata, OBJ_TABLE, ed.table, 0);
        if (id >= 0)
            nb_current_inst()->table = ed.table = id;
        break;
    case PG_WAVE:
    case PG_SYNTH:
        id = nb_clone(&songdata, OBJ_SYNTH, ed.wave >> 4, 0);
        if (id >= 0) {
            ed.wave = id * 16 + (ed.wave & 15);
            int ins = ed.brush[WAV];
            if (ins < 64 && songdata.inst[ins].type == WAVE)
                songdata.inst[ins].frame = ed.wave;
        }
        break;
    default:
        nb_notice("CLONE ON GRID", "");
        return;
    }
    if (id < 0) {
        nb_notice("NO FREE SLOT", "");
        return;
    }
    nb_changed();
    nb_notice((c == 255 || ((ed.page == PG_CHAIN || ed.page == PG_PHRASE) && p == 255)) ? "ALLOCATED"
                                                                                        : "CLONED",
              "");
}
static int nb_ref_delta(int v, int d, int max) {
    if (v == NB_NONE)
        v = -1;
    return (uint8_t)nb_limit(v + d, -1, max);
}
static void nb_insert(NbCell *cell, int ch, int note, int vel) {
    cell->note = note;
    cell->ins = ed.brush[ch];
    if (prefs.velocity == 2 && (!cell->fx || cell->fx == FX_E) && ch != WAV) {
        cell->fx = FX_E;
        cell->arg = (uint8_t)((nb_limit((vel + 7) / 8, 1, 15) << 4) | 2);
    }
}
static int nb_piano(int midi, int ch, int inst) {
    int type = nb_type(&songdata, ch, inst);
    if (type == KIT) {
        int k = nb_wrap(midi - 53, 27);
        return k < 15 ? ((k + 1) << 4) : k - 14;
    }
    if (type == SPEECH)
        return 1 + nb_wrap(midi - 53, NB_WORDS);
    if (type == NOISE)
        return nb_limit(midi - 11, 1, 120);
    return nb_note_code(midi, type);
}
// F is a relative frame or kit block on WAV. One step left of
// zero selects -1 (FF), right of FF goes back to zero.
static uint8_t nb_adjust_arg(int fx, int old, int d, int fast) {
    int value = old + d * (fast ? 16 : 1);
    if (ed.channel == PU1 && fx == FX_S)
        return fast ? (uint8_t)value : (uint8_t)((old & 0xf0) | (value & 15));
    return ed.channel == WAV && fx == FX_F ? (uint8_t)value : (uint8_t)nb_limit(value, 0, 255);
}
static void nb_phrase_adjust(NbCell *r, int k, int d, int fast) {
    int ch = ed.channel;
    if (!r->note && ed.range >= 0 && k == 0)
        return;
    if (k == 0) {
        int type = nb_type(&songdata, ch, r->ins == 255 ? ed.brush[ch] : r->ins);
        int n = r->note;
        if (type == KIT) {
            if (fast)
                n = (n & 240) | nb_limit((n & 15) + d, 0, 15);
            else
                n = (n & 15) | (nb_limit((n >> 4) + d, 0, 15) << 4);
        } else if (!n)
            n = d > 0 ? ed.last[ch] : NB_CUT;
        else if (n == NB_CUT)
            n = d > 0 ? ed.last[ch] : 0;
        else
            n = nb_limit(n + (fast ? (type == NOISE ? 4 : 12) : 1) * d, 0,
                         type == SPEECH  ? 14
                         : type == NOISE ? 120
                                         : 97);
        if (!r->note && n && n != NB_CUT && r->ins == 255)
            r->ins = ed.brush[ch];
        if (n != NB_CUT && n)
            ed.last[ch] = n;
        r->note = n;
        if (!n)
            r->ins = NB_NONE;
    } else if (k == 1) {
        if (!r->note && ed.range >= 0)
            return;
        r->ins = nb_ref_delta(r->ins, d * (fast ? 16 : 1), ch == WAV ? 64 : 63);
        if (r->ins != 255)
            nb_brush(r->ins);
    } else if (k == 2) {
        r->fx = nb_limit(r->fx + d, 0, FX_COUNT - 1);
        if (!r->fx)
            r->arg = 0;
    } else
        r->arg = nb_adjust_arg(r->fx, r->arg, d, fast);
}
static const char *const nb_amp_names[NB_AMPS] = {"DMG", "POCKET", "COLOR"};
static void nb_knob(int k, int d, int fast) {
    int pg = ed.page, focus = nb_row(), ch = ed.channel;
    int dx = d * (fast ? 16 : 1);
    ed.knob = k;
    ed.need = 1;
    ed.toast_end = 0;
    ed.confirm = 0;
    if (pg == PG_INST || pg == PG_SYNTH || pg == PG_PROJECT || pg == PG_FILES) {
        nb_adjust(nb_parameter(pg, focus, k), d, fast);
    } else if (pg == PG_SONG) {
        if (k != ch) {
            nb_channel(k);
            ch = k;
        }
        for (int i = nb_first(); i <= nb_last(); i++) {
            uint8_t *val = &songdata.song[i][k];
            *val = nb_ref_delta(*val, dx, 127);
        }
        nb_changed();
    } else if (pg == PG_CHAIN) {
        int c = nb_materialise();
        if (c < 0)
            return;
        if (k < 2) {
            for (int i = nb_first(); i <= nb_last(); i++) {
                NbLink *v = &songdata.chain[c][i];
                if (k == 0)
                    v->phrase = nb_ref_delta(v->phrase, dx, 254);
                else
                    v->transpose = nb_limit(v->transpose + (fast ? 12 : 1) * d, -128, 127);
            }
        } else if (k == 2) {
            songdata.song[ed.song][ch] = nb_ref_delta(c, dx, 127);
        } else
            nb_adjust(PAR_TEMPO, d, fast);
        nb_changed();
    } else if (pg == PG_PHRASE) {
        int f = nb_materialise();
        if (f < 0)
            return;
        for (int i = nb_first(); i <= nb_last(); i++)
            nb_phrase_adjust(&songdata.phrase[f][i], k, d, fast);
        nb_changed();
    } else if (pg == PG_TABLE) {
        for (int i = nb_first(); i <= nb_last(); i++) {
            NbTableCell *r = &songdata.table[ed.table][i];
            if (k == 0)
                r->env = nb_limit(r->env + dx, 0, 255);
            if (k == 1)
                r->transpose = nb_limit(r->transpose + (fast ? 12 : 1) * d, -128, 127);
            if (k == 2) {
                uint8_t *fx = ed.bank ? &r->fx2 : &r->fx;
                *fx = nb_limit(*fx + d, 0, FX_COUNT - 1);
            }
            if (k == 3) {
                uint8_t *a = ed.bank ? &r->arg2 : &r->arg;
                *a = nb_adjust_arg(ed.bank ? r->fx2 : r->fx, *a, d, fast);
            }
        }
        nb_changed();
    } else if (pg == PG_GROOVE) {
        uint8_t *g = songdata.grooves[ed.groove];
        if (k == 0)
            g[focus] = nb_limit(g[focus] + dx, focus ? 0 : 1, 255);
        else if (k == 1) {
            int even = focus & 14;
            int a = g[even] ? g[even] : 6, b = g[even + 1] ? g[even + 1] : 6;
            int swing = nb_limit(d, nb_max(1 - a, b - 255), nb_min(b - 1, 255 - a));
            g[even] = a + swing;
            g[even + 1] = b - swing;
        } else if (k == 2)
            nb_adjust(PAR_GROOVE, d, fast);
        else
            nb_adjust(PAR_TEMPO, d, fast);
        nb_changed();
    } else if (pg == PG_WAVE) {
        uint8_t *w = songdata.wave[ed.wave];
        if (k == 0)
            nb_pack(w, focus, nb_limit(nb_packed(w, focus) + d, 0, 15));
        else if (k == 1) {
            nb_turn_preset(dx);
            return;
        } else {
            uint8_t old[16];
            nb_copy(old, w, 16);
            for (int i = 0; i < 32; i++) {
                int n = nb_packed(old, k == 3 ? nb_wrap(i - d, 32) : i);
                nb_pack(w, i, k == 2 ? nb_limit(n + d, 0, 15) : n);
            }
        }
        songdata.edited[ed.wave >> 4] = 1;
        nb_changed();
    } else if (pg == PG_WORD) {
        NbWord *w = &songdata.word[ed.word];
        if (!k) {
            int code = nb_limit(w->phone[focus] + dx, 0, NB_PHONES - 1);
            if (code && !w->phone[focus] && !w->duration[focus])
                w->duration[focus] = 6;
            w->phone[focus] = code;
        }
        if (k == 1)
            w->duration[focus] = nb_limit(w->duration[focus] + dx, 0, 255);
        if (k == 2)
            ed.which_char = nb_wrap(ed.which_char + d, 4);
        if (k == 3)
            w->name[ed.which_char] = nb_character(w->name[ed.which_char], d);
        nb_changed();
    } else if (pg == PG_MIX) {
        if (k == 3 && fast) {
            songdata.amp = nb_limit(songdata.amp + d, 0, NB_AMPS - 1);
            nb_changed();
            nb_notice("OUTPUT AMP", nb_amp_names[songdata.amp]);
            return;
        }
        if (focus == 0)
            songdata.gain[k] = nb_limit(songdata.gain[k] + d, 0, 15);
        if (focus == 1)
            songdata.pan[k] = nb_limit(songdata.pan[k] + d, 0, 3);
        if (focus == 2) {
            if (d > 0)
                player.mute |= 1 << k;
            else
                player.mute &= ~(1 << k);
        }
        if (focus == 3)
            player.solo = d > 0 ? k : -1;
        if (focus < 2)
            nb_changed();
    } else if (pg == PG_LIVE) {
        uint32_t f = plat_lock();
        nb_queue(&player, &songdata, k, d > 0 ? ed.song : -2);
        plat_unlock(f);
    } else if (pg == PG_HELP)
        nb_select_row(focus + d);
    if (ed.action)
        ed.edit_kind = (pg << 20) | (ch << 18) | (focus << 6) | (ed.bank << 4) | k;
}
