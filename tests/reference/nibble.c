// SPDX-License-Identifier: MPL-2.0
// Exercise the same sequencer and synthesizer objects linked into the device.
#include "nibble.h"
#include <stddef.h>
static NbProject project;
static NbEngine engine;
static int channel;
static int32_t out[2 * 44100 * 12];
void nb_out(uint8_t s, uint8_t a, uint8_t b) {
    (void)s;
    (void)a;
    (void)b;
}

void prepare(int ch, int code, int duty, int env, int fx, int arg, int params) {
    // Isolate consecutive cases, including a tone after a repeated phrase.
    // Avoid regenerating a blank synth bank for thousands of short probes.
    static NbProject blank;
    if (!blank.magic[0])
        nb_init(&blank, 0);
    project = blank;
    channel = ch;
    for (int i = 0; i < 4; i++)
        project.song[0][i] = i == ch ? 0 : 255;
    project.chain[0][0].phrase = 0;
    project.phrase[0][0] = (NbCell){code, ch, fx, arg};
    nb_preset(&project.inst[ch], nb_voice_type(ch));
    NbInst *v = &project.inst[ch];
    v->duty = duty;
    v->env[0] = env;
    v->vibrato = params & 7;
    v->pitch = (params >> 3) & 3;
    for (int i = 0; i < 32; i++)
        nb_pack(project.wave[0], i, i < 16 ? i : 31 - i);
    project.tempo = 128;
    project.timing = 0;
    project.amp = AMP_DMG;
    nb_reset(&engine, &project);
    engine.gain = 1;
    nb_start(&engine, &project, MODE_SONG, ch, 0, 0, 0);
}
void output_profile(int amp) {
    project.amp = nb_limit(amp, 0, NB_AMPS - 1);
}
int32_t *render(int n) {
    if (n < 1 || n > 44100 * 3)
        return NULL;
    nb_render(&engine, &project, out, n, 4096);
    return out;
}
int probe(int mode) {
    NbLane *v = &engine.v[channel];
    switch (mode) {
    case 1:
        return v->tone.divisor;
    case 2:
        return v->tone.shape;
    case 3:
        return v->tone.env_rate;
    case 4:
        return ~v->voice.sweep & 127;
    case 5:
        return v->voice.pan;
    case 6:
        return v->tone.level;
    case 7:
        return v->active;
    case 8:
        return v->voice.duty;
    case 9:
        return v->voice.level;
    case 10:
        return v->pitch;
    case 11:
        return v->row;
    case 12:
        return v->duration;
    default:
        return -1;
    }
}
int until_row(void) {
    int row = engine.v[channel].row;
    for (int n = 1; n <= 20000; n++) {
        nb_render(&engine, &project, out, 1, 4096);
        if (engine.v[channel].row != row)
            return n;
    }
    return -1;
}

void nb_timer_mode(int mode, int groove) {
    project.timing = mode;
    project.grooves[0][0] = groove;
    project.grooves[0][1] = 0;
    for (int i = 1; i < 16; i++)
        project.phrase[0][i] = (NbCell){34, 0, 0, 0};
}
void project_tempo(int bpm, int mode, int groove) {
    prepare(PU1, 34, 2, 240, 0, 0, 1);
    nb_timer_mode(mode, groove);
    project.tempo = bpm & 255;
    nb_start(&engine, &project, MODE_SONG, PU1, 0, 0, 0);
}
// A bare pulse-channel check against independent DMG-01 calibration recordings.
// NR12 passes through the firmware E command, including its rate quantisation.
void calibration(int nr10, int nr11, int nr12, int nr13, int nr14) {
    prepare(0, 34, nr11 >> 6, 240, 0, 0, 1);
    nb_tick(&engine, &project);
    NbLane *v = engine.v;
    v->running = 0;
    engine.playing = 0;
    engine.phase = 0;
    v->voice.sweep = (~nr10) & 127;
    nb_tone_period(&v->tone, 2048 - ((nr14 & 7) * 256 + nr13), 0);
    nb_tone_amp(v, nr12);
    nb_tone_sweep(v);
    v->tone.length = nr14 & 64 ? 64 - (nr11 & 63) : 0;
}
void noise_calibration(int nr41, int nr42, int nr43, int nr44) {
    prepare(3, 49, 0, 240, 0, 0, 1);
    project.timing = TIMER_DMG;
    nb_tick(&engine, &project);
    NbLane *v = &engine.v[3];
    v->running = 0;
    engine.playing = 0;
    engine.phase = 0;
    nb_tone_noise(&v->tone, nr43);
    nb_tone_amp(v, nr42);
    v->tone.length = nr44 & 64 ? 64 - (nr41 & 63) : 0;
}

int play_export(const void *bytes, int n) {
    if (n != sizeof project)
        return 0;
    nb_copy(&project, bytes, n);
    if (!nb_valid(&project))
        return 0;
    channel = 0;
    nb_reset(&engine, &project);
    engine.gain = 1;
    nb_start(&engine, &project, MODE_SONG, 0, 0, 0, 0);
    return engine.playing;
}
int observed(int ch) {
    const NbLane *v = &engine.v[ch];
    if (!v->active)
        return -1;
    return ch == NOI ? v->tone.shape : v->tone.divisor;
}

