// SPDX-License-Identifier: MPL-2.0
// Nibble's file, editing and audio types. The synth and transport are independent of the panel.
#pragma once
#include <stdint.h>

enum {
    NB_VOICES = 4,
    NB_ROWS = 16,
    NB_CHAINS = 128,
    NB_PHRASES = 255,
    NB_INST = 64,
    NB_TABLES = 32,
    NB_GROOVES = 32,
    NB_SYNTHS = 16,
    NB_WAVES = 256,
    NB_WORDS = 14,
    NB_PHONES = 60, // Code 00 ends the word, 01..3B select speech sounds.
    NB_KITS = 4,
    NB_HITS = 15,
    NB_RATE = 44100,
    NB_WAVE_HZ = 2097152,  // One step of the wave timer every two clocks.
    NB_PULSE_HZ = 1048576, // One step of the Game Boy pulse timer every four clocks.
    NB_SLOTS = 4,
    NB_NONE = 255,
    NB_CUT = 254,
    NB_SPEECH = 64,
    NB_KIT_BYTES = 0x4000 - 0x60
};
enum { PU1, PU2, WAV, NOI };
enum { PULSE, WAVE, KIT, NOISE, SPEECH };
enum { FAST, TICK, STEP, DRUM };
enum { MANUAL, ONCE, LOOP, PINGPONG };
enum {
    FX_NONE,
    FX_A,
    FX_B,
    FX_C,
    FX_D,
    FX_E,
    FX_F,
    FX_G,
    FX_H,
    FX_K,
    FX_L,
    FX_M,
    FX_O,
    FX_P,
    FX_R,
    FX_S,
    FX_T,
    FX_V,
    FX_W,
    FX_Z,
    FX_COUNT
};
enum { MODE_SONG, MODE_CHAIN, MODE_PHRASE, MODE_LIVE };
enum { CLOCK_INT, CLOCK_OUT, CLOCK_USB, CLOCK_TRS };
enum { TIMER_EXACT, TIMER_DMG, TIMER_CGB };
enum { NB_BLANK, NB_BIT_TEST, NB_KEY_WAVES, NB_PULSE_SWEEP };
enum { AMP_DMG, AMP_POCKET, AMP_COLOR, NB_AMPS };

// All persisted fields are single bytes, including the little-endian CRC of bytes [8, end).
typedef struct {
    uint8_t note, ins, fx, arg;
} NbCell; // note 0 = blank, FE = kill, 1..97 = C2..C10 pulse, C1..C9 wave
typedef struct {
    uint8_t phrase;
    int8_t transpose;
} NbLink;
typedef struct {
    uint8_t env;
    int8_t transpose;
    uint8_t fx, arg, fx2, arg2;
} NbTableCell;
typedef struct {
    char name[5];
    uint8_t type, env[3], length, pan, duty, sweep, pitch, vibrato, rate, transpose;
    uint8_t fine;
    int8_t pu2;
    uint8_t table, step, frame, play, speed, frames, loop, level, safe;
    uint8_t kit[2], clip, half;
} NbInst;
typedef struct {
    uint8_t offset[2], size[2], loop[2], cart_kit[2]; // imported kit ID plus one, zero uses local choice
} NbSlice;
typedef struct {
    uint8_t signal, filter, dist, phase;
    uint8_t start[6], end[6]; // gain, cutoff, Q, bias, limit, phase
} NbSynth;
typedef struct {
    char name[4];
    uint8_t phone[16], duration[16];
} NbWord;
typedef struct {
    uint8_t magic[4], crc[4];
    char title[8];
    uint8_t tempo; // 00..27 means 256..295, 28..FF is 40..255
    int8_t transpose;
    uint8_t groove, gain[4], pan[4], instrument[4], deep;
    uint8_t edited[16], timing, amp, reserved[14];
    uint8_t song[256][4];
    uint8_t mark[32];
    NbLink chain[128][16];
    NbCell phrase[255][16];
    NbInst inst[64];
    NbSlice slice[64];
    NbTableCell table[32][16];
    uint8_t grooves[32][16]; // zero terminates the cycle
    uint8_t wave[256][16];   // nybble pair, most significant first
    NbSynth synth[16];
    NbWord word[14];
} NbProject;
typedef struct {
    uint8_t magic[4], crc[4];
    char name[15][4];
    uint8_t ends[15][2]; // cumulative number of samples in little-endian order
    uint8_t data[NB_KIT_BYTES];
    char title[6];
} NbKit;
typedef char nb_project_fits[(sizeof(NbProject) <= 0x8000 - 32 && sizeof(NbInst) == 32) ? 1 : -1];
typedef char nb_kit_layout[(sizeof(NbKit) == 16392) ? 1 : -1];

