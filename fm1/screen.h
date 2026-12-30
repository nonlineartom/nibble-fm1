// SPDX-License-Identifier: MPL-2.0
#include "pixels.h"
#define NB_BG RGB(12, 17, 26)
#define NB_DARK RGB(19, 26, 38)
#define NB_STRIPE RGB(27, 36, 50)
#define NB_RULE RGB(47, 60, 75)
#define NB_GHOST RGB(83, 100, 118)
#define NB_DIM RGB(156, 175, 191)
#define NB_WHITE RGB(240, 245, 237)
#define NB_LIME RGB(201, 247, 101)
#define NB_GOLD RGB(255, 193, 83)
#define NB_RED RGB(255, 103, 87)
#define NB_CYAN RGB(93, 225, 222)
#define NB_VIOLET RGB(191, 157, 255)
static uint16_t nb_accent(int ch) {
    static const uint16_t themes[][4] = {
        {NB_LIME, NB_CYAN, NB_VIOLET, NB_GOLD},
        {RGB(255, 173, 82), RGB(248, 209, 128), RGB(243, 155, 145), RGB(234, 224, 199)},
        {RGB(181, 240, 179), RGB(172, 225, 196), RGB(164, 224, 194), RGB(153, 218, 166)}};
    return themes[prefs.color][ch & 3];
}
static int nb_is_muted(int ch) {
    return player.solo >= 0 ? player.solo != ch : (player.mute & (1 << ch));
}
static void nb_arrow(int x, int y, uint16_t c) {
    for (int i = 0; i < 5; i++)
        cv_rect(x + i, y + i, 1, 9 - i * 2, c);
}
static void nb_mark(int x, int y, int ch, uint16_t c) {
    if (ch < 2) {
        cv_rect(x, y + 6, 3, 2, c);
        cv_rect(x + 2, y + 1, 2, 7, c);
        cv_rect(x + 3, y + 1, 4 + ch * 3, 2, c);
        cv_rect(x + 6 + ch * 3, y + 1, 2, 7, c);
        cv_rect(x + 7 + ch * 3, y + 6, 7 - ch * 3, 2, c);
    } else if (ch == 2) {
        for (int i = 0; i < 14; i++)
            cv_rect(x + i, y + ((int[]){4, 2, 1, 0, 0, 1, 2, 4, 5, 6, 7, 7, 6, 5})[i], 1, 2, c);
    } else {
        for (int i = 0; i < 7; i++) {
            int h = (int[]){3, 7, 5, 9, 3, 7, 5}[i];
            cv_rect(x + i * 2, y + 4 - h / 2, 1, h, c);
        }
    }
}
static int nb_object_id(void) {
    switch (ed.page) {
    case PG_CHAIN:
        return nb_chosen_chain();
    case PG_PHRASE:
        return nb_chosen_phrase();
    case PG_INST:
        return ed.ins;
    case PG_TABLE:
        return ed.table;
    case PG_GROOVE:
        return ed.groove;
    case PG_SYNTH:
        return ed.wave >> 4;
    case PG_WAVE:
        return ed.wave;
    case PG_WORD:
        return ed.word;
    case PG_SONG:
    case PG_LIVE:
        return ed.song;
    default:
        return -1;
    }
}
static void nb_header(void) {
    int ch = ed.channel, pg = ed.page;
    uint16_t color = nb_accent(ch);
    char buf[12];
    int id = nb_object_id();
    cv_rect(0, 0, 240, 23, NB_DARK);
    cv_rect(0, 0, 3, 23, color);
    int x = nb_px_text(8, 4, pg_names[pg], 2, NB_WHITE);
    if (id >= 0) {
        if (id == 255 && (pg == PG_CHAIN || pg == PG_PHRASE))
            nb_strn(buf, "--", 2);
        else
            nb_hex(buf, id);
        nb_px_text(x + 5, 4, buf, 2, color);
    }
    if (pg == PG_CHECK) {
        cv_rect(119, 4, 39, 15, check.color ? NB_CYAN : NB_LIME);
        nb_center(138, 7, check.color ? "CGB" : "DMG", 1, NB_BG);
        if (check.running)
            nb_arrow(165, 7, NB_LIME);
        else
            cv_rect(164, 8, 7, 7, NB_GHOST);
        nb_center(192, 7,
                  ed.last_disp    ? "VOL"
                  : check.running ? check.all ? "ALL" : "ONE"
                                  : "RDY",
                  0, NB_WHITE);
    } else {
        cv_rect(119, 4, 39, 15, nb_is_muted(ch) ? NB_RULE : color);
        nb_center(138, 7, nb_is_muted(ch) ? "MUT" : chan_names[ch], 1, NB_BG);
        if (ed.armed)
            cv_rect(164, 7, 8, 8, NB_RED);
        else if (player.playing)
            nb_arrow(165, 7, NB_LIME);
        else
            cv_rect(164, 8, 7, 7, NB_GHOST);
        if (ed.last_disp) {
            nb_int(buf, (ed.pot * 100 + 2048) / 4096);
            nb_append(buf, "%", 11);
            nb_center(194, 7, buf, 1, NB_WHITE);
        } else {
            nb_int(buf, player.bpm);
            nb_center(193, 7, buf, 1, NB_WHITE);
            cv_rect(179, 18, 28, 1, NB_RULE);
            if (player.playing)
                cv_rect(179 + 7 * (player.beat & 3), 17, 6, 2, NB_LIME);
        }
    }
    int bat = plat_battery();
    cv_rect(216, 7, 16, 9, bat == 0 ? NB_RED : NB_GHOST);
    cv_rect(217, 8, 14, 7, NB_DARK);
    cv_rect(232, 9, 2, 5, NB_GHOST);
    if (bat >= 0)
        cv_rect(218, 9, nb_limit(4 * bat, 1, 12), 5, bat == 4 ? NB_CYAN : bat == 0 ? NB_RED : NB_DIM);
    if (ed.dirty || ed.file_dirty)
        cv_rect(113, 4, 3, 3, NB_GOLD);
}
static void nb_foot(const char *a, const char *b) {
    uint16_t color = nb_accent(ed.channel);
    cv_rect(0, 214, 240, 26, NB_DARK);
    cv_rect(0, 214, 240, 1, NB_RULE);
    if (ed.toast_end) {
        int size = nb_strlen(ed.message) <= 28 ? 1 : 0;
        nb_center(120, 223, ed.message, size, ed.confirm ? NB_RED : NB_WHITE);
        return;
    }
    if (ed.page == PG_CHECK && (ed.buttons & NB_BIT(B_SEL))) {
        a = "SEL+PLAY  ONE     GLO  EXIT";
        b = "K1 TEST   K2 CHIP   K3 AMP   K4 PLAY";
    } else if ((ed.buttons & NB_BIT(B_SEL)) && ed.page == PG_MIX) {
        b = "GLO CHIP CHECK          K4 OUTPUT AMP";
    } else if (ed.page == PG_WAVE && (ed.buttons & NB_BIT(B_SEL))) {
        a = "WHITE  SAMPLE   TWO KEYS  RANGE";
        b = "SELECT  EXTEND   ENV COPY  LFO PASTE";
    } else if (ed.page == PG_WAVE && (ed.buttons & NB_BIT(B_SEQ))) {
        a = ed.range < 0 ? "WHITE  LEVEL 0-F     STEP AND WRITE" : "WHITE  DRAW RAMP TO LEVEL 0-F";
        b = "OCT-  LEFT HALF     OCT+  RIGHT HALF";
    } else if (ed.buttons & NB_BIT(B_SEL)) {
        a = "WHITE  ROW / RANGE     BLACK  TRACK";
        b = "1-4 TRACK  5-8 MUTE  9 SOLO  -/+ UNDO";
    } else if (nb_wave_keys() && (ed.buttons & NB_BIT(B_SEQ))) {
        a = "K3 PLAY MODE   OCT BANK   SELECT STEP";
        b = player.playing ? "WHITE SETS NEXT ATTACK   FX SYNTH" : "WHITE SETS PATCH    RELEASE SEQ BACK";
    } else if (nb_noise_keys() && (ed.buttons & NB_BIT(B_SEQ))) {
        a = "OCT  BANK    SELECT  SHIFT ONE PAIR";
        b = player.playing ? "WHITE  PICK NOW     HEAR WHEN STOPPED" : "WHITE  TRY AND PICK     EDIT PHRASE";
    } else if (nb_pulse_keys() && (ed.buttons & NB_BIT(B_SEQ))) {
        a = "WHITE  SET WIDTH    4 KEYS PER OCTAVE";
        b = player.playing ? "UPDATES ON NEXT PATCH    EDIT PHRASE" : "C2 TO C5   RELEASE SEQ TO RETURN";
    } else if (ed.buttons & NB_BIT(B_SEQ)) {
        a = "PADS   0 1 2 3 4 5 6 7 8 9 A B C D E F";
        b = "WHITE  STAMP / ERASE     BLACK  TRACK";
    }
    nb_px_text(6, 219, a, 0, color);
    nb_px_text(6, 230, b, 0, NB_DIM);
}
static void nb_grid_base(int i, int row, int selected, int playing, int end) {
    int y = 38 + 11 * i;
    uint16_t color = nb_accent(ed.channel);
    int mark = ed.range >= 0 && row >= nb_first() && row <= nb_last();
    if (selected || mark || playing || !(row & 3)) {
        cv_rect(0, y, end, 11,
                selected  ? NB_RULE
                : mark    ? RGB(34, 63, 69)
                : playing ? RGB(47, 54, 52)
                          : NB_DARK);
    }
    if (mark)
        cv_rect(0, y, 2, 11, NB_CYAN);
    if (playing)
        nb_arrow(1, y + 1, NB_GOLD);
    if (selected)
        cv_rect(6, y, 17, 11, color);
    char a[3];
    nb_hex(a, row);
    int wide = ed.page == PG_SONG || ed.page == PG_LIVE;
    nb_center(14, y + 1, a + !wide, 1, selected ? NB_BG : (row & 3) ? NB_GHOST : NB_DIM);
}
static void nb_grid_value(int x, int y, int w, const char *s, uint16_t c, int hot) {
    if (hot)
        cv_rect(x - w / 2, y, w, 11, nb_accent(ed.channel));
    nb_center(x, y + 1, s, 1, hot ? NB_BG : c);
}
static void nb_col(int x, const char *s, int active) {
    nb_center(x, 27, s, 0, active ? nb_accent(ed.channel) : NB_DIM);
}
static void nb_mini_wave(int x, int y, int w, int h, int frame, uint16_t color) {
    int last = y;
    for (int i = 0; i < w; i++) {
        int n = nb_packed(songdata.wave[frame], i * 32 / w);
        int next = y + (15 - n) * (h - 2) / 15;
        if (!i)
            last = next;
        // Draw the held level and the step into it, including sharp
        // changes that would otherwise leave gaps in a 32-pixel tile.
        int top = nb_min(last + 1, next);
        cv_rect(x + i, top, 1, nb_max(last, next + 1) - top + 1, color);
        last = next;
    }
}
static void nb_side_value(int y, const char *cap, int value, int missing) {
    char s[3];
    nb_hex(s, value);
    nb_center(214, y, cap, 0, NB_DIM);
    nb_center(214, y + 11, missing ? "--" : s, 1, NB_WHITE);
}
static void nb_rail(void) {
    cv_rect(189, 24, 51, 189, NB_DARK);
    int c = nb_chosen_chain(), ch = ed.channel;
    uint16_t color = nb_accent(ch);
    nb_side_value(29, "SONG", ed.song, 0);
    nb_side_value(56, "CHAIN", c, c == 255);
    nb_side_value(83, "LINK", ed.link, 0);
    if (ed.page == PG_PHRASE || ed.page == PG_CHAIN) {
        int ins = ed.brush[ch];
        char buf[8];
        nb_side_value(110, "BRUSH", ins, 0);
        if (ins == 64)
            nb_strn(buf, "VOICE", 5);
        else
            nb_strn(buf, songdata.inst[ins].name, 5);
        nb_center(214, 135, buf, 0, color);
    }
    for (int i = 0; i < 4; i++) {
        int y = 151 + i * 15;
        uint16_t col = nb_is_muted(i) ? NB_GHOST : nb_accent(i);
        nb_mark(194, y, i, col);
        cv_rect(212, y + 1, 22, 7, NB_RULE);
        int level = nb_limit((int)player.peak[i] / 20783, 0, 22);
        if (nb_is_muted(i))
            nb_center(223, y + 1, "M", 0, NB_DIM);
        else if (level)
            cv_rect(212, y + 1, level, 7, col);
        if (i == ch)
            cv_rect(189, y, 2, 9, color);
    }
}
// The same B command has three different meanings. Show what the
// selected row will actually do while K4 edits the hexadecimal value.
static void nb_append_percent(char *label, int per_mille) {
    char b[12];
    nb_int(b, per_mille / 10);
    nb_append(label, b, 38);
    if (per_mille % 10) {
        nb_append(label, ".", 38);
        nb_int(b, per_mille % 10);
        nb_append(label, b, 38);
    }
    nb_append(label, "%", 38);
}
static void nb_chance_tip(char *label, int arg, int kit) {
    int x = arg >> 4, y = arg & 15;
    char b[12];
    if (ed.page == PG_TABLE) {
        nb_strn(label, "HOP TO ", 38);
        nb_hex(b, y);
        nb_append(label, b, 38);
        nb_append(label, "     ", 38);
        nb_int(b, x);
        nb_append(label, b, 38);
        nb_append(label, "/16    ", 38);
        nb_append_percent(label, (1000 * x + 8) / 16);
    } else if (kit) {
        nb_strn(label, "LEFT ", 38);
        nb_append_percent(label, (1000 * x + 7) / 15);
        nb_append(label, "      RIGHT ", 38);
        nb_append_percent(label, (1000 * y + 7) / 15);
    } else {
        nb_strn(label, "NOTE    X OR Y    ", 38);
        nb_append_percent(label, (1000 * (225 - (15 - x) * (15 - y)) + 112) / 225);
    }
}
// R8 is a clock divider, while ordinary R commands use row ticks.
// Show the restart frequency directly while the player turns K4.
static int nb_resync_cmd(int fx, int value) {
    return fx == FX_R && value >> 4 == 8;
}
static void nb_resync_tip(char *label, int arg) {
    if (arg == 0x8f) {
        nb_strn(label, "OFF     FREE RUNNING", 38);
        return;
    }
    int divisor = (arg & 15) + 1;
    int hz10 = (41943040 + divisor * 5852) / (11704 * divisor);
    char field[12];
    nb_strn(label, "DIVIDE BY ", 38);
    nb_int(field, divisor);
    nb_append(label, field, 38);
    nb_append(label, "      ", 38);
    nb_int(field, hz10 / 10);
    nb_append(label, field, 38);
    nb_append(label, ".", 38);
    nb_int(field, hz10 % 10);
    nb_append(label, field, 38);
    nb_append(label, " HZ", 38);
}
static void nb_frame_hint(int arg, int target, char *label) {
    char s[10];
    nb_strn(label, arg ? "MOVE " : "NO OFFSET", 38);
    if (arg) {
        nb_signed(s, (int8_t)arg);
        nb_append(label, s, 38);
    }
    nb_append(label, "     FX  EDIT WAVE ", 38);
    nb_hex(s, target);
    nb_append(label, s, 38);
}
static void nb_frame_pair(int from, int target) {
    cv_rect(189, 24, 51, 123, NB_DARK);
    for (int i = 0; i < 2; ++i) {
        int y = 30 + 60 * i;
        int frame = i ? target : from;
        uint16_t ink = i ? nb_accent(WAV) : NB_DIM;
        nb_side_value(y, i ? "TO" : "FROM", frame, 0);
        cv_rect(194, y + 25, 41, 26, NB_RULE);
        cv_rect(195, y + 26, 39, 24, NB_DARK);
        nb_mini_wave(198, y + 30, 32, 16, frame, ink);
    }
}
static void nb_sweep_label(int reg, char *label) {
    char b[10];
    nb_strn(label, "NR10 ", 38);
    nb_hex(b, reg);
    nb_append(label, b, 38);
    if (!(reg & 0x77)) {
        nb_append(label, "     SWEEP OFF", 38);
        return;
    }
    nb_append(label, "     PACE ", 38);
    nb_int(b, reg >> 4);
    nb_append(label, b, 38);
    nb_append(label, reg & 8 ? "     DOWN " : "     UP ", 38);
    nb_int(b, reg & 7);
    nb_append(label, b, 38);
}
static void nb_sweep_pair(int from, int to) {
    cv_rect(189, 24, 51, 123, NB_DARK);
    nb_side_value(29, "NR10 IN", from, 0);
    nb_side_value(59, "NR10 OUT", to, 0);
    for (int i = 0; i < 2; i++) {
        int y = 92 + i * 26;
        nb_center(214, y, i ? "SHIFT" : "PACE", 0, NB_DIM);
        int value = i ? (to & 7) : (to >> 4);
        for (int j = 0; j < 7; j++)
            cv_rect(194 + 6 * j, y + 11, 5, 6, j < value ? (i ? NB_GOLD : nb_accent(PU1)) : NB_RULE);
    }
}
// Actual eight-position latch pattern. A second period on the large
// view makes both edges visible even at the narrowest setting.
static void nb_width_line(int x, int y, int duty, int dx, int dy, int cycles, uint16_t color) {
    int old = 0;
    for (int i = 0; i < cycles * 8; i++) {
        int high = nb_duty(duty, i) == 2;
        int ty = y + (high ? 0 : dy);
        if (i && old != high)
            cv_rect(x - 1, y, 2, dy + 2, color);
        cv_rect(x, ty, dx, 2, color);
        old = high;
        x += dx;
    }
}
static void nb_width_pair(int from, int to) {
    cv_rect(189, 24, 51, 123, NB_DARK);
    for (int i = 0; i < 2; i++) {
        int value = i ? to : from, y = 29 + i * 59;
        uint16_t ink = i ? nb_accent(ed.channel) : NB_DIM;
        nb_center(214, y, i ? "AFTER" : "BEFORE", 0, NB_DIM);
        nb_center(214, y + 12, width_name[value], 1, ink);
        nb_width_line(194, y + 30, value, 5, 13, 1, ink);
    }
}
static void nb_width_keys(int duty, uint16_t color) {
    nb_px_text(8, 31, "PULSE WIDTH", 1, NB_WHITE);
    nb_px_text(153, 32, "K2  PATCH", 0, color);
    for (int i = 0; i < 4; i++) {
        int y = 48 + 30 * i;
        int selected = i == duty;
        uint16_t ink = selected ? NB_BG : NB_WHITE;
        cv_rect(5, y, 230, 27, selected ? color : NB_DARK);
        char cmd[4] = {'W', '0', '0' + i, 0};
        nb_px_text(12, y + 10, cmd, 0, selected ? NB_BG : NB_DIM);
        nb_px_text(44, y + 9, width_name[i], 1, ink);
        nb_width_line(96, y + 6, i, 8, 13, 2, selected ? NB_BG : color);
    }
    for (int group = 0; group < 4; group++) {
        int x = 8 + group * 58;
        char name[3] = {'C', '2' + group, 0};
        nb_center(x + 23, 174, name, 0, NB_DIM);
        for (int i = 0; i < 4; i++) {
            int key = whitekeys[4 * group + i];
            int down = !!(ed.keys & NB_BIT(key));
            int on = duty == i;
            cv_rect(x + i * 12, 186, 10, 23, down ? NB_GOLD : on ? color : NB_RULE);
            char digit[2] = {'0' + i, 0};
            nb_center(x + i * 12 + 5, 194, digit, 0, on || down ? NB_BG : NB_WHITE);
        }
    }
    nb_foot("", "");
}
static void nb_fx_tip(int at, int arg, int row, int kit) {
    static const char *const tip[FX_COUNT] = {"K1 NOTE  K2 INST  K3 CMD  K4 VALUE",
                                              "00-1F TABLE   20 STOP",
                                              "",
                                              "X Y SEMITONES / 00 RESET",
                                              "WAIT NN TICKS",
                                              "XY LEVEL / RATE   WAV 00-03",
                                              "PU2 / FINE   WAV MOVE FRAME",
                                              "00-1F GROOVE   LFO TO EDIT",
                                              "0X NEXT   XY LOOP   FF STOP",
                                              "CUT AFTER NN TICKS",
                                              "GLIDE   HIGHER = SLOWER",
                                              "LEFT / RIGHT   0-7 LEVEL",
                                              "0 OFF  1 LEFT  2 RIGHT  3 BOTH",
                                              "SIGNED RATE   00 STOP",
                                              "DELTA / RATE   8X RESYNC",
                                              "PU1 SWEEP   NOI SHAPE",
                                              "28-FF BPM   00-27 ADD 256",
                                              "SPEED / DEPTH   00 MIN",
                                              "PU DUTY   WAV SPEED / LENGTH",
                                              "RANDOM ADD TO LAST COMMAND"};
    char line[40] = "", b[10];
    int from = 0;
    int target = at == FX_F ? nb_frame_target(&from) : -1;
    int patch = 0, sweep = at == FX_S ? nb_sweep_target(&from, &patch) : -1;
    int width = at == FX_W ? nb_width_target(&from, &patch) : -1;
    if (!at) {
        nb_strn(line, ed.armed ? (player.playing ? "REC LIVE   " : "REC STEP   ") : "BRUSH ", 35);
        nb_hex(b, ed.brush[ed.channel]);
        nb_append(line, b, 38);
        nb_append(line, "   STEP ", 38);
        nb_int(b, prefs.step);
        nb_append(line, b, 38);
        nb_append(line, "   OCT ", 38);
        nb_signed(b, prefs.octave);
        nb_append(line, b, 38);
        if (ed.range >= 0)
            nb_append(line, "   BLOCK", 38);
    } else {
        line[0] = nb_commands[at];
        line[1] = 0;
        nb_hex(b, arg);
        nb_append(line, b, 38);
        nb_append(line, "  ", 38);
        nb_append(line,
                  target >= 0              ? "WAVE FRAME"
                  : sweep >= 0             ? "PU1 SWEEP"
                  : width >= 0             ? "PULSE WIDTH"
                  : nb_resync_cmd(at, arg) ? "RESYNC"
                                           : nb_fx_name[at],
                  38);
        if (sweep >= 0 || width >= 0) {
            nb_append(line, "     FX PATCH ", 38);
            nb_hex(b, patch);
            nb_append(line, b, 38);
        } else if (row >= 0) {
            nb_append(line, "    ROW ", 38);
            nb_hex(b, row);
            nb_append(line, b, 38);
        }
    }
    if (target >= 0) {
        char label[40];
        nb_frame_pair(from, target);
        nb_frame_hint(arg, target, label);
        nb_foot(line, label);
    } else if (width >= 0) {
        nb_width_pair(from, width);
        nb_foot(line, "K4 SETS ROW WIDTH   PATCH STAYS AS IS");
    } else if (sweep >= 0) {
        char label[40];
        nb_sweep_pair(from, sweep);
        nb_sweep_label(sweep, label);
        nb_foot(line, label);
    } else if (nb_resync_cmd(at, arg)) {
        char label[40];
        nb_resync_tip(label, arg);
        nb_foot(line, label);
    } else if (at == FX_B) {
        char label[40];
        nb_chance_tip(label, arg, kit);
        nb_foot(line, label);
    } else
        nb_foot(line, tip[at]);
}
static void nb_phrase_view(void) {
    int ch = ed.channel, f = nb_chosen_phrase();
    uint16_t col = nb_accent(ch);
    NbLane *v = &player.v[ch];
    nb_col(14, "#", 0);
    nb_col(54, "NOTE", ed.knob == 0);
    nb_col(101, "INST", ed.knob == 1);
    nb_col(136, "CMD", ed.knob == 2);
    nb_col(169, "VAL", ed.knob == 3);
    cv_rect(0, 36, 186, 1, NB_RULE);
    int fx = 0, arg = 0, id = ed.brush[ch], kit = 0;
    for (int i = 0; i < 16; i++) {
        int y = 38 + i * 11, sel = i == ed.row;
        int play = v->running && v->phrase == f && v->row == i;
        nb_grid_base(i, i, sel, play, 187);
        NbCell r = f == 255 ? (NbCell){0, 255, 0, 0} : songdata.phrase[f][i];
        if (r.ins != 255)
            id = r.ins;
        int type = nb_type(&songdata, ch, id);
        char note[12], ins[4], cmd[2] = {nb_commands[r.fx], 0}, val[4];
        nb_name(note, r.note, type);
        if (type == KIT && r.note) {
            nb_strn(note, nb_hit_name(player.user, songdata.inst[id].kit[0], r.note >> 4), 3);
            nb_strn(note + 3, nb_hit_name(player.user, songdata.inst[id].kit[1], r.note & 15), 3);
        }
        nb_hex(ins, r.ins);
        nb_hex(val, r.arg);
        nb_grid_value(54, y, 55, note, r.note ? NB_WHITE : NB_GHOST, sel && ed.knob == 0);
        nb_grid_value(101, y, 32, r.ins == 255 ? "--" : ins, r.ins == 255 ? NB_GHOST : col,
                      sel && ed.knob == 1);
        nb_grid_value(136, y, 26, cmd, r.fx ? NB_CYAN : NB_GHOST, sel && ed.knob == 2);
        nb_grid_value(169, y, 31, r.fx || r.arg ? val : "--", r.fx || r.arg ? NB_GOLD : NB_GHOST,
                      sel && ed.knob == 3);
        if (sel) {
            fx = r.fx;
            arg = r.arg;
            kit = type == KIT;
        }
    }
    nb_rail();
    if (f == 255)
        nb_foot("EMPTY   REC + PLAY KEYS", "EDIT ALLOCATES A NEW PHRASE");
    else if (ed.range >= 0)
        nb_foot("BLOCK   K1 TRANSPOSE / K2 PATCH", "SEL+ENV COPY   SEL+FX CLEAR");
    else if (fx && (ed.knob >= 2 || (fx == FX_F && nb_frame_target(0) >= 0) ||
                    (fx == FX_W && nb_width_target(0, 0) >= 0) || (fx == FX_S && nb_sweep_target(0, 0) >= 0)))
        nb_fx_tip(fx, arg, ed.row, kit);
    else
        nb_fx_tip(0, 0, ed.row, 0);
}
static void nb_song_view(void) {
    int first = ed.song & ~15, ch = ed.channel;
    for (int i = 0; i < 4; i++) {
        int x = 51 + 52 * i;
        if (ch == i)
            cv_rect(x - 24, 24, 48, 12, NB_RULE);
        nb_mark(x - 20, 26, i, nb_is_muted(i) ? NB_GHOST : nb_accent(i));
        nb_center(x + 8, 27, nb_is_muted(i) ? "MUT" : chan_names[i], 0, NB_WHITE);
    }
    for (int i = 0; i < 16; i++) {
        int row = first + i, y = 38 + 11 * i;
        int sel = row == ed.song;
        nb_grid_base(i, row, sel, 0, 240);
        if ((songdata.mark[row >> 3] >> (row & 7)) & 1)
            cv_rect(2, y + 2, 3, 7, NB_GOLD);
        for (int j = 0; j < 4; j++) {
            NbLane *v = player.v + j;
            int c = songdata.song[row][j], x = 51 + j * 52;
            char t[3];
            nb_hex(t, c);
            uint16_t col = nb_is_muted(j) ? NB_GHOST : nb_accent(j);
            if (!sel && v->running && v->song == row)
                cv_rect(x - 23, y, 46, 11, NB_RULE);
            nb_grid_value(x, y, 46, c == 255 ? "--" : t, c == 255 ? NB_GHOST : col, sel && j == ch);
            if (v->running && v->song == row)
                nb_arrow(x - 21, y + 1, sel && j == ch ? NB_BG : NB_WHITE);
            if (v->queued == row || ((v->queued == -2) && row == v->song))
                cv_rect(x + 16, y + 2, 4, 7, NB_RED);
        }
    }
    if (ed.page == PG_LIVE)
        nb_foot("WHITE  SCENE      REC  LAUNCH LANE", "K1-4  TURN + QUEUE / - STOP");
    else
        nb_foot("K1-4  CHAINS    SEQ  OPEN CHAIN", "SEL+EDIT CLONE   SEL+SEQ LIVE");
}
static void nb_chain_view(void) {
    int c = nb_chosen_chain();
    NbLane *v = &player.v[ed.channel];
    nb_col(14, "#", 0);
    nb_col(47, "PHR", ed.knob == 0);
    nb_col(92, "TSP", ed.knob == 1);
    nb_col(146, "STEPS", 0);
    for (int i = 0; i < 16; i++) {
        int y = 38 + i * 11, sel = i == ed.link;
        nb_grid_base(i, i, sel, v->running && v->chain == c && v->link == i, 187);
        NbLink r = c == 255 ? (NbLink){255, 0} : songdata.chain[c][i];
        char buf[8];
        nb_hex(buf, r.phrase);
        nb_grid_value(47, y, 39, r.phrase == 255 ? "--" : buf, r.phrase == 255 ? NB_GHOST : NB_WHITE,
                      sel && ed.knob == 0);
        nb_hex(buf, (uint8_t)r.transpose);
        nb_grid_value(92, y, 39, r.phrase == 255 ? "--" : buf, r.transpose ? NB_GOLD : NB_GHOST,
                      sel && ed.knob == 1);
        for (int j = 0; j < 16; j++) {
            int x = 115 + 4 * j;
            int n = r.phrase == 255 ? 0 : songdata.phrase[r.phrase][j].note;
            int h = n ? 7 : 2;
            cv_rect(x, y + 9 - h, 3, h, n ? nb_accent(ed.channel) : NB_RULE);
        }
    }
    nb_rail();
    nb_foot("K1 PHRASE   K2 TRANSPOSE   EDIT OPEN", "K3 CHAIN    K4 TEMPO    SEL+EDIT COPY");
}
static void nb_table_view(void) {
    const int xs[6] = {44, 81, 115, 145, 179, 213};
    const char *const caps[6] = {"ENV", "TSP", "A", "VAL", "B", "VAL"};
    int hot = ed.knob + (ed.knob >= 2 ? ed.bank * 2 : 0);
    for (int i = 0; i < 6; i++)
        nb_col(xs[i], caps[i], hot == i);
    NbLane *v = player.v + ed.channel;
    cv_rect(xs[2 + ed.bank * 2] - 12, 35, 57, 1, nb_accent(ed.channel));
    for (int i = 0; i < 16; i++) {
        int y = 38 + i * 11, sel = i == ed.pos[PG_TABLE];
        NbTableCell t = songdata.table[ed.table][i];
        int live = v->active && v->table == ed.table;
        int left = live && ((v->table_row - 1) & 15) == i, right = live && ((v->table_right - 1) & 15) == i;
        nb_grid_base(i, i, sel, ed.bank ? right : left, 240);
        if (left)
            cv_rect(62, y + 2, 3, 7, NB_GOLD);
        if (right)
            cv_rect(160, y + 2, 3, 7, NB_CYAN);
        if (live && v->table_env_time > 0 && ((v->table_env_row - 1) & 15) == i)
            cv_rect(25, y + 2, 3, 7, NB_WHITE);
        for (int j = 0; j < 6; j++) {
            char buf[3];
            int n = ((uint8_t *)&t)[j];
            int on = n;
            if (j == 2 || j == 4) {
                buf[0] = nb_commands[n];
                buf[1] = 0;
            } else if (!j && (n & 15) == 15) {
                buf[0] = nb_digit(n >> 4);
                buf[1] = 'H';
                buf[2] = 0;
            } else {
                if (j == 3 || j == 5)
                    on |= j == 3 ? t.fx : t.fx2;
                nb_hex(buf, n);
            }
            nb_grid_value(xs[j], y, 29, on ? buf : (j == 2 || j == 4 ? "-" : "--"),
                          on ? (j < 2     ? NB_WHITE
                                : (j & 1) ? NB_GOLD
                                          : NB_CYAN)
                             : NB_GHOST,
                          sel && j == hot);
        }
    }
    NbTableCell *r = &songdata.table[ed.table][ed.pos[PG_TABLE]];
    int fx = ed.bank ? r->fx2 : r->fx;
    if (fx && hot >= 2)
        nb_fx_tip(fx, ed.bank ? r->arg2 : r->arg, ed.pos[PG_TABLE], 0);
    else
        nb_foot(ed.bank ? "ARP  CMD B     K1 ENV   K2 TRANSPOSE" : "ARP  CMD A     K1 ENV   K2 TRANSPOSE",
                ed.ins < 64 && nb_current_inst()->table == ed.table ? "SEL+ARP UNLINK    PRESETS TABLE"
                                                                    : "SEL+ARP LINK      PRESETS TABLE");
}
static void nb_groove_view(void) {
    uint8_t *groove = songdata.grooves[ed.groove];
    int end = 0;
    nb_col(46, "TICKS", 1);
    nb_col(118, "DURATION", 0);
    int sum = 0;
    for (int i = 0; i < 16; i++) {
        int y = 38 + i * 11, sel = i == ed.pos[PG_GROOVE];
        int n = groove[i];
        if (!n)
            end = 1;
        if (!end)
            sum += n;
        nb_grid_base(i, i, sel, 0, 179);
        char a[4];
        nb_hex(a, n);
        nb_grid_value(46, y, 36, n ? a : "--", end ? NB_GHOST : NB_WHITE, sel);
        int width = nb_min(18, n);
        for (int j = 0; j < width; j++)
            cv_rect(72 + 6 * j, y + 3, 5, 5, end ? NB_GHOST : j < 6 ? nb_accent(ed.channel) : NB_GOLD);
    }
    char b[12];
    cv_rect(182, 24, 58, 189, NB_DARK);
    nb_side_value(31, "DEFAULT", songdata.groove, 0);
    nb_center(211, 72, "SWING", 0, NB_DIM);
    int pair = ed.pos[PG_GROOVE] & 14;
    nb_int(b, 100 * groove[pair] / nb_max(1, groove[pair] + groove[pair + 1]));
    nb_append(b, "%", 10);
    nb_center(211, 86, b, 1, NB_GOLD);
    nb_center(211, 119, "TICKS", 0, NB_DIM);
    nb_int(b, sum);
    nb_center(211, 131, b, 1, NB_WHITE);
    nb_foot("K1 TICKS   K2 SWING   K3 SONG   K4 BPM", "PRESETS GROOVE    SEL+ARP APPLY");
}
static const char *const nb_pan_names[] = {"OFF", "LEFT", "RIGHT", "BOTH"};
static const char *const nb_types[] = {"PULSE", "WAVE", "KIT", "NOISE"};
static const char *nb_fmt(char *s, int id) {
    int n = nb_param_value(id);
    switch (id) {
    case PAR_TYPE:
        return nb_types[n];
    case PAR_DUTY:
        return width_name[n];
    case PAR_LENGTH:
        if (!n)
            return "HOLD";
        break;
    case PAR_OUTPUT:
        return nb_pan_names[n];
    case PAR_PITCH:
        return ((const char *[]){"FAST", "TICK", "STEP", "DRUM"})[n];
    case PAR_SAFE:
        return n ? "SAFE" : "FREE";
    case PAR_VIB:
        return ((const char *[]){"TRI-", "TRI+", "SAW-", "SAW+", "SQR-", "SQR+"})[n];
    case PAR_TABLE:
        if (n < 0)
            return "OFF";
        break;
    case PAR_CLOCK:
        return n ? "STEP" : "TICK";
    case PAR_VOLUME:
        return ((const char *[]){"OFF", "25%", "50%", "100%"})[n];
    case PAR_PLAY:
        return ((const char *[]){"MAN", "ONCE", "LOOP", "PONG"})[n];
    case PAR_KIT1:
    case PAR_KIT2:
        return nb_kits[n];
    case PAR_CLIP:
        return ((const char *[]){"HARD", "SOFT", "FOLD", "WRAP"})[n];
    case PAR_LOOP1:
    case PAR_LOOP2:
        return ((const char *[]){"OFF", "ON", "ATK"})[n];
    case PAR_SIZE1:
    case PAR_SIZE2:
        if (!n)
            return "ALL";
        break;
    case PAR_CHAR:
        nb_int(s, n + 1);
        return s;
    case PAR_NAME:
        s[0] = n == ' ' ? '_' : (char)n;
        s[1] = 0;
        return s;
    case PAR_TEMPO:
    case PAR_STEP:
        nb_int(s, n);
        return s;
    case PAR_SYNC:
        return ((const char *[]){"INT", "SEND", "USB", "TRS"})[n];
    case PAR_KEYS:
        return n ? "CH 1-4" : "OMNI";
    case PAR_VEL:
        return ((const char *[]){"FIXED", "PLAY", "WRITE"})[n];
    case PAR_DEEP:
        return n ? "DEEP" : "SLIM";
    case PAR_BRIGHT:
        nb_int(s, n * 100 / 16);
        nb_append(s, "%", 8);
        return s;
    case PAR_TIMING:
        return n == TIMER_CGB ? "CGB" : n == TIMER_DMG ? "DMG" : "EXACT";
    case PAR_USB_MODE:
        return n ? "6 CH" : "2 CH";
    case PAR_STEMS:
        return n ? "PRE" : "POST";
    case PAR_TRIM:
        return ((const char *[]){"-6 DB", "0 DB", "+6 DB"})[n];
    case PAR_RETURN:
        nb_int(s, n * 100 / 16);
        nb_append(s, "%", 8);
        return s;
    case PAR_THEME:
        return ((const char *[]){"CITRUS", "AMBER", "MINT"})[n];
    case PAR_TUNE:
    case PAR_PU2:
        nb_signed(s, n);
        return s;
    case PAR_TRANS:
    case PAR_HALF:
    case PAR_TOUCH:
    case PAR_FOLLOW:
    case PAR_SEND:
    case PAR_LISTEN:
        return n ? "ON" : "OFF";
    case PAR_SIGNAL:
        if (n == 3) {
            s[0] = 'W';
            s[1] = '.';
            nb_hex(s + 2, 240 + (ed.wave >> 4));
            return s;
        }
        return ((const char *[]){"SQR", "SAW", "TRI"})[n];
    case PAR_FILTER:
        return ((const char *[]){"LP", "HP", "BP", "ALL"})[n];
    case PAR_DIST:
        return ((const char *[]){"CLIP", "FOLD", "WRAP"})[n];
    case PAR_PHASE:
        return ((const char *[]){"PINCH", "WARP", "SYNC", "SYNC2"})[n];
    case PAR_PANIC:
        return "TURN";
    case PAR_SLOT:
        s[0] = (char)('A' + n);
        s[1] = 0;
        return s;
    case PAR_ACTION:
        return file_names[n];
    default:
        break;
    }
    nb_hex(s, n);
    return s;
}
static void nb_param_strip(int y, int row, int active) {
    uint16_t color = nb_accent(ed.channel);
    if (active) {
        cv_rect(0, y, 240, 30, NB_STRIPE);
        cv_rect(0, y, 3, 30, color);
    }
    for (int k = 0; k < 4; k++) {
        int x = k * 59 + 32, id = nb_parameter(ed.page, row, k);
        char buf[12];
        if (!id)
            continue;
        int focus = active && ed.knob == k;
        if (focus)
            cv_rect(x - 27, y + 1, 54, 28, color);
        nb_center(x, y + 5, nb_param_name[id], 0, focus ? NB_BG : active ? color : NB_DIM);
        const char *a = nb_fmt(buf, id);
        nb_center(x, y + 16, a, nb_strlen(a) < 7, focus ? NB_BG : NB_WHITE);
    }
}
// The unused fifth parameter row shows the noise generator itself.
static void nb_noise_display(uint16_t color) {
    const NbLane *v = &player.v[NOI];
    int code = ed.last[NOI];
    uint32_t flags = plat_lock();
    int on = v->active && v->inst == ed.ins && v->type == NOISE;
    int shape = v->tone.noise_live;
    int position = v->noise_position + 1;
    uint16_t bits = v->tone.lfsr;
    plat_unlock(flags);
    if (on)
        code = position;
    else {
        shape = nb_noise_shape(code);
        bits = 0;
    }
    cv_rect(5, 182, 230, 28, NB_DARK);
    int width = shape & 8 ? 7 : 15;
    char s[4];
    nb_note_label(s, code, NOISE);
    nb_center(31, 186, on ? "NOTE" : "LAST", 0, NB_DIM);
    nb_center(31, 198, s, 1, color);
    nb_center(86, 186, "NR43", 0, NB_DIM);
    nb_hex(s, shape);
    nb_center(86, 198, s, 1, NB_WHITE);
    nb_center(169, 186, width == 7 ? "7-BIT LFSR" : "15-BIT LFSR", 0, NB_DIM);
    for (int i = 0; i < width; i++)
        cv_rect(169 + (width / 2 - i) * 7 - 2, 198, 5, 8, bits & (1 << i) ? color : NB_RULE);
}
static void nb_noise_pairs(uint16_t color) {
    nb_px_text(8, 28, "NOISE PAIRS", 1, NB_WHITE);
    nb_px_text(168, 29, nb_current_inst()->safe ? "K2  SAFE" : "K2  FREE", 0, color);
    for (int mode = 0; mode < 2; mode++) {
        int x = 5 + mode * 117;
        nb_px_text(x + 4, 42, mode ? "7-BIT" : "15-BIT", 0, color);
        nb_px_text(x + 76, 42, "NR43", 0, NB_DIM);
        for (int j = 0; j < 8; j++) {
            int w = 2 * j + mode, note = nb_pair_note(w);
            int y = 53 + j * 16;
            int last = ed.last[NOI] == note, down = !!(ed.keys & NB_BIT(whitekeys[w]));
            uint16_t accent = down ? NB_GOLD : color;
            int lit = last || down;
            cv_rect(x, y, 113, 15, lit ? accent : j & 1 ? NB_STRIPE : NB_DARK);
            if (!lit && ed.last[NOI] == nb_pair_note(w ^ 1))
                cv_rect(x, y, 2, 15, color);
            char a[5];
            nb_int(a, w + 1);
            nb_center(x + 14, y + 4, a, 0, lit ? NB_BG : NB_DIM);
            nb_note_label(a, note, NOISE);
            nb_center(x + 48, y + 3, a, 1, lit ? NB_BG : NB_WHITE);
            nb_hex(a, nb_noise_shape(note));
            nb_center(x + 89, y + 4, a, 0, lit ? NB_BG : color);
        }
    }
    nb_noise_display(color);
    nb_foot("", "");
}
static void nb_wave_choices(const NbInst *v, uint16_t color) {
    int manual = v->play == MANUAL, selected = nb_wave_index(v);
    char pitch[4];
    nb_note_label(pitch, nb_note_code(ed.wave_pitch, WAVE), WAVE);
    nb_px_text(7, 29, manual ? "FRAME KEYS" : "SYNTH KEYS", 1, NB_WHITE);
    nb_center(141, 29, wave_mode[v->play], 1, color);
    nb_center(214, 29, pitch, 1, NB_GOLD);
    for (int w = 0; w < 16; w++) {
        int x = 5 + (w & 3) * 58, y = 45 + (w >> 2) * 32;
        int frame = nb_wave_choice(v, w), lit = w == selected;
        cv_rect(x, y, 56, 30, lit ? color : NB_DARK);
        nb_two(x + 4, y + 12, manual ? frame : w, 0, lit ? NB_BG : NB_DIM);
        nb_mini_wave(x + 19, y + 5, 32, 20, frame, lit ? NB_BG : color);
    }
    // Top tiles show the first frame of each synth. The lower scope
    // follows the actual frame sent to the DAC while this patch plays.
    const NbLane *lane = player.v + WAV;
    int active = lane->active && lane->type == WAVE && lane->inst == ed.ins;
    int frame = active ? lane->tone.ram_frame & 255 : v->frame;
    nb_px_text(8, 181, "START", 0, NB_DIM);
    nb_two(49, 180, v->frame, 1, color);
    nb_px_text(8, 197, active ? "RAM" : "KEY", 0, NB_DIM);
    nb_two(49, 196, active ? frame : selected, 1, NB_WHITE);
    nb_mini_wave(76, 178, 156, 31, frame, color);
    nb_foot("", "");
}
static void nb_params(void) {
    int pg = ed.page;
    uint16_t color = nb_accent(ed.channel);
    if (pg == PG_INST) {
        char buf[12];
        NbInst *v = nb_current_inst();
        if (ed.ins == 64) {
            nb_px_text(9, 40, "SPEECH", 2, NB_WHITE);
            nb_strn(buf, songdata.word[ed.word].name, 4);
            nb_px_text(9, 75, buf, 2, color);
            nb_param_strip(115, 0, 1);
            nb_foot("WAV ONLY   ENV EDITS THIS WORD", "PRESETS SELECTS AN INSTRUMENT");
            return;
        }
        if (nb_wave_keys() && (ed.buttons & NB_BIT(B_SEQ)) && !(ed.buttons & NB_BIT(B_SEL))) {
            nb_wave_choices(v, color);
            return;
        }
        if (nb_noise_keys() && (ed.buttons & NB_BIT(B_SEQ)) && !(ed.buttons & NB_BIT(B_SEL))) {
            nb_noise_pairs(color);
            return;
        }
        if (nb_pulse_keys() && (ed.buttons & NB_BIT(B_SEQ)) && !(ed.buttons & NB_BIT(B_SEL))) {
            nb_width_keys(v->duty, color);
            return;
        }
        nb_strn(buf, v->name, 5);
        nb_px_text(9, 34, buf, 2, color);
        if (v->type == WAVE)
            nb_mini_wave(94, 28, 135, 23, v->frame, color);
        else if (nb_pulse_keys() && ed.knob == 1)
            nb_width_line(92, 30, v->duty, 8, 17, 2, color);
        else if (v->type == KIT) {
            for (int i = 0; i < 2; i++) {
                const char *name = nb_kits[v->kit[i]];
                if (v->kit[i] == 3 && player.user && player.user->title[0]) {
                    nb_strn(buf, player.user->title, 6);
                    name = buf;
                }
                nb_px_text(i ? 173 : 91, 37, name, 1, i ? NB_GOLD : NB_CYAN);
            }
            nb_px_text(150, 37, "+", 1, NB_GHOST);
        } else {
            int x = 91, level = 0;
            for (int j = 0; j < 3; j++) {
                int next = v->env[j] >> 4;
                cv_line(x, 50 - level, x + 1, 50 - next, NB_WHITE);
                int width = nb_limit((v->env[j] & 15) * 3 + 22, 22, 46);
                int to = (v->env[j] & 15) ? (j == 2 ? 0 : v->env[j + 1] >> 4) : next;
                cv_line(x + 1, 50 - next, x + width, 50 - to, color);
                x += width;
                level = to;
            }
            nb_mark(214, 32, v->type == PULSE ? 0 : 3, NB_DIM);
        }
        for (int i = 0; i < nb_row_count(pg); i++)
            nb_param_strip(56 + 31 * i, i, ed.pos[pg] == i);
        if (v->type == NOISE)
            nb_noise_display(color);
        if (v->type != nb_voice_type(ed.channel) && !(v->type == KIT && ed.channel == WAV))
            nb_foot("PATCH / TRACK MISMATCH", "ALGORITHM TRACK   K1 TYPE ON ROW 1");
        else if (nb_wave_keys())
            nb_foot(v->play == MANUAL ? "K3 PLAY   SEQ + WHITE  PICK FRAME"
                                      : "K3 PLAY   SEQ + WHITE  PICK SYNTH",
                    "PRESETS PATCH    FX SYNTH    EDIT BACK");
        else if (nb_noise_keys())
            nb_foot("K2 SAFE / FREE    SEQ  NOISE PAIRS", "PRESETS PATCH   ENV SET   EDIT BACK");
        else if (nb_pulse_keys())
            nb_foot("K2 DUTY   SEQ + WHITE  TRY 4 WIDTHS", "PRESETS PATCH   ENV SET   EDIT BACK");
        else if (v->type == PULSE && ed.channel == PU1 && ed.pos[PG_INST] == 1 && ed.knob == 3) {
            char label[40];
            nb_sweep_label(v->sweep ^ 127, label);
            nb_foot(label, "K4 LOW   SEL+K4 HIGH   EDIT PHRASE");
        } else
            nb_foot("SELECT ROW   PRESETS PATCH   ENV SET", "SEL+KNOB COARSE     ARP TABLE");
    } else if (pg == PG_SYNTH) {
        for (int i = 0; i < 4; i++)
            nb_param_strip(26 + 31 * i, i, ed.pos[pg] == i);
        for (int i = 0; i < 4; i++) {
            int f = (ed.wave & 240) + i * 5;
            nb_center(31 + i * 59, 157, "", 0, NB_DIM);
            nb_two(24 + i * 59, 157, f, 0, NB_DIM);
            cv_rect(6 + i * 59, 186, 51, 1, NB_RULE);
            nb_mini_wave(6 + i * 59, 169, 51, 35, f, color);
        }
        nb_foot("A TO B  16 FRAMES   FX WAVE EDITOR", songdata.synth[ed.wave >> 4].signal == 3
                                                          ? "SEL+FX DRAW SOURCE    FX TO APPLY"
                                                          : "PRESETS BANK    SEL+EDIT CLONE");
    } else {
        char buf[24], t[10];
        nb_strn(buf, songdata.title, 8);
        nb_px_text(7, 27, buf, 1, color);
        nb_px_text(159, 27, "NIBBLE 1.0RC1", 1, NB_DIM);
        for (int i = 0; i < 5; i++)
            nb_param_strip(40 + 31 * i, i, ed.pos[pg] == i);
        nb_strn(buf, "CPU ", 23);
        nb_int(t, (int)plat_cpu_pct());
        nb_append(buf, t, 23);
        nb_append(buf, "%   XRUN ", 23);
        nb_int(t, (int)plat_xruns());
        nb_append(buf, t, 23);
        nb_px_text(7, 199, buf, 0, NB_DIM);
        nb_px_text(159, 199, plat_headphones() == 1 ? "HEADPHONES" : "SPEAKER", 0, NB_WHITE);
        if (ed.pos[pg] == 4)
            nb_foot("SEL+K1 CHANGES USB AND RECONNECTS", "1-2 MIX   3-6 PU1 PU2 WAV NOI");
        else
            nb_foot("GLO TAP BPM   SEL+GLO MIXER", "SEL+SAVE FILES    SAVE STORE PREFS");
    }
}
static void nb_wave_view(void) {
    int at = ed.pos[PG_WAVE];
    const uint8_t *wave = songdata.wave[ed.wave];
    uint16_t col = nb_accent(ed.channel);
    int range = ed.range >= 0;
    int drawing = (ed.buttons & (NB_BIT(B_SEQ) | NB_BIT(B_SEL))) == NB_BIT(B_SEQ);
    int wrote = drawing && ed.wave_entry;
    int point = wrote ? ed.wave_entry - 1 : at;
    int level = nb_packed(wave, point);
    nb_px_text(8, 30, range ? "FROM" : wrote ? "WROTE" : "SAMPLE", 0, NB_DIM);
    nb_two(51, 29, range ? ed.range : point, 1, NB_WHITE);
    nb_px_text(88, 30, "LEVEL", 0, NB_DIM);
    nb_two(124, 29, level, 1, col);
    nb_px_text(164, 30, range ? "TO" : wrote ? "NEXT" : "STEP", 0, NB_DIM);
    nb_two(208, 29, range ? ed.range_end : wrote ? at : prefs.step, 1, NB_GOLD);
    cv_rect(at < 16 ? 8 : 120, 46, 112, 130, NB_DARK);
    if (range)
        cv_rect(8 + nb_first() * 7, 46, (nb_last() - nb_first() + 1) * 7 - 1, 130, RGB(29, 54, 61));
    for (int i = 0; i < 16; i++)
        cv_rect(8, 51 + 8 * i, 224, 1, i % 4 ? NB_STRIPE : NB_RULE);
    cv_rect(119, 46, 1, 130, NB_RULE);
    for (int i = 0; i < 32; i++) {
        int x = 8 + i * 7, y = 51 + 8 * (15 - nb_packed(wave, i));
        int selected = range && i >= nb_first() && i <= nb_last();
        if (i == at)
            cv_rect(x, 46, 6, 130, NB_RULE);
        if (i > 0) {
            int last = 51 + 8 * (15 - nb_packed(wave, i - 1));
            cv_rect(x - 1, nb_min(last, y), 1, 1 + nb_max(last, y) - nb_min(last, y),
                    selected ? NB_CYAN : NB_DIM);
        }
        int ink = i == at ? NB_GOLD : i == point ? NB_WHITE : selected ? NB_CYAN : col;
        cv_rect(x, y - 2, 6, 5, ink);
        cv_rect(x, 180, 6, (i == at || i == point) ? 5 : 2,
                (i == point || i == at || selected) ? ink : NB_RULE);
        if (!drawing) {
            char digit[2] = {nb_digit(i), 0};
            nb_px_text(x + 1, 194, digit, 0,
                       i == at           ? NB_GOLD
                       : selected        ? NB_CYAN
                       : ((i ^ at) & 16) ? NB_GHOST
                                         : NB_DIM);
        }
    }
    if (drawing) {
        for (int i = 0; i < 16; i++) {
            int x = 8 + i * 14;
            char digit[2] = {nb_digit(i), 0};
            cv_rect(x, 190, 12, 16, i == level ? col : i < level ? NB_RULE : NB_DARK);
            nb_center(x + 6, 194, digit, 1, i == level ? NB_BG : i < level ? NB_WHITE : NB_DIM);
        }
    } else {
        cv_rect(at < 16 ? 8 : 120, 205, 111, 2, col);
    }
    nb_foot("K1 LEVEL  K2 FRAME  K3 BIAS  K4 SPIN", ed.source_bank ? "SEQ DRAW     FX APPLY AND RETURN"
                                                    : range        ? "SEQ+WHITE  RAMP     SELECT  UNMARK"
                                                                   : "SEQ+WHITE  DRAW       FX  SYNTH");
}
static void nb_word_view(void) {
    NbWord *w = songdata.word + ed.word;
    char b[8];
    nb_strn(b, w->name, 4);
    nb_col(14, "#", 0);
    nb_col(56, "PHONE", 1);
    nb_col(106, "TIME", 0);
    nb_px_text(165, 63, b, 2, nb_accent(WAV));
    nb_px_text(163, 96, "ENV", 1, NB_WHITE);
    nb_px_text(163, 111, "RETURN", 1, NB_DIM);
    for (int i = 0; i < 16; i++) {
        int sel = ed.pos[PG_WORD] == i;
        int y = 38 + 11 * i;
        nb_grid_base(i, i, sel, 0, 146);
        nb_grid_value(56, y, 49, nb_phones[w->phone[i]], w->phone[i] ? NB_WHITE : NB_GHOST, sel && !ed.knob);
        nb_hex(b, w->duration[i]);
        nb_grid_value(106, y, 37, w->phone[i] || w->duration[i] ? b : "--", NB_GOLD, sel && ed.knob == 1);
    }
    nb_foot("K1 PHONE  K2 TICKS  K3-4 NAME", "PRESETS WORD    PLAY A KEY TO HEAR");
}
static void nb_mixer_view(void) {
    static const char *const names[] = {"LEVEL", "OUTPUT", "MUTE", "SOLO"};
    int mode = ed.pos[PG_MIX];
    for (int c = 0; c < 4; c++) {
        int x = 5 + 58 * c;
        uint16_t color = nb_accent(c);
        if (nb_is_muted(c))
            color = NB_GHOST;
        nb_center(x + 27, 35, chan_names[c], 1, color);
        cv_rect(x, 52, 54, 80, NB_DARK);
        for (int j = 0; j < 15; j++) {
            int y = 126 - 5 * j;
            cv_rect(x + 15, y, 20, 3, j < songdata.gain[c] ? color : NB_RULE);
            cv_rect(x + 38, y, 5, 3, (int)player.peak[c] > j * 30480 ? NB_WHITE : NB_RULE);
        }
        for (int j = 0; j < 4; j++) {
            int y = 136 + j * 18;
            const char *t;
            char v[3];
            nb_hex(v, songdata.gain[c]);
            if (!j)
                t = v;
            else if (j == 1)
                t = nb_pan_names[songdata.pan[c]];
            else if (j == 2)
                t = player.mute & (1 << c) ? "MUTE" : "ON";
            else
                t = player.solo == c ? "SOLO" : "--";
            if (j == mode)
                cv_rect(x, y, 54, 16, nb_accent(c));
            nb_center(x + 27, y + 4, t, 1, j == mode ? NB_BG : NB_DIM);
        }
    }
    char line[38] = "K1-4  ";
    nb_append(line, names[mode], 37);
    nb_append(line, "     AMP ", 37);
    nb_append(line, nb_amp_names[songdata.amp], 37);
    nb_foot(line, "SEL+GLO CHIP CHECK     SEL+K4 AMP");
}
static void nb_check_view(void) {
    int id = check.id;
    uint32_t age = check.age;
    int playing = check.running;
    uint16_t color = check.color ? NB_CYAN : NB_LIME;
    nb_px_text(7, 31,
               playing ? (age >= CHECK_ON ? "GAP"
                          : check.all     ? "ALL SEVEN"
                                          : "SINGLE")
                       : "CHIP CHECK",
               1, color);
    nb_px_text(130, 31, "AMP", 1, NB_DIM);
    nb_px_text(163, 31, nb_amp_names[check.amp], 1, NB_WHITE);
    for (int i = 0; i < CHECK_COUNT; i++) {
        const NbReading *r = readings + i;
        int y = 48 + i * 18, sel = id == i;
        uint16_t hue = nb_accent(r->channel);
        cv_rect(0, y, 240, 17, sel ? color : NB_DARK);
        cv_rect(0, y, 4, 17, hue);
        char number[4];
        nb_int(number, i + 1 + 8 * check.color);
        nb_center(16, y + 5, number, 1, sel ? NB_BG : NB_DIM);
        nb_px_text(32, y + 5, chan_names[r->channel], 1, sel ? NB_BG : hue);
        nb_px_text(76, y + 5, r->name, 1, sel ? NB_BG : NB_WHITE);
        nb_px_text(165, y + 5, r->label, 1, sel ? NB_BG : NB_DIM);
    }
    cv_rect(7, 179, 226, 4, NB_RULE);
    if (playing)
        cv_rect(7, 179, 1 + nb_min(225, (int)age * 225 / CHECK_ON), 4, color);
    nb_center(120, 195, "1-8 DMG   9-16 CGB   BLACK STOP", 0, NB_WHITE);
    nb_foot("PLAY ALL / STOP     GLO MIXER", "K1 TEST   K2 CHIP   K3 AMP   K4 PLAY");
}
static void nb_file_view(void) {
    char b[16];
    nb_strn(b, songdata.title, 8);
    nb_px_text(10, 33, b, 2, NB_WHITE);
    cv_rect(10 + 12 * ed.which_char, 50, 10, 2, NB_GOLD);
    nb_px_text(137, 37, ed.dirty ? "UNSAVED" : "PROJECT", 1, ed.dirty ? NB_GOLD : NB_DIM);
    for (int i = 0; i < 4; i++) {
        int y = 60 + i * 24;
        uint16_t col = ed.slot == i ? nb_accent(ed.channel) : NB_DARK;
        if (prefs.slot == i && ed.slot != i)
            col = NB_STRIPE;
        uint16_t fg = ed.slot == i ? NB_BG : NB_WHITE;
        cv_rect(6, y, 228, 22, col);
        char let[2] = {(char)('A' + i), 0};
        nb_px_text(13, y + 6, let, 1, fg);
        uint8_t head[16];
        int occupied = plat_file_size(&nb_files[i]) == (int)sizeof(NbProject) &&
                       !plat_file_read(&nb_files[i], 0, head, sizeof head);
        if (occupied) {
            nb_strn(b, (const char *)head + 8, 8);
            nb_px_text(46, y + 6, b, 1, fg);
        } else
            nb_px_text(46, y + 6, "EMPTY", 1, ed.slot == i ? NB_BG : NB_GHOST);
        if (prefs.slot == i)
            nb_px_text(175, y + 7, "CURRENT", 0, fg);
    }
    nb_param_strip(173, 0, 1);
    nb_foot("K1 SLOT   K2 ACTION   K3-4 RENAME", "SAVE CONFIRM   EDIT BACK TO PHRASE");
}
static const char *const nb_help_pages[][9] = {
    {"FIRST NOTES", "PLAY       START / STOP", "REC        ARM STEP OR LIVE", "KEYS       PLAY / WRITE",
     "SELECT     MOVE ROW", "PRESETS    PICK PATCH", "ALGORITHM  PICK TRACK", "1-4        NOTE INS FX VALUE",
     "SEL+PLAY   LOOP PHRASE"},
    {"PAGES", "HOME       SONG", "SEQ        CHAIN", "EDIT       PHRASE", "ENV        INSTRUMENT",
     "ARP        TABLE / CMD A-B", "LFO        GROOVE", "FX         SYNTH / WAVE", "GLO        PROJECT"},
    {"STEP PADS", "SEQ+WHITE  STAMP OR ERASE", "SEL+WHITE  GO TO ROW", "TWO WHITES SELECT RANGE",
     "SEL+REC    WRITE K00", "SEL+KNOB   BIGGER STEPS", "SEL+SELECT MOVE FOUR ROWS", "SEL+ALGO   TEMPO",
     "SEL+PRESET RECORD STRIDE"},
    {"EDITING", "HOLD SEL AND PRESS", "ENV        COPY ROW / BLOCK", "LFO        PASTE", "FX         CLEAR",
     "EDIT       CLONE / NEW", "OCT-       UNDO", "OCT+       REDO", "HOME       BOOKMARK IN SONG"},
    {"PLAY LIVE", "SEL+SEQ    LIVE MODE", "WHITE      LAUNCH SCENE", "REC        QUEUE ONE CHAIN",
     "K1-4       + QUEUE / - STOP", "QUEUE TWO TIMES FOR PHRASE", "BLACK 1-4  SELECT TRACK",
     "BLACK 5-8  MUTE TRACK", "BLACK 9    SOLO"},
    {"SOUND", "ENV        EDIT PATCH", "SELECT     ROW OF KNOBS", "ENV AGAIN  APPLY PATCH",
     "ARP        EDIT TABLE", "SEL+ARP    LINK / UNLINK", "FX         SYNTH / WAVE", "LFO        GROOVE",
     "SEL+ARP    APPLY GROOVE"},
    {"MIX AND MIDI", "SEL+GLO    MIXER", "SELECT     LEVEL PAN MUTE SOLO", "K1-4       FOUR TRACKS",
     "GLO        SETTINGS", "GLO AGAIN  TAP TEMPO", "SYNC       INT SEND USB TRS",
     "IN         OMNI OR CH 1-4", "PANIC      GLO ROW 2 K4"},
    {"PROJECTS", "SAVE       QUICK SAVE", "SEL+SAVE   FILES", "K1         CHOOSE A-D",
     "K2         LOAD SAVE NEW", "K3 K4      NAME LETTER", "SAVE       CONFIRM", "SAVE TWICE TO REPLACE",
     "STOP BEFORE WRITING"}};