const uint8_t *generate_bank(const uint8_t *s) {
    nb_copy(project.synth, s, sizeof(NbSynth));
    nb_generate(&project, 0);
    return project.wave[0];
}
const uint8_t *custom_bank(int bank, const uint8_t *src, const uint8_t *s) {
    nb_copy(project.wave[240 + bank], src, 16);
    nb_copy(project.synth + bank, s, sizeof(NbSynth));
    nb_generate(&project, bank);
    return project.wave[bank * 16];
}
void tune(int n) {
    project.inst[channel].fine = (uint8_t)n;
}
void wave_setup(int frame, int play, int speed, int last, int loop, int fx, int arg, int row) {
    prepare(2, 34, 2, 0xf0, 0, 0, 1);
    project.phrase[0][1] = (NbCell){0, 255, 0, 0};
    project.phrase[0][row].fx = fx;
    project.phrase[0][row].arg = arg;
    NbInst *s = project.inst + 2;
    s->frame = frame;
    s->play = play;
    s->speed = speed;
    s->frames = last;
    s->loop = loop;
}
int wave_probe(void) {
    NbLane *v = &engine.v[2];
    nb_tick(&engine, &project);
    return v->active ? v->tone.frame : -1;
}

// Play through the public rendering entry point. Log the actual timer after
// each modulation update, including duplicate values near the target.
void slide_setup(int ch, int pitch, int a, int b, int arg, int reset) {
    prepare(ch, a, 2, 240, 0, 0, 1 | (pitch << 3));
    project.timing = 1;
    project.phrase[0][1] = (NbCell){b, reset ? ch : NB_NONE, FX_L, arg};
    nb_render(&engine, &project, out, 1, 4096);
    until_row();
}
int slide_value(int first) {
    NbLane *v = engine.v + channel;
    int clocked = v->voice.pitch == TICK;
    if (first && clocked)
        return v->tone.divisor;
    if (!v->slide_rate)
        return -1;
    uint32_t old_ticks = engine.ticks;
    for (int n = 0; n < 1000; n++) {
        uint32_t old = engine.fast;
        nb_render(&engine, &project, out, 1, 4096);
        if (clocked ? engine.ticks != old_ticks : engine.fast < old)
            return v->tone.divisor;
    }
    return -2;
}

void sequence_setup(const void *cells, const void *table, const void *grooves, int enable, int step,
                    int rate) {
    prepare(0, 13, 2, 240, 0, 0, 1);
    nb_copy(project.phrase[0], cells, sizeof project.phrase[0]);
    nb_copy(project.table[0], table, sizeof project.table[0]);
    nb_copy(project.grooves, grooves, 32);
    project.inst[0].table = enable ? 0 : NB_NONE;
    project.inst[0].step = step;
    project.inst[0].rate = rate;
    project.inst[0].pitch = TICK;
}
int sequence_step(void) {
    nb_tick(&engine, &project);
    NbLane *v = engine.v;
    int amp = v->active ? (v->table_env < 0 ? v->tone.level : v->table_env) : 0;
    int div = amp ? v->tone.divisor : 0;
    int master = engine.master[0] * 16 + engine.master[1];
    return div | (amp << 12) | (master << 16) | (v->voice.pan << 24) | (v->voice.duty << 26);
}

void noise_setup(const void *cells, int vibrato, int rate, int safe) {
    prepare(3, 49, 2, 240, 0, 0, vibrato);
    nb_copy(project.phrase[0], cells, sizeof project.phrase[0]);
    project.inst[3].rate = rate;
    project.inst[3].safe = safe;
}
int noise_tick(void) {
    // Nothing advances the noise oscillator between two calls here.
    // Sentinel phase lets the test observe trigger decisions independently.
    engine.v[NOI].tone.phase = 1;
    nb_tick(&engine, &project);
    return observed(NOI) | ((engine.v[NOI].tone.phase == 0) << 8);
}

void pulse_setup(int ch, int env1, int env2, int env3, int arg, int rate, int next) {
    prepare(ch, 25, 2, env1, 0, 0, 1);
    project.inst[ch].env[1] = env2;
    project.inst[ch].env[2] = env3;
    project.inst[ch].rate = rate;
    project.phrase[0][1] = (NbCell){0, 255, arg < 0 ? FX_NONE : FX_R, (uint8_t)arg};
    project.phrase[0][2] = (NbCell){0, 255, next < 0 ? FX_NONE : FX_R, (uint8_t)next};
}
int pulse_level(void) {
    NbLane *v = &engine.v[channel];
    if (!engine.ticks)
        nb_tick(&engine, &project);
    else
        nb_tone_env(v);
    return v->tone.level;
}
int pulse_tick(void) {
    nb_tick(&engine, &project);
    return engine.v[channel].tone.level;
}

// Return the active flag once per audio frame. A second impulse tests that
// expiry of a length timer leaves the register's enable bit set.
const uint8_t *gate_probe(int ch, int period, int model, int count, int second) {
    static uint8_t state[44100];
    if (count < 1 || count > (int)sizeof state)
        return NULL;
    prepare(ch, ch == NOI ? 60 : 34, 2, 0xf0, FX_NONE, 0, 1);
    project.inst[ch].length = period;
    project.timing = model;
    project.phrase[0][1] = second ? project.phrase[0][0] : (NbCell){0, 255, 0, 0};
    nb_start(&engine, &project, MODE_SONG, ch, 0, 0, 0);
    for (int i = 0; i < count; i++) {
        nb_render(&engine, &project, out, 1, 4096);
        state[i] = engine.v[ch].active;
    }
    return state;
}

