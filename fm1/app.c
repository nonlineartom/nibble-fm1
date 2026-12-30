// SPDX-License-Identifier: MPL-2.0
// FM-1 main loop adapter. fm1-base includes this file from its board and host
// builds. Only this translation unit knows how the controls or LCD are wired.
#include "nibble.h"
#define NB_BIT(n) (1u << (n))
enum {
    PG_SONG,
    PG_CHAIN,
    PG_PHRASE,
    PG_INST,
    PG_TABLE,
    PG_GROOVE,
    PG_SYNTH,
    PG_WAVE,
    PG_PROJECT,
    PG_MIX,
    PG_LIVE,
    PG_FILES,
    PG_WORD,
    PG_HELP,
    PG_CHECK,
    PG_COUNT
};
enum { FILE_LOAD, FILE_SAVE, FILE_NEW, FILE_TEST, FILE_CLEAN, FILE_WAVES, FILE_SWEEP, FILE_COUNT };
enum { PAGE_SONG, PAGE_CHAIN, PAGE_PHRASE, PAGE_TABLE, PAGE_GROOVE, PAGE_WAVE, PAGE_CLIP_NONE };
typedef struct {
    uint8_t tag[4], slot, step, sync, thru, pressure, velocity, bright, listen;
    int8_t octave;
    uint8_t color, midi_track, autofollow;
    uint8_t multitrack, stem_pre, stem_trim, usb_return;
} NbPrefs;
// The FM-1 reports each physical key independently. Keep the pitch
// and instrument from the strike even if octave or track changes later.
typedef struct {
    uint8_t key, channel, midi, pitch, inst, velocity;
    int16_t table;
} NbHeldKey;
typedef struct {
    int page, previous, channel, song, link, row, ins, table, groove, wave, word, knob, bank;
    int pos[PG_COUNT], brush[4], last[4], slot, file, which_char, confirm, armed, dirty;
    int source_bank, noise_base, wave_pitch;
    uint8_t source_snapshot[16];
    int brush_selected, range, range_page, range_end, anchor, sel_used, seq_used, wave_entry, held_count;
    int last_tap, tempo_timer, played, need, need_all, generation, kit_ok, ready;
    int xrun, pot, pitchwheel;
    NbHeldKey held[27];
    int transfer, transfer_pos, transfer_end, action, edit_kind, file_dirty;
    uint32_t buttons, keys, toast_end, confirm_end, revision, drew_ms, seq_time, alt_time;
    uint32_t tap_time, voice_led[4], last_meter[4], last_screen[20], last_disp, clock_ms;
    char message[40], context[40];
    uint8_t clipboard[32][6], clip_page, clip_n, clip_ch;
} NbUi;
static NbProject songdata PLAT_POOL;
static NbEngine player;
static NbUi ed;
static NbPrefs prefs;
static NbKit userkit PLAT_POOL;
static union {
    NbProject song;
    NbKit kit;
    uint8_t bytes[sizeof(NbProject)];
} incoming PLAT_POOL;
static volatile uint8_t paused_dsp;
static const uint8_t whitekeys[16] = PLAT_WHITE_KEYS;
static const uint8_t blackkeys[11] = PLAT_BLACK_KEYS;
static const char *const chan_names[] = {"PU1", "PU2", "WAV", "NOI"};
static const char *const pg_names[] = {"SONG",   "CHAIN", "PHRASE", "INSTR",   "TABLE",
                                       "GROOVE", "SYNTH", "WAVE",   "PROJECT", "MIXER",
                                       "LIVE",   "FILES", "WORD",   "HELP",    "CHECK"};
static const char *const file_names[] = {"LOAD",  "SAVE AS",  "NEW",     "BIT TEST",
                                         "CLEAN", "KEYWAVES", "PU1SWEEP"};