static void nb_help_view(void) {
    int i = ed.pos[PG_HELP];
    const char *const *p = nb_help_pages[i];
    nb_px_text(8, 32, p[0], 1, nb_accent(ed.channel));
    for (int k = 0; k < 8; k++)
        cv_rect(154 + k * 10, 34, 7, 5, k == i ? NB_LIME : NB_RULE);
    for (int j = 1; j < 9; j++) {
        int y = 55 + (j - 1) * 19;
        if (j & 1)
            cv_rect(0, y - 4, 240, 18, NB_DARK);
        nb_px_text(6, y, p[j], nb_strlen(p[j]) > 28 ? 0 : 1, NB_WHITE);
    }
    nb_foot("SELECT TURN PAGE      SEL BACK", "NIBBLE   FM-1 / 1.0 RC1");
}
static void nb_display(void) {
    if (!ed.need)
        return;
    cv_begin(240, 240, NB_BG);
    nb_header();
    switch (ed.page) {
    case PG_SONG:
    case PG_LIVE:
        nb_song_view();
        break;
    case PG_CHAIN:
        nb_chain_view();
        break;
    case PG_PHRASE:
        nb_phrase_view();
        break;
    case PG_TABLE:
        nb_table_view();
        break;
    case PG_GROOVE:
        nb_groove_view();
        break;
    case PG_INST:
    case PG_PROJECT:
    case PG_SYNTH:
        nb_params();
        break;
    case PG_WAVE:
        nb_wave_view();
        break;
    case PG_CHECK:
        nb_check_view();
        break;
    case PG_MIX:
        nb_mixer_view();
        break;
    case PG_FILES:
        nb_file_view();
        break;
    case PG_WORD:
        nb_word_view();
        break;
    case PG_HELP:
        nb_help_view();
        break;
    }
    // A full logical canvas avoids tearing. Merge adjacent changed bands before
    // sending to the panel. The panel's DMA may read a band until cv_begin.
    int first = -1;
    for (int band = 0; band <= 20; band++) {
        int dirty = 0;
        if (band < 20) {
            const uint16_t *r = cv_px + band * 12 * 240;
            uint32_t hash = 2166136261u;
            for (int i = 0; i < 12 * 240; i++)
                hash = (hash ^ r[i]) * 16777619u;
            dirty = ed.need_all || ed.last_screen[band] != hash;
            ed.last_screen[band] = hash;
        }
        if (dirty && first < 0)
            first = band;
        if (!dirty && first >= 0) {
            lcd_blit(0, (uint32_t)(first * 12), 240, (uint32_t)((band - first) * 12),
                     cv_px + first * 12 * 240);
            first = -1;
        }
    }
    ed.need = ed.need_all = 0;
    ed.drew_ms = plat_ms();
}