// Load the caller's own packed test signal, independent of any cartridge data.
void custom_wave(const uint8_t *ram, int level) {
    nb_copy(project.wave[0], ram, 16);
    project.inst[WAV].level = level;
}

const uint16_t *sweep_probe(int note, int nr10, int model, int count, int fx) {
    static uint16_t period[44100];
    if (count < 1 || count > 44100)
        return NULL;
    prepare(0, note, 2, 0xf0, fx < 0 ? FX_NONE : FX_S, fx < 0 ? 0 : fx, 1);
    project.inst[0].sweep = nr10 ^ 0x7f;
    project.timing = model;
    nb_start(&engine, &project, MODE_SONG, PU1, 0, 0, 0);
    for (int i = 0; i < count; i++) {
        nb_render(&engine, &project, out, 1, 4096);
        period[i] = engine.v[PU1].active ? engine.v[PU1].tone.divisor : 0;
    }
    return period;
}

// The Project tempo determines the phase of the first frame-sequencer
// clock even though the hardware length and sweep frequencies are fixed.
int tempo_sweep_start(int bpm, int model) {
    project_tempo(bpm, model, 6);
    int offset = engine.hw + (model == TIMER_CGB ? 256 : 0);
    // Convert the internal 256 Hz accumulator back to 2 MHz clocks,
    // adding back the fractional write latency used by the renderer.
    return (((2 - engine.sweep_phase) * NB_RATE - offset) * 8192 + NB_RATE / 2) / NB_RATE +
           (model == TIMER_CGB ? 1 : 2);
}
const uint16_t *tempo_gate(int ch, int bpm, int model, int count, int length) {
    static uint16_t state[44100];
    if (count < 1 || count > 44100 || (ch != PU1 && ch != PU2 && ch != NOI))
        return NULL;
    prepare(ch, ch == NOI ? 60 : 25, 2, 0xf0, FX_NONE, 0, 1);
    project.inst[ch].length = length;
    if (ch == PU1)
        project.inst[ch].sweep = 0x1f ^ 127;
    project.timing = model;
    project.tempo = bpm;
    nb_start(&engine, &project, MODE_SONG, ch, 0, 0, 0);
    for (int i = 0; i < count; i++) {
        nb_render(&engine, &project, out, 1, 4096);
        state[i] = engine.v[ch].active ? (ch == PU1 ? engine.v[ch].tone.divisor : 1) : 0;
    }
    return state;
}

// Follow the PU1 timer and stereo mixer of the installed project
// together so the sweep display cannot shift one relative to the other.
int32_t *pulse_timers(int frames, uint16_t *dst) {
    if (!dst || frames < 1 || frames > 3 * NB_RATE)
        return NULL;
    const NbLane *v = engine.v + PU1;
    for (int i = 0; i < frames; i++) {
        nb_render(&engine, &project, out + 2 * i, 1, 4096);
        dst[i] = v->active ? v->tone.divisor : 0;
    }
    return out;
}

// Read the real renderer across a 16-row S sweep test. Record latched
// NR10 and live NR52/divider together, including notes that overflow at
// the first trigger and might be restarted by the second.
int sweep_rows(int model, int nr10, int code, int repeat, const uint8_t *cmd, int32_t dst[16][6]) {
    prepare(PU1, code, 0, 0xf0, FX_S, cmd[0], 1);
    project.inst[0].sweep = nr10 ^ 0x7f;
    project.timing = model;
    project.grooves[0][0] = 1;
    project.grooves[0][1] = 0;
    for (int i = 1; i < 16; i++)
        project.phrase[0][i] = (NbCell){repeat ? code : 0, repeat ? 0 : NB_NONE, FX_S, cmd[i]};
    nb_start(&engine, &project, MODE_SONG, PU1, 0, 0, 0);
    const NbLane *v = engine.v;
    int start = -1;
    for (int i = 0; i < 15000; ++i) {
        uint32_t t = engine.ticks;
        nb_render(&engine, &project, out, 1, 4096);
        if (!engine.ticks || engine.ticks > 16)
            return 0;
        int32_t *d = dst[engine.ticks - 1];
        if (engine.ticks != t) {
            start = i;
            d[0] = i;
            d[1] = v->voice.sweep ^ 127;
            d[2] = v->active ? v->tone.divisor : 0;
            d[3] = -1;
        }
        if (d[3] < 0 && !v->tone.sweep_write) {
            d[3] = i;
            d[4] = v->voice.sweep ^ 127;
        }
        if (i - start == 35) {
            d[5] = v->active ? v->tone.divisor : 0;
            if (engine.ticks == 16)
                return 1;
        }
    }
    return 0;
}

int transpose_probe(int ch, int note, int chain, int song, int enabled) {
    prepare(ch, note, 2, 0xf0, 0, 0, 1);
    project.transpose = song;
    project.chain[0][0].transpose = chain;
    project.inst[ch].transpose = enabled;
    nb_start(&engine, &project, MODE_SONG, ch, 0, 0, 0);
    nb_render(&engine, &project, out, 1, 4096);
    return observed(ch);
}