static inline int nb_limit(int x, int lo, int hi) {
    return x < lo ? lo : x > hi ? hi : x;
}
static inline int nb_min(int x, int y) {
    return x < y ? x : y;
}
static inline int nb_max(int x, int y) {
    return x > y ? x : y;
}
static inline int nb_wrap(int x, int n) {
    int r = x % n;
    return r < 0 ? r + n : r;
}
static inline int nb_bpm(uint8_t b) {
    return b < 40 ? b + 256 : b;
}
static inline int nb_signed4(int n) {
    return (n & 7) - (n & 8);
}
static inline int nb_packed(const uint8_t *p, int i) {
    return (p[i >> 1] >> ((i & 1) ? 0 : 4)) & 15;
}
static inline void nb_pack(uint8_t *p, int i, int value) {
    int sh = (i & 1) ? 0 : 4;
    p[i >> 1] = (uint8_t)((p[i >> 1] & ~(15 << sh)) | ((value & 15) << sh));
}
static inline int nb_hit_end(const NbKit *k, int i) {
    return i < 0 ? 0 : k->ends[i][0] + 256 * k->ends[i][1];
}
static inline int nb_voice_type(int ch) {
    return ch < 2 ? PULSE : ch == WAV ? WAVE : NOISE;
}
static inline int nb_type(const NbProject *p, int ch, int i) {
    if (ch != WAV)
        return nb_voice_type(ch);
    if (i == NB_SPEECH)
        return SPEECH;
    return i < NB_INST && p->inst[i].type == KIT ? KIT : WAVE;
}

// As in the cartridge, the same phrase sounds an octave lower on channel 3.
// Keep the stored number independent of the channel to preserve shared phrases.
static inline int nb_sound_note(int code, int type) {
    if (type == PULSE || type == WAVE)
        return nb_limit(code, 1, 97) + (type == WAVE ? 23 : 35);
    return code;
}
static inline int nb_note_code(int midi, int type) {
    if (type == PULSE || type == WAVE)
        return nb_limit(midi - (type == WAVE ? 23 : 35), 1, 97);
    return midi;
}

void nb_note_label(char buf[4], int n, int type);
int nb_noise_shape(int code);
void nb_zero(void *p, uint32_t n);
void nb_copy(void *to, const void *from, uint32_t n);
uint32_t nb_crc(const void *p, uint32_t n);
void nb_seal(void *p, uint32_t n);
int nb_valid(const NbProject *p);
int nb_kit_valid(const NbKit *k);
void nb_init(NbProject *p, int demo);
void nb_preset(NbInst *v, int type);
void nb_generate(NbProject *p, int bank);
int nb_free(const NbProject *p, int kind, uint8_t *taken);
int nb_clone(NbProject *p, int kind, int source, int deep);
int nb_ensure(NbProject *p, int row, int ch, int link, int phrase);
int nb_clean(NbProject *p);
int nb_used(const NbProject *p, int kind, int index);
enum { OBJ_CHAIN, OBJ_PHRASE, OBJ_INST, OBJ_TABLE, OBJ_SYNTH };
extern const int8_t nb_sine[256];
extern const int8_t bank_low[1024], bank_high[1024], bank_part[1120];
extern const char *const nb_commands;
extern const char *const nb_fx_name[FX_COUNT];
extern const char *const nb_phones[NB_PHONES];
extern const char *const nb_kits[NB_KITS];
const char *nb_hit_name(const NbKit *k, int kit, int n);