static int nb_string_eq(const char *a, const char *b) {
    while (*a && *a == *b) {
        a++;
        b++;
    }
    return *a == *b;
}
static int nb_strn(char *dest, const char *src, int cap) {
    int i = 0;
    if (src)
        for (; i < cap && src[i]; i++)
            dest[i] = src[i];
    dest[i] = 0;
    return i;
}
static int nb_strlen(const char *s) {
    int i = 0;
    while (s && s[i])
        i++;
    return i;
}
static void nb_append(char *dest, const char *src, int cap) {
    int len = nb_strlen(dest);
    if (len < cap)
        nb_strn(dest + len, src, cap - len);
}
static int nb_chosen_chain(void) {
    return songdata.song[ed.song][ed.channel];
}
static int nb_chosen_phrase(void) {
    int c = nb_chosen_chain();
    return c == NB_NONE ? NB_NONE : songdata.chain[c][ed.link].phrase;
}
static int nb_chosen_inst(void) {
    int f = nb_chosen_phrase();
    int id = f < 255 ? songdata.phrase[f][ed.row].ins : NB_NONE;
    return id == NB_NONE ? ed.brush[ed.channel] : id;
}
static NbInst *nb_current_inst(void) {
    return &songdata.inst[ed.ins < 64 ? ed.ins : 2];
}
static void nb_force(void) {
    ed.need_all = ed.need = 1;
}
static void nb_notice(const char *a, const char *b) {
    nb_strn(ed.message, a, 38);
    if (b && *b) {
        nb_append(ed.message, " ", 38);
        nb_append(ed.message, b, 38);
    }
    ed.toast_end = plat_ms() + 1180u;
    ed.need = 1;
    if (ann_on())
        ann_say(ed.message, 0, ANN_NOW);
}
void app_say(const char *a, const char *b) {
    nb_notice(a, b);
}
void app_redraw(void) {
    nb_force();
}
void nb_out(uint8_t status, uint8_t a, uint8_t b) {
    uint32_t cin = status >= 0xf8 ? 15 : status >> 4;
    uint32_t packet = cin | ((uint32_t)status << 8) | ((uint32_t)a << 16) | ((uint32_t)b << 24);
    plat_midi_out(packet);
}
#ifndef PLAT_HOST
static volatile uint32_t block_t24, block_frame;
#endif
#include "check.h"
void app_render(int32_t *lr, uint32_t n, uint32_t master) {
#ifndef PLAT_HOST
    block_t24 = plat_ticks24();
    block_frame = player.frames;
#endif
    int16_t *out = 0;
#if PLAT_USB_CH == 4
    static int16_t taps[4 * APP_BLOCK];
    uint32_t run = 0;
    int16_t *ring = prefs.multitrack && n <= APP_BLOCK ? plat_usb_ch(0, &run) : 0;
    if (ring && run)
        out = taps;
#endif
    if (paused_dsp) {
        nb_zero(lr, n * 2u * sizeof *lr);
        if (out)
            nb_zero(out, n * 4u * sizeof *out);
    } else if (ed.page == PG_CHECK) {
        nb_check_render(lr, n, master, out);
        player.frames += n;
    } else
        nb_render_stems(&player, &songdata, lr, n, master, out);
#if PLAT_USB_CH == 4
    // A USB ring wrap can fall inside a single audio block. Channels 1
    // and 2 are written by the platform after the synth returns.
    for (uint32_t off = 0; ring && run && off < n;) {
        if (run > n - off)
            run = n - off;
        for (uint32_t j = 0; j < run; j++)
            for (int ch = 0; ch < 4; ch++)
                ring[j * PLAT_USB_CH_STRIDE + ch] = taps[4 * (off + j) + ch];
        off += run;
        if (off < n)
            ring = plat_usb_ch(off, &run);
    }
#endif
}
void app_panic(void) {
    nb_check_stop();
    ed.held_count = 0;
    uint32_t f = plat_lock();
    nb_stop(&player);
    for (int ch = 0; ch < 4; ch++)
        player.v[ch].wheel = 0;
    player.dc[0] = player.dc[1] = 0;
    plat_unlock(f);
}
static void nb_display(void);
static void nb_leds(void);
static void nb_page(int pg);
static void read_panel(int role);
static void read_entry(int ch, int row, int id, int note);
#include "store.h"
#include "editor.h"
#include "panel.h"
#include "screen.h"
#include "reader.h"
#ifdef PLAT_HOST
#include "probe.h"
#endif