// Expose the frame actually reaching the DAC, independent of the logical
// sequence position. A marker bank records a different value in each frame.
const uint8_t *wave_transfers(int note, int rate, int model, int count, const uint8_t *bank, int tempo) {
    static uint8_t selected[88200];
    if (count < 1 || count > (int)sizeof selected)
        return NULL;
    wave_setup(0, LOOP, rate, 15, 0, FX_NONE, 0, 0);
    project.phrase[0][0].note = note;
    project.timing = model;
    nb_copy(project.wave, bank, 256);
    project.tempo = (uint8_t)tempo;
    nb_start(&engine, &project, MODE_SONG, WAV, 0, 0, 0);
    for (int i = 0; i < count; i++) {
        nb_render(&engine, &project, &out[2 * i], 1, 4096);
        selected[i] = engine.v[WAV].tone.ram_frame;
    }
    return selected;
}
// Observe completed 16-byte speech transfers, including identical adjacent
// blocks. Record the time and logical sound only. The payload is original.
int speech_transfers(int model, int tempo, int groove, int samples, const uint8_t *word,
                     int32_t events[][3]) {
    if (samples < 1 || samples > (int)(sizeof out / sizeof *out / 2))
        return -1;
    prepare(WAV, 1, 2, 0xf0, 0, 0, 1);
    project.phrase[0][0].ins = NB_SPEECH;
    project.timing = model;
    project.grooves[0][0] = groove;
    project.grooves[0][1] = 0;
    project.tempo = (uint8_t)tempo;
    for (int i = 0; i < 16; i++) {
        if (word[i * 2] >= NB_PHONES)
            return -2;
        project.word[0].phone[i] = word[i * 2];
        project.word[0].duration[i] = word[i * 2 + 1];
    }
    nb_start(&engine, &project, MODE_SONG, WAV, 0, 0, 0);
    NbLane *v = &engine.v[WAV];
    int count = 0;
    for (int i = 0; i < samples; i++) {
        int write = v->tone.speech_wait == 1;
        nb_render(&engine, &project, &out[2 * i], 1, 4096);
        if (write && v->active && v->tone.speech_active && v->tone.speech_wait == 0) {
            events[count][0] = i;
            events[count][1] = v->tone.speech_id;
            events[count++][2] = v->tone.divisor;
        }
    }
    return count;
}
const int32_t *wave_listen(void) {
    return out;
}
void wavetable_setup(int level, const uint8_t *envelopes) {
    prepare(WAV, 34, 2, 0xF0, 0, 0, 1);
    project.inst[WAV].table = 0;
    project.inst[WAV].level = level;
    nb_zero(project.table[0], sizeof project.table[0]);
    for (int i = 0; i < 16; i++)
        project.table[0][i].env = envelopes[i];
}
int wavetable_level(void) {
    nb_tick(&engine, &project);
    return nb_wave_level(&engine.v[WAV]);
}
void noise_tempo(int bpm) {
    project.tempo = (uint8_t)bpm;
}
void player_model(int timer, int safe) {
    project.timing = timer;
    project.inst[channel].safe = safe;
    nb_start(&engine, &project, MODE_SONG, channel, 0, 0, 0);
}

void repeated(int ch, int code, int duty, int groove, int mode) {
    prepare(ch, code, duty, 240, 0, 0, 1);
    nb_timer_mode(mode, groove);
    for (int j = 0; j < 16; j++)
        project.phrase[0][j] = (NbCell){code, ch, 0, 0};
    nb_start(&engine, &project, MODE_SONG, ch, 0, 0, 0);
}
// Apply all sixteen W arguments on real phrase rows. Capture the voice
// after dispatch and count hardware attacks rather than consulting patch data.
int width_phrase(int timer, int ch, int duty, int base, int held, uint8_t output[32]) {
    if ((unsigned)ch > 1 || (unsigned)duty > 3 || (unsigned)base > 240 || !output)
        return 0;
    prepare(ch, 34, duty, 240, 0, 0, 1);
    nb_timer_mode(timer, 1);
    for (int r = 0; r < 16; r++) {
        int fresh = !held || !r;
        project.phrase[0][r] = (NbCell){fresh ? 34 : 0, fresh ? ch : NB_NONE, FX_W, base + r};
    }
    nb_start(&engine, &project, MODE_SONG, ch, 0, 0, 0);
    int n = 0;
    for (int i = 0; i < 15000 && n < 16; i++) {
        nb_render(&engine, &project, out, 1, 4096);
        if (engine.ticks > (unsigned)n) {
            const NbLane *v = &engine.v[ch];
            if (!v->active || v->row != n)
                return 0;
            output[n] = v->voice.duty;
            output[16 + n] = (engine.attacks >> ch) & 1;
            n++;
        }
    }
    return n;
}
void chord(int mask, int mode, const uint8_t *cmds) {
    nb_init(&project, 0);
    project.timing = mode;
    for (int c = 0; c < 4; c++) {
        if (!(mask & (1 << c)))
            continue;
        int phrase = nb_ensure(&project, 0, c, 0, 1);
        // Use exactly the same flat F0 patches as attack_test.strike().
        if (c != WAV)
            project.inst[c].env[0] = 0xf0;
        if (c < WAV)
            project.inst[c].duty = 2;
        project.phrase[phrase][0] = (NbCell){c == NOI ? 58 : 34, c, cmds[c * 2], cmds[c * 2 + 1]};
    }
    nb_reset(&engine, &project);
    nb_start(&engine, &project, MODE_SONG, PU1, 0, 0, 0);
    nb_tick(&engine, &project);
}
int channel_start(int ch) {
    return engine.v[ch].active ? engine.v[ch].prior.wait : -1;
}