// One monophonic oscillator per hardware channel. Musical time is in ticks.
// Pitch and phase are quantised separately, so a bend still goes through the chip's pitch steps.
typedef struct {
    // Noise uses the high 14 bits of Q17 phase as a free-running divisor
    // counter. Its period and event deadlines count 2 MHz clocks x NB_RATE.
    uint32_t phase, inc, noise_period;
    uint32_t noise_grid, noise_wait, noise_retrigger;
    int32_t noise_lag; // Signed sub-sample offset of the paired NR44 write.
    uint32_t restart;
    uint32_t timer_left;  // Timer ticks remaining times NB_RATE. Reload only at overflow.
    uint32_t reload_part; // Fractional time of the high frequency write plus one, or zero for frame timing.
    uint16_t reload_wait, reload_old;
    uint16_t sweep_at, sweep_old; // A timer reload can fall before a sweep inside this sample.
    uint16_t lfsr;
    uint8_t profile, noise_latch, muted_osc, env_strobe, noise_live, noise_tick, noise_bit, noise_history,
        noise_pair, pulse_latch, wave_hold, wave_gate, pulse_half, sweep_confirm;
    int level, env_stage, env_time, env_rate, env_dest;
    int shape, sweep_time, sweep_period, divisor, sweep_shadow, length, length_enabled;
    int frame, frame_pos, frame_dir, frame_time;
    int ram_frame, ram_ready, ram_wait, ram_clock, ram_period, ram_remainder, ram_bias, ram_lag;
    // A phrase and each table column can copy a frame in one tick.
    int ram_delta[2];
    uint16_t ram_cost;
    uint8_t ram_next[2], ram_count, ram_column;
    int pos[2], end[2], start[2], lo[2], hi[2], kit_period;
    uint32_t kit_clock;
    uint8_t kit_frame[16], kit_load, sample[2];
    int word, phone, phone_time;
    uint8_t speech_id, speech_pos, speech_ready, speech_wait, speech_active, speech_released;
    // Cached Fourier coefficients for the top of the WAV range.
    int partial[5][2], mean, spectrum, spectrum_shift;
    uint8_t waveform[16];
    // A DMG trigger can alter the hardware RAM copy without changing the instrument.
    uint8_t wave_ram[16], ram_glitch, ram_pending, ram_early, sweep_write;
} NbTone;
// A fresh allophone is timed differently when the last transfer from
// its predecessor fell in the immediately preceding interrupt.
enum { SPEECH_WAIT, SPEECH_RUN, SPEECH_CHANGE, SPEECH_BOUNDARY, SPEECH_BRIEF };
// PU1 S adds to the stored instrument nibbles independently. Bit 7
// is disconnected on NR10. The low nibble never carries into pace.
static inline int nb_sweep_next(int sweep, int arg) {
    return ((sweep + (arg & 0x70)) & 0x70) | ((sweep + arg) & 15);
}
// Processor machine cycles from the instrument trigger to a second
// trigger on the same row. S with an envelope rate writes the level
// once more. E paired with a length reloads the length counter.
static inline int nb_trigger_gap(int ch, int sweep, int env) {
    if (sweep)
        return env & 15 ? 406 : 356;
    return ch == PU1 ? 347 : ch == PU2 ? 357 : 390;
}
static inline int nb_trigger_samples(int ch, int sweep, int env, int model) {
    int clocks = nb_trigger_gap(ch, sweep, env);
    int color = model == TIMER_CGB;
    // Color starts the first PU1 sweep a frame into the renderer's phase.
    int round = sweep && color ? NB_PULSE_HZ - 1 : NB_PULSE_HZ / 2;
    return (clocks * (color ? NB_RATE / 2 : NB_RATE) + round) / NB_PULSE_HZ;
}
// 0 before the first timer clock, 1 when off, 2 when on.
static inline int nb_duty(int width, uint32_t step) {
    static const uint8_t duty[] = {0x01, 0x81, 0x87, 0x7e};
    return 1 + ((duty[width] >> (7 - (step & 7))) & 1u);
}
// The Game Boy latches a byte of wave RAM. Triggering uses the upper
// nibble of the old latch until the first timer expiry, then sample 1.
static inline int nb_wave_latched(const NbTone *t, const NbProject *p) {
    if (t->wave_hold)
        return t->wave_hold - 1;
    const uint8_t *ram = t->ram_glitch ? t->wave_ram : p->wave[t->ram_frame & 255];
    return ram[(t->phase >> 20) & 15] >> 4;
}
static inline void nb_wave_prime(NbTone *t, int old, int fraction) {
    t->phase = 0;
    // PERIOD=$7E0 for the first step, plus three trigger clocks. In
    // hardware modes center an unobserved write within its audio frame
    // and allow another half frame for the DAC filter. fraction is the
    // timing error of a scheduled refresh in Q16 samples, -65535..0.
    t->ram_glitch = 0;
    t->wave_gate = t->profile == TIMER_CGB ? 29 : 23;
    t->wave_hold = t->profile ? old + 1 : 0;
    t->timer_left = t->profile ? 35 * NB_RATE + NB_WAVE_HZ + 32 * fraction : 32 * NB_RATE;
}
// Direct F commands, note attacks and previews bypass the animation queue.
static inline void nb_wave_load(NbTone *t, int frame, int old) {
    t->ram_frame = t->frame = frame & 255;
    t->ram_ready = t->ram_frame;
    t->ram_wait = t->ram_clock = t->ram_remainder = t->ram_bias = t->ram_lag = 0;
    t->ram_pending = t->ram_early = t->ram_count = 0;
    nb_wave_prime(t, old, 0);
}
typedef struct {
    int32_t delta[128], sum;
    int last;
    uint8_t cursor, bias;
} NbDac;
enum { OSC_PLAY, OSC_KILLED, OSC_GATED };
enum { VIB_OFF, VIB_RUNNING, VIB_ARMED };
typedef struct {
    int running, song, chain, link, phrase, transpose, row, tick, duration, groove, gi, need_row;
    int queued, fast_queue, hops, slide_origin;
    int active, inst, note, type, velocity, live_key, pressure, release, gate;
    int bend, wheel, bend_rate, noise_fraction, slide, slide_rate, slide_to, slide_base, slide_wait, pitch,
        detune;
    int arp, arp_step, arp_cursor, vib, vib_state, vib_phase, rate, kill, retrig, retrig_t, retrig_vol;
    int noise_position, noise_previous;
    int resync, resync_t, resync_pos, last_fx, last_arg, delay, overdue;
    NbCell pending;
    NbInst voice;
    NbSlice slice;
    int table, table_row, table_right, table_time, table_groove, table_gi, table_trans, table_env,
        table_env_row, table_env_time;
    int table_loops[2][16], table_last[2], table_arg[2];
    NbTone tone;
    // During a staggered write the current ticker already owns the new
    // note. Continue the previous oscillator through the same DAC.
    struct {
        NbTone tone;
        int wait, velocity, level, duty, pan, negate;
        uint32_t clocked;
    } prior;
    NbDac dac;
    int midi_note;
} NbLane;
// NR32 has just two volume bits. Table envelopes select the same four
// shifts as an E command, even for a hex amplitude greater than three.
static inline int nb_wave_level(const NbLane *v) {
    return v->table_env >= 0 ? (v->table_env & 3) : v->voice.level;
}
typedef struct {
    NbLane v[4];
    int playing, mode, focus, bpm, master[2], mute, solo, sync, midi_out, sent, ext_idle, ext_pulses;
    int grid_wait, sweep_phase;
    uint32_t pulse_frame[24];
    unsigned pulse_read;
    uint8_t attacks, attack_cmd[4], attack_arg[4], first_mask, repeats, powered;
    int8_t first_lead;
    uint8_t apu_delay, vibrato_writes, origin, cut_mask, env_delay, env_updates, short_irq, video_slot,
        video_busy;
    uint32_t elapsed, phase, fast, hw, ticks, random, frames, beat, last_clock, env_advance;
    int start_row, start_link, start_phrase;
    float dc[2], amp_dc[2], gain;
    float stem_dc[4];
    int stem_pre, stem_trim;
    uint32_t peak[4], rev;
    const NbKit *user;
} NbEngine;
void nb_tone_on(NbLane *v, const NbProject *p, const NbKit *k, int ch, int note, uint32_t hw);
int nb_drum_index(int div);
// The speed increases by an extra pitch unit every four detents.
static inline int nb_bend_step(int rate) {
    int x = rate < 0 ? -rate : rate;
    int groups = (x + 3) >> 2;
    int step = groups * (x - 2 * (groups - 1));
    return rate < 0 ? -step : step;
}
int nb_bend_cycles(const NbLane *v, int ch, int command, int argument);
void nb_tone_pitch(NbLane *v, int ch);
void nb_tone_tie(NbLane *v, int ch);
void nb_tone_frame(NbLane *v, const NbProject *p, uint32_t fast, int ch);
void nb_tone_env(NbLane *v);
void nb_tone_hw(NbLane *v, int ch, int sweep_tick);
void nb_tone_slice(NbLane *v, const NbKit *k);
int nb_kit_clip(int sum, int clip);
void nb_kit_seek(NbLane *v, int delta);
void nb_kit_loop(NbLane *v, int arg);
void nb_tone_sweep(NbLane *v);
void nb_tone_period(NbTone *t, int divisor, int wave);
void nb_tone_noise(NbTone *t, int shape);
void nb_noise_start(NbLane *v, int time, int delay, int second, int fraction);
void nb_tone_amp(NbLane *v, int arg);
void nb_tone_strobe(NbLane *v, int ch);
int nb_sample(NbLane *v, const NbProject *p, const NbKit *k, int ch);
void nb_reset(NbEngine *e, const NbProject *p);
void nb_start(NbEngine *e, const NbProject *p, int mode, int focus, int row, int link, int phrase);
void nb_stop(NbEngine *e);
void nb_queue(NbEngine *e, const NbProject *p, int ch, int row);
void nb_key_preview(NbEngine *e, const NbProject *p, int ch, int note, int inst, int key, int vel, int table);
void nb_key_on(NbEngine *e, const NbProject *p, int ch, int note, int inst, int key, int vel);
void nb_key_off(NbEngine *e, int key);
int nb_join_record(NbEngine *e, const NbProject *p, int ch, int song, int source);
void nb_monitor(NbEngine *e, const NbProject *p, int ch, int patch);
void nb_pressure(NbLane *v, int ch, int pressure);
// FM-1 timestamps MIDI at 24 MHz. Convert relative to the last audio
// block, including across timer wrap. Eight milliseconds of lookahead
// lets the main loop finish an LCD update without moving the beat.
static inline uint32_t nb_clock_frame(uint32_t frame, uint32_t now, uint32_t arrival) {
    int ticks = nb_limit((int32_t)(arrival - now), -240000, 240000);
    return frame + (uint32_t)nb_max(0, ((ticks + 192000) * 147 + 40000) / 80000);
}
void nb_pulse_at(NbEngine *e, uint32_t frame);
void nb_pulse(NbEngine *e, const NbProject *p);
void nb_tick(NbEngine *e, const NbProject *p);
void nb_render(NbEngine *e, const NbProject *p, int32_t *lr, uint32_t n, uint32_t master);
// The optional buffer takes four interleaved mono voices, independent of stereo monitoring.
void nb_render_stems(NbEngine *e, const NbProject *p, int32_t *lr, uint32_t n, uint32_t master,
                     int16_t *stems);
void nb_out(uint8_t status, uint8_t a, uint8_t b); // implemented by the board or test harness