// Same tap as the USB driver, with the device's default PRE / 0 dB
// setting. The bench checks these words against the binary USB stream.
const int16_t *render_taps(int n) {
    static int16_t taps[4 * 4096];
    if (n < 1 || n > 4096)
        return NULL;
    nb_render_stems(&engine, &project, out, n, 4096, taps);
    return taps;
}

/* Feed a silent bank to the normal KIT path. Only the total hit length
 * is shared with the reference. Retain frame times and timer periods. */
int kit_probe(const uint8_t *config, int blocks, int *time, int *period, int capacity) {
    static NbKit testbank;
    if (capacity <= 0 || capacity > 512 || blocks < 1 || blocks > 700)
        return -1;
    for (int j = 0; j < blocks * 16; j++)
        testbank.data[j] = 0x88;
    for (int i = 0; i < 15; i++) {
        testbank.ends[i][0] = (uint8_t)(blocks * 32);
        testbank.ends[i][1] = (uint8_t)(blocks * 32 >> 8);
    }
    nb_init(&project, 0);
    project.timing = config[0];
    project.tempo = 128;
    project.song[0][WAV] = 0;
    project.chain[0][0].phrase = 0;
    project.phrase[0][0] = (NbCell){0x10, WAV, config[1], config[2]};
    NbInst *v = &project.inst[WAV];
    nb_preset(v, KIT);
    v->kit[0] = 3;
    v->pitch = config[3];
    v->vibrato = config[4];
    v->half = config[5];
    v->fine = config[6];
    project.slice[WAV].offset[0] = config[7];
    project.slice[WAV].size[0] = config[8];
    project.slice[WAV].loop[0] = config[9];
    nb_reset(&engine, &project);
    engine.user = &testbank;
    nb_start(&engine, &project, MODE_SONG, WAV, 0, 0, 0);
    int frames = 0;
    NbLane *voice = engine.v + WAV;
    for (int i = 0; i < 132300 && frames < capacity; i++) {
        int transfer = i == 0 || voice->tone.kit_load;
        nb_render(&engine, &project, out, 1, 4096);
        if (!voice->active)
            break;
        if (transfer) {
            time[frames] = i;
            period[frames++] = voice->tone.divisor;
        }
    }
    return frames;
}

// Compare the real playback path at audio rate, including cases where
// the fast interrupt and a second attack fall in the same output frame.
const uint8_t *level_probe(int ch, int code, int env, int efx, int timer, int groove, int count) {
    static uint8_t levels[44100];
    if (count < 1 || count > (int)sizeof levels)
        return NULL;
    prepare(ch, code, 2, env, 0, 0, 1);
    project.timing = timer;
    project.grooves[0][0] = (uint8_t)groove;
    project.grooves[0][1] = 0;
    for (int i = 0; i < 16; i++) {
        int hit = i < 3;
        project.phrase[0][i] =
            (NbCell){hit ? code : 0, hit ? ch : 255, hit && efx >= 0 ? FX_E : FX_NONE, efx < 0 ? 0 : efx};
    }
    nb_start(&engine, &project, MODE_SONG, ch, 0, 0, 0);
    for (int i = 0; i < count; ++i) {
        nb_render(&engine, &project, out, 1, 4096);
        NbLane *v = engine.v + ch;
        levels[i] = v->active ? v->tone.level : 0;
    }
    return levels;
}

// Isolate the length register and the secondary trigger written by E.
const uint8_t *strobe_probe(int ch, int timer, int length, int mode, int n) {
    static uint8_t volume[22000];
    if (n < 1 || n > (int)sizeof volume)
        return NULL;
    prepare(ch, 34, 2, 0xf0, FX_NONE, 0, 1);
    project.timing = timer;
    project.inst[ch].length = length;
    for (int i = 0; i < 16; ++i)
        project.phrase[0][i] = (NbCell){0, 255, 0, 0};
    project.phrase[0][0] = (NbCell){34, ch,
                                    mode == 4   ? FX_K
                                    : mode == 3 ? FX_NONE
                                                : FX_E,
                                    mode == 4 ? 3 : 0xc0};
    if (mode)
        project.phrase[0][1] = (NbCell){mode == 2 ? 34 : 0, mode == 2 ? ch : 255, FX_E, 0xc0};
    nb_start(&engine, &project, MODE_SONG, ch, 0, 0, 0);
    for (int i = 0; i < n; ++i) {
        nb_render(&engine, &project, out, 1, 4096);
        const NbLane *v = engine.v + ch;
        volume[i] = v->active ? v->tone.level : 0;
    }
    return volume;
}

/* The same monophonic pulse with several lanes active at the same time.
 * Solo runs through the mixer after the commands and timer work. */
void pulse_train(int ch, int code, int mode, const uint8_t *masks, int test) {
    nb_init(&project, 0);
    project.tempo = 128;
    project.timing = mode;
    project.grooves[0][0] = 3;
    project.grooves[0][1] = 0;
    for (int c = 0; c < 4; c++) {
        int f = nb_ensure(&project, 0, c, 0, 1);
        project.inst[c].env[0] = 240;
        project.inst[c].duty = 2;
        for (int i = 0; i < 16; i++) {
            if (masks[i] & (1 << c)) {
                int note = (c == ch ? code : c == WAV ? 13 : c == NOI ? 58 : 34);
                project.phrase[f][i] = (NbCell){note, c, 0, 0};
            }
            if (test && c == WAV && masks[i] & 4) {
                project.phrase[f][i].fx = FX_K;
                project.phrase[f][i].arg = 4;
            }
            if (test == 2 && c == ch && !(i % 4)) {
                project.phrase[f][i].fx = FX_W;
                project.phrase[f][i].arg = 1;
            }
        }
    }
    nb_reset(&engine, &project);
    engine.gain = 1;
    engine.solo = ch;
    nb_start(&engine, &project, MODE_SONG, ch, 0, 0, 0);
}

// Start another lane first and leave it running at the mixer, inaudible.
// Return the actual onset in frames, consuming that single sample.
int onset(int ch, int code, int width, int env, int mode, int other, int wait) {
    nb_init(&project, 0);
    channel = ch;
    project.timing = mode;
    project.tempo = 128;
    project.grooves[0][0] = 3;
    project.grooves[0][1] = 0;
    int f = nb_ensure(&project, 0, ch, 0, 1);
    if (ch == WAV) {
        for (int i = 0; i < 32; i++)
            nb_pack(project.wave[0], i, width);
        project.inst[ch].level = 3;
    } else
        project.inst[ch].duty = width;
    project.inst[ch].env[0] = env;
    project.phrase[f][wait] = (NbCell){code, ch, 0, 0};
    if (other >= 0) {
        int j = nb_ensure(&project, 0, other, 0, 1);
        project.phrase[j][0] = (NbCell){32, other, 0, 0};
    }
    nb_reset(&engine, &project);
    engine.gain = 1;
    engine.solo = ch;
    nb_start(&engine, &project, MODE_SONG, ch, 0, 0, 0);
    for (int i = 0; i < 12000; i++) {
        nb_render(&engine, &project, out, 1, 4096);
        if (engine.v[ch].active && !engine.v[ch].prior.wait)
            return i;
    }
    return -1;
}

#ifdef NB_TRACE_TIMING
// Reference build only. The silent return path and this storage are
// absent from the firmware and browser. A negative offset denotes a
// phase correction for a write that occurred before the grid boundary.
static int32_t (*traces)[4];
static int stride;
static int planned[4], valid_at[4];
int strike_delay(int ch) {
    if (ch == WAV)
        return 0;
    return valid_at[ch] == (int)engine.frames ? planned[ch] : -1000000;
}
void nb_time_write(const NbEngine *e, int ch, int delay) {
    int strobe = e->v[ch].tone.env_strobe;
    // The countdown includes the initial sample of the note.
    planned[ch] = delay + (strobe ? strobe - 1 : 0);
    valid_at[ch] = (int)e->frames;
    if (!traces || !e->ticks)
        return;
    int tick = e->ticks - 1, row = tick / stride;
    if (row < 16 && tick % stride == 0)
        traces[row][ch] = (int32_t)e->frames - 1 + planned[ch];
}
// Test the first IRQ at two resolutions. The scheduler reports CPU
// machine cycles. The oscillator observer runs inside nb_sample after
// any delayed old samples, before the next timer update.
static int32_t (*onsets)[5];
void nb_trace_write(int ch, int second, int mcycles) {
    if (onsets)
        onsets[ch][second] = mcycles;
}
void nb_trace_switch(const NbLane *v, int ch) {
    if (!onsets || v != &engine.v[ch])
        return;
    int32_t now = (int32_t)engine.frames - 1;
    if (onsets[ch][2] < 0)
        onsets[ch][2] = now;
    if (v->tone.env_strobe == 1)
        onsets[ch][3] = now;
}
int timing_probe(int mode, int mask, const uint8_t *cells, int32_t result[4][5]) {
    if (!cells || !result || mask < 1 || mask > 15 || mode < TIMER_DMG || mode > TIMER_CGB)
        return 0;
    nb_init(&project, 0);
    project.tempo = 128;
    project.timing = mode;
    for (int c = 0; c < 4; c++) {
        for (int j = 0; j < 5; j++)
            result[c][j] = -1;
        if (!(mask & (1 << c)))
            continue;
        int p = nb_ensure(&project, 0, c, 0, 1);
        if (p < 0 || p >= NB_PHRASES)
            return 0;
        const uint8_t *row = cells + 5 * c;
        project.inst[c].env[0] = row[3];
        project.inst[c].length = row[4];
        if (c < WAV)
            project.inst[c].duty = 2;
        project.phrase[p][0] = (NbCell){row[0], c, row[1], row[2]};
    }
    nb_reset(&engine, &project);
    nb_start(&engine, &project, MODE_SONG, PU1, 0, 0, 0);
    for (int c = 0; c < 4; c++)
        valid_at[c] = -1;
    // WAV anchors the write grid when it strikes. An isolated voice is
    // the other zero-latency case. Both bypass multi-voice scheduling.
    if (mask & 4)
        result[WAV][0] = 0;
    if (!(mask & (mask - 1)))
        for (int c = 0; c < 4; c++)
            if (mask & (1 << c))
                result[c][0] = 0;
    onsets = result;
    nb_render(&engine, &project, out, 1, 4096);
    for (int c = 0; c < 4; c++) {
        if (!(mask & (1 << c)))
            continue;
        const NbLane *v = &engine.v[c];
        // An isolated E or paired S adds a fixed machine-cycle interval
        // without crossing an interrupt. Use the same value as the APU.
        if (v->tone.env_strobe && result[c][1] == -1)
            result[c][1] = result[c][0] + nb_trigger_gap(c, !!v->tone.sweep_write, v->voice.env[0]);
        result[c][4] = strike_delay(c);
    }
    nb_render(&engine, &project, out, 207, 4096);
    onsets = NULL;
    return engine.ticks == 1;
}

static int prepare_phrase(const uint8_t *p, int timer, int frames, int listen, int duty, int fine) {
    if (!p || !p[1] || frames < 1 || frames > 44100 * 3 || listen < 0 || listen > 3 || (unsigned)duty > 3 ||
        (unsigned)fine > 255)
        return 0;
    nb_init(&project, 0);
    project.timing = timer;
    project.tempo = *p++;
    stride = project.grooves[0][0] = *p++;
    project.grooves[0][1] = 0;
    for (int c = 0; c < 4; c++)
        project.inst[c].env[0] = *p++;
    for (int c = 0; c < 4; c++)
        project.inst[c].length = *p++;
    for (int c = 0; c < 4; c++) {
        int index = nb_ensure(&project, 0, c, 0, 1);
        if (index < 0 || index >= NB_PHRASES)
            return 0;
        project.inst[c].duty = c == listen ? duty : 2;
        if (c == listen && c < WAV)
            project.inst[c].fine = fine;
        for (int row = 0; row < 16; row++, p += 3)
            project.phrase[index][row] = (NbCell){p[0], p[0] ? c : NB_NONE, p[1], p[2]};
    }
    nb_reset(&engine, &project);
    engine.gain = 1;
    engine.solo = listen;
    nb_start(&engine, &project, MODE_SONG, 0, 0, 0, 0);
    return 1;
}
int32_t *busy_play(const uint8_t *p, int timer, int frames, int listen, int32_t markers[16][4]) {
    if (!markers || !prepare_phrase(p, timer, frames, listen, 2, 0))
        return NULL;
    traces = markers;
    int32_t *audio = render(frames);
    traces = NULL;
    return audio;
}
// Sample the logical pitch and the frame of the scheduled high write.
// With no new attack, the oscillator keeps its running counter.
int32_t *arp_play(const uint8_t *p, int timer, int frames, int listen, int duty, int fine,
                  int32_t log[128][4]) {
    if (!log || listen >= WAV || !prepare_phrase(p, timer, frames, listen, duty, fine) || stride > 8)
        return NULL;
    uint32_t ticks = 0;
    for (int i = 0; i < frames; i++) {
        nb_render(&engine, &project, out + 2 * i, 1, 4096);
        if (engine.ticks <= ticks || ticks >= 16u * (unsigned)stride)
            continue;
        int32_t *entry = log[ticks++];
        const NbLane *v = engine.v + listen;
        entry[0] = i;
        entry[1] = v->active ? v->tone.divisor : 0;
        entry[2] = i + 1 + v->prior.wait + v->tone.reload_wait - (v->tone.reload_part != 0);
        entry[3] = (engine.attacks >> listen) & 1;
    }
    return ticks == 16u * (unsigned)stride ? out : NULL;
}
void reloads(int32_t divs[3]) {
    const NbTone *t = &engine.v[channel].tone;
    divs[0] = t->reload_wait ? t->reload_old : t->divisor;
    divs[1] = t->divisor;
    divs[2] = t->reload_wait;
}
#endif

// Return one event byte per tick for a four-lane B phrase. The bits
// identify attacks. In kit mode the byte is the actual pair of hits.
int chances(const uint8_t args[64], int timer, int kit, int count, uint8_t *events) {
    if (!events || !args || count < 1 || count > 65536)
        return 0;
    nb_init(&project, 0);
    project.timing = timer;
    project.tempo = 128;
    project.grooves[0][0] = 1;
    project.grooves[0][1] = 0;
    for (int c = 0; c < 4; c++) {
        if (kit && c != WAV)
            continue;
        int id = nb_ensure(&project, 0, c, 0, 1);
        if (id < 0 || id >= NB_PHRASES)
            return 0;
        int note = kit ? 0x12 : c == NOI ? 55 : 34, ins = kit ? 4 : c;
        project.inst[c].fine = project.inst[c].pu2 = 0;
        for (int j = 0; j < 16; j++)
            project.phrase[id][j] = (NbCell){note, ins, FX_B, args[16 * c + j]};
    }
    nb_reset(&engine, &project);
    engine.gain = 1;
    nb_start(&engine, &project, MODE_SONG, 0, 0, 0, 0);
    for (int i = 0; i < count; i++) {
        nb_tick(&engine, &project);
        if (!engine.playing)
            return 0;
        if (kit)
            events[i] = engine.attacks ? engine.v[WAV].note : 0;
        else {
            events[i] = engine.attacks;
            for (int c = 0; c < 4; c++)
                if ((engine.attacks & (1 << c)) && observed(c) != (c == NOI ? 5 : 298))
                    return -(c + 1);
        }
    }
    return 1;
}
// Feed only observed NR34 write times and frame IDs to the normal renderer.
// This separates a late frame transfer from an error in the wave oscillator.
const int32_t *wave_bus(int note, int model, int total, const uint8_t *bank, int n,
                        const int32_t events[][3]) {
    if (n < 1 || n > 128 || total < 1 || total > 88200 || events[0][0] != 0 || events[0][1] != 0)
        return NULL;
    wave_setup(0, LOOP, 1, 15, 0, FX_NONE, 0, 0);
    project.phrase[0][0].note = note;
    project.timing = model;
    nb_copy(project.wave, bank, 256);
    nb_start(&engine, &project, MODE_SONG, WAV, 0, 0, 0);
    nb_tick(&engine, &project);
    engine.sync = CLOCK_USB; // No external clocks, oscillator runs without advancing the phrase.
    NbTone *t = &engine.v[WAV].tone;
    int pos = 0;
    for (int i = 0; i < n && pos < total; i++) {
        int at = events[i][0], frame = events[i][1], fraction = events[i][2];
        if (at >= total)
            break;
        if (at < pos || at - pos > 8000 || (unsigned)frame > 15 || (unsigned)fraction >= 3 * 4194304u)
            return NULL;
        // Convert Q22 to the firmware's Q16 deadline relative to the
        // assumed midpoint of the current frame. SameBoy can already
        // have elapsed one full sample on the audio timeline.
        int extra = fraction / 64 - 32768;
        t->ram_clock = (at - pos) * 65536 + extra;
        t->ram_ready = frame;
        t->ram_wait = 0;
        int end = nb_min(total, at + 1 + ((extra + 65535) / 65536));
        nb_render(&engine, &project, out + 2 * pos, end - pos, 4096);
        if (end < total && (t->ram_ready != -1 || t->ram_frame != frame))
            return NULL;
        pos = end;
    }
    if (pos < total)
        nb_render(&engine, &project, out + 2 * pos, total - pos, 4096);
    return out;
}

// Only the timing observer is conditional. The samples come from
// the production sequencer, including any natural timer collisions.
static int32_t *restart_log;
static int restart_count;
void nb_observe_resync(int c, int stamp) {
    if (restart_log && restart_count < 256 && c == channel)
        restart_log[restart_count++] = engine.frames - 1 + ((stamp - 1) >> 21);
}
const int32_t *resync_render(int note, int ch, int effect, int model, int bpm, int n, int32_t ticks[256],
                             const uint8_t transition[6]) {
    if (n < 1 || n > 25000 || (unsigned)ch > 3 || (unsigned)(effect - 128) > 15)
        return NULL;
    prepare(ch, note, 2, 0xF0, FX_R, effect, 1);
    project.tempo = bpm;
    if (transition) {
        int next = !!transition[0];
        project.grooves[0][0] = transition[1];
        project.grooves[0][1] = 0;
        if (next)
            project.chain[0][1].phrase = 1;
        project.phrase[next][!next] = (NbCell){transition[2], transition[3], transition[4], transition[5]};
    }
    player_model(model, 0);
    restart_count = 0;
    restart_log = ticks;
    nb_render(&engine, &project, out, n, 4096);
    restart_log = NULL;
    return restart_count < 256 ? out : NULL;
}

// Record changes of the actual wave RAM frame, keeping control and
// audio events on one timeline. The 16 phrase rows use note codes.
const int32_t *manual_test(int note, int model, int tempo, int groove, int start, int count,
                           const uint8_t *bank, const uint8_t *cells, int32_t events[128],
                           const uint8_t *table) {
    if (count < 1 || count > 120000 || tempo < 40 || tempo > 295 || (unsigned)start >= 256)
        return NULL;
    wave_setup(start, MANUAL, 4, 15, 0, FX_NONE, 0, 0);
    if (table) {
        project.inst[2].table = 0;
        nb_copy(project.table[0], table, sizeof(project.table[0]));
    }
    project.inst[7] = project.inst[2];
    project.inst[7].frame = (start + 4) & 255;
    project.timing = model;
    project.tempo = tempo;
    project.grooves[0][0] = groove;
    project.grooves[0][1] = 0;
    nb_copy(project.phrase[0], cells, 16 * sizeof(NbCell));
    project.phrase[0][0].note = note;
    nb_copy(project.wave, bank, sizeof(project.wave));
    nb_start(&engine, &project, MODE_SONG, WAV, 0, 0, 0);
    int old = -1, idx = 0;
    for (int i = 0; i < count; i++) {
        uint32_t tick = engine.ticks;
        int write = engine.v[WAV].tone.ram_pending && engine.v[WAV].tone.ram_clock <= 0;
        nb_render(&engine, &project, &out[2 * i], 1, 4096);
        NbTone *t = &engine.v[WAV].tone;
        if (write || (t->ram_pending != 2 &&
                      (t->ram_frame != old || (tick != engine.ticks && (engine.attacks & (1 << WAV)))))) {
            old = t->ram_frame;
            if (idx >= 128)
                return NULL;
            events[idx++] = i;
            events[idx++] = old;
        }
    }
    return out;
}
